"""
PDF 处理器 — 核心主控流程
负责协调：提取文字 → 翻译 → 擦除原文 → 写入中文 → 保存
"""
import os
import fitz
import config
from text_grouper import process_page
from translator import Translator
from font_calculator import calculate_font_size, insert_multiline_text


def translate_pdf(input_path: str, output_path: str, api_key: str,
                  progress_callback=None, cancel_check=None) -> str:
    """
    翻译 PDF 文件的主流程。

    参数:
      input_path: 输入 PDF 文件路径
      output_path: 输出 PDF 文件路径
      api_key: DeepSeek API 密钥
      progress_callback: 进度回调函数，签名: (message: str, percentage: int)
      cancel_check: 取消检查函数，签名: () -> bool，返回 True 表示取消

    返回:
      输出文件路径
    """
    if progress_callback is None:
        progress_callback = lambda msg, pct: None
    if cancel_check is None:
        cancel_check = lambda: False

    # ===== 阶段 0：打开 PDF =====
    progress_callback("正在打开 PDF 文件...", 0)

    try:
        doc = fitz.open(input_path)
    except Exception as e:
        raise Exception(f"无法打开 PDF 文件: {str(e)}")

    total_pages = len(doc)

    if total_pages == 0:
        doc.close()
        raise Exception("PDF 文件是空的，没有页面可以翻译。")

    # ===== 阶段 1：提取所有页面的文字 =====
    all_paragraphs = []

    for page_num in range(total_pages):
        if cancel_check():
            doc.close()
            raise Exception("翻译已取消。")

        progress_callback(
            f"正在分析第 {page_num + 1}/{total_pages} 页...",
            int(25 * (page_num + 1) / total_pages)
        )

        page = doc[page_num]
        paragraphs = process_page(page, page_num)
        all_paragraphs.extend(paragraphs)

    # 检测是否是扫描件
    total_text_len = sum(len(p["text"]) for p in all_paragraphs)
    if total_text_len < 50:
        doc.close()
        raise Exception(
            "此 PDF 可能是扫描件（无可提取的文字层）。\n\n"
            "当前版本不支持扫描版 PDF。扫描版 PDF 需要先经过 OCR 软件识别文字。"
        )

    translatable_count = sum(1 for p in all_paragraphs if not p.get("skip_translate"))
    progress_callback(
        f"分析完成：共 {total_pages} 页，{len(all_paragraphs)} 个段落"
        f"（其中 {translatable_count} 个需要翻译，"
        f"{len(all_paragraphs) - translatable_count} 个跳过）",
        25
    )

    # ===== 阶段 2：翻译 =====
    progress_callback("正在初始化翻译引擎...", 26)

    try:
        translator = Translator(api_key)
    except Exception as e:
        doc.close()
        raise Exception(f"翻译引擎初始化失败: {str(e)}")

    def trans_progress(msg, pct):
        # pct 在 translator 内部是 0-100，映射到总进度的 25-70
        overall_pct = 25 + int(45 * pct / 100)
        progress_callback(msg, overall_pct)

    try:
        translated_results = translator.translate_all(all_paragraphs, trans_progress)
    except Exception as e:
        doc.close()
        raise Exception(f"翻译过程出错:\n{str(e)}")

    # ===== 阶段 3：渲染 — 擦除原文、写入中文 =====
    # 按页分组翻译结果
    results_by_page = {}
    for result in translated_results:
        page_num = result["page_num"]
        if page_num not in results_by_page:
            results_by_page[page_num] = []
        results_by_page[page_num].append(result)

    # 确保输出目录存在
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    for page_num in range(total_pages):
        if cancel_check():
            doc.close()
            raise Exception("翻译已取消。")

        progress_callback(
            f"正在生成第 {page_num + 1}/{total_pages} 页...",
            int(70 + 29 * (page_num + 1) / total_pages)
        )

        page = doc[page_num]
        page_results = results_by_page.get(page_num, [])

        # 步骤 A：标记需要擦除的文字区域
        for result in page_results:
            if result.get("skip"):
                continue  # 公式、页眉页脚不擦除
            for block in result.get("blocks", []):
                bbox = block["bbox"]
                rect = fitz.Rect(*bbox)
                # 用白色填充擦除
                page.add_redact_annot(rect, fill=(1, 1, 1))

        # 步骤 B：执行擦除（图片和表格不受影响！）
        page.apply_redactions()

        # 步骤 C：在原位置写入中文翻译
        for result in page_results:
            if result.get("skip"):
                continue  # 跳过的内容不写入翻译

            translated_text = result["translated"]
            if not translated_text or not translated_text.strip():
                continue

            bbox = result["bbox"]

            # 计算合适的中文字号
            fontsize = calculate_font_size(
                translated_text,
                bbox,
                config.MIN_FONT_SIZE,
                config.MAX_FONT_SIZE,
                config.DEFAULT_FONT_SIZE,
            )

            # 插入中文（自动换行，传入页面边界防止溢出）
            page_rect = (page.rect.x0, page.rect.y0, page.rect.x1, page.rect.y1)
            insert_multiline_text(page, translated_text, bbox, fontsize,
                                  page_rect=page_rect)

    # ===== 阶段 4：保存 =====
    progress_callback("正在保存 PDF 文件...", 99)

    try:
        doc.save(output_path, garbage=4, deflate=True)
    except Exception as e:
        raise Exception(f"保存 PDF 失败: {str(e)}")
    finally:
        doc.close()

    progress_callback("翻译完成！", 100)
    return output_path
