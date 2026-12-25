"""命令行入口：``python -m md_toc``。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence, TextIO, Tuple

from . import __version__
from .core import TOC_END, TOC_START, TocError, extract_headings, render_toc, update_toc

_EXIT_OK = 0
_EXIT_STALE = 1
_EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="md-toc",
        description="为 Markdown 生成 GitHub 风格的目录（TOC），零依赖、纯标准库实现。",
    )
    parser.add_argument(
        "files",
        nargs="*",
        metavar="FILE",
        help="Markdown 文件；省略或使用 - 时从标准输入读取",
    )
    parser.add_argument(
        "-m",
        "--min-level",
        type=int,
        default=1,
        metavar="N",
        help="纳入目录的最小标题级别（默认：1）",
    )
    parser.add_argument(
        "-M",
        "--max-level",
        type=int,
        default=3,
        metavar="N",
        help="纳入目录的最大标题级别（默认：3）",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        metavar="N",
        help="每级缩进的空格数（默认：2）",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "-i",
        "--in-place",
        action="store_true",
        help="将目录写回单个文件（位于 {} 与 {} 标记之间）".format(TOC_START, TOC_END),
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="只检查单个文件的目录是否为最新；过期时以状态码 1 退出",
    )
    parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    return parser


def _read_stdin() -> str:
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is not None:
        return buffer.read().decode("utf-8-sig")
    return sys.stdin.read()


def _read_file(path: Path) -> Tuple[str, bool]:
    """读取文件，返回 (文本, 是否带 UTF-8 BOM)。"""
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    return text, has_bom


def _write_file(path: Path, text: str, has_bom: bool) -> None:
    data = text.encode("utf-8")
    if has_bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)


def _write_stdout(stream: TextIO, text: str) -> None:
    try:
        stream.write(text)
    except UnicodeEncodeError:
        # Windows 下输出被重定向到非 UTF-8 编码时，退回写入 UTF-8 字节
        stream.flush()
        buffer = getattr(stream, "buffer", None)
        if buffer is None:
            raise
        buffer.write(text.encode("utf-8"))
        buffer.flush()


def _process_file(args: argparse.Namespace, name: str) -> int:
    is_stdin = name == "-"
    try:
        if is_stdin:
            text, has_bom = _read_stdin(), False
        else:
            text, has_bom = _read_file(Path(name))
    except (OSError, UnicodeDecodeError) as exc:
        print("md-toc: 无法读取 {}：{}".format(name, exc), file=sys.stderr)
        return _EXIT_ERROR

    headings = extract_headings(text, args.min_level, args.max_level)
    toc = render_toc(headings, indent=args.indent)

    if args.in_place or args.check:
        try:
            updated = update_toc(text, toc)
        except TocError as exc:
            print(
                "md-toc: {}：{}（请先添加 {} 与 {} 标记）".format(name, exc, TOC_START, TOC_END),
                file=sys.stderr,
            )
            return _EXIT_ERROR

        if args.check:
            if updated != text:
                print(
                    "md-toc: {}：目录已过期，请运行 `md-toc -i {}` 更新".format(name, name),
                    file=sys.stderr,
                )
                return _EXIT_STALE
            return _EXIT_OK

        if updated != text:
            try:
                _write_file(Path(name), updated, has_bom)
            except OSError as exc:
                print("md-toc: 无法写入 {}：{}".format(name, exc), file=sys.stderr)
                return _EXIT_ERROR
        return _EXIT_OK

    _write_stdout(sys.stdout, toc + ("\n" if toc else ""))
    return _EXIT_OK


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.indent < 1:
        parser.error("--indent 必须 >= 1")
    if not (1 <= args.min_level <= args.max_level <= 6):
        parser.error("标题级别需满足 1 <= --min-level <= --max-level <= 6")

    files: List[str] = list(args.files) or ["-"]
    if (args.in_place or args.check) and (len(files) != 1 or files[0] == "-"):
        parser.error("--in-place 与 --check 只能用于单个文件")

    exit_code = _EXIT_OK
    for name in files:
        code = _process_file(args, name)
        if code != _EXIT_OK:
            exit_code = code
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
