"""
数据库配置管理
"""
from typing import Dict, Any
import tomllib
from pathlib import Path


class DatabaseConfig:
    """数据库配置管理器"""
    
    def __init__(self, config_path: str = "config.toml"):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = Path(config_path)
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if not self.config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
        
        with open(self.config_path, "rb") as f:
            return tomllib.load(f)
    
    @property
    def database_config(self) -> Dict[str, Any]:
        """获取数据库配置"""
        return self._config.get("database", {})
    
    @property
    def output_path(self) -> str:
        """获取输出路径"""
        return self._config.get("outpath", "./data")
    
    @property
    def log_path(self) -> str:
        """获取日志路径"""
        return self._config.get("logpath", "./logs")
    
    @property
    def batch_size(self) -> int:
        """获取批处理大小"""
        return self._config.get("batch_size", 1000)
    
    def get(self, key: str, default=None):
        """获取配置项"""
        return self._config.get(key, default)
