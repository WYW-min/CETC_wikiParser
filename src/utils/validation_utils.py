"""
验证工具模块

提供数据验证功能
"""

def validate_page_input(title: str, content: str):
    """
    验证页面输入数据
    
    Args:
        title: 页面标题
        content: 页面内容
        
    Raises:
        ValueError: 当输入数据无效时
    """
    if not title or not title.strip():
        raise ValueError("页面标题不能为空")
    
    if not content or not content.strip():
        raise ValueError("页面内容不能为空")
    
    if len(title) > 1000:
        raise ValueError("页面标题过长")

class ValidationUtils:
    """验证工具类"""
    
    @staticmethod
    def validate_page_input(title: str, content: str):
        """验证页面输入"""
        validate_page_input(title, content)
