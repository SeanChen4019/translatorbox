"""
字号计算器 — 根据原文位置框和中文文本长度，计算合适的中文字号
同时负责在 PDF 页面上插入中文文本（支持自动换行和混合字体）
"""
import os
import fitz
import config

# 缓存字体对象，避免重复加载
_font_cache = None


def _get_cjk_font():
    """获取 CJK 中文字体对象（带缓存）"""
    global _font_cache
    if _font_cache is not None:
        return _font_cache

    if os.path.exists(config.FONT_PATH):
        _font_cache = fitz.Font(fontfile=config.FONT_PATH)
    else:
        raise FileNotFoundError(
            f"找不到中文字体文件:\n"
            f"  {config.FONT_PATH}\n\n"
            f"请从 Google Fonts 下载 NotoSansSC-Regular.ttf 并放到项目文件夹中。\n"
            f"下载地址: https://fonts.google.com/noto/specimen/Noto+Sans+SC"
        )
    return _font_cache


def calculate_font_size(text: str, bbox: tuple, min_size=None, max_size=None, default_size=None) -> float:
    """
    根据中文文本和原文边界框，计算合适的中文字号。
    使用估算宽度法（混合中英文宽度计算）。
    """
    if min_size is None:
        min_size = config.MIN_FONT_SIZE
    if max_size is None:
        max_size = config.MAX_FONT_SIZE
    if default_size is None:
        default_size = config.DEFAULT_FONT_SIZE

    if not text or not text.strip():
        return default_size

    x0, y0, x1, y1 = bbox
    box_width = x1 - x0
    box_height = y1 - y0

    if box_width <= 0 or box_height <= 0:
        return default_size

    # 使用估算宽度（混合中英文）
    est_single_char_width = _estimate_text_width(text, 1.0) / max(len(text), 1)
    font_by_width = box_width / (est_single_char_width * max(len(text), 1)) * 1.0

    # 按高度校验
    if font_by_width > 0:
        chars_per_line = max(1, int(box_width / (est_single_char_width * font_by_width)))
        lines_needed = (len(text) + chars_per_line - 1) // chars_per_line
        total_height_needed = lines_needed * font_by_width * config.LINE_SPACING

        if total_height_needed > box_height:
            font_by_height = box_height / (lines_needed * config.LINE_SPACING)
            font_by_width = min(font_by_width, font_by_height)

    result = max(min(font_by_width, max_size), min_size)
    return round(result, 1)


def insert_multiline_text(page, text: str, bbox: tuple, fontsize: float,
                          page_rect=None):
    """
    在 PDF 页面的指定区域内插入中文文本，支持自动换行。
    使用混合字体渲染：中文用 china-s，英文/数字用 helv。

    参数:
      page: PyMuPDF Page 对象
      text: 要插入的中文文本
      bbox: 目标区域 (x0, y0, x1, y1)
      fontsize: 字号（pt）
      page_rect: 页面边界 (x0, y0, x1, y1)，用于限制不超出页面
    """
    if not text or not text.strip():
        return

    x0, y0, x1, y1 = bbox
    max_width = x1 - x0
    line_height = fontsize * config.LINE_SPACING

    if max_width <= 0:
        return

    # 页面边界：取 block bbox 和 page rect 的交集
    if page_rect is not None:
        page_x0, page_y0, page_x1, page_y1 = page_rect
        x0 = max(x0, page_x0 + 5)      # 左边距留 5pt
        x1 = min(x1, page_x1 - 5)      # 右边距留 5pt
        max_width = x1 - x0
        # y1 不能超过页面底部（留 10pt 边距）
        y1 = min(y1, page_y1 - 10)

    if max_width <= 0:
        return

    # 使用估算宽度进行换行（避免 CJK 字体测量拉丁字符不准确导致溢出）
    lines = []
    current_line = ""

    for char in text:
        test_line = current_line + char
        text_width = _estimate_text_width(test_line, fontsize)

        if text_width <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = char

    if current_line:
        lines.append(current_line)

    if not lines:
        return

    # 逐行渲染，严格限制在 bbox 内
    for i, line in enumerate(lines):
        y = y0 + fontsize + i * line_height

        # 严格检查：本行底部不得超过 y1
        if y > y1:
            break

        # 渲染这一行（带水平溢出保护）
        _render_line_mixed_font(page, x0, y, line, fontsize, x1)


def _estimate_text_width(text: str, fontsize: float) -> float:
    """估算文本宽度：中文字符 ≈ 1.0×字号，拉丁字符 ≈ 0.6×字号"""
    width = 0.0
    for ch in text:
        if _is_cjk_char(ch):
            width += fontsize * 1.0
        else:
            width += fontsize * 0.6
    return width


def _is_cjk_char(ch: str) -> bool:
    """判断字符是否为 CJK（中日韩）字符"""
    cp = ord(ch)
    return (
        0x4E00 <= cp <= 0x9FFF or   # CJK 统一汉字
        0x3000 <= cp <= 0x303F or   # CJK 标点符号
        0xFF00 <= cp <= 0xFFEF or   # 全角字符
        0x3040 <= cp <= 0x309F or   # 平假名
        0x30A0 <= cp <= 0x30FF or   # 片假名
        0x3400 <= cp <= 0x4DBF or   # CJK 扩展 A
        0xF900 <= cp <= 0xFAFF or   # CJK 兼容汉字
        ch in '，。！？；：""''（）【】《》…—・、·'
    )


def _render_line_mixed_font(page, x_start: float, y: float, line: str,
                            fontsize: float, x_limit: float):
    """使用混合字体渲染一行文本，确保不超出 x_limit"""
    x = x_start
    seg_text = ""
    seg_is_cjk = None

    for ch in line:
        ch_is_cjk = _is_cjk_char(ch)

        if seg_is_cjk is None:
            seg_is_cjk = ch_is_cjk
            seg_text = ch
        elif ch_is_cjk == seg_is_cjk:
            seg_text += ch
        else:
            x = _render_segment(page, x, y, seg_text, seg_is_cjk, fontsize, x_limit)
            if x >= x_limit:
                return  # 超出右边距，停止渲染
            seg_text = ch
            seg_is_cjk = ch_is_cjk

    if seg_text and x < x_limit:
        _render_segment(page, x, y, seg_text, seg_is_cjk, fontsize, x_limit)


def _render_segment(page, x: float, y: float, text: str, is_cjk: bool,
                    fontsize: float, x_limit: float) -> float:
    """渲染一段同类型文本，返回渲染后的 x 位置。超过 x_limit 则截断。"""
    if not text or x >= x_limit:
        return x

    fontname = "china-s" if is_cjk else "helv"

    # 估算这段文本宽度
    est_width = _estimate_text_width(text, fontsize)

    # 如果会超出，尝试截断
    if x + est_width > x_limit:
        # 逐个字符尝试，找到能放下的最大子串
        fit_chars = 0
        for ch in text:
            if x + _estimate_text_width(text[:fit_chars + 1], fontsize) <= x_limit:
                fit_chars += 1
            else:
                break
        if fit_chars == 0:
            return x  # 一个字符都放不下
        text = text[:fit_chars]
        # 如果截断了，最后加个省略号标识
        if fit_chars < len(text):
            text = text[:-1] + "…" if len(text) > 1 else ""

    if not text:
        return x

    try:
        page.insert_text((x, y), text, fontname=fontname, fontsize=fontsize)
    except Exception:
        pass

    # 返回新的 x 位置
    return x + _estimate_text_width(text, fontsize)
