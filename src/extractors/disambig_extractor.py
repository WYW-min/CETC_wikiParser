"""
消歧义提取器模块

从维基页面中提取消歧义信息
"""

from typing import Dict, Any, Tuple, List
import mwparserfromhell as mwp
import re
from loguru import logger

try:
    from .base_extractor import BaseExtractor
except ImportError:
    from base_extractor import BaseExtractor


class DisambigExtractor(BaseExtractor):
    """消歧义信息处理器主类"""
    
    def __init__(self):
        # 消歧义模板名称列表
        self.disambig_templates = {
            'disambig', 'disambiguation', 'dab', 'disamb', 'disambiguation',
            '消歧义', '消歧義', 'disambiguation needed', 'dn', 'clarify',
            'hndis', 'geo-dis', 'school-dis', 'hospital-dis', 'church-dis'
        }
        
        # 消歧义标题后缀
        self.disambig_title_suffixes = [
            "(消歧义)", "(消歧義)", "(disambiguation)", "(disambig)"
        ]

    def extract(
        self,
        wikicode: str | mwp.wikicode.Wikicode,
        title: str = ""
    ) -> tuple[Dict[str, Any], mwp.wikicode.Wikicode]:
        """
        处理维基代码，提取消歧义信息
        
        Args:
            wikicode: 维基代码字符串或解析对象
            title: 页面标题，用于检测标题中的消歧义标记
            
        Returns:
            元组包含：
            - 消歧义信息字典
            - 移除消歧义模板后的维基代码对象
        """
        # 创建新的 wikicode 对象，避免修改原始输入
        if isinstance(wikicode, str):
            code = mwp.parse(wikicode)
        else:
            code = mwp.parse(str(wikicode))
        
        disambig_info = {
            "is_disambiguation": False,
            "disambiguation_type": None,
            "templates": [],
            "title_suffix": None,
            "__meta__": {}
        }
        
        # 检查标题中的消歧义标记
        self._check_title_disambiguation(title, disambig_info)
        
        # 查找消歧义模板
        disambig_templates = [
            template for template in code.filter_templates()
            if self._is_disambig_template(template)
        ]
        
        # 处理消歧义模板
        for template in disambig_templates:
            self._process_disambig_template(template, disambig_info)
            code.remove(template)
        
        # 设置总体消歧义状态
        disambig_info["is_disambiguation"] = (
            len(disambig_info["templates"]) > 0 or 
            disambig_info["title_suffix"] is not None
        )
        
        return disambig_info, code
    
    def _check_title_disambiguation(self, title: str, disambig_info: Dict[str, Any]) -> None:
        """检查标题中的消歧义标记"""
        if not title:
            return
            
        title = title.strip()
        for suffix in self.disambig_title_suffixes:
            if title.endswith(suffix):
                disambig_info["title_suffix"] = suffix
                disambig_info["disambiguation_type"] = "title_based"
                break
    
    def _is_disambig_template(self, template) -> bool:
        """判断是否为消歧义模板"""
        template_name = self.normalize_template_name(template.name).lower()
        return template_name in self.disambig_templates
    

    def normalize_template_name(self, name_obj: str | mwp.wikicode.Wikicode) -> str:
        """标准化模板名称"""
        name = str(getattr(name_obj, "strip_code", lambda: str(name_obj))()).strip()
        name = name.replace("_", " ")
        name = re.sub(r"(?i)^template:\s*", "", name)
        return name
    
    
    def _process_disambig_template(self, template, disambig_info: Dict[str, Any]) -> None:
        """处理单个消歧义模板"""
        template_name = self.normalize_template_name(template.name)
        
        template_data = {
            "name": template_name,
            "params": []
        }
        
        # 处理模板参数
        for param in template.params:
            param_name = str(param.name).strip()
            param_value = str(param.value).strip()
            
            if param_name:
                template_data["params"].append({
                    "name": param_name,
                    "value": param_value
                })
            else:
                template_data["params"].append(param_value)
        
        disambig_info["templates"].append(template_data)
        
        # 设置消歧义类型
        if not disambig_info["disambiguation_type"]:
            disambig_info["disambiguation_type"] = "template_based"