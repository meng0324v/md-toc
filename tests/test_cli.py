"""md_toc.cli 的单元测试（仅使用标准库 unittest）。"""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

from md_toc import __version__
from md_toc.cli import main

SAMPLE = "# 标题\n\n## 小节一\n\n### 子节\n\n## 小节二\n"


def run_cli(argv, stdin_text=None):
    """运行 CLI，返回 (退出码, 标准输出, 标准错误)。"""
    stdout, stderr = io.StringIO(), io.StringIO()
    wrapper = None
    if stdin_text is not None:
        # 新行用 \n 保留，避免平台差异影响断言
        wrapper = io.TextIOWrapper(io.BytesIO(stdin_text.encode("utf-8")), encoding="utf-8", newline="")
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            if wrapper is not None:
                with mock.patch.object(sys, "stdin", wrapper):
                    code = main(argv)
            else:
                code = main(argv)
    finally:
        if wrapper is not None:
            wrapper.detach()
    return code, stdout.getvalue(), stderr.getvalue()


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmpdir = self._tmp.name

    def write(self, name, content, encoding="utf-8"):
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding=encoding, newline="") as fh:
            fh.write(content)
        return path

    def read_bytes(self, path):
        with open(path, "rb") as fh:
            return fh.read()

    def read_text(self, path):
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            return fh.read()


