# PDF 英语→中文 翻译工具

> 基于 DeepSeek API 的学术论文 PDF 英译中桌面软件，保留图片、表格和公式，中文原位排版。

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)]()
[![DeepSeek](https://img.shields.io/badge/API-DeepSeek-orange)](https://platform.deepseek.com/)

## 功能特性

- **整篇翻译** — 输入英文论文 PDF，一键生成中文版 PDF
- **保留排版** — 图片、表格、图表保持原位不动
- **公式保护** — 自动识别并保留数学公式原文，不翻译、不擦除
- **位置对应** — 中文翻译放置在原文对应位置，阅读流畅
- **双栏支持** — 自动识别学术论文常见的双栏排版
- **现代化界面** — 基于 CustomTkinter 的桌面 GUI，支持浅色/深色主题
- **后台翻译** — 翻译在后台线程运行，界面不卡顿，可随时取消

## 工作原理

```
PDF 输入
  ↓
【步骤1】提取文字 + 记录精确坐标
  ↓
【步骤2】调用 DeepSeek API 批量翻译
  ↓
【步骤3】擦除英文原文，在原位置写入中文
  ↓
新 PDF 输出（图片、表格、公式保留不动）
```

## 快速开始

### 方式一：使用打包好的 EXE（推荐）

1. 从 [Releases](../../releases) 页面下载 `PDF翻译工具.exe`
2. 下载中文字体 `NotoSansSC-Regular.ttf`（[下载地址](https://fonts.google.com/noto/specimen/Noto+Sans+SC)），放在 exe 同目录
3. 双击运行，输入 DeepSeek API Key，选择 PDF 开始翻译

### 方式二：从源码运行

**环境要求：Python 3.10+**

```bash
# 克隆项目
git clone https://github.com/你的用户名/PDF翻译工具.git
cd PDF翻译工具

# 创建虚拟环境（可选）
python -m venv venv
venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 下载中文字体，放到项目根目录
# https://fonts.google.com/noto/specimen/Noto+Sans+SC

# 启动
python main.py
```

## 使用说明

1. **获取 API Key** — 注册 [DeepSeek 平台](https://platform.deepseek.com)，创建 API Key 并充值（测试用 10 元足够）
2. **下载字体** — 从 [Google Fonts](https://fonts.google.com/noto/specimen/Noto+Sans+SC) 下载 `NotoSansSC-Regular.ttf`，放在程序同目录
3. **启动程序** — 双击 exe 或运行 `python main.py`
4. **粘贴 API Key** — Key 会自动保存，下次无需重新输入
5. **选择 PDF** — 点击"浏览..."选择要翻译的英文论文
6. **开始翻译** — 点击"开始翻译"，进度条和日志会实时显示状态
7. **查看结果** — 翻译完成后自动提示，输出文件在 `output/` 目录

### DeepSeek API 费用参考

| 论文规模 | 预估费用 |
|---------|---------|
| 5 页 ~5000 词 | 约 ¥0.02 |
| 10 页 ~10000 词 | 约 ¥0.04 |
| 20 页 ~20000 词 | 约 ¥0.08 |

> DeepSeek V3 价格远低于 ChatGPT，翻译一篇 10 页论文不到 5 分钱。

## 界面预览

```
┌──────────────────────────────────────────────────┐
│  PDF 英语 → 中文翻译工具                           │
│                                                   │
│  DeepSeek API 密钥: [●●●●●●●●●●●●●●]             │
│                                                   │
│  输入 PDF 文件:   [conference.pdf    ] [浏览...]   │
│  输出目录:         [./output         ] [浏览...]   │
│                                                   │
│  字体设置: 最小 [6]  最大 [14]  默认 [10]          │
│                                                   │
│  ┌─ 翻译日志 ──────────────────────────────────┐  │
│  │  [10:30:15] 正在分析 PDF 结构...            │  │
│  │  [10:30:16] 检测到 2 栏布局                 │  │
│  │  [10:30:17] 共 156 个段落需要翻译           │  │
│  │  [10:30:18] 正在翻译第 1/8 批...            │  │
│  └─────────────────────────────────────────────┘  │
│                                                   │
│  [████████████████░░░░░░░░ 55%]                  │
│                                                   │
│  [开始翻译]  [取消]   状态: 翻译中...              │
└──────────────────────────────────────────────────┘
```

## 项目结构

```
PDF翻译工具/
├── main.py                  # 程序入口
├── gui_app.py               # 图形界面（CustomTkinter）
├── pdf_processor.py         # PDF 处理核心流程
├── translator.py            # DeepSeek API 翻译引擎
├── text_grouper.py          # 文字提取、分栏检测、公式识别
├── font_calculator.py       # 中文字号计算、混合字体渲染
├── config.py                # 全局配置
├── requirements.txt         # Python 依赖
├── .gitignore
├── README.md
├── LICENSE
└── output/                  # 翻译输出目录（自动创建）
```

## 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| 语言 | Python 3.12 | 主编程语言 |
| GUI | CustomTkinter | 现代化桌面界面 |
| PDF 引擎 | PyMuPDF (fitz) | 文字提取、擦除、写入 |
| 翻译 API | DeepSeek V3 | 高性价比中英翻译 |
| 字体 | Noto Sans SC | Google 开源简体中文字体 |
| 打包 | PyInstaller | 生成独立 EXE |

## 已知限制

- **扫描版 PDF** — 不支持（PDF 必须是文字层，不能是扫描图片）。如需支持扫描件，需额外集成 OCR 引擎
- **复杂排版** — 极少数 PDF 中内嵌的特殊排版可能导致中文位置偏移
- **Windows 专用** — 目前仅在 Windows 10/11 上测试通过
- **英文术语** — 专业术语和缩写保留原文不翻译（如 "LSTM", "BERT"）

## 常见问题

**Q: 中文显示为方框怎么办？**
A: 确保 `NotoSansSC-Regular.ttf` 字体文件在程序同目录下。

**Q: 翻译失败/报错？**
A: 检查 API Key 是否正确，DeepSeek 账户余额是否充足。

**Q: 公式被翻译了？**
A: 部分内嵌公式可能被误判为正文。欢迎提交 Issue 附带样本 PDF。

**Q: 如何自己打包 EXE？**
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "PDF翻译工具" --add-data "NotoSansSC-Regular.ttf;." main.py
```

## 贡献指南

欢迎提交 Issue 和 Pull Request！

- 报告 Bug 请附带样本 PDF 和错误日志
- 新功能建议请先在 Issue 中讨论
- 代码风格保持与现有代码一致

## 许可证

[MIT License](LICENSE) — 可自由使用、修改和分发。

---

*如果你觉得这个项目有帮助，请给一个 Star ⭐*
