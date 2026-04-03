"""
新的数据库读取器模块

基于重构后的设计提供数据库访问功能
"""

import uuid
from typing import Iterator, Dict, Any, Optional
import pandas as pd
import ibis
from ibis import _
from loguru import logger
from src.utils.logging_utils import _get_tqdm

class WikiDataReader:
    """
    维基数据读取器
    
    从PostgreSQL数据库读取维基数据，支持直接DataFrame和分批读取
    """
    
    def __init__(self, db_config: Dict[str, Any]) -> None:
        """
        初始化读取器
        
        Args:
            db_config: 数据库配置字典
        """
        self.instance_id = str(uuid.uuid4())[:8]
        self.db_config = db_config
        self.con = None
        self.query = None
        self.total_count = None
        
        self._validate_config()
        self._connect_database()
        self._build_query()
        
        logger.info(f"[{self.instance_id}] WikiDataReader 初始化完成")
    
    def _validate_config(self) -> None:
        """验证数据库配置"""
        required_keys = ['host', 'port', 'database', 'user', 'password']
        missing_keys = [key for key in required_keys if key not in self.db_config]
        
        if missing_keys:
            raise ValueError(f"缺少必要的数据库配置: {missing_keys}")
    
    def _connect_database(self) -> None:
        """建立数据库连接"""
        try:
            connect_config = {
                'host': self.db_config['host'],
                'port': self.db_config.get('port', 5432),
                'database': self.db_config['database'],
                'user': self.db_config['user'],
                'password': self.db_config['password'],
            }
            
            # 添加schema配置
            if 'schema' in self.db_config:
                connect_config['options'] = f"-c search_path={self.db_config['schema']}"
            
            self.con = ibis.postgres.connect(**connect_config)
            
            logger.info(f"[{self.instance_id}] 数据库连接成功")
            
        except Exception as e:
            logger.error(f"[{self.instance_id}] 数据库连接失败: {e}")
            raise
    
    def _build_query(self) -> None:
        """构建查询表达式"""
        try:
            # 获取表引用
            pages = self.con.table('v_page_with_current_revision')
            content = self.con.table('content_blob')
            
            # 构建查询
            self.query = (
                pages
                .filter(_.is_redirect == False)
                .select([
                    'page_id',
                    _.latest_rev_id.name('rev_id'),
                    'content_id',
                    'title'
                ])
                .join(content, 'content_id')
                .select([
                    'page_id',
                    'rev_id',
                    'content_id',
                    'title',
                    content.data.name('content')
                ])
            )
            
            # 获取总数量
            self.total_count = (
                pages
                .filter(pages.is_redirect == False)
                .count()
                .execute()
            )
            
            logger.info(f"[{self.instance_id}] 查询构建完成，总记录数: {self.total_count}")
            
        except Exception as e:
            logger.error(f"[{self.instance_id}] 构建查询失败: {e}")
            raise
    
    def __call__(self, limit: Optional[int] = None, show_progress: bool = True) -> pd.DataFrame:
        """
        直接读取数据并返回DataFrame
        
        Args:
            limit: 限制读取的记录数
            show_progress: 是否显示进度
            
        Returns:
            DataFrame包含页面数据
        """
        try:
            # 应用限制
            query_to_execute = self.query.limit(limit) if limit else self.query
            
            if show_progress:
                logger.info(f"[{self.instance_id}] 正在读取数据...")
            
            # 转换为DataFrame
            result_df = query_to_execute.to_pandas()
            
            logger.info(f"[{self.instance_id}] 数据读取完成，获取 {len(result_df)} 条记录")
            
            return result_df
            
        except Exception as e:
            logger.error(f"[{self.instance_id}] 数据读取失败: {e}")
            raise
    
    def read_batches(self, batch_size: int = 1000, show_progress: bool = True) -> Iterator[pd.DataFrame]:
        import sys
        """
        分批读取数据
        
        Args:
            batch_size: 批次大小
            show_progress: 是否显示进度
            
        Yields:
            每个批次的DataFrame
        """
        if show_progress:
            pbar = self._create_progress_bar()
            batch_count = 0
            processed_count = 0
        try:
            logger.info(f"[{self.instance_id}] 开始分批读取，批大小: {batch_size}")

            for batch_df in self.query.to_pandas_batches(chunk_size=batch_size):
                batch_count += 1
                current_batch_size = batch_df.shape[0]
                processed_count += current_batch_size
                
                if show_progress and pbar:
                    pbar.update(current_batch_size)
                    pbar.set_postfix({
                        '当前批次': batch_count,
                        '批次大小': current_batch_size
                    })
                yield batch_df

        except Exception as e:
            logger.error(f"[{self.instance_id}] 分批读取失败: {e}")
            raise
        
    def _create_progress_bar(self):
        """创建进度条"""
        tqdm = _get_tqdm()
        return tqdm(
            total=self.total_count, 
            desc="处理页面数据", 
            unit="条",
            leave=True, 
            dynamic_ncols=True
        )
    
    def close(self) -> None:
        """关闭数据库连接"""
        if self.con:
            self.con = None
            logger.info(f"[{self.instance_id}] 数据库连接已关闭")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()
