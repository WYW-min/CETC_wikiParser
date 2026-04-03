"""
基础提取器

所有提取器的基类
"""

from abc import ABC, abstractmethod
import re
from typing import Any, Dict, List, Tuple
import mwparserfromhell as mwp

class BaseExtractor(ABC):
    """
    基础提取器抽象类
    
    所有具体提取器都应该继承此类
    """
    
    def __init__(self):
        """初始化基础提取器"""
        pass
    
    @abstractmethod
    def extract(self, wikicode) -> Tuple[Any, Any]:
        """
        提取数据的抽象方法
        
        Args:
            wikicode: 输入的维基代码
            
        Returns:
            提取结果元组
        """
        pass
    
    def __call__(self, *args, **kwds):
        return self.extract(*args, **kwds)
    
    def normalize_template_name(self, name_obj: str | mwp.wikicode.Wikicode) -> str:
        """标准化模板名称"""
        name = str(getattr(name_obj, "strip_code", lambda: str(name_obj))()).strip()
        name = name.replace("_", " ")
        name = re.sub(r"(?i)^template:\s*", "", name)
        return name
    
    
    def process_field_value(self, val_code) -> Tuple[Any, List[str], List[str], Dict[str, Any]]:
        """
        处理字段值，返回清理后的值、链接、图片和衍生数据
        
        Args:
            val_code: mwparserfromhell 解析的维基代码对象
            
        Returns:
            Tuple containing:
            - final_value: 清理后的最终值
            - links: 提取的维基链接列表
            - images: 提取的图片链接列表
            - derived_data: 从模板中提取的结构化数据
        """
        # 获取原始文本
        raw_wikitext = str(val_code)
        
        # 清理文本
        cleaned_text = self.remove_refs(raw_wikitext)
        final_text = mwp.parse(cleaned_text).strip_code().strip()
        
        # 提取链接和图片
        links, images = self.extract_links_and_images(val_code)
        
        # 解析模板获取衍生数据
        derived_data = self.parse_date_templates(val_code)
        
        # 处理多值字段
        value_items = self.split_list_values(final_text)
        final_value = value_items if len(value_items) > 1 else final_text
        
        return final_value, links, images, derived_data
    
    def split_list_values(self, text: str) -> List[str]:
        """将文本按常见分隔符拆分为列表"""
        # 支持 <br>、换行、中文顿号、分号、项目符号等分隔符
        separators = r"(?i)<br\s*/?>|\n|、|;|；|•|\u2022|·"
        parts = re.split(separators, text)
        
        # 清理并过滤空值
        cleaned_parts = []
        for part in parts:
            cleaned = part.strip(" ，,;；·•")
            if cleaned:
                cleaned_parts.append(cleaned)
        
        return cleaned_parts


    def remove_refs(self, wikitext: str) -> str:
        """移除引用标签"""
        # 移除 <ref>…</ref> 和 <ref name="…"/>
        wikitext = re.sub(r"(?is)<ref[^>/]*?>.*?</ref>", "", wikitext)
        wikitext = re.sub(r"(?is)<ref[^>]*/>", "", wikitext)
        return wikitext

    def extract_links_and_images(self, val_code) -> Tuple[List[str], List[str]]:
        """提取维基链接和图片链接"""
        links, images = [], []
        
        for wikilink in val_code.filter_wikilinks(recursive=True):
            title = str(wikilink.title).strip()
            links.append(title)
            
            # 检查是否为图片链接
            image_pattern = r"(?i)^(file|image|文件|圖像|图像|檔案|档案):"
            if re.match(image_pattern, title):
                images.append(title)
        
        return links, images
    
    
    def parse_date_templates(self, val_code) -> Dict[str, Any]:
        """解析日期相关模板，提取结构化数据"""
        result: Dict[str, Any] = {}
        
        for template in val_code.filter_templates(recursive=True):
            name = self.normalize_template_name(template.name).lower()
            
            # 解析出生日期模板
            if name in {"birth date and age", "birth date", "bda"}:
                date_info = self._extract_date_from_template(template)
                if date_info:
                    result.setdefault("dates", {})["birth_date_iso"] = date_info
            
            # 解析年龄模板
            elif name == "age":
                age_info = self._extract_age_from_template(template)
                if age_info:
                    result.setdefault("derived", {})["age_from_template"] = age_info
        
        return result
    

    def _extract_date_from_template(self, template) -> str | None:
        """从日期模板中提取ISO格式日期"""
        try:
            year = int(template.get(1).value.strip_code())
            month = int(template.get(2).value.strip_code())
            day = int(template.get(3).value.strip_code())
            return f"{year:04d}-{month:02d}-{day:02d}"
        except (ValueError, AttributeError):
            return None
        
    def _extract_age_from_template(self, template) -> Dict[str, int] | None:
        """从年龄模板中提取年龄信息"""
        try:
            year = int(template.get(1).value.strip_code())
            month = int(template.get(2).value.strip_code())
            day = int(template.get(3).value.strip_code())
            return {"year": year, "month": month, "day": day}
        except (ValueError, AttributeError):
            return None