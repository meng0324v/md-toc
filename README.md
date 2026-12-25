# md-toc

[![CI](https://github.com/meng0324v/md-toc/actions/workflows/ci.yml/badge.svg)](https://github.com/meng0324v/md-toc/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)](pyproject.toml)

一个**零依赖**的 Python 命令行工具：为 Markdown 文件生成与 GitHub 一致的目录（TOC），可以把目录写回文件，也可以在 CI 中检查目录是否过期。

## 目录

<!-- toc -->
- [目录](#目录)
- [功能](#功能)
- [安装](#安装)
- [使用方法](#使用方法)
  - [输出到终端](#输出到终端)
  - [写回文件](#写回文件)
  - [检查目录是否最新](#检查目录是否最新)
  - [命令行选项](#命令行选项)
- [在 CI 中使用](#在-ci-中使用)
- [作为库使用](#作为库使用)
- [标题与锚点规则](#标题与锚点规则)
- [退出码](#退出码)
- [开发](#开发)
  - [项目结构](#项目结构)
- [贡献](#贡献)
- [许可证](#许可证)
<!-- /toc -->

## 功能

- 生成 GitHub 风格锚点：支持中文标题、重复标题自动编号（`usage`、`usage-1`）、自动去除标点并保留连字符与下划线
- 自动忽略围栏代码块（```` ``` ```` 与 `~~~`）里的“标题”，也不会把引用块、列表或缩进代码块中的 `#` 当作标题
- 自动去除标题中的行内 Markdown 标记（粗体、斜体、行内代码、链接、图片、HTML 标签）
- `--in-place` 把目录写回标记之间，保留文件原有的 LF / CRLF 换行和 UTF-8 BOM，重复运行结果不变
- `--check` 检查目录是否为最新，过期时返回状态码 `1`，适合放进 CI 或 Git 钩子
- 只使用 Python 标准库，Python 3.9 及以上版本均可运行

## 安装

无需安装，克隆仓库后直接运行即可：

```bash
python -m md_toc --version
```

也可以安装为命令行工具（安装后可以用 `md-toc` 代替 `python -m md_toc`）：

```bash
pip install .
md-toc --version
```

或者直接从 GitHub 安装：

```bash
pip install "git+https://github.com/meng0324v/md-toc.git"
```

## 使用方法

### 输出到终端

```bash
python -m md_toc docs/example.md -m 2
```

输出（`-m 2` 表示从二级标题开始收录，默认最多到三级标题）：

```markdown
- [快速开始](#快速开始)
  - [环境要求](#环境要求)
  - [第一次运行](#第一次运行)
- [进阶用法](#进阶用法)
  - [示例](#示例)
  - [配置项](#配置项)
- [常见问题](#常见问题)
  - [示例](#示例-1)
- [许可证](#许可证)
```

不传文件名或文件名为 `-` 时从标准输入读取：

```bash
cat docs/example.md | python -m md_toc -m 2
```

### 写回文件

1. 在文档中放一对标记（各自独占一行，通常放在 `## 目录` 下面）：

   ```markdown
   <!-- toc -->
   <!-- /toc -->
   ```

2. 运行 `-i`（`--in-place`）：

   ```bash
   python -m md_toc -i docs/example.md -m 2
   ```

标记之间的内容会被替换成最新目录，标记之外的内容保持不变：

```markdown
<!-- toc -->
- [快速开始](#快速开始)
  - [环境要求](#环境要求)
  - [第一次运行](#第一次运行)
- [进阶用法](#进阶用法)
  - [示例](#示例)
  - [配置项](#配置项)
- [常见问题](#常见问题)
  - [示例](#示例-1)
- [许可证](#许可证)
<!-- /toc -->
```

### 检查目录是否最新

```bash
python -m md_toc --check README.md -m 2
```

`--check` 不会修改文件：目录是最新时退出码为 `0`；过期时退出码为 `1`，并在标准错误中给出提示；文件无法读取或缺少标记时退出码为 `2`。

### 命令行选项

| 选项 | 说明 |
| --- | --- |
| `FILE ...` | 要处理的 Markdown 文件；省略或写 `-` 时从标准输入读取 |
| `-m, --min-level N` | 纳入目录的最小标题级别，默认 `1` |
| `-M, --max-level N` | 纳入目录的最大标题级别，默认 `3` |
| `--indent N` | 每级缩进的空格数，默认 `2` |
| `-i, --in-place` | 把目录写回单个文件（需要标记） |
| `--check` | 检查单个文件的目录是否为最新（需要标记） |
| `--version` | 显示版本号 |
| `-h, --help` | 显示帮助信息 |

`--in-place` 与 `--check` 互斥，并且都只能用于单个文件。

## 在 CI 中使用

仓库自带的 [`.github/workflows/ci.yml`](.github/workflows/ci.yml) 会在多个 Python 版本上运行测试并检查目录。在你自己的项目里，可以在测试步骤后面加一行：

```yaml
- name: Check Markdown TOC
  run: python -m md_toc --check README.md -m 2
```

## 作为库使用

```python
from md_toc import extract_headings, render_toc, update_toc

markdown = "# 标题\n\n## 小节\n"
headings = extract_headings(markdown, min_level=1, max_level=3)
toc = render_toc(headings)  # "- [标题](#标题)\n  - [小节](#小节)"
updated = update_toc("<!-- toc -->\n<!-- /toc -->\n## 小节\n", toc)
```

常用 API：`slugify`、`extract_headings`、`render_toc`、`update_toc`、`Heading`、`TocError`。

## 标题与锚点规则

- 只识别 ATX 标题（行首 1~6 个 `#`，后面必须有空格或行尾，如 `## 标题`、`## 标题 ##`），不识别 Setext 标题（下划线形式）；`#标签`、引用块、列表以及缩进四格的代码中的 `#` 都不会被当作标题。
- 围栏代码块（至少三个 `` ` `` 或 `~`）中的内容会被忽略；闭合围栏必须与开始围栏同种字符且长度不少于开始围栏。
- 锚点生成规则与 GitHub 保持一致：
  - 转为小写，去掉字母、数字（包括中文）、下划线、连字符和空格以外的字符；
  - 每个空格替换为一个 `-`（连续空格不会合并）；
  - 同名标题按出现顺序追加 `-1`、`-2`……
  - 即使某个标题因 `--min-level` / `--max-level` 未进入目录，它仍然参与锚点去重，因此生成的链接与 GitHub 页面上的锚点一致。
- 目录文字是去掉行内 Markdown 标记后的纯文本，其中的 `[` 和 `]` 会被转义。
- 目录项为 `- [文字](#锚点)` 形式，缩进以实际纳入目录的最小标题级别为基准。
- 标记必须独占一行，代码块中出现的标记会被忽略；只替换第一对标记之间的内容。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 成功 |
| `1` | `--check` 发现目录不是最新 |
| `2` | 参数错误、文件无法读取或写入、缺少标记等 |

## 开发

克隆仓库后运行测试（同样不需要安装第三方依赖）：

```bash
python -m unittest discover -s tests -v
python -m md_toc --check README.md -m 2
python -m md_toc --check docs/example.md -m 2
```

### 项目结构

```text
md-toc/
├── .github/workflows/ci.yml   # GitHub Actions：多版本 Python 测试 + 目录检查
├── docs/example.md            # 示例文档
├── md_toc/
│   ├── __init__.py            # 包入口与公开 API
│   ├── __main__.py            # 支持 python -m md_toc
│   ├── cli.py                 # 命令行解析与文件读写
│   └── core.py                # 标题解析、锚点生成、目录渲染与写回
├── tests/
│   ├── test_cli.py
│   └── test_core.py
├── .gitignore
├── LICENSE
├── pyproject.toml
└── README.md
```

## 贡献

欢迎提交 Issue 和 Pull Request：先 Fork 本仓库并从 `main` 创建分支，确保 `python -m unittest discover -s tests` 与上面的目录检查都通过，再发起 PR。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
