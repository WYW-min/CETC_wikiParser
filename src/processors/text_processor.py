"""
文本处理器模块

提供维基文本的预处理和清理功能
"""

import re
from typing import Optional, List
from loguru import logger
from .template_handler import TemplateHandler

class TextProcessor:
    """
    维基文本处理器
    
    提供各种文本预处理、清理和格式化功能
    """
    
    def __init__(self):
        """初始化文本处理器"""
        # 编译常用的正则表达式
        self._compile_patterns()
        
        logger.debug("TextProcessor 初始化完成")

    def _compile_patterns(self):
        """编译常用的正则表达式模式"""
        # 多个连续换行
        self.multiple_newlines_pattern = re.compile(r'\n{3,}')
        
        # 维基链接模式
        self.wiki_link_pattern = re.compile(r'\[\[([^|\]]+)(?:\|([^|\]]+))?\]\]')
        
        # 外部链接模式
        self.external_link_pattern = re.compile(r'\[([http|https|ftp][^\s\]]+)\s*([^\]]*)\]')
        
        # 维基模板模式
        self.template_pattern = re.compile(r'\{\{([^{}]+)\}\}')
        
        # HTML标签模式
        self.html_tag_pattern = re.compile(r'<[^>]+>')
        
        # 文件引用模式
        self.file_pattern = re.compile(r'\[\[(?:File|Image|文件|图片):([^|\]]+)[^\]]*\]\]', re.IGNORECASE)
        
        # 分类模式
        self.category_pattern = re.compile(r'\[\[(?:Category|分类):([^\]]+)\]\]', re.IGNORECASE)
        
        # 引用模式
        self.ref_pattern = re.compile(r'<ref[^>]*>.*?</ref>', re.DOTALL | re.IGNORECASE)
        self.ref_short_pattern = re.compile(r'<ref[^>]*/?>', re.IGNORECASE)
        
        # 注释模式
        self.comment_pattern = re.compile(r'<!--.*?-->', re.DOTALL)
        
        # 空白字符规范化
        self.whitespace_pattern = re.compile(r'\s+')

    def _preprocess_templates_for_pandoc(self, text: str) -> str:
        """
        为Pandoc转换预处理维基模板和语法
        
        Args:
            text: 包含维基模板的文本
            
        Returns:
            处理后的文本
        """
        if not text:
            return ""
        
        # 1. 先处理维基表格语法问题
        text = self._fix_wikitable_for_pandoc(text)
        
        # 2. 处理模板
        text = self._process_wiki_templates(text)
        
        # 3. 处理其他Pandoc不兼容的语法
        text = self._fix_pandoc_incompatible_syntax(text)
        
        return text

    def _fix_wikitable_for_pandoc(self, text: str) -> str:
        """修复维基表格语法，使其兼容Pandoc"""
        
        # 分行处理
        lines = text.split('\n')
        processed_lines = []
        in_table = False
        
        for i, line in enumerate(lines):
            original_line = line
            line = line.strip()
            
            # 检测表格开始
            if line.startswith('{|'):
                in_table = True
                # 修复表格开始行的CSS语法问题
                line = self._fix_table_start_line(line)
                processed_lines.append(line)
                continue
            
            # 检测表格结束
            if line.startswith('|}'):
                in_table = False
                processed_lines.append('|}')
                continue
            
            # 如果在表格内
            if in_table:
                # 修复表格行
                fixed_line = self._fix_table_row(line)
                if fixed_line is not None:
                    processed_lines.append(fixed_line)
                else:
                    # 如果行无法修复，跳过或转换为注释
                    processed_lines.append(f'<!-- 跳过的表格行: {line[:50]}... -->')
            else:
                # 不在表格内，保持原样
                processed_lines.append(original_line)
        
        return '\n'.join(processed_lines)

    def _fix_table_start_line(self, line: str) -> str:
        """修复表格开始行的语法"""
        # 修复类似 {| class="wikitable" style="text-align:center;"; border="1" 的问题
        
        # 1. 移除多余的分号（在引号后面的分号）
        line = re.sub(r'";(\s*[a-zA-Z]+=)', r'" \1', line)
        
        # 2. 确保属性之间有空格分隔
        line = re.sub(r'([a-zA-Z]+="[^"]*")([a-zA-Z]+=)', r'\1 \2', line)
        
        # 3. 修复 style 属性内容
        def fix_style_content(match):
            style_content = match.group(1)
            # 移除末尾多余的分号，然后添加一个
            style_content = style_content.rstrip(';') + ';'
            return f'style="{style_content}"'
        
        line = re.sub(r'style="([^"]*)"', fix_style_content, line)
        
        # 4. 确保 class 值正确引用
        line = re.sub(r'class=\s*([^"\s]+)', r'class="\1"', line)
        
        # 5. 修复其他属性的引用
        line = re.sub(r'(\w+)=([^"\s]\S*)', r'\1="\2"', line)
        
        # 6. 移除可能导致问题的特殊字符
        line = re.sub(r'[^\x20-\x7E\u4e00-\u9fff]', '', line)
        
        return line

    def _fix_table_row(self, line: str) -> Optional[str]:
        """修复表格行，返回None表示应该跳过此行"""
        if not line:
            return line
        
        # 处理表格分隔行
        if line.startswith('|-'):
            return '|-'
        
        # 处理表头行
        if line.startswith('!'):
            # 修复表头行的语法
            # 处理 !1990 !! 1992 !! 1994 这样的格式
            if '!!' in line:
                # 分割单元格
                cells = re.split(r'\s*!!\s*', line[1:])  # 移除开头的 !
                if cells:
                    # 重新组装，确保格式正确
                    return '! ' + ' !! '.join(cell.strip() for cell in cells if cell.strip())
            else:
                return line
        
        # 处理表格数据行
        if line.startswith('|'):
            # 检查是否包含标题格式（如 ==标题==）
            if '==' in line:
                # 这可能是表格内的标题，需要特殊处理
                content = line[1:].strip()  # 移除开头的 |
                
                # 如果整行都是标题格式，转换为普通文本
                if re.match(r'^==.*==$', content):
                    # 移除等号，保留标题文本
                    title_text = re.sub(r'^=+\s*(.*?)\s*=+$', r'\1', content)
                    return f'| **{title_text}**'  # 使用粗体标记
                else:
                    # 如果是混合内容，保持原样但确保格式正确
                    return f'| {content}'
            
            # 处理特殊的表格标记
            if line.startswith('|+'):
                # 表格标题行，修复格式
                content = line[2:].strip()
                if content.startswith('|'):
                    content = content[1:].strip()
                return f'|+ {content}'
            
            # 普通数据行
            if '||' in line:
                # 分割单元格
                cells = re.split(r'\s*\|\|\s*', line[1:])  # 移除开头的 |
                if cells:
                    # 检查每个单元格是否包含标题格式
                    processed_cells = []
                    for cell in cells:
                        cell = cell.strip()
                        if cell and re.match(r'^==.*==$', cell):
                            # 转换标题格式
                            title_text = re.sub(r'^=+\s*(.*?)\s*=+$', r'\1', cell)
                            processed_cells.append(f'**{title_text}**')
                        else:
                            processed_cells.append(cell)
                    
                    return '| ' + ' || '.join(processed_cells)
            else:
                # 单个单元格
                if line == '|':
                    return '| '  # 空单元格
                
                # 检查单元格内容是否为标题格式
                content = line[1:].strip()
                if content and re.match(r'^==.*==$', content):
                    title_text = re.sub(r'^=+\s*(.*?)\s*=+$', r'\1', content)
                    return f'| **{title_text}**'
                
                return line
        
        # 如果行不符合表格格式，可能需要转换或跳过
        if line and not line.startswith(('!', '|', '{')):
            # 非表格行在表格内，可能是换行的内容
            # 检查是否为标题格式
            if re.match(r'^==.*==$', line.strip()):
                title_text = re.sub(r'^=+\s*(.*?)\s*=+$', r'\1', line.strip())
                return f'| **{title_text}**'
            else:
                return f'| {line}'
        
        return line

    def _process_wiki_templates(self, text: str) -> str:
        """处理维基模板"""
        # 定义模板处理规则
        template_handlers = {
            # 语言模板：{{lang|ja|かでな}} => かでな
            r'lang(?:-[\w\-]+)?': TemplateHandler.handle_lang_template,
            # 日语模板：{{nihongo|漢字|かな|romaji}} => 漢字（かな，romaji）
            r'nihongo': TemplateHandler.handle_nihongo_template,
            # 注音模板：{{ruby|漢字|ふりがな}} => 漢字（ふりがな）
            r'ruby': TemplateHandler.handle_ruby_template,
            # IPA音标：{{IPA|/ka.de.na/}} => /ka.de.na/
            r'ipa(?:c?(?:-[\w\-]+)?)?': TemplateHandler.handle_ipa_template,
            # 跨语言链接：{{ill|显示文本|外语条目}} => 显示文本
            r'ill': TemplateHandler.handle_ill_template,
            # 不换行：{{nowrap|text}} => text
            r'nowrap': TemplateHandler.handle_nowrap_template,
            # 小字体：{{small|text}} => text
            r'small': TemplateHandler.handle_simple_wrapper_template,
        }
        
        # 处理每种模板类型
        for pattern, handler in template_handlers.items():
            text = self._apply_template_handler(text, pattern, handler)
        
        # 处理成对的 nowrap 标记
        text = re.sub(r'\{\{\s*nowrap\s+begin\s*\}\}', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\{\{\s*nowrap\s+end\s*\}\}', '', text, flags=re.IGNORECASE)
        
        return text

    def _fix_pandoc_incompatible_syntax(self, text: str) -> str:
        """修复其他Pandoc不兼容的语法"""
        
        # 1. 移除或简化复杂的HTML注释
        text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
        
        # 2. 处理复杂的引用标签
        text = re.sub(r'<ref[^>]*>.*?</ref>', '', text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<ref[^>]*/?>', '', text, flags=re.IGNORECASE)
        
        # 3. 简化或移除复杂的HTML标签
        text = re.sub(r'<math[^>]*>.*?</math>', '[数学公式]', text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<nowiki[^>]*>.*?</nowiki>', '', text, flags=re.DOTALL | re.IGNORECASE)
        
        # 4. 处理可能导致问题的特殊字符
        text = re.sub(r'&nbsp;', ' ', text)
        text = re.sub(r'&[a-zA-Z]+;', ' ', text)  # 移除HTML实体
        
        # 5. 修复列表格式
        text = self._fix_list_format(text)
        
        # 6. 清理多余的空行和空格
        text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text)
        text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)
        
        return text

    def _fix_list_format(self, text: str) -> str:
        """修复列表格式"""
        lines = text.split('\n')
        processed_lines = []
        
        for line in lines:
            stripped = line.strip()
            
            # 确保列表项格式正确
            if stripped.startswith('*') or stripped.startswith('#'):
                # 确保列表项后有空格
                if len(stripped) > 1 and stripped[1] != ' ':
                    stripped = stripped[0] + ' ' + stripped[1:]
                processed_lines.append(stripped)
            else:
                processed_lines.append(line)
        
        return '\n'.join(processed_lines)

    def _apply_template_handler(self, text: str, pattern: str, handler) -> str:
        """
        应用模板处理器
        
        Args:
            text: 输入文本
            pattern: 模板匹配模式
            handler: 处理函数
            
        Returns:
            处理后的文本
        """
        regex = rf'\{{\{{\s*{pattern}\s*\|([^{{}}]*)\}}\}}'
        return re.sub(regex, handler, text, flags=re.IGNORECASE)

    def preprocess_for_pandoc(self, text: str) -> str:
        """
        为Pandoc转换预处理文本
        
        Args:
            text: 维基文本
            
        Returns:
            适合Pandoc转换的文本
        """
        if not text:
            return ""
        
        # 基础预处理
        processed_text = self.preprocess_wikitext(text)
        
        # Pandoc特定的处理
        processed_text = self._preprocess_templates_for_pandoc(processed_text)
        
        return processed_text

    def preprocess_wikitext(self, text: str) -> str:
        """
        预处理维基文本
        
        Args:
            text: 原始维基文本
            
        Returns:
            预处理后的文本
        """
        if not text:
            return ""
        
        # 基本清理
        processed_text = self._basic_cleanup(text)
        
        # 修复常见的语法问题
        processed_text = self._fix_common_syntax_issues(processed_text)
        
        return processed_text
    
    def clean_abstract(self, text: str) -> str:
        """
        清理摘要文本
        
        Args:
            text: 原始摘要文本
            
        Returns:
            清理后的摘要
        """
        if not text:
            return ""
        
        # 移除维基标记
        cleaned_text = self._remove_wiki_markup(text)
        
        # 清理空白和格式
        cleaned_text = self._normalize_whitespace(cleaned_text)
        
        # 限制长度
        if len(cleaned_text) > 500:
            cleaned_text = cleaned_text[:500] + "..."
        
        return cleaned_text.strip()
    
    def _remove_wiki_markup(self, text: str) -> str:
        """
        移除维基标记
        
        Args:
            text: 包含维基标记的文本
            
        Returns:
            清理后的文本
        """
        # 移除注释
        text = self.comment_pattern.sub('', text)
        
        # 移除引用
        text = self.ref_pattern.sub('', text)
        text = self.ref_short_pattern.sub('', text)
        
        # 处理链接（保留显示文本）
        text = self.wiki_link_pattern.sub(r'\2', text)  # 使用显示文本
        text = self.external_link_pattern.sub(r'\2', text)  # 使用链接文本
        
        # 移除文件引用
        text = self.file_pattern.sub('', text)
        
        # 移除分类
        text = self.category_pattern.sub('', text)
        
        # 移除模板（简单处理）
        text = self.template_pattern.sub('', text)
        
        # 移除HTML标签
        text = self.html_tag_pattern.sub('', text)
        
        return text
    
    def _normalize_whitespace(self, text: str) -> str:
        """
        规范化空白字符
        
        Args:
            text: 输入文本
            
        Returns:
            规范化后的文本
        """
        # 统一空白字符
        text = self.whitespace_pattern.sub(' ', text)
        
        # 移除行首行尾空白
        lines = text.split('\n')
        lines = [line.strip() for line in lines]
        
        # 移除空行
        lines = [line for line in lines if line]
        
        return ' '.join(lines)
    
    def _basic_cleanup(self, text: str) -> str:
        """
        基本文本清理
        
        Args:
            text: 输入文本
            
        Returns:
            清理后的文本
        """
        # 移除BOM和特殊字符
        text = text.replace('\ufeff', '')  # BOM
        text = text.replace('\r\n', '\n')  # 统一换行符
        text = text.replace('\r', '\n')
        
        # 移除过多的连续空行
        text = self.multiple_newlines_pattern.sub('\n\n', text)
        
        return text
    
    def _fix_common_syntax_issues(self, text: str) -> str:
        """
        修复常见的维基语法问题
        
        Args:
            text: 输入文本
            
        Returns:
            修复后的文本
        """
        # 修复不匹配的大括号
        text = self._fix_unmatched_braces(text)
        
        # 修复不匹配的方括号
        text = self._fix_unmatched_brackets(text)
        
        # 修复表格语法
        text = self._fix_table_syntax_issues(text)
        
        return text
    
    def _fix_unmatched_braces(self, text: str) -> str:
        """
        修复不匹配的大括号
        
        Args:
            text: 输入文本
            
        Returns:
            修复后的文本
        """
        # 简单的大括号平衡检查和修复
        open_count = text.count('{{')
        close_count = text.count('}}')
        
        if open_count > close_count:
            # 添加缺失的闭合括号
            text += '}}' * (open_count - close_count)
        elif close_count > open_count:
            # 移除多余的闭合括号
            excess = close_count - open_count
            for _ in range(excess):
                text = text.rsplit('}}', 1)[0] + text.rsplit('}}', 1)[1].replace('}}', '', 1)
        
        return text
    
    def _fix_unmatched_brackets(self, text: str) -> str:
        """
        修复不匹配的方括号
        
        Args:
            text: 输入文本
            
        Returns:
            修复后的文本
        """
        # 修复双方括号（内部链接）
        open_count = text.count('[[')
        close_count = text.count(']]')
        
        if open_count > close_count:
            text += ']]' * (open_count - close_count)
        elif close_count > open_count:
            # 移除多余的闭合括号
            excess = close_count - open_count
            text = re.sub(r'\]\]', ']', text, count=excess)
        
        return text
    
    def _fix_table_syntax_issues(self, text: str) -> str:
        """
        修复表格语法问题
        
        Args:
            text: 输入文本
            
        Returns:
            修复后的文本
        """
        # 确保表格行在行首
        text = re.sub(r'\n\s+(\|\-)', r'\n\1', text)
        text = re.sub(r'\n\s+(\|[^-])', r'\n\1', text)
        text = re.sub(r'\n\s+(\!)', r'\n\1', text)
        
        # 修复表格结束标记
        text = re.sub(r'\n\s+(\|\})', r'\n\1', text)
        
        return text
    
    def sanitize_filename(self, filename: str) -> str:
        """
        清理文件名，移除非法字符
        
        Args:
            filename: 原始文件名
            
        Returns:
            安全的文件名
        """
        # 移除或替换非法字符
        safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
        
        # 移除控制字符
        safe_name = re.sub(r'[\x00-\x1f\x7f]', '', safe_name)
        
        # 限制长度
        if len(safe_name) > 200:
            safe_name = safe_name[:200]
        
        # 确保不以点开头或结尾
        safe_name = safe_name.strip('.')
        
        return safe_name or "unnamed"
