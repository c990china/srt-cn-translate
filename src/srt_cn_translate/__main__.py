"""``python -m srt_cn_translate`` 等价于 ``srt-cn-translate``。"""
import sys

from .srt_tools import main

if __name__ == '__main__':
    sys.exit(main())
