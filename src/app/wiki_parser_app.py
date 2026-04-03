from concurrent.futures import ProcessPoolExecutor, as_completed
import re
import sys
import time
from pathlib import Path
from typing import Optional
import argparse
from loguru import logger
import orjsonl
from src.config.settings import get_database_config, format_config
from src.data_access.database_reader import WikiDataReader
from src.core.parser import WikiParser
from src.entities.extracted_result import ExtractionResult
from src.entities.wiki_page import WikiPage
from src.utils.exception_utils import TaskTimeoutError, soft_time_limit
from src.utils.logging_utils import _get_tqdm
import orjson



class WikiParserApp:
    """维基解析器应用程序主类"""

    def __init__(self, config_dict: dict[str, any]):
        """
        初始化应用程序
        
        Args:
            config_dict: 配置字典
        """
        
        # 加载配置
        self.config = self.parse_arguments(config_dict)
        logger.info(f"配置解析完成：\n{format_config(self.config)}")
        
        # 设置基础输出目录
        base_output_dir = Path(self.config["app"]["outpath"])
        self.output_dir = base_output_dir / config_dict["now_str"]
        
        # 初始化断点相关变量
        self.checkpoint_ids = set()  # 修复：作为实例变量
        self.checkpoint = None
        
        # 检查断点恢复
        checkpoint_flag = self.config["app"].get("checkpoint")
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.partition_id = 0
        if checkpoint_flag:
            self._setup_checkpoint_recovery(base_output_dir, checkpoint_flag)
        
        
        
        # 其他初始化
        self.max_workers = self.config["app"].get("workers", 4)
        
        self.metainfo_buffer = []
        
        # 初始化组件
        self.reader = None
        self.parser = None
        
        # 统计信息
        self.stats = {
            'total_pages': 0,
            'successful_pages': 0,
            'failed_pages': 0,
            'disambiguation_pages': 0,
            'pages_with_infobox': 0,
            'start_time': None,
            'end_time': None
        }

    def _setup_checkpoint_recovery(self, base_output_dir: Path, checkpoint_flag: str):
        """
        设置断点恢复
        
        Args:
            base_output_dir: 基础输出目录
            checkpoint_flag: 断点标志
        """
        try:
            if not base_output_dir.exists():
                logger.warning(f"基础输出目录不存在: {base_output_dir}")
                return
            
            # 获取所有子目录（按时间戳命名）
            subdirs = [d for d in base_output_dir.iterdir() if d.is_dir()]
            if not subdirs:
                logger.warning("未找到任何断点目录")
                return
            
            # 选择断点目录
            if checkpoint_flag == "latest":
                # 选择最新的目录（按名称排序，假设是时间戳格式）
                self.checkpoint = max(subdirs, key=lambda x: x.name)
                logger.info(f"选择最新断点目录: {self.checkpoint}")
            else:
                # 查找指定名称的目录
                target_checkpoint = base_output_dir / checkpoint_flag
                if target_checkpoint.exists() and target_checkpoint.is_dir():
                    self.checkpoint = target_checkpoint
                    logger.info(f"使用指定断点目录: {self.checkpoint}")
                else:
                    logger.warning(f"指定的断点目录不存在: {target_checkpoint}")
                    return
            
            # 恢复断点状态
            self._recover_checkpoint_state()
            
        except Exception as e:
            logger.error(f"设置断点恢复时出错: {e}")
            self.checkpoint = None

    def _recover_checkpoint_state(self):
        """从断点恢复状态"""
        if not self.checkpoint:
            return
        

        # 查找所有元信息文件
        meta_files = list(self.checkpoint.glob("meta_*.jsonl"))
        if not meta_files:
            logger.warning(f"断点目录中未找到元信息文件: {self.checkpoint}")
            return
        
        logger.info(f"找到 {len(meta_files)} 个元信息文件，开始恢复...")
        
        recovered_count = 0
        for meta_file in meta_files:

            # 复制元信息文件到新的输出目录
            target_meta_file = self.output_dir / meta_file.name

            with open(meta_file, "rb") as infp, \
                    open(target_meta_file, "wb") as outfp:
                for line_bytes in infp:
                    outfp.write(line_bytes)
                    
                    # 解析行以获取page_id

                    line = orjson.loads(line_bytes)
                    if "page_id" in line:
                        self.checkpoint_ids.add(line["page_id"])
                        recovered_count += 1
  
        


        
        logger.info(f"断点恢复完成，已恢复 {recovered_count} 个页面的元信息")
        logger.info(f"跳过的页面ID数量: {len(self.checkpoint_ids)}")
        self.partition_id = max([int(f.stem.lstrip("meta_")) for f in meta_files]) + 1
        logger.info(f"当前分区ID: {self.partition_id}")

    def initialize(self):
        """初始化组件"""
        logger.info("初始化维基解析器应用程序")
        
        try:
            # 初始化数据读取器
            self.reader = WikiDataReader(self.config["db"])
            logger.info("数据读取器初始化完成")
            
            # 初始化解析器
            self.parser = WikiParser()
            logger.info("解析器初始化完成")
            
            logger.info("应用程序初始化完成")
            
        except Exception as e:
            logger.error(f"应用程序初始化失败: {e}")
            raise
    
    def run(self):
        """
        运行解析器

        """
        self.stats['start_time'] = time.time()
        batch_size = self.config["app"]["batch_size"]
        try:
            logger.info(f"开始处理维基数据，处理批大小: {batch_size}")
            for chunk in self.reader.read_batches(batch_size=batch_size):

                self._process_dataframe_with_multi(chunk)

        except Exception as e:
            logger.error(f"处理过程中出错: {e}")
            raise
        finally:
            if self.metainfo_buffer:
                self._write_metainfo_buffer()
            self.stats['end_time'] = time.time()
            self._log_final_statistics()
    

    
    def _process_dataframe(self, df):
        """处理单个DataFrame"""
        self.stats['total_pages'] += len(df)
        tqdm = _get_tqdm()
        for _, row in tqdm(df.iterrows(), desc="处理页面", total=df.shape[0], leave=False):
            try:
                
                good_keys = set(row.keys()) & (WikiPage.model_fields.keys())
                # 将row组装为所需格式
                wiki_page = WikiPage(
                    **{k: row[k] for k in good_keys}
                )

                # 解析页面
                parse_result = self.parser.parse_page(wiki_page)
                # 更新统计
                self.stats['successful_pages'] += 1
                
                if parse_result.is_disambiguation_page:
                    self.stats['disambiguation_pages'] += 1

                if parse_result.has_infobox:
                    self.stats['pages_with_infobox'] += 1
                
                
                # 记录处理结果
                self._process_page_result(parse_result)
            except Exception as e:
                self.stats['failed_pages'] += 1
                logger.exception(f"处理页面 '{row['title']}' 失败: \n")

    @staticmethod
    def _parse_wiki_page_worker(wiki_page_data: dict, per_task_timeout) -> ExtractionResult:
        """静态工作函数：解析单个维基页面"""
        parser = WikiParser()
        wiki_page = WikiPage(**wiki_page_data)
        

        with soft_time_limit(per_task_timeout):
            result = parser.parse_page(wiki_page)
        return result
    def _process_dataframe_with_multi(self, df):
        """处理单个DataFrame - 多进程版本"""
        original_count = len(df)
        # 过滤已处理的页面
        if self.checkpoint_ids:
            df = df.assign(page_id = df.page_id.astype("str"))
            df_filtered = df[~df["page_id"].isin(self.checkpoint_ids)]
            filtered_count = len(df_filtered)
            skipped_count = original_count - filtered_count
            
            if skipped_count > 0:
                logger.debug(f"跳过已处理的页面: {skipped_count} 个")
        else:
            df_filtered = df
            filtered_count = original_count
        
        self.stats['total_pages'] += original_count
        
        if filtered_count == 0:
            logger.debug("当前批次中的所有页面都已处理，跳过")
            return
        
        # 准备工作数据
        work_items = []
        for _, row in df_filtered.iterrows():
            good_keys = set(row.keys()) & (WikiPage.model_fields.keys())
            wiki_page_data = {k: row[k] for k in good_keys}
            work_items.append(wiki_page_data)
        
        logger.debug(f"当前批次处理 {len(work_items)} 个页面")
        per_task_timeout = self.config["app"].get("per_task_timeout", 10)
        # 使用进程池处理
        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_data = {
                executor.submit(self._parse_wiki_page_worker, item, per_task_timeout): item
                for item in work_items
            }
            
            # 处理完成的任务
            tqdm = _get_tqdm()
            for index, future in tqdm(enumerate(as_completed(future_to_data)), 
                             desc="处理页面", 
                             total=len(work_items), 
                             leave=False):

                wiki_page_data = future_to_data[future]
                try:
                    result = future.result()
                    self.stats['successful_pages'] += 1
                    if result.is_disambiguation_page:
                        self.stats['disambiguation_pages'] += 1
                    
                    if result.has_infobox:
                        self.stats['pages_with_infobox'] += 1
                    self._process_page_result(result)
                except TaskTimeoutError as e:
                    self.stats['failed_pages'] += 1
                    title = (wiki_page_data or {}).get('title', 'Unknown')
                    logger.error(f"页面 '{title}' 解析超时：{e}")
        
                except Exception:
                    self.stats['failed_pages'] += 1
                    title = wiki_page_data.get('title', 'Unknown')
                    logger.exception(f"处理页面 '{title}' 失败")

    def _process_page_result(self, extracted_result:ExtractionResult):
        # 保存元信息
        self.save_info(extracted_result)

        """记录页面处理结果"""
        logger.debug(
            f"页面: {extracted_result.title} | "
            f"信息框: {len(extracted_result.infoboxes_info)} | "
            f"分类: {len(extracted_result.categories_info.get("categories", []))} | "
            f"是否消歧义页面: {extracted_result.is_disambiguation_page}"
        )

    def save_info(self, result:ExtractionResult):
        if not self.output_dir.exists():
            self.output_dir.mkdir(parents=True, exist_ok=True)    
        # 组装元信息
        metainfo = {k: v for k, v in result.model_dump().items() if k != "markdown"}    
        
        file_path = self.output_dir / "text" / str(self.partition_id) / f"{self._create_safe_filename(result.title)}.md"
        metainfo["markdown_path"] = str(file_path.absolute())
        
        if not file_path.parent.exists():
            file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(result.markdown, encoding="utf-8")
        
        cur_partition_id = self.stats['successful_pages'] // self.config["app"]["save_batch_size"]
        if cur_partition_id != self.partition_id and self.metainfo_buffer:
            self._write_metainfo_buffer()
            self.partition_id = cur_partition_id
        else:
            # 保存至元信息缓冲区
            self.metainfo_buffer.append(metainfo)
            
    def _write_metainfo_buffer(self):
        meta_outpath = self.output_dir / f"meta_{self.partition_id}.jsonl"
        orjsonl.save(meta_outpath, self.metainfo_buffer)
        logger.debug(f"已保存分区元信息：{str(meta_outpath)}")
        self.metainfo_buffer.clear()
    def _create_safe_filename(self, title: str) -> str:
        """
        创建安全的文件名
        
        Args:
            title: 页面标题
            
        Returns:
            安全的文件名
        """
        # 替换非法字符
        safe_name = re.sub(r'[<>:"/\\|?*]', '_', title)
        
        # 限制长度
        if len(safe_name) > 200:
            safe_name = safe_name[:200]
        
        return safe_name

    
    def _log_final_statistics(self):
        """记录最终统计信息"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        logger.info("=== 处理完成 ===")
        logger.info(f"总页面数: {self.stats['total_pages']}")
        logger.info(f"成功处理: {self.stats['successful_pages']}")
        logger.info(f"处理失败: {self.stats['failed_pages']}")
        logger.info(f"消歧义页面: {self.stats['disambiguation_pages']}")
        logger.info(f"包含信息框: {self.stats['pages_with_infobox']}")
        logger.info(f"处理时间: {duration:.2f} 秒")
        
        if self.stats['total_pages'] > 0:
            success_rate = (self.stats['successful_pages'] / self.stats['total_pages']) * 100
            logger.info(f"成功率: {success_rate:.2f}%")
            
            if duration > 0:
                pages_per_second = self.stats['total_pages'] / duration
                logger.info(f"处理速度: {pages_per_second:.2f} 页面/秒")
    
    def cleanup(self):
        """清理资源"""
        if self.reader:
            self.reader.close()
        
        logger.info("资源清理完成")




    def parse_arguments(self, config_dict):
        """解析命令行参数"""
        db_config = get_database_config(config_dict)
        app_config = config_dict.get("parser", {})
        
        return {
            "now_str": config_dict["now_str"],
            "db": db_config,
            "app": app_config
        }
