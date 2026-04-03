
"""
应用设置和常量
"""

# 文件名相关设置
MAX_FILENAME_LENGTH = 200
FILENAME_HASH_LENGTH = 8

# Windows保留文件名
WINDOWS_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
}

# 文件系统不安全字符
UNSAFE_FILENAME_CHARS = r'[<>:"/\\|?*\x00-\x1f]'

# 默认处理进程数
DEFAULT_MAX_PROCESSES = 8

# 日志格式
LOG_FORMAT = "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {message}"

# infobox相关配置
class InfoboxConfig:
    
    @staticmethod
    def normalize_key(key: str) -> str:
        """标准化字段键名"""
        key = key.strip()
        
        # 查找别名映射
        for canonical_key, aliases in InfoboxConfig.KEY_ALIASES.items():
            if key == canonical_key or key in aliases:
                return canonical_key
        
        return key
    # 中文信息框前缀
    ZH_INFOBOX_PREFIXES = ("信息框", "資訊框", "資料框")
    
    # 特殊信息框模板（非标准命名但实际是信息框）
    GOOD_FLAG = "box"
    
    # 字段名标准化映射
    KEY_ALIASES = {
        "birth_date": ["出生日期", "出生", "生於", "出生时间", "出生時間"],
        "birth_place": ["出生地", "出生地点", "出生地點"],
        "death_date": ["逝世日期", "死亡日期"],
        "death_place": ["逝世地", "死亡地"],
        "spouse": ["配偶"],
        "children": ["子女", "子嗣"],
        "website": ["网站", "網站", "网址", "網址", "网站地址", "官方網站"],
        "image": ["image", "image_name", "图像", "圖像", "图片", "圖片", 
                 "肖像", "照片", "logo", "徽标", "標誌"],
    }
    
    # 无效值集合
    INVALID_VALUES = {"—", "-", "— —", "N/A", "n/a", "未知", "不详", "不詳", ""}


# 配置文件读取函数
import tomllib
from pathlib import Path
from typing import Dict, Any
from loguru import logger
import json
def load_config(config_path: Path = None) -> Dict[str, Any]:
    """加载配置文件"""
    if config_path is None:
        config_path = Path(__file__).parent.parent / "config.toml"
    config_dict = {}
    try:
        with open(config_path, "rb") as f:
            config_dict = tomllib.load(f)
    except Exception as e:
        logger.exception(f"加载配置文件失败: {e}")
    finally:
        config_dict["now_str"] = get_now_str()
    
        return config_dict

def _add_nowstr_for_path(config_dict: Dict[str, Any], now_str) -> None:
    """为配置字典中的路径添加时间戳"""
    
    new_config = dict()
    for k, v in config_dict.items():
        if isinstance(v, str) and k.endswith("path"):
            new_config[k] = str(Path(v) / now_str)
        elif isinstance(v, dict):
            new_config[k] = _add_nowstr_for_path(v, now_str)
        else:
            new_config[k] = v

    return new_config

def get_database_config(config_dict: Dict[str, Any]) -> Dict[str, Any]:
    """获取数据库配置"""
    return config_dict.get("database", {})


def get_now_str():
    from datetime import datetime
    return datetime.now().strftime("%Y%m%d%H%M%S")

def format_config(config_dict):
    """格式化配置字典"""
    return json.dumps(config_dict, indent=4, ensure_ascii=False)
