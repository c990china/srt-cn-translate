"""srt-cn-translate — 外文字幕（.srt）→ 纯中文 + 中英双语两份成品的流水线工具。

纯标准库、零第三方依赖。命令行入口：``srt-cn-translate``（或 ``python -m srt_cn_translate``）。
"""
from .srt_tools import __version__, main

__all__ = ['__version__', 'main']
