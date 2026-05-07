"""
PDF 英译中工具 — 配置文件
所有可调整的参数都在这里，方便统一管理。
"""
import os
import sys


def _get_base_dir():
    """获取应用根目录（兼容 PyInstaller 打包和源码运行）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，用 exe 所在目录
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))


def _get_font_path():
    """获取中文字体路径（兼容打包后 sys._MEIPASS）"""
    if getattr(sys, 'frozen', False):
        # 打包后字体在临时解压目录
        meipass = getattr(sys, '_MEIPASS', '')
        font_in_meipass = os.path.join(meipass, 'NotoSansSC-Regular.ttf')
        if os.path.exists(font_in_meipass):
            return font_in_meipass
    # 源码运行：在项目目录查找
    font_local = os.path.join(_get_base_dir(), 'NotoSansSC-Regular.ttf')
    if os.path.exists(font_local):
        return font_local
    return font_local  # 返回默认路径，让后续检查报友好错误

# ===== DeepSeek API 设置 =====
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

# ===== PDF 处理设置 =====
MIN_FONT_SIZE = 6       # 最小中文字号（pt），再小就看不清了
MAX_FONT_SIZE = 14      # 最大中文字号（pt）
DEFAULT_FONT_SIZE = 10  # 默认字号（pt）
LINE_SPACING = 1.3      # 行间距倍数

# ===== 段落分组参数 =====
SAME_LINE_Y_TOLERANCE = 5   # 垂直偏差在此范围内视为同一行（pt）
SAME_PARA_GAP_RATIO = 1.5   # 行间距 > 平均行高×此比例 → 认为是新段落
COLUMN_GAP_THRESHOLD = 30   # 水平坐标差 > 此值认为是不同栏（pt）

# ===== API 调用参数 =====
MAX_TOKENS_PER_REQUEST = 8192  # 单次 API 请求最大输出 token 数
TEMPERATURE = 0.1              # 翻译随机性（0=确定性强，1=更随机）
BATCH_SIZE = 20                # 每批翻译的段落数
BATCH_DELAY = 0.3              # 批次间等待秒数，避免触发限流
MAX_RETRIES = 3                # API 调用失败最大重试次数

# ===== 文件路径 =====
OUTPUT_DIR = os.path.join(_get_base_dir(), "output")    # 翻译输出目录
FONT_PATH = _get_font_path()                            # 中文字体
CONFIG_PATH = os.path.expanduser("~/.pdf_translator_config.json")  # 用户配置（存 API Key）
