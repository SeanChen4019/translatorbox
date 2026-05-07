"""
文字分组器 — 从 PDF 页面提取文字，分组为翻译段落

核心改进:
  1. 使用 page.get_text("blocks") 获取干净文本（避免 PDF 内部乱码）
  2. 使用 page.get_text("dict") 获取精确文字坐标（仅用于擦除）
  3. 每个 PyMuPDF 文本块 = 一个翻译段落
  4. 正确的阅读顺序（多栏支持）
  5. 强公式检测 — 宁可多保留原文，不能误删公式
"""
import re
import config


def process_page(page, page_num: int) -> list:
    """
    处理一页 PDF，提取文字并分组成段落。
    """
    # ===== 方法1: 获取干净的文本块（用于翻译）=====
    raw_blocks = page.get_text("blocks")

    # ===== 方法2: 获取精确的 span 位置（用于擦除原文）=====
    text_dict = page.get_text("dict")
    all_spans = _extract_all_spans(text_dict)

    if not all_spans:
        return []

    # 筛选文本块
    text_blocks = []
    for b in raw_blocks:
        if b[6] == 0 and b[4].strip():  # type=0 且有文字
            text_blocks.append(b)

    if not text_blocks:
        return []

    # 按阅读顺序排序（先 y 后 x）
    text_blocks.sort(key=lambda b: (b[1], b[0]))

    # 检测分栏
    block_x0s = [b[0] for b in text_blocks]
    columns = _detect_block_columns(block_x0s)

    # 多栏时按栏组织阅读顺序
    if len(columns) > 1:
        text_blocks = _order_blocks_by_columns(text_blocks, sorted(columns))

    # ===== 生成段落 =====
    paragraphs = []
    page_rect = page.rect
    page_height = page_rect.y1 - page_rect.y0

    for block in text_blocks:
        x0, y0, x1, y1 = block[:4]
        block_text = block[4].strip()

        # 找到与此块重叠的 span（用于擦除原文）
        block_spans = _find_overlapping_spans(all_spans, x0, y0, x1, y1)

        # 跳过无文字的块
        if not block_spans:
            continue

        # 检测是否为页眉页脚
        y0_ratio = (y0 - page_rect.y0) / page_height if page_height > 0 else 0
        y1_ratio = (page_rect.y1 - y1) / page_height if page_height > 0 else 0
        is_hf = (
            (y0_ratio < 0.06 or y1_ratio < 0.06) and
            len(block_text) < 40
        )
        if is_hf:
            continue

        # 清理文本：换行变空格，合并多余空格
        clean_text = re.sub(r'\s+', ' ', block_text).strip()
        if not clean_text or len(clean_text) < 2:
            continue

        # 检测是否为公式（加强版）
        skip = _is_likely_equation(clean_text)

        paragraphs.append({
            "text": clean_text,
            "bbox": (x0, y0, x1, y1),
            "page_num": page_num,
            "blocks": [{"bbox": s["bbox"]} for s in block_spans],
            "skip_translate": skip,
        })

    return paragraphs


def _extract_all_spans(text_dict: dict) -> list:
    """从 get_text('dict') 结果中提取所有文字 span 的位置"""
    spans = []
    for block in text_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = span.get("text", "").strip()
                if text:
                    spans.append({
                        "text": text,
                        "bbox": tuple(span["bbox"]),
                    })
    return spans


def _detect_block_columns(x_positions: list) -> list:
    """通过聚类块的 x0 坐标检测分栏"""
    if not x_positions:
        return [0]

    x_sorted = sorted(set(round(x, 0) for x in x_positions))
    if len(x_sorted) <= 1:
        return [x_sorted[0]]

    clusters = [[x_sorted[0]]]
    for x in x_sorted[1:]:
        if x - clusters[-1][-1] > config.COLUMN_GAP_THRESHOLD:
            clusters.append([x])
        else:
            clusters[-1].append(x)

    min_size = max(1, len(x_positions) * 0.05)
    valid = [c for c in clusters if len(c) >= min_size]
    return [sum(c) / len(c) for c in (valid or clusters)]


