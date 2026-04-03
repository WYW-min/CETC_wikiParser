"""
分类提取器模块

从维基页面中提取分类信息
"""

from typing import List, Tuple
import mwparserfromhell
import re
from loguru import logger

try:
    from .base_extractor import BaseExtractor
except ImportError:
    from base_extractor import BaseExtractor


"""
维基百科分类信息提取工具

提供从维基百科页面中提取分类信息的功能。
"""

from typing import Any, Dict, List, Optional
import mwparserfromhell as mwp


class CategoryExtractor(BaseExtractor):
    """分类信息处理器主类"""
    
    def __init__(self):
        # 分类前缀列表
        self.category_prefixes = ['category:', '分类:', 'cat:']
    
    def extract(
        self,
        wikicode: str | mwp.wikicode.Wikicode
    ) -> tuple[Dict[str, Any], mwp.wikicode.Wikicode]:
        """
        处理维基代码，提取分类信息
        
        Args:
            wikicode: 维基代码字符串或解析对象
            
        Returns:
            元组包含：
            - 分类信息字典
            - 移除分类链接后的维基代码对象
        """
        # 创建新的 wikicode 对象，避免修改原始输入
        if isinstance(wikicode, str):
            code = mwp.parse(wikicode)
        else:
            code = mwp.parse(str(wikicode))
        
        category_info = {
            "categories": [],
            "category_count": 0,
            "__meta__": {
                "sorted_categories": [],
                "hidden_categories": [],
                "category_links": []
            }
        }
        
        # 查找所有分类链接
        category_links = [
            link for link in code.filter_wikilinks()
            if self._is_category_link(link)
        ]
        
        # 处理每个分类链接
        for link in category_links:
            category_data = self._process_category_link(link)
            category_info["categories"].append(category_data)
            category_info["__meta__"]["category_links"].append(str(link))
            code.remove(link)
        
        # 统计信息
        category_info["category_count"] = len(category_info["categories"])
        
        # 分类排序和分组
        self._organize_categories(category_info)
        
        return category_info, code
    
    def _is_category_link(self, link) -> bool:
        """判断是否为分类链接"""
        link_title = str(link.title).strip().lower()
        return any(link_title.startswith(prefix) for prefix in self.category_prefixes)
    
    def _process_category_link(self, link) -> Dict[str, Any]:
        """处理单个分类链接"""
        link_title = str(link.title).strip()
        
        # 提取分类名称（移除前缀）
        category_name = link_title
        for prefix in self.category_prefixes:
            if link_title.lower().startswith(prefix):
                category_name = link_title[len(prefix):].strip()
                break
        
        # 提取排序键
        sort_key = None
        if link.text:
            sort_key = str(link.text).strip()
        
        category_data = {
            "name": category_name,
            "sort_key": sort_key,
            "original_link": str(link),
            "is_hidden": self._is_hidden_category(category_name)
        }
        
        return category_data
    
    def _is_hidden_category(self, category_name: str) -> bool:
        """判断是否为隐藏分类"""
        hidden_keywords = [
            'hidden', '隐藏', 'maintenance', '维护', 'tracking', '跟踪',
            'cleanup', '清理', 'stub', '小作品', 'pages with', '含有'
        ]
        
        category_lower = category_name.lower()
        return any(keyword in category_lower for keyword in hidden_keywords)
    
    def _organize_categories(self, category_info: Dict[str, Any]) -> None:
        """组织和分类信息"""
        sorted_categories = []
        hidden_categories = []
        
        for category in category_info["categories"]:
            if category["is_hidden"]:
                hidden_categories.append(category)
            else:
                sorted_categories.append(category)
        
        # 按名称排序
        sorted_categories.sort(key=lambda x: x["name"])
        hidden_categories.sort(key=lambda x: x["name"])
        
        category_info["__meta__"]["sorted_categories"] = sorted_categories
        category_info["__meta__"]["hidden_categories"] = hidden_categories