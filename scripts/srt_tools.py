#!/usr/bin/env python3
"""兼容入口：python scripts/srt_tools.py <子命令> ...

实现已移到 src/srt_cn_translate/srt_tools.py（可 pip 安装）。本文件只为保留
「克隆即用、零安装」的调用方式：装了包就走已安装的包，没装就直接加载仓库里的 src/。
"""
import os
import sys

try:
    from srt_cn_translate.srt_tools import main
except ImportError:                       # 未安装：直接用仓库里的源码
    sys.path.insert(0, os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
    from srt_cn_translate.srt_tools import main

if __name__ == '__main__':
    sys.exit(main())
