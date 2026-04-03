"""
文件操作工具
"""
import re
import hashlib
from pathlib import Path
from typing import Set
from config.settings import (
    MAX_FILENAME_LENGTH, 
    FILENAME_HASH_LENGTH, 
    WINDOWS_RESERVED_NAMES, 
    UNSAFE_FILENAME_CHARS
)


def safe_filename(title: str, max_length: int = MAX_FILENAME_LENGTH) -> str:
    """
    生成安全的文件名
    
    Args:
        title: 原始标题
        max_length: 最大文件名长度
        
    Returns:
        安全的文件名
    """
    if not title:
        return "untitled"
    
    # 替换不安全字符
    safe_title = re.sub(UNSAFE_FILENAME_CHARS, '_', title)
    
    # 替换连续的空格和下划线
    safe_title = re.sub(r'[_\s]+', '_', safe_title)
    
    # 移除首尾的点号和空格
    safe_title = safe_title.strip('. ')
    
    # 检查Windows保留名称
    if safe_title.upper() in WINDOWS_RESERVED_NAMES:
        safe_title = f"_{safe_title}"
    
    # 处理过长的文件名
    if len(safe_title) > max_length:
        title_hash = hashlib.md5(title.encode('utf-8')).hexdigest()[:FILENAME_HASH_LENGTH]
        safe_title = safe_title[:max_length-9] + "_" + title_hash
    
    # 确保不为空
    if not safe_title:
        title_hash = hashlib.md5(title.encode('utf-8')).hexdigest()[:FILENAME_HASH_LENGTH]
        safe_title = f"page_{title_hash}"
    
    return safe_title


def get_unique_filename(filename: str, used_filenames: Set[str]) -> str:
    """
    获取唯一的文件名，避免冲突
    
    Args:
        filename: 原始文件名
        used_filenames: 已使用的文件名集合
        
    Returns:
        唯一的文件名
    """
    if filename not in used_filenames:
        return filename
    
    # 如果文件名已存在，添加数字后缀
    base_name = filename
    counter = 1
    while f"{base_name}_{counter}" in used_filenames:
        counter += 1
    
    return f"{base_name}_{counter}"


def ensure_directory(path: Path) -> None:
    """
    确保目录存在
    
    Args:
        path: 目录路径
    """
    path.mkdir(parents=True, exist_ok=True)


def write_text_file(file_path: Path, content: str, encoding: str = "utf-8") -> None:
    """
    写入文本文件
    
    Args:
        file_path: 文件路径
        content: 文件内容
        encoding: 编码格式
    """
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding=encoding)
