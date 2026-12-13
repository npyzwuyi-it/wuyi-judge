#!/usr/bin/env python3
"""Wuyi-judge —— 离线编程题测评机入口。

用法示例：
    python judge.py --config config.yaml --submissions submissions --data data --output output
    python judge.py --config config.yaml --check-env
    python judge.py --config config.yaml --dry-run
"""
import sys

from noijudge.cli import main

if __name__ == "__main__":
    sys.exit(main())
