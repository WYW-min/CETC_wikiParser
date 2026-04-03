"""
维基百科解析器核心模块

提供从原始维基文本到结构化数据的完整解析功能
"""

import re
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
import mwparserfromhell
from loguru import logger
import orjsonl
from pydantic import ValidationError
# 使用绝对导入或当前目录导入
try:
    from entities.wiki_page import WikiPage
    from entities.extracted_result import ExtractionResult
    from extractors.infobox_extractor import InfoboxExtractor
    from extractors.category_extractor import CategoryExtractor
    from extractors.disambig_extractor import DisambigExtractor
    from processors.markdown_converter import MarkdownConverter
    from processors.text_processor import TextProcessor
    from utils.validation_utils import ValidationUtils
except ImportError:
    # 备用导入方式
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    from entities.wiki_page import WikiPage
    from entities.extracted_result import ExtractionResult
    from extractors.infobox_extractor import InfoboxExtractor
    from extractors.category_extractor import CategoryExtractor
    from extractors.disambig_extractor import DisambigExtractor
    from processors.markdown_converter import MarkdownConverter
    from processors.text_processor import TextProcessor
    from utils.validation_utils import ValidationUtils


class WikiParser:
    """
    维基百科数据解析器主类
    
    负责协调各个提取器和处理器，将原始维基文本转换为结构化数据
    """
    
    def __init__(self):
        """
        初始化解析器
        
        Args:
            output_dir: markdown文件输出目录，如果为None则不保存文件
        """

        
        # 初始化各个组件
        self._initialize_components()
        
    
    def _initialize_components(self):
        """初始化所有组件"""
        self.infobox_extractor = InfoboxExtractor()
        self.category_extractor = CategoryExtractor()
        self.disambig_extractor = DisambigExtractor()
        self.markdown_converter = MarkdownConverter()
        self.text_processor = TextProcessor()
    
    def parse_page(self, wiki_page:WikiPage) -> ExtractionResult:
        """
        解析单个页面
        
        Args:
            title: 页面标题
            content: 页面原始内容
            
        Returns:
            ExtractionResult: 包含所有提取结果的对象
            
        Raises:
            Exception: 当解析过程中发生错误时
        """
        try:
            logger.debug(f"开始解析页面: {wiki_page.title}")
            
            
            # 解析维基代码
            wikicode = self._parse_wikitext(wiki_page.content)

            # 执行提取流程
            extraction_result = self._extract_page_data(wiki_page, wikicode)

            logger.debug(f"页面解析完成: {wiki_page.title}")
            return extraction_result
            
        except Exception as e:
            logger.error(f"解析页面 '{wiki_page.title}' 时出错: {e}")
            raise
    
    def _parse_wikitext(self, content: str) -> mwparserfromhell.wikicode.Wikicode:
        """
        解析维基文本
        
        Args:
            content: 原始维基文本
            
        Returns:
            解析后的维基代码对象
        """
        try:
            return mwparserfromhell.parse(content)
        except Exception as e:
            logger.warning(f"维基文本解析失败，尝试预处理: {e}")
            # 尝试预处理后再解析
            cleaned_content = self.text_processor.preprocess_wikitext(content)
            return mwparserfromhell.parse(cleaned_content)
    
    def _extract_page_data(self, page: WikiPage, wikicode) -> ExtractionResult:
        """
        执行数据提取流程
        
        Args:
            page: 页面对象
            wikicode: 解析后的维基代码
            
        Returns:
            ExtractionResult: 提取结果
        """
        # 创建结果对象
        result = ExtractionResult.model_construct()

        # 逐步提取各种信息
        current_code = wikicode
        result.page_id = str(page.page_id)
        result.title = page.title

        result.infoboxes_info, current_code = self.infobox_extractor.extract(current_code)
        

        result.disambig_info, current_code = self.disambig_extractor.extract(
            current_code, page.title
        )
        

        result.categories_info, current_code = self.category_extractor.extract(current_code)
        

        result.abstract = self._extract_abstract(current_code)
        

        result.markdown = self.markdown_converter.convert(page.title, current_code)
        
        try:
            ExtractionResult.model_validate(result.model_dump())  # 用当前数据验证实例
            
        except ValidationError as e:
            logger.error(f"验证失败：{e}")
            raise e

        
        return result
    
    def _extract_abstract(self, wikicode) -> str:
        """
        提取页面摘要（通常是第一段）
        
        Args:
            wikicode: 维基代码对象
            
        Returns:
            页面摘要文本
        """
        try:
            sections = wikicode.get_sections()
            if sections and len(sections) > 0:
                # 获取第一个章节（通常是导语）
                first_section = sections[0]
                abstract = first_section.strip_code().strip()
                
                # 清理摘要文本
                abstract = self.text_processor.clean_abstract(abstract)
                return abstract
                
            return ""
            
        except Exception as e:
            logger.warning(f"提取摘要失败: {e}")
            return ""
    

    
    


