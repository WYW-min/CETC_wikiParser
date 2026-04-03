"""
日志工具模块
"""

import sys
from pathlib import Path
from loguru import logger


def setup_logging(log_path: Path = None, level: str = "INFO") -> None:
    """
    设置日志配置
    
    Args:
        log_path: 日志文件路径
        level: 日志级别
    """
    # 移除默认的stderr处理器
    logger.remove()
    
    # 添加控制台输出
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
        level="ERROR"
    )
    
    # 如果指定了日志路径，添加文件输出
    if log_path:
        log_path = Path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.add(
            log_path,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
            level=level,
            rotation="100 MB",
            retention="10 days"
        )
        
def _get_tqdm():
    """获取合适的tqdm版本"""
    try:
        # 检查是否在 Jupyter 环境中
        get_ipython()
        # 尝试导入 notebook 版本
        from tqdm.notebook import tqdm
        return tqdm
    except (NameError, ImportError):
        # 如果不在 Jupyter 中或者缺少 ipywidgets，使用普通版本
        from tqdm import tqdm
        return tqdm