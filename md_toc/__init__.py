"""md-toc：为 Markdown 生成 GitHub 风格目录（TOC）的零依赖命令行工具。"""

from __future__ import annotations

from .core import (
    TOC_END,
    TOC_START,
    Heading,
    TocError,
    extract_headings,
    render_toc,
    slugify,
    update_toc,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Heading",
    "TocError",
    "TOC_START",
    "TOC_END",
    "slugify",
    "extract_headings",
    "render_toc",
    "update_toc",
]
