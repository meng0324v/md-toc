"""md-toc 核心逻辑：解析标题、生成 GitHub 风格锚点与目录。

本模块只依赖 Python 标准库，既可以作为命令行工具的底层实现，
也可以直接作为库调用::

    from md_toc import extract_headings, render_toc

    print(render_toc(extract_headings("# 标题\\n## 小节")))
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Pattern, Tuple

__all__ = [
    "Heading",
    "TocError",
    "TOC_START",
    "TOC_END",
    "slugify",
    "extract_headings",
    "render_toc",
    "update_toc",
]

#: 写回模式（``--in-place`` / ``--check``）使用的开始标记
TOC_START = "<!-- toc -->"
#: 写回模式（``--in-place`` / ``--check``）使用的结束标记
TOC_END = "<!-- /toc -->"

# 围栏代码块的开头：最多 3 个空格缩进，3 个以上 ` 或 ~
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
# ATX 标题：最多 3 个空格缩进，1~6 个 #，后面必须是空白或行尾
_ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
# 标题末尾可选的闭合 #（例如 "## 标题 ##"）
_CLOSING_HASHES_RE = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")

# 行内 Markdown 处理
_AUTOLINK_RE = re.compile(r"<((?:https?|mailto):[^>\s]+)>")
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_INLINE_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_REF_LINK_RE = re.compile(r"\[([^\]]*)\]\[[^\]]*\]")
_TAG_RE = re.compile(r"<[^>]+>")
_ESCAPE_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!~])")
_UNDERSCORE_EMPHASIS_RE = re.compile(r"(?<!\w)_+|_+(?!\w)")
_STRIKE_RE = re.compile(r"~~")
_BRACKET_RE = re.compile(r"([\[\]])")


class TocError(ValueError):
    """写回目录时无法定位标记等错误。"""


@dataclass(frozen=True)
class Heading:
    """一个 Markdown 标题。"""

    level: int  #: 标题级别，1~6
    text: str  #: 去掉行内 Markdown 标记后的标题文本
    slug: str  #: GitHub 风格锚点（不含 ``#``）


def slugify(text: str) -> str:
    """把标题文本转换为 GitHub 风格锚点（不含 ``#``）。

    规则与 GitHub 基本一致：转小写，去掉字母、数字、下划线、连字符、
    空格以外的字符，空格替换为 ``-``（不合并连续空格）。
    """
    text = text.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE)
    return text.replace(" ", "-")


def strip_inline_markdown(text: str) -> str:
    """去掉标题中的常见行内 Markdown 标记，得到纯文本。"""
    text = _AUTOLINK_RE.sub(r"\1", text)
    text = _IMAGE_RE.sub(r"\1", text)
    text = _INLINE_LINK_RE.sub(r"\1", text)
    text = _REF_LINK_RE.sub(r"\1", text)
    text = _TAG_RE.sub("", text)
    text = _ESCAPE_RE.sub(r"\1", text)
    text = _STRIKE_RE.sub("", text)
    text = text.replace("`", "").replace("*", "")
    text = _UNDERSCORE_EMPHASIS_RE.sub("", text)
    return text.strip()


def _closing_fence_re(fence_marker: str) -> Pattern[str]:
    """返回匹配闭合围栏的正则：同种字符、长度不少于开始围栏、其后只有空白。"""
    return re.compile(
        r"^ {0,3}" + re.escape(fence_marker[0]) + "{" + str(len(fence_marker)) + r",}[ \t]*$"
    )


def _open_fence(line: str) -> Optional[Pattern[str]]:
    """若 ``line`` 是围栏代码块的开始行，返回对应的闭合围栏正则，否则返回 None。"""
    match = _FENCE_RE.match(line)
    if match is None:
        return None
    marker, info = match.group(1), match.group(2)
    # CommonMark：反引号围栏的 info string 不能包含反引号
    if marker[0] == "`" and "`" in info:
        return None
    return _closing_fence_re(marker)


def _iter_headings(markdown: str) -> List[Heading]:
    """解析文档中的全部 ATX 标题，并按 GitHub 规则计算去重后的锚点。"""
    headings: List[Heading] = []
    seen: Dict[str, int] = {}
    fence_re: Optional[Pattern[str]] = None

    for line in markdown.splitlines():
        if fence_re is not None:
            # 处于围栏代码块内：只关心闭合围栏
            if fence_re.match(line):
                fence_re = None
            continue

        fence_re = _open_fence(line)
        if fence_re is not None:
            continue

        match = _ATX_RE.match(line)
        if match is None:
            continue

        level = len(match.group(1))
        content = _CLOSING_HASHES_RE.sub("", (match.group(2) or "").strip()).strip()
        text = strip_inline_markdown(content)
        base = slugify(text)
        count = seen.get(base, 0)
        seen[base] = count + 1
        slug = base if count == 0 else "{}-{}".format(base, count)
        headings.append(Heading(level=level, text=text, slug=slug))

    return headings


def extract_headings(markdown: str, min_level: int = 1, max_level: int = 3) -> List[Heading]:
    """提取级别在 ``[min_level, max_level]`` 内的标题。

    锚点去重基于文档中的全部标题计算（与 GitHub 页面上的锚点一致），
    然后才按级别过滤，因此被过滤掉的标题仍会影响同名标题的锚点编号。
    """
    if not (1 <= min_level <= max_level <= 6):
        raise ValueError("标题级别需满足 1 <= min_level <= max_level <= 6")
    return [h for h in _iter_headings(markdown) if min_level <= h.level <= max_level]


def render_toc(headings: Iterable[Heading], indent: int = 2) -> str:
    """把标题列表渲染为 Markdown 无序列表形式的目录。

    缩进以列表中实际出现的最小标题级别为基准，每深一级多缩进
    ``indent`` 个空格。没有标题时返回空字符串。
    """
    if indent < 1:
        raise ValueError("indent 必须 >= 1")
    items = list(headings)
    if not items:
        return ""
    base_level = min(h.level for h in items)
    lines = []
    for h in items:
        pad = " " * (indent * (h.level - base_level))
        label = _BRACKET_RE.sub(r"\\\1", h.text)
        lines.append("{}- [{}](#{})".format(pad, label, h.slug))
    return "\n".join(lines)


def update_toc(
    markdown: str,
    toc: str,
    start: str = TOC_START,
    end: str = TOC_END,
) -> str:
    """用 ``toc`` 替换 ``markdown`` 中 ``start`` 与 ``end`` 标记之间的内容。

    标记必须独占一行；围栏代码块内出现的同名行会被忽略。函数保留标记本身、
    文件原有的换行风格（LF / CRLF）以及标记之外的全部内容。只替换第一对
    标记之间的内容，找不到标记时抛出 :class:`TocError`。
    """
    lines = markdown.splitlines(keepends=True)
    start_index: Optional[int] = None
    end_index: Optional[int] = None
    fence_re: Optional[Pattern[str]] = None

    for i, line in enumerate(lines):
        bare = line.rstrip("\r\n")
        if fence_re is not None:
            if fence_re.match(bare):
                fence_re = None
            continue

        fence_re = _open_fence(bare)
        if fence_re is not None:
            continue

        stripped = bare.strip()
        if start_index is None:
            if stripped == start:
                start_index = i
        elif stripped == end:
            end_index = i
            break

    if start_index is None:
        raise TocError("未找到开始标记 {!r}".format(start))
    if end_index is None:
        raise TocError("未找到结束标记 {!r}".format(end))

    eol = "\r\n" if lines[start_index].endswith("\r\n") else "\n"
    block = ""
    if toc:
        block = eol.join(toc.split("\n")) + eol

    new_lines = lines[: start_index + 1] + ([block] if block else []) + lines[end_index:]
    return "".join(new_lines)
