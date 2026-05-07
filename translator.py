"""
翻译引擎 — 封装 DeepSeek API 调用
负责将英文段落批量翻译成中文
"""
import time
from openai import OpenAI
import config

# 翻译系统提示词：告诉 DeepSeek 如何翻译
SYSTEM_PROMPT = """You are a professional academic translator. Translate English academic text to Simplified Chinese.

CRITICAL RULES - follow exactly:
1. Output ONLY the Chinese translation. No explanations, no notes, no prefixes.
2. The input contains multiple paragraphs separated by "---PARA---" markers. Your output MUST use the SAME "---PARA---" markers to separate the translated paragraphs.
3. The number of output paragraphs MUST equal the number of input paragraphs.
4. Keep technical terms, proper nouns, and abbreviations in their original English form (e.g., "LSTM", "BERT", "5G", "CNN", "Kalman", "Bartlett").
5. Maintain academic tone appropriate for published Chinese papers.
6. Keep ALL mathematical notation, numbers, units, variables, and symbols completely unchanged.
7. If the text is already Chinese or contains only numbers/symbols, return it unchanged.
8. Translate naturally - the output should read like native Chinese academic writing, not word-for-word translation.

Example:
Input: "Machine learning is powerful. ---PARA--- Deep learning uses neural networks."
Output: "机器学习非常强大。 ---PARA--- 深度学习使用神经网络。"""


class Translator:
    """DeepSeek 翻译器"""

    def __init__(self, api_key: str):
        """
        初始化翻译器
        api_key: DeepSeek API 密钥
        """
        self.client = OpenAI(
            api_key=api_key,
            base_url=config.DEEPSEEK_BASE_URL,
        )

    def translate_batch(self, paragraphs: list) -> list:
        """
        翻译一批段落。
        输入: [{"text": "英文段落1"}, {"text": "英文段落2"}, ...]
        输出: ["中文段落1", "中文段落2", ...]
        """
        if not paragraphs:
            return []

        # 用特殊分隔符把所有段落拼接成一段文本
        joined_text = "\n---PARA---\n".join(p["text"] for p in paragraphs)

        for attempt in range(config.MAX_RETRIES):
            try:
                response = self.client.chat.completions.create(
                    model=config.DEEPSEEK_MODEL,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": joined_text},
                    ],
                    temperature=config.TEMPERATURE,
                    max_tokens=config.MAX_TOKENS_PER_REQUEST,
                )

                translated_text = response.choices[0].message.content

                # 按分隔符拆回单个段落
                parts = translated_text.split("---PARA---")

                # 清理每个段落
                translated_paragraphs = []
                for part in parts:
                    part = part.strip()
                    # 去掉开头可能的编号（如 "1. ", "1）", "1、", "- "）
                    if part and len(part) > 2:
                        if part[0].isdigit() and len(part) > 1 and part[1] in ".、．)）)":
                            part = part[2:].strip()
                        elif part.startswith("- ") or part.startswith("• "):
                            part = part[2:].strip()
                    if part:  # 只添加非空的
                        translated_paragraphs.append(part)

                # 处理段落数量不匹配的情况
                if len(translated_paragraphs) != len(paragraphs):
                    # 尝试用双换行拆分（API 可能没用 ---PARA--- 分隔）
                    if len(translated_paragraphs) == 1 and len(paragraphs) > 1:
                        translated_paragraphs = [
                            p.strip() for p in translated_text.split("\n\n")
                            if p.strip()
                        ]

                # 再次检查数量
                if len(translated_paragraphs) != len(paragraphs):
                    while len(translated_paragraphs) < len(paragraphs):
                        idx = len(translated_paragraphs)
                        translated_paragraphs.append(paragraphs[idx]["text"])
                    translated_paragraphs = translated_paragraphs[:len(paragraphs)]

                return translated_paragraphs

            except Exception as e:
                error_msg = str(e)
                if attempt < config.MAX_RETRIES - 1:
                    wait_seconds = 2 ** attempt  # 指数退避：1s, 2s, 4s
                    print(f"[重试] API 调用失败，{wait_seconds}秒后重试（{attempt + 1}/{config.MAX_RETRIES}）: {error_msg}")
                    time.sleep(wait_seconds)
                else:
                    raise Exception(f"翻译失败，已重试 {config.MAX_RETRIES} 次。\n错误信息: {error_msg}")

        # 理论上不会到这里，但作为保护
        return [p["text"] for p in paragraphs]

    def translate_all(self, all_paragraphs: list, progress_callback=None) -> list:
        """
        翻译全部段落，分批处理。
        输入: [{"text": "...", "bbox": (...), "page_num": 0, ...}, ...]
        输出: [{"original": "...", "translated": "...", ...}, ...]
        """
        results = []

        for i in range(0, len(all_paragraphs), config.BATCH_SIZE):
            batch = all_paragraphs[i:i + config.BATCH_SIZE]
            batch_num = i // config.BATCH_SIZE + 1
            total_batches = (len(all_paragraphs) + config.BATCH_SIZE - 1) // config.BATCH_SIZE

            if progress_callback:
                progress_callback(
                    f"正在翻译第 {batch_num}/{total_batches} 批（共 {len(all_paragraphs)} 个段落）...",
                    50 + int(30 * i / max(len(all_paragraphs), 1))
                )

            # 分离出需要翻译的段落和跳过的段落
            to_translate = []
            skip_indices = []
            for j, para in enumerate(batch):
                if para.get("skip_translate"):
                    skip_indices.append(j)
                else:
                    to_translate.append(para)

            # 翻译需要翻译的段落
            if to_translate:
                translations = self.translate_batch(to_translate)
            else:
                translations = []

            # 重新组合结果
            trans_idx = 0
            for j in range(len(batch)):
                para = batch[j]
                if j in skip_indices:
                    # 不翻译的内容保留原文
                    results.append({
                        "original": para["text"],
                        "translated": para["text"],
                        "bbox": para["bbox"],
                        "page_num": para["page_num"],
                        "blocks": para.get("blocks", []),
                        "skip": True,
                    })
                else:
                    translation = translations[trans_idx] if trans_idx < len(translations) else para["text"]
                    trans_idx += 1
                    results.append({
                        "original": para["text"],
                        "translated": translation,
                        "bbox": para["bbox"],
                        "page_num": para["page_num"],
                        "blocks": para.get("blocks", []),
                        "skip": False,
                    })

            # 批次间延迟，避免触发 API 限流
            if i + config.BATCH_SIZE < len(all_paragraphs):
                time.sleep(config.BATCH_DELAY)

        return results