def _order_blocks_by_columns(text_blocks: list, columns: list) -> list:
    """多栏布局：按正确阅读顺序排列文字块"""
    col_blocks = {i: [] for i in range(len(columns))}
    for b in text_blocks:
        distances = [abs(b[0] - c) for c in columns]
        col_idx = distances.index(min(distances))
        col_blocks[col_idx].append(b)

    ordered = []
    for col_idx in sorted(col_blocks.keys()):
        col_blocks[col_idx].sort(key=lambda b: b[1])
        ordered.extend(col_blocks[col_idx])
    return ordered


def _find_overlapping_spans(spans: list, x0: float, y0: float, x1: float, y1: float) -> list:
    """找到与给定矩形区域重叠的 span"""
    result = []
    margin = 2
    for s in spans:
        sx0, sy0, sx1, sy1 = s["bbox"]
        if (sx0 < x1 + margin and sx1 > x0 - margin and
                sy0 < y1 + margin and sy1 > y0 - margin):
            result.append(s)
    return result


def _is_likely_equation(text: str) -> bool:
    """
    检测文本是否可能是数学公式或不应翻译的技术内容。
    宁可误判（保留原文不翻译），也不能漏判（擦除公式）。
    """
    if not text or len(text) < 2:
        return True  # 极短文本一律保留

    # ---- 检测1: PDF 内部编码乱码字符（Private Use Area）----
    garbled_count = sum(
        1 for c in text
        if 0xE000 <= ord(c) <= 0xF8FF
    )
    if garbled_count >= 2:
        return True

    # ---- 检测2: 数学符号占比 ----
    equation_symbols = set(
        "\\${}^_∑∫∂αβγδεθλμπστφω∈∀∃∞√±∓×÷·∘∧∨¬⇒⇔→←↑↓↔"
        "ℕℤℚℝℂ⟨⟩∥∠△∇⊗⊕⊤⊥⊆⊇∪∩∅∖≈≅≠≤≥≪≫≺≻⊂⊃⊄⊅"
        "ℓℜℑ"
    )
    special_count = sum(1 for c in text if c in equation_symbols)
    if len(text) > 0 and special_count / max(len(text), 1) > 0.03:
        return True

    # ---- 检测3: 公式编号模式 "(7)", "(12)", "(15a)" ----
    if re.search(r'\(\d+[a-z]?\)\.?\s*$', text.strip()):
        return True

    # ---- 检测4: 常见数学表达式模式 ----
    math_patterns = [
        r'^\s*\$.*\$\s*$',
        r'^\s*\\begin\{',
        r'\b(arg\s*max|arg\s*min)\b',
        r'\b(max|min|sin|cos|tan|log|exp|det|tr|diag)\s*[\(\[]',
        r'→∞|→\s*0',
        r'[ΣΠ∫∂]',  # 大型运算符
    ]
    for pattern in math_patterns:
        if re.search(pattern, text):
            return True

    # ---- 检测5: 包含等号/不等号的短文本 ----
    if len(text) < 80 and re.search(r'[=≈≠≤≥]', text):
        has_sub_super = (
            '_' in text or '^' in text or '\\' in text or
            bool(re.search(r'[a-zA-Z]_\{?[a-zA-Z0-9]', text))
        )
        many_equals = len(re.findall(r'[=≈≠≤≥]', text)) >= 2
        if has_sub_super or many_equals:
            return True

    # ---- 检测6: 短文本 + 数学记号（上下标、希腊字母）----
    if len(text) < 50:
        has_subscript = bool(re.search(r'[a-zA-Z]_\{?[a-zA-Z0-9]', text))
        has_superscript = bool(re.search(r'\^\{?[a-zA-Z0-9]', text))
        has_greek = bool(re.search(r'[αβγδεθλμπστφω]', text))
        if has_subscript or has_superscript or has_greek:
            return True

    # ---- 检测7: 短文本中符号/数字占比高 ----
    if len(text) < 40:
        symbol_chars = sum(
            1 for c in text
            if c in '=+-*/<>()[]{}|,.^_~\\:;!?@#$%&'
            or c.isdigit()
            or c in equation_symbols
        )
        if symbol_chars / max(len(text), 1) > 0.35:
            return True

    return False
