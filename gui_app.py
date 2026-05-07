"""
图形界面 — 基于 CustomTkinter 的现代化桌面界面
提供文件选择、参数设置、进度显示、翻译控制等功能
"""
import os
import sys
import json
import queue
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox

import config
from pdf_processor import translate_pdf


# ===== 主题设置 =====
ctk.set_appearance_mode("system")      # 跟随系统浅色/深色模式
ctk.set_default_color_theme("blue")    # 蓝色主题


def _load_api_key() -> str:
    """从本地配置文件加载 API Key"""
    try:
        if os.path.exists(config.CONFIG_PATH):
            with open(config.CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("api_key", "")
    except Exception:
        pass
    return ""


def _save_api_key(api_key: str):
    """保存 API Key 到本地配置文件"""
    try:
        config_dir = os.path.dirname(config.CONFIG_PATH)
        if config_dir and not os.path.exists(config_dir):
            os.makedirs(config_dir, exist_ok=True)
        with open(config.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"api_key": api_key}, f)
    except Exception:
        pass  # 保存失败不影响使用


class TranslationWorker(threading.Thread):
    """后台翻译线程，避免阻塞 GUI"""

    def __init__(self, input_path: str, output_path: str, api_key: str):
        super().__init__(daemon=True)
        self.input_path = input_path
        self.output_path = output_path
        self.api_key = api_key
        self.message_queue = queue.Queue()
        self._cancelled = False

    def cancel(self):
        """取消翻译"""
        self._cancelled = True

    def run(self):
        """线程主函数"""
        def progress(msg: str, pct: int):
            self.message_queue.put(("progress", msg, pct))

        try:
            output = translate_pdf(
                self.input_path,
                self.output_path,
                self.api_key,
                progress_callback=progress,
                cancel_check=lambda: self._cancelled,
            )
            self.message_queue.put(("done", output))
        except Exception as e:
            self.message_queue.put(("error", str(e)))


