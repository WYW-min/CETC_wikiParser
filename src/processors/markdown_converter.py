"""
Markdown转换器模块

负责将维基文本转换为Markdown格式
"""

import re
from typing import Optional
import mwparserfromhell
try:
    import pypandoc
except ImportError:
    pypandoc = None
from loguru import logger

try:
    from .text_processor import TextProcessor
except ImportError:
    from text_processor import TextProcessor


class MarkdownConverter:
    """
    维基文本到Markdown的转换器
    
    使用pypandoc进行转换，并提供错误处理和后备方案
    """
    
    def __init__(self):
        """初始化转换器"""
        self.text_processor = TextProcessor()
        
        # Pandoc转换参数
        self.pandoc_args = ['--quiet', '--wrap=none']
        
        logger.debug("MarkdownConverter 初始化完成")
    
    def convert(self, title: str, wikicode) -> str:
        """
        转换维基代码为Markdown
        
        Args:
            title: 页面标题
            wikicode: 维基代码对象或字符串
            
        Returns:
            转换后的Markdown内容
        """
        try:
            # 获取干净的维基文本
            wikitext = str(wikicode)
            
            # 预处理文本
            preprocessed_text = self.text_processor._preprocess_templates_for_pandoc(wikitext)
            
            # 尝试转换
            content = self._safe_convert_to_markdown(preprocessed_text)
            
            # 组装最终的Markdown
            markdown = self._build_final_markdown(title, content)
            
            return markdown
            
        except Exception as e:
            logger.error(f"转换 '{title}' 为Markdown失败: {e}")
            # 返回基本的Markdown格式
            return self._create_fallback_markdown(title, wikicode)
    
    def _preprocess_for_conversion(self, wikitext: str) -> str:
        """
        为转换预处理维基文本
        
        Args:
            wikitext: 原始维基文本
            
        Returns:
            预处理后的文本
        """
        # 使用文本处理器进行预处理
        processed_text = self.text_processor.preprocess_for_pandoc(wikitext)
        
        # 修复表格语法
        processed_text = self._fix_table_syntax(processed_text)
        
        # 清理问题模板
        processed_text = self._clean_problematic_templates(processed_text)
        
        return processed_text
    
    def _fix_table_syntax(self, text: str) -> str:
        """
        修复维基表格语法问题
        
        Args:
            text: 输入文本
            
        Returns:
            修复后的文本
        """
        # 修复表格行语法
        text = re.sub(r'^\|-\s*$', '|-', text, flags=re.MULTILINE)
        
        # 修复表格标题语法
        text = re.sub(r'^\!\s*([^|]+)\s*$', r'! \1', text, flags=re.MULTILINE)
        
        # 修复表格单元格语法
        text = re.sub(r'^\|\s*([^|]+)\s*$', r'| \1', text, flags=re.MULTILINE)
        
        return text
    
    def _clean_problematic_templates(self, text: str) -> str:
        """
        清理可能导致转换问题的模板
        
        Args:
            text: 输入文本
            
        Returns:
            清理后的文本
        """
        # 移除复杂的参考文献模板
        text = re.sub(r'\{\{[Rr]ef.*?\}\}', '', text, flags=re.DOTALL)
        
        # 移除复杂的坐标模板
        text = re.sub(r'\{\{[Cc]oord.*?\}\}', '', text, flags=re.DOTALL)
        
        # 移除某些导致问题的模板
        text = re.sub(r'\{\{[Nn]owrap.*?\}\}', '', text, flags=re.DOTALL)
        
        return text
    
    def _safe_convert_to_markdown(self, wikitext: str) -> str:
        """
        安全地转换维基文本为Markdown
        
        Args:
            wikitext: 预处理后的维基文本
            
        Returns:
            转换后的Markdown内容
            
        Raises:
            Exception: 当所有转换方法都失败时
        """
        try:
            # 尝试标准转换
            return self._convert_with_pandoc(wikitext, 'gfm')
            
        except Exception as e:
            logger.warning(f"标准转换失败，尝试备选方案: {e}")
            return mwparserfromhell.parse(wikitext).strip_code()

    def _convert_with_pandoc(self, text: str, format: str = 'gfm') -> str:
        """
        使用Pandoc进行转换
        
        Args:
            text: 输入文本
            format: 输出格式
            
        Returns:
            转换后的内容
        """
        return pypandoc.convert_text(
            text,
            format,
            format='mediawiki',
            extra_args=self.pandoc_args
        )
    
    def _remove_tables(self, text: str) -> str:
        """
        移除维基表格
        
        Args:
            text: 输入文本
            
        Returns:
            移除表格后的文本
        """
        # 移除完整的表格结构
        text = re.sub(r'\{\|.*?\|\}', '', text, flags=re.DOTALL)
        
        # 移除单独的表格行
        text = re.sub(r'^\|.*?$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\!.*?$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\|-.*?$', '', text, flags=re.MULTILINE)
        
        return text
    

    
    def _regex_clean_text(self, text: str) -> str:
        """
        使用正则表达式清理文本
        
        Args:
            text: 输入文本
            
        Returns:
            清理后的文本
        """
        # 移除链接，保留显示文本
        text = re.sub(r'\[\[([^|\]]+)\|([^\]]+)\]\]', r'\2', text)
        text = re.sub(r'\[\[([^\]]+)\]\]', r'\1', text)
        
        # 移除外部链接
        text = re.sub(r'\[http[^\s]+ ([^\]]+)\]', r'\1', text)
        
        # 移除模板
        text = re.sub(r'\{\{[^}]+\}\}', '', text)
        
        # 移除HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        
        # 清理多余的空白
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = text.strip()
        
        return text
    
    def _build_final_markdown(self, title: str, content: str) -> str:
        """
        构建最终的Markdown文档
        
        Args:
            title: 页面标题
            content: 内容
            
        Returns:
            完整的Markdown文档
        """
        # 清理标题
        clean_title = title.strip()
        
        # 清理内容
        clean_content = content.strip()
        
        # 组装文档
        if clean_content:
            return f"# {clean_title}\n\n{clean_content}"
        else:
            return f"# {clean_title}\n\n*暂无内容*"
    
    def _create_fallback_markdown(self, title: str, wikicode) -> str:
        """
        创建备选的Markdown文档
        
        Args:
            title: 页面标题
            wikicode: 维基代码
            
        Returns:
            基本的Markdown文档
        """
        try:
            # 尝试获取纯文本
            content = self._strip_wiki_markup(str(wikicode))
        except Exception:
            content = "*解析失败*"
        
        return self._build_final_markdown(title, content)
