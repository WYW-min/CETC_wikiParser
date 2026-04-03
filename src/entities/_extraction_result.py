"""
提取结果实体类
"""
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from pathlib import Path

try:
    from .page import WikiPage
except ImportError:
    from page import WikiPage


@dataclass
class ExtractionResult:
    """
    页面提取结果
    
    包含页面解析过程中提取的所有信息
    """
    page: WikiPage
    infoboxes: List[Dict[str, Any]] = field(default_factory=list)
    categories: List[str] = field(default_factory=list)
    disambig_info: Dict[str, Any] = field(default_factory=dict)
    abstract: str = ""
    markdown: str = ""
    markdown_path: Optional[Path] = None
    _is_disambiguation: bool = field(default=False, init=False)
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.page:
            raise ValueError("页面对象不能为空")
    
    @property
    def title(self) -> str:
        """页面标题"""
        return self.page.title
    
    @property
    def has_infobox(self) -> bool:
        """是否包含信息框"""
        return bool(self.infoboxes)
    
    @property
    def infobox_count(self) -> int:
        """信息框数量"""
        return len(self.infoboxes)
    
    @property
    def category_count(self) -> int:
        """分类数量"""
        return len(self.categories)
    
    @property
    def is_disambiguation(self) -> bool:
        """是否为消歧义页面"""
        return bool(self.disambig_info) or self._is_disambiguation
    
    @is_disambiguation.setter
    def is_disambiguation(self, value: bool):
        """设置是否为消歧义页面"""
        self._is_disambiguation = value
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "title": self.title,
            "abstract": self.abstract,
            "infoboxes": self.infoboxes,
            "infobox_count": self.infobox_count,
            "categories": self.categories,
            "category_count": self.category_count,
            "disambiguation_info": self.disambig_info,
            "is_disambiguation": self.is_disambiguation,
            "has_infobox": self.has_infobox,
            "markdown_path": str(self.markdown_path) if self.markdown_path else None,
        }