class PDFTranslatorApp(ctk.CTk):
    """PDF 翻译工具主窗口"""

    def __init__(self):
        super().__init__()

        # 窗口基本设置
        self.title("PDF 英语 → 中文翻译工具")
        self.geometry("800x650")
        self.minsize(700, 550)

        # 翻译状态
        self.worker = None
        self.is_translating = False

        # 构建界面
        self._build_ui()

        # 加载已保存的 API Key
        saved_key = _load_api_key()
        if saved_key:
            self.api_key_var.set(saved_key)
            self._log("已加载保存的 API 密钥。")

        # 启动队列轮询
        self._poll_queue()

    # ===== 界面构建 =====

    def _build_ui(self):
        """构建所有界面元素"""
        # ----- 标题 -----
        self.title_label = ctk.CTkLabel(
            self,
            text="PDF 英语 → 中文翻译工具",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        self.title_label.pack(pady=(15, 5))

        self.subtitle_label = ctk.CTkLabel(
            self,
            text="使用 DeepSeek API 将英文论文翻译成中文，保留图片、表格和排版",
            font=ctk.CTkFont(size=12),
            text_color="gray",
        )
        self.subtitle_label.pack(pady=(0, 15))

        # ----- API 密钥设置 -----
        api_frame = ctk.CTkFrame(self)
        api_frame.pack(fill="x", padx=20, pady=(0, 10))

        ctk.CTkLabel(api_frame, text="DeepSeek API 密钥:", width=140).pack(side="left", padx=(10, 5))
        self.api_key_var = ctk.StringVar()
        self.api_key_entry = ctk.CTkEntry(
            api_frame,
            textvariable=self.api_key_var,
            show="●",           # 密码遮蔽
            width=400,
            placeholder_text="请输入你的 DeepSeek API Key...",
        )
        self.api_key_entry.pack(side="left", padx=(0, 10), fill="x", expand=True)
        self.api_key_entry.bind("<FocusOut>", self._on_api_key_changed)

        # ----- 文件设置 -----
        file_frame = ctk.CTkFrame(self)
        file_frame.pack(fill="x", padx=20, pady=(0, 10))

        # 输入文件行
        ctk.CTkLabel(file_frame, text="输入 PDF 文件:", width=140).grid(
            row=0, column=0, sticky="w", padx=(10, 5), pady=(10, 5)
        )
        self.input_path_var = ctk.StringVar()
        self.input_entry = ctk.CTkEntry(
            file_frame,
            textvariable=self.input_path_var,
            placeholder_text="选择要翻译的英文 PDF 文件...",
        )
        self.input_entry.grid(row=0, column=1, padx=(0, 5), pady=(10, 5), sticky="ew")
        self.browse_input_btn = ctk.CTkButton(
            file_frame,
            text="浏览...",
            width=80,
            command=self._browse_input,
        )
        self.browse_input_btn.grid(row=0, column=2, padx=(0, 10), pady=(10, 5))

        # 输出目录行
        ctk.CTkLabel(file_frame, text="输出目录:", width=140).grid(
            row=1, column=0, sticky="w", padx=(10, 5), pady=(5, 10)
        )
        self.output_dir_var = ctk.StringVar(value=config.OUTPUT_DIR)
        self.output_entry = ctk.CTkEntry(
            file_frame,
            textvariable=self.output_dir_var,
        )
        self.output_entry.grid(row=1, column=1, padx=(0, 5), pady=(5, 10), sticky="ew")
        self.browse_output_btn = ctk.CTkButton(
            file_frame,
            text="浏览...",
            width=80,
            command=self._browse_output,
        )
        self.browse_output_btn.grid(row=1, column=2, padx=(0, 10), pady=(5, 10))

        file_frame.columnconfigure(1, weight=1)

        # ----- 字体设置 -----
        font_frame = ctk.CTkFrame(self)
        font_frame.pack(fill="x", padx=20, pady=(0, 10))

        ctk.CTkLabel(font_frame, text="字体设置:", width=140).pack(side="left", padx=(10, 5))

        ctk.CTkLabel(font_frame, text="最小字号:", width=60).pack(side="left")
        self.min_font_var = ctk.StringVar(value=str(config.MIN_FONT_SIZE))
        self.min_font_entry = ctk.CTkEntry(font_frame, textvariable=self.min_font_var, width=50)
        self.min_font_entry.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(font_frame, text="最大字号:", width=60).pack(side="left")
        self.max_font_var = ctk.StringVar(value=str(config.MAX_FONT_SIZE))
        self.max_font_entry = ctk.CTkEntry(font_frame, textvariable=self.max_font_var, width=50)
        self.max_font_entry.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(font_frame, text="默认字号:", width=60).pack(side="left")
        self.default_font_var = ctk.StringVar(value=str(config.DEFAULT_FONT_SIZE))
        self.default_font_entry = ctk.CTkEntry(font_frame, textvariable=self.default_font_var, width=50)
        self.default_font_entry.pack(side="left", padx=(0, 10))

        # ----- 日志区域 -----
        log_frame = ctk.CTkFrame(self)
        log_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        ctk.CTkLabel(log_frame, text="翻译日志:").pack(anchor="w", padx=10, pady=(10, 0))

        self.log_text = ctk.CTkTextbox(log_frame, wrap="word", font=ctk.CTkFont(size=11))
        self.log_text.pack(fill="both", expand=True, padx=10, pady=(5, 10))
        self.log_text.configure(state="disabled")  # 只读

        # ----- 进度条 -----
        self.progress_var = ctk.DoubleVar(value=0)
        self.progress_bar = ctk.CTkProgressBar(self)
        self.progress_bar.pack(fill="x", padx=20, pady=(0, 5))
        self.progress_bar.set(0)

        self.progress_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=11))
        self.progress_label.pack(pady=(0, 5))

        # ----- 按钮和状态 -----
        bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_frame.pack(fill="x", padx=20, pady=(0, 10))

        self.start_btn = ctk.CTkButton(
            bottom_frame,
            text="开始翻译",
            width=140,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._start_translation,
        )
        self.start_btn.pack(side="left", padx=(0, 10))

        self.cancel_btn = ctk.CTkButton(
            bottom_frame,
            text="取消",
            width=100,
            height=38,
            fg_color="#c0392b",
            hover_color="#e74c3c",
            command=self._cancel_translation,
            state="disabled",
        )
        self.cancel_btn.pack(side="left")

        self.status_var = ctk.StringVar(value="就绪")
        self.status_label = ctk.CTkLabel(
            bottom_frame,
            textvariable=self.status_var,
            font=ctk.CTkFont(size=11),
            text_color="gray",
        )
        self.status_label.pack(side="right", padx=(0, 5))

    # ===== 事件处理 =====

    def _on_api_key_changed(self, event=None):
        """API Key 输入框失去焦点时自动保存"""
        key = self.api_key_var.get().strip()
        if key:
            _save_api_key(key)

    def _browse_input(self):
        """选择输入 PDF 文件"""
        filepath = filedialog.askopenfilename(
            title="选择 PDF 文件",
            filetypes=[("PDF 文件", "*.pdf"), ("所有文件", "*.*")],
        )
        if filepath:
            self.input_path_var.set(filepath)

    def _browse_output(self):
        """选择输出目录"""
        dirpath = filedialog.askdirectory(
            title="选择输出目录",
            initialdir=self.output_dir_var.get(),
        )
        if dirpath:
            self.output_dir_var.set(dirpath)

    def _start_translation(self):
        """开始翻译"""
        # 验证输入
        api_key = self.api_key_var.get().strip()
        if not api_key:
            messagebox.showwarning("提示", "请先输入 DeepSeek API 密钥。\n\n"
                                   "前往 https://platform.deepseek.com 获取。")
            return

        input_path = self.input_path_var.get().strip()
        if not input_path:
            messagebox.showwarning("提示", "请先选择要翻译的 PDF 文件。")
            return
        if not os.path.exists(input_path):
            messagebox.showerror("错误", f"找不到文件:\n{input_path}")
            return

        output_dir = self.output_dir_var.get().strip()
        if not output_dir:
            output_dir = config.OUTPUT_DIR
            self.output_dir_var.set(output_dir)

        # 生成输出文件名
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        output_path = os.path.join(output_dir, f"{base_name}_中文翻译.pdf")

        # 保存 API Key
        _save_api_key(api_key)

        # 更新字体设置
        try:
            config.MIN_FONT_SIZE = int(self.min_font_var.get())
            config.MAX_FONT_SIZE = int(self.max_font_var.get())
            config.DEFAULT_FONT_SIZE = int(self.default_font_var.get())
        except ValueError:
            messagebox.showwarning("提示", "字体设置必须是整数，已使用默认值。")

        # 清空日志
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

        # 更新界面状态
        self.is_translating = True
        self.start_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.status_var.set("正在翻译...")
        self.progress_var.set(0)
        self.progress_bar.set(0)
        self.progress_label.configure(text="")

        self._log("=" * 50)
        self._log(f"输入文件: {input_path}")
        self._log(f"输出文件: {output_path}")
        self._log("=" * 50)

        # 启动后台翻译线程
        self.worker = TranslationWorker(input_path, output_path, api_key)
        self.worker.start()

    def _cancel_translation(self):
        """取消翻译"""
        if self.worker and self.is_translating:
            result = messagebox.askyesno("确认", "确定要取消翻译吗？\n已翻译的内容不会保存。")
            if result:
                self.worker.cancel()
                self._log("[取消] 正在中止翻译...")
                self.status_var.set("正在取消...")
                self.cancel_btn.configure(state="disabled")

    def _poll_queue(self):
        """定时轮询翻译线程的消息队列"""
        if self.worker:
            try:
                while True:
                    msg_type, *args = self.worker.message_queue.get_nowait()

                    if msg_type == "progress":
                        msg, pct = args
                        self._update_progress(msg, pct)

                    elif msg_type == "done":
                        output_path = args[0]
                        self._on_translation_done(output_path)

                    elif msg_type == "error":
                        error_msg = args[0]
                        self._on_translation_error(error_msg)

            except queue.Empty:
                pass

        # 每 100 毫秒轮询一次
        self.after(100, self._poll_queue)

    def _update_progress(self, msg: str, pct: int):
        """更新进度显示"""
        self.progress_var.set(pct / 100.0)
        self.progress_bar.set(pct / 100.0)
        self.progress_label.configure(text=f"{msg}  ({pct}%)")
        self._log(msg)

    def _on_translation_done(self, output_path: str):
        """翻译完成"""
        self.is_translating = False
        self.start_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        self.status_var.set("翻译完成")

        self._log("=" * 50)
        self._log(f"翻译完成！输出文件: {output_path}")

        # 弹窗询问是否打开
        result = messagebox.askyesno(
            "翻译完成",
            f"PDF 翻译完成！\n\n输出文件:\n{output_path}\n\n是否打开文件所在文件夹？"
        )
        if result:
            os.startfile(os.path.dirname(output_path))

    def _on_translation_error(self, error_msg: str):
        """翻译出错"""
        self.is_translating = False
        self.start_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        self.status_var.set("翻译失败")

        self._log(f"[错误] {error_msg}")
        messagebox.showerror("翻译失败", error_msg)

    def _log(self, message: str):
        """向日志区域添加消息"""
        self.log_text.configure(state="normal")
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")  # 自动滚动到底部
        self.log_text.configure(state="disabled")


def main():
    """启动 GUI 应用"""
    app = PDFTranslatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
