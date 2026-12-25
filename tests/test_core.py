"""md_toc.core 的单元测试（仅使用标准库 unittest）。"""

import unittest

from md_toc import (
    TOC_END,
    TOC_START,
    Heading,
    TocError,
    extract_headings,
    render_toc,
    slugify,
    update_toc,
)


class SlugifyTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_punctuation_removed(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")
        self.assertEqual(slugify("C++ 入门指南"), "c-入门指南")
        self.assertEqual(slugify("v1.2.3 发布说明"), "v123-发布说明")

    def test_spaces_are_not_collapsed(self):
        self.assertEqual(slugify("  Spaces   Everywhere "), "spaces---everywhere")

    def test_keeps_underscore_and_hyphen(self):
        self.assertEqual(slugify("snake_case and kebab-case"), "snake_case-and-kebab-case")

    def test_chinese(self):
        self.assertEqual(slugify("安装与使用"), "安装与使用")


class ExtractHeadingsTests(unittest.TestCase):
    def test_levels_and_closing_hashes(self):
        md = "\n".join(
            [
                "# 标题",
                "## 小节一",
                "### 子节",
                "## 小节二 ##",
                "###### 六级标题",
            ]
        )
        headings = extract_headings(md, min_level=1, max_level=6)
        self.assertEqual(
            [(h.level, h.text) for h in headings],
            [(1, "标题"), (2, "小节一"), (3, "子节"), (2, "小节二"), (6, "六级标题")],
        )

    def test_not_headings(self):
        md = "\n".join(
            [
                "#没有空格的井号",
                "    # 缩进四格是代码块",
                "> ## 引用块里的标题",
                "- ## 列表里的标题",
                "####### 七个井号",
                "",
            ]
        )
        self.assertEqual(extract_headings(md, 1, 6), [])

    def test_empty_heading(self):
        headings = extract_headings("##\n", 1, 6)
        self.assertEqual(len(headings), 1)
        self.assertEqual(headings[0].level, 2)
        self.assertEqual(headings[0].text, "")

    def test_fenced_code_blocks_are_ignored(self):
        md = "\n".join(
            [
                "# 真实标题",
                "```python",
                "# 代码里的注释",
                "## 也不是标题",
                "```",
                "~~~md",
                "## 波浪线围栏里的标题",
                "~~~",
                "````",
                "# 四个反引号围栏里的标题",
                "```",
                "## 仍然是代码块",
                "````",
                "## 结尾",
            ]
        )
        texts = [h.text for h in extract_headings(md, 1, 6)]
        self.assertEqual(texts, ["真实标题", "结尾"])

    def test_triple_backticks_inline_code_is_not_a_fence(self):
        md = "```foo```\n# 仍然可见\n"
        self.assertEqual([h.text for h in extract_headings(md, 1, 6)], ["仍然可见"])

    def test_unclosed_fence_hides_rest_of_document(self):
        md = "# 之前\n```\n# 围栏内\n"
        self.assertEqual([h.text for h in extract_headings(md, 1, 6)], ["之前"])

    def test_inline_markdown_is_stripped(self):
        md = "\n".join(
            [
                "## **粗体** 与 *斜体*",
                "## 使用 `md-toc` 命令",
                "## [链接](https://example.com) 和 ![图片](a.png)",
                "## <span>HTML</span> 标签",
                "## __init__ 方法",
                "## snake_case 命名",
                "## 转义 \\*星号\\*",
                "## 引用[链接][ref]",
                "## 自动链接 <https://example.com>",
            ]
        )
        headings = extract_headings(md, 1, 6)
        self.assertEqual(
            [(h.text, h.slug) for h in headings],
            [
                ("粗体 与 斜体", "粗体-与-斜体"),
                ("使用 md-toc 命令", "使用-md-toc-命令"),
                ("链接 和 图片", "链接-和-图片"),
                ("HTML 标签", "html-标签"),
                ("init 方法", "init-方法"),
                ("snake_case 命名", "snake_case-命名"),
                ("转义 星号", "转义-星号"),
                ("引用链接", "引用链接"),
                ("自动链接 https://example.com", "自动链接-httpsexamplecom"),
            ],
        )

    def test_duplicate_slugs_are_numbered(self):
        md = "# Usage\n## Usage\n### Usage\n## 安装\n## 安装\n"
        headings = extract_headings(md, 1, 6)
        self.assertEqual(
            [h.slug for h in headings],
            ["usage", "usage-1", "usage-2", "安装", "安装-1"],
        )

    def test_level_filtering_happens_after_slug_dedup(self):
        md = "# Usage\n## Usage\n### Usage\n"
        headings = extract_headings(md, min_level=2, max_level=3)
        self.assertEqual([(h.level, h.slug) for h in headings], [(2, "usage-1"), (3, "usage-2")])

    def test_default_max_level_is_three(self):
        md = "# 1\n## 2\n### 3\n#### 4\n##### 5\n###### 6\n"
        self.assertEqual([h.text for h in extract_headings(md)], ["1", "2", "3"])

    def test_invalid_levels(self):
        with self.assertRaises(ValueError):
            extract_headings("# a", min_level=3, max_level=2)
        with self.assertRaises(ValueError):
            extract_headings("# a", min_level=0, max_level=3)
        with self.assertRaises(ValueError):
            extract_headings("# a", min_level=1, max_level=7)


class RenderTocTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(render_toc([]), "")

    def test_nesting(self):
        headings = [
            Heading(1, "一", "一"),
            Heading(2, "二", "二"),
            Heading(3, "三", "三"),
            Heading(2, "四", "四"),
        ]
        expected = "\n".join(
            [
                "- [一](#一)",
                "  - [二](#二)",
                "    - [三](#三)",
                "  - [四](#四)",
            ]
        )
        self.assertEqual(render_toc(headings), expected)

    def test_indent_relative_to_minimum_level(self):
        headings = [Heading(2, "二", "二"), Heading(4, "四", "四")]
        self.assertEqual(render_toc(headings), "- [二](#二)\n    - [四](#四)")

    def test_custom_indent(self):
        headings = [Heading(2, "二", "二"), Heading(3, "三", "三")]
        self.assertEqual(render_toc(headings, indent=4), "- [二](#二)\n    - [三](#三)")

    def test_invalid_indent(self):
        with self.assertRaises(ValueError):
            render_toc([Heading(1, "a", "a")], indent=0)

    def test_brackets_in_label_are_escaped(self):
        md = "## 数组 \\[0\\]\n"
        toc = render_toc(extract_headings(md))
        self.assertEqual(toc, "- [数组 \\[0\\]](#数组-0)")

    def test_duplicate_slugs_in_toc(self):
        md = "## 安装\n## 安装\n"
        toc = render_toc(extract_headings(md))
        self.assertEqual(toc, "- [安装](#安装)\n- [安装](#安装-1)")


class UpdateTocTests(unittest.TestCase):
    def test_replaces_content_between_markers(self):
        md = "intro\n<!-- toc -->\nold\n<!-- /toc -->\noutro\n"
        updated = update_toc(md, "- [A](#a)\n- [B](#b)")
        self.assertEqual(
            updated,
            "intro\n<!-- toc -->\n- [A](#a)\n- [B](#b)\n<!-- /toc -->\noutro\n",
        )

    def test_empty_toc_removes_old_content(self):
        md = "<!-- toc -->\n- [旧](#旧)\n<!-- /toc -->\n"
        self.assertEqual(update_toc(md, ""), "<!-- toc -->\n<!-- /toc -->\n")

    def test_markers_without_trailing_newline(self):
        md = "<!-- toc -->\nold\n<!-- /toc -->"
        self.assertEqual(update_toc(md, "x"), "<!-- toc -->\nx\n<!-- /toc -->")

    def test_crlf_is_preserved(self):
        md = "a\r\n<!-- toc -->\r\nold\r\n<!-- /toc -->\r\nb\r\n"
        updated = update_toc(md, "x\ny")
        self.assertEqual(updated, "a\r\n<!-- toc -->\r\nx\r\ny\r\n<!-- /toc -->\r\nb\r\n")

    def test_whitespace_around_markers_is_tolerated(self):
        md = "  <!-- toc -->  \nold\n\t<!-- /toc -->\t\n"
        updated = update_toc(md, "x")
        self.assertEqual(updated, "  <!-- toc -->  \nx\n\t<!-- /toc -->\t\n")

    def test_only_first_marker_pair_is_replaced(self):
        md = "<!-- toc -->\n1\n<!-- /toc -->\nmid\n<!-- toc -->\n2\n<!-- /toc -->\n"
        updated = update_toc(md, "new")
        self.assertEqual(
            updated,
            "<!-- toc -->\nnew\n<!-- /toc -->\nmid\n<!-- toc -->\n2\n<!-- /toc -->\n",
        )

    def test_custom_markers(self):
        md = "<!-- TOC -->\nold\n<!-- /TOC -->\n"
        self.assertEqual(
            update_toc(md, "x", start="<!-- TOC -->", end="<!-- /TOC -->"),
            "<!-- TOC -->\nx\n<!-- /TOC -->\n",
        )

    def test_markers_inside_code_fences_are_ignored(self):
        md = (
            "```markdown\n"
            "<!-- toc -->\n"
            "示例里的旧内容\n"
            "<!-- /toc -->\n"
            "```\n"
            "<!-- toc -->\n"
            "真实旧目录\n"
            "<!-- /toc -->\n"
        )
        updated = update_toc(md, "x")
        self.assertEqual(
            updated,
            "```markdown\n<!-- toc -->\n示例里的旧内容\n<!-- /toc -->\n```\n"
            "<!-- toc -->\nx\n<!-- /toc -->\n",
        )

    def test_markers_only_inside_code_fence_raise(self):
        md = "~~~\n<!-- toc -->\n<!-- /toc -->\n~~~\n"
        with self.assertRaises(TocError):
            update_toc(md, "x")

    def test_missing_markers_raise(self):
        with self.assertRaises(TocError):
            update_toc("no markers here\n", "x")
        with self.assertRaises(TocError):
            update_toc("<!-- toc -->\nonly start\n", "x")
        with self.assertRaises(TocError):
            update_toc("<!-- /toc -->\nonly end\n", "x")
        with self.assertRaises(TocError):
            update_toc("<!-- /toc -->\n<!-- toc -->\n", "x")

    def test_idempotent(self):
        md = "# 标题\n<!-- toc -->\n<!-- /toc -->\n## 小节\n"
        toc = render_toc(extract_headings(md))
        once = update_toc(md, toc)
        self.assertEqual(update_toc(once, toc), once)

    def test_constants(self):
        self.assertEqual(TOC_START, "<!-- toc -->")
        self.assertEqual(TOC_END, "<!-- /toc -->")


class EndToEndTests(unittest.TestCase):
    def test_readme_style_document(self):
        md = (
            "# 项目\n"
            "\n"
            "简介\n"
            "\n"
            "<!-- toc -->\n"
            "过期的目录\n"
            "<!-- /toc -->\n"
            "\n"
            "## 功能\n"
            "### 特性 A\n"
            "## 安装\n"
            "```bash\n"
            "## 注释不是标题\n"
            "```\n"
            "## 安装\n"
            "## 许可证\n"
        )
        toc = render_toc(extract_headings(md, min_level=2, max_level=3))
        self.assertEqual(
            toc,
            "\n".join(
                [
                    "- [功能](#功能)",
                    "  - [特性 A](#特性-a)",
                    "- [安装](#安装)",
                    "- [安装](#安装-1)",
                    "- [许可证](#许可证)",
                ]
            ),
        )
        updated = update_toc(md, toc)
        self.assertIn("<!-- toc -->\n" + toc + "\n<!-- /toc -->", updated)
        # 再次生成应保持稳定
        toc2 = render_toc(extract_headings(updated, min_level=2, max_level=3))
        self.assertEqual(toc2, toc)
        self.assertEqual(update_toc(updated, toc2), updated)


if __name__ == "__main__":
    unittest.main()
