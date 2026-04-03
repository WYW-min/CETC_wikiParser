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

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Union
from pathlib import Path
disambig_indicators = [
    "(消歧义)", "(消歧義)", "(disambiguation)",
    "（消歧义）", "（消歧義）", "（disambiguation）"
]

class ExtractionResult(BaseModel):
    """页面提取结果，包含页面解析过程中提取的所有信息"""


    page_id:str = Field(..., description="页面ID")
    
    
    title: str = Field(
        ...,
        description="页面标题"
    )
    
    infoboxes_info: List[Dict[str, Any]] | None = Field(
        None,
        description="页面中提取的信息框列表，每个信息框为键值对字典"
    )
    categories_info: Dict[str, Any] | None = Field(
        None,
        description="页面所属的分类信息"
    )
    disambig_info: Dict[str, Any] | None = Field(
        None,
        description="消歧义页面信息，包含相关链接和说明"
    )
    abstract: str = Field(
        ...,
        description="页面摘要内容"
    )
    markdown: str = Field(
        ...,
        description="页面转换后的Markdown格式内容"
    )
    

    @property
    def is_disambiguation_page(self) -> bool:
        """判断当前页面是否为消歧义页面"""
        if not bool(self.disambig_info):
            return False
        else:
            return self.disambig_info.get("is_disambiguation", False)

    @property
    def has_infobox(self) -> bool:
        """是否包含信息框"""
        return bool(self.infoboxes_info)
    
    
