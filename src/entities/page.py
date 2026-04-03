"""
页面实体类
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class WikiPage:
    """维基百科页面实体"""
    title: str
    content: str
    page_id: Optional[int] = None
    namespace: Optional[int] = None
    redirect_title: Optional[str] = None
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.title:
            raise ValueError("页面标题不能为空")
        if not self.content:
            raise ValueError("页面内容不能为空")
    
    @property
    def content_length(self) -> int:
        """获取内容长度"""
        return len(self.content)
    
    @property
    def is_redirect(self) -> bool:
        """判断是否为重定向页面"""
        return self.redirect_title is not None or self.content.strip().lower().startswith('#redirect')
    
    def __str__(self) -> str:
        return f"WikiPage(title='{self.title}', content_length={len(self.content)})"


# 保持向后兼容
Page = WikiPage
