"""
页面实体类
"""
from pydantic import BaseModel, Field
from typing import Optional


class WikiPage(BaseModel):
    """维基百科页面实体"""
    page_id: int = Field(..., description="页面唯一标识符")
    title: str = Field(..., description="页面标题", min_length=1)
    content: str = Field(..., description="页面内容")
    redirect_target: str|None = Field(None, description="重定向目标页面标题")
