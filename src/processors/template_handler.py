
from typing import List


class TemplateHandler:
    
    @staticmethod
    def handle_lang_template(match) -> str:
        """处理语言模板：{{lang|ja|かでな}} => かでな"""
        params = TemplateHandler._split_template_params(match.group(1))
        return params[1] if len(params) >= 2 else match.group(0)

    @staticmethod
    def handle_nihongo_template(match) -> str:
        """处理日语模板：{{nihongo|漢字|かな|romaji}} => 漢字（かな，romaji）"""
        params = TemplateHandler._split_template_params(match.group(1))
        
        if len(params) < 1:
            return match.group(0)
        
        kanji = params[0] if len(params) > 0 else ""
        kana = params[1] if len(params) > 1 else ""
        romaji = params[2] if len(params) > 2 else ""
        
        # 主要显示文本
        main_text = kanji or kana or romaji
        
        # 附加信息
        extras = []
        if kana and kana != main_text:
            extras.append(kana)
        if romaji and romaji not in (main_text, kana):
            extras.append(romaji)
        
        return f"{main_text}（{'，'.join(extras)}）" if extras else main_text

    @staticmethod
    def handle_ruby_template(match) -> str:
        """处理注音模板：{{ruby|漢字|ふりがな}} => 漢字（ふりがな）"""
        params = TemplateHandler._split_template_params(match.group(1))
        
        if len(params) < 2:
            return params[0] if params else match.group(0)
        
        base, annotation = params[0], params[1]
        return f"{base}（{annotation}）" if base and annotation else (base or annotation)

    @staticmethod
    def handle_ipa_template(match) -> str:
        """处理IPA音标：{{IPA|ka.de.na}} => /ka.de.na/"""
        params = TemplateHandler._split_template_params(match.group(1))
        
        if not params or not params[0]:
            return ""
        
        ipa_text = params[0].strip()
        
        # 如果已经有斜杠包围，直接返回
        if ipa_text.startswith('/') and ipa_text.endswith('/'):
            return ipa_text
        
        # 否则添加斜杠
        return f"/{ipa_text.strip('/')}/"

    @staticmethod
    def handle_ill_template(match) -> str:
        """处理跨语言链接：{{ill|显示文本|外语条目}} => 显示文本"""
        params = TemplateHandler._split_template_params(match.group(1))
        
        if not params:
            return match.group(0)
        
        # 优先使用第一个参数（显示文本），如果为空则使用第二个
        display_text = params[0] or (params[1] if len(params) > 1 else "")
        return display_text or match.group(0)

    @staticmethod
    def handle_nowrap_template(match) -> str:
        """处理不换行模板：{{nowrap|text}} => text"""
        params = TemplateHandler._split_template_params(match.group(1))
        return params[0] if params else ""

    @staticmethod
    def handle_simple_wrapper_template(match) -> str:
        """处理简单包装模板：{{small|text}} => text"""
        params = TemplateHandler._split_template_params(match.group(1))
        return params[0] if params else ""
    
    @staticmethod
    def _split_template_params(param_string: str) -> List[str]:
        """
        分割模板参数
        
        Args:
            param_string: 参数字符串
            
        Returns:
            参数列表
        """
        return [p.strip() for p in param_string.split('|')]