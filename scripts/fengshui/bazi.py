#!/usr/bin/env python3
"""进阶八字计算入口：真太阳时 / 夏令时 / 合冲刑害 / 调候原文 / 交互命盘。

用法：python scripts/fengshui/bazi.py --help
计算包 kanyu/ 与 fengshui.py 共用同一份确定性计算代码。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kanyu.cli_bazi import main  # noqa: E402

if __name__ == "__main__":
    main()