class StdoutModeTests(CliTestCase):
    def test_reads_from_stdin_when_no_files(self):
        code, out, err = run_cli([], stdin_text=SAMPLE)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "- [标题](#标题)\n  - [小节一](#小节一)\n    - [子节](#子节)\n  - [小节二](#小节二)\n",
        )

    def test_dash_means_stdin(self):
        code, out, _ = run_cli(["-"], stdin_text="## 甲\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "- [甲](#甲)\n")

    def test_file_to_stdout_does_not_modify_file(self):
        path = self.write("doc.md", SAMPLE)
        before = self.read_bytes(path)
        code, out, err = run_cli([path])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertTrue(out.startswith("- [标题](#标题)\n"))
        self.assertEqual(self.read_bytes(path), before)

    def test_multiple_files_are_concatenated(self):
        a = self.write("a.md", "# A\n")
        b = self.write("b.md", "## B\n")
        code, out, _ = run_cli([a, b])
        self.assertEqual(code, 0)
        self.assertEqual(out, "- [A](#a)\n- [B](#b)\n")

    def test_no_headings_produces_empty_output(self):
        code, out, _ = run_cli([], stdin_text="只有正文\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_level_options(self):
        code, out, _ = run_cli(["-m", "2", "-M", "2", "--indent", "4"], stdin_text=SAMPLE)
        self.assertEqual(code, 0)
        self.assertEqual(out, "- [小节一](#小节一)\n- [小节二](#小节二)\n")

    def test_missing_file_returns_error(self):
        code, _, err = run_cli([os.path.join(self.tmpdir, "missing.md")])
        self.assertEqual(code, 2)
        self.assertIn("无法读取", err)

    def test_invalid_utf8_returns_error(self):
        path = os.path.join(self.tmpdir, "bad.md")
        with open(path, "wb") as fh:
            fh.write(b"\xff\xfe\x00bad")
        code, _, err = run_cli([path])
        self.assertEqual(code, 2)
        self.assertIn("无法读取", err)


class InPlaceModeTests(CliTestCase):
    def test_updates_file_between_markers(self):
        path = self.write(
            "doc.md",
            "# 标题\n\n<!-- toc -->\n旧目录\n<!-- /toc -->\n\n## 小节一\n### 子节\n## 小节二\n",
        )
        code, out, err = run_cli(["-i", path])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        self.assertEqual(
            self.read_text(path),
            "# 标题\n\n<!-- toc -->\n"
            "- [标题](#标题)\n  - [小节一](#小节一)\n    - [子节](#子节)\n  - [小节二](#小节二)\n"
            "<!-- /toc -->\n\n## 小节一\n### 子节\n## 小节二\n",
        )

    def test_in_place_is_idempotent(self):
        path = self.write("doc.md", "<!-- toc -->\n<!-- /toc -->\n## 甲\n## 乙\n")
        self.assertEqual(run_cli(["-i", path])[0], 0)
        first = self.read_bytes(path)
        self.assertEqual(run_cli(["--in-place", path])[0], 0)
        self.assertEqual(self.read_bytes(path), first)

    def test_preserves_bom_and_crlf(self):
        content = "\ufeff# 标题\r\n<!-- toc -->\r\nold\r\n<!-- /toc -->\r\n## 小节\r\n"
        path = os.path.join(self.tmpdir, "crlf.md")
        with open(path, "wb") as fh:
            fh.write(content.encode("utf-8"))
        code, _, _ = run_cli(["-i", path])
        self.assertEqual(code, 0)
        raw = self.read_bytes(path)
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn("<!-- toc -->\r\n- [标题](#标题)\r\n  - [小节](#小节)\r\n<!-- /toc -->\r\n".encode("utf-8"), raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))

    def test_also_works_without_bom(self):
        path = self.write("doc.md", "<!-- toc -->\n<!-- /toc -->\n## 甲\n")
        self.assertEqual(run_cli(["-i", path])[0], 0)
        raw = self.read_bytes(path)
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.decode("utf-8"), "<!-- toc -->\n- [甲](#甲)\n<!-- /toc -->\n## 甲\n")

    def test_missing_markers_returns_error(self):
        path = self.write("doc.md", "# 标题\n")
        code, _, err = run_cli(["-i", path])
        self.assertEqual(code, 2)
        self.assertIn("未找到开始标记", err)
        self.assertEqual(self.read_text(path), "# 标题\n")

    def test_missing_end_marker_returns_error(self):
        path = self.write("doc.md", "<!-- toc -->\n旧\n")
        code, _, err = run_cli(["-i", path])
        self.assertEqual(code, 2)
        self.assertIn("未找到结束标记", err)
        self.assertEqual(self.read_text(path), "<!-- toc -->\n旧\n")

    def test_requires_exactly_one_file(self):
        a = self.write("a.md", "<!-- toc -->\n<!-- /toc -->\n")
        b = self.write("b.md", "<!-- toc -->\n<!-- /toc -->\n")
        for argv in (["-i"], ["-i", a, b]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit) as ctx:
                run_cli(argv, stdin_text="<!-- toc -->\n<!-- /toc -->\n")
            self.assertEqual(ctx.exception.code, 2)


class CheckModeTests(CliTestCase):
    def test_stale_toc_returns_one(self):
        path = self.write("doc.md", "<!-- toc -->\n旧目录\n<!-- /toc -->\n## 甲\n")
        before = self.read_bytes(path)
        code, out, err = run_cli(["--check", path])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("目录已过期", err)
        self.assertEqual(self.read_bytes(path), before)  # 不修改文件

    def test_up_to_date_toc_returns_zero(self):
        path = self.write("doc.md", "<!-- toc -->\n- [甲](#甲)\n<!-- /toc -->\n## 甲\n")
        code, out, err = run_cli(["--check", path])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_update_then_check(self):
        path = self.write("doc.md", "<!-- toc -->\n<!-- /toc -->\n## 甲\n### 乙\n")
        self.assertEqual(run_cli(["--check", path])[0], 1)
        self.assertEqual(run_cli(["-i", path])[0], 0)
        self.assertEqual(run_cli(["--check", path])[0], 0)

    def test_missing_markers_returns_error(self):
        path = self.write("doc.md", "## 甲\n")
        code, _, err = run_cli(["--check", path])
        self.assertEqual(code, 2)
        self.assertIn("未找到开始标记", err)

    def test_requires_exactly_one_file(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli(["--check"], stdin_text="<!-- toc -->\n<!-- /toc -->\n")
        self.assertEqual(ctx.exception.code, 2)


class ArgumentTests(CliTestCase):
    def test_version(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), "md-toc {}".format(__version__))

    def test_in_place_and_check_are_mutually_exclusive(self):
        path = self.write("doc.md", "<!-- toc -->\n<!-- /toc -->\n")
        with self.assertRaises(SystemExit) as ctx:
            run_cli(["-i", "--check", path])
        self.assertEqual(ctx.exception.code, 2)

    def test_invalid_levels_are_rejected(self):
        for argv in (["-m", "0"], ["-M", "7"], ["-m", "3", "-M", "2"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit) as ctx:
                run_cli(argv, stdin_text="# a\n")
            self.assertEqual(ctx.exception.code, 2)

    def test_invalid_indent_is_rejected(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli(["--indent", "0"], stdin_text="# a\n")
        self.assertEqual(ctx.exception.code, 2)

    def test_continues_with_remaining_files_after_error(self):
        missing = os.path.join(self.tmpdir, "missing.md")
        ok = self.write("ok.md", "# OK\n")
        code, out, err = run_cli([missing, ok])
        self.assertEqual(code, 2)
        self.assertEqual(out, "- [OK](#ok)\n")
        self.assertIn("无法读取", err)


if __name__ == "__main__":
    unittest.main()
