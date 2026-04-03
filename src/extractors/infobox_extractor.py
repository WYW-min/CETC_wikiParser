"""
信息框提取器模块

从维基页面中提取信息框数据
"""

from typing import List, Dict, Any, Tuple
import mwparserfromhell as mwp
from loguru import logger
from src.config.settings import InfoboxConfig
try:
    from .base_extractor import BaseExtractor
except ImportError:
    from base_extractor import BaseExtractor


class InfoboxExtractor(BaseExtractor):
    """信息框处理器主类"""
    
    def __init__(self):
        super().__init__()

    def extract(
        self,
        wikicode: str | mwp.wikicode.Wikicode,
        *,
        only_best: bool = False
    ) -> Tuple[List[Dict[str, Any]], mwp.wikicode.Wikicode]:
        """
        处理维基代码，提取信息框数据
        
        Args:
            wikicode: 维基代码字符串或解析对象
            only_best: 是否只返回字段最多的信息框
            
        Returns:
            元组: (信息框数据列表, 移除信息框后的wikicode)
        """
        # 创建新的 wikicode 对象，避免修改原始输入
        if isinstance(wikicode, str):
            code = mwp.parse(wikicode)
        else:
            # 通过字符串重新解析来创建副本
            code = mwp.parse(str(wikicode))
        
        # 查找所有信息框模板
        infoboxes = [
            template for template in code.filter_templates()
            if self.is_infobox_template(template)
        ]
        
        if not infoboxes:
            return [], code
        
        # 处理每个信息框
        processed_boxes = []
        templates_to_remove = []
        
        for infobox in infoboxes:
            try:
                processed_data = self._process_single_infobox(infobox)
                processed_boxes.append(processed_data)
                templates_to_remove.append(infobox)
            except Exception as e:
                logger.warning(f"处理信息框时出错: {e}, 模板: {infobox.name}")
                # 继续处理其他信息框
                continue
        
        # 安全移除模板
        self._safe_remove_templates(code, templates_to_remove)
        
        # 根据需要返回最佳结果或全部结果
        if only_best and processed_boxes:
            return [self._select_best_infobox(processed_boxes)], code
        
        return processed_boxes, code
    
    def _safe_remove_templates(self, code: mwp.wikicode.Wikicode, templates_to_remove: List) -> None:
        """安全地移除模板"""
        for template in templates_to_remove:
            try:
                code.remove(template)
            except ValueError as e:
                # 如果直接移除失败，尝试通过字符串替换
                try:
                    template_str = str(template)
                    code_str = str(code)
                    if template_str in code_str:
                        # 使用字符串替换的方式移除
                        new_code_str = code_str.replace(template_str, '', 1)
                        # 重新解析并替换内容
                        new_code = mwp.parse(new_code_str)
                        code.nodes = new_code.nodes
                        logger.debug(f"通过字符串替换移除模板: {template.name}")
                    else:
                        logger.warning(f"无法移除模板: {template.name}, 原因: {e}")
                except Exception as fallback_error:
                    logger.warning(f"移除模板失败: {template.name}, 错误: {fallback_error}")
                    # 继续处理，不中断整个流程
                    continue
    
    def is_infobox_template(self, template) -> bool:
        """判断是否为信息框模板"""
        try:
            name = self.normalize_template_name(template.name).lower()
            
            # 检查标准前缀
            infobox_prefixes = ("infobox",) + InfoboxConfig.ZH_INFOBOX_PREFIXES
            if any((prefix.lower() in name) for prefix in infobox_prefixes):
                return True
            
            str_chunks = name.split()
            # 检查特殊信息框
            if any(chunk.strip().endswith(InfoboxConfig.GOOD_FLAG) for chunk in str_chunks):
                return True
            
            return False
        except Exception as e:
            logger.warning(f"检查信息框模板时出错: {e}")
            return False
    
    def _process_single_infobox(
        self, 
        infobox
    ) -> Dict[str, Any]:
        """处理单个信息框"""
        try:
            data: Dict[str, Any] = {
                "__template__": self.normalize_template_name(infobox.name)
            }
            
            # 元数据收集
            meta_links: Dict[str, List[str]] = {}
            meta_images: Dict[str, List[str]] = {}
            derived_data: Dict[str, Any] = {}
            
            # 处理每个参数
            for param in infobox.params:
                try:
                    self._process_single_param(param, data, meta_links, meta_images, derived_data)
                except Exception as e:
                    logger.debug(f"处理参数时出错: {e}, 参数: {param}")
                    continue
            
            # 添加元数据
            self._add_metadata_to_result(data, meta_links, meta_images, derived_data)
            
            return data
        except Exception as e:
            logger.error(f"处理信息框失败: {e}")
            raise

    def _process_single_param(
        self, 
        param, 
        data: Dict[str, Any], 
        meta_links: Dict[str, List[str]], 
        meta_images: Dict[str, List[str]], 
        derived_data: Dict[str, Any]
    ) -> None:
        """处理单个参数"""
        try:
            raw_key = str(param.name.strip_code().strip())
            if not raw_key:
                return

            normalized_key = InfoboxConfig.normalize_key(raw_key)

            # 处理字段值
            value, links, images, extra_data = self.process_field_value(
                param.value
            )
            
            # 检查值的有效性
            value_text = value if isinstance(value, str) else str(value)
            if value_text in InfoboxConfig.INVALID_VALUES:
                return
            
            # 收集链接和图片
            if links:
                meta_links[normalized_key] = links
            if images:
                meta_images[normalized_key] = images
            
            # 合并衍生数据
            for category, category_data in extra_data.items():
                derived_data.setdefault(category, {}).update(category_data)
            
            # 处理重复键（保留信息量更大的值）
            if normalized_key in data:
                if self._get_value_score(value) > self._get_value_score(data[normalized_key]):
                    data[normalized_key] = value
            else:
                data[normalized_key] = value
                
        except Exception as e:
            logger.debug(f"处理单个参数时出错: {e}")
            # 继续处理其他参数

    def _add_metadata_to_result(
        self, 
        data: Dict[str, Any], 
        meta_links: Dict[str, List[str]], 
        meta_images: Dict[str, List[str]], 
        derived_data: Dict[str, Any]
    ) -> None:
        """添加元数据到结果中"""
        if meta_links or meta_images or derived_data:
            data["__meta__"] = {}
            if meta_links:
                data["__meta__"]["links"] = meta_links
            if meta_images:
                data["__meta__"]["images"] = meta_images
            if derived_data:
                data["__meta__"]["derived"] = derived_data
    
    @staticmethod
    def _get_value_score(value: Any) -> int:
        """计算值的信息量分数"""
        if isinstance(value, str):
            return len(value)
        elif isinstance(value, list):
            return sum(len(str(item)) for item in value)
        else:
            return len(str(value))
    
    @staticmethod
    def _select_best_infobox(infoboxes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """选择字段数量最多的信息框"""
        def count_data_fields(data: Dict[str, Any]) -> int:
            return sum(1 for key in data.keys() if not key.startswith("__"))
        
        return max(infoboxes, key=count_data_fields)
