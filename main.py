"""
PDF 英译中工具 — 程序入口
双击此文件或在命令行运行: python main.py
"""
import sys
import os

# 确保能正确导入项目内的模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui_app import main

if __name__ == "__main__":
    main()
