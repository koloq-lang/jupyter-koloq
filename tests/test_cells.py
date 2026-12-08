# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""How a cell is cut into koloq-repl's entries (koloq_kernel.cells), without a kernel."""

import unittest

from koloq_kernel.cells import is_complete, split


def entries(code):
    return [(e.line, e.text) for e in split(code)]


class Split(unittest.TestCase):
    def test_one_line_entries(self):
        self.assertEqual(entries("var y = 2\ny * 10"), [(1, "var y = 2"), (2, "y * 10")])

    def test_an_entry_while_its_brackets_are_open(self):
        self.assertEqual(entries("fn f(a : int32) -> int32 {\n    return a * 2\n}\nf(41)"),
                         [(1, "fn f(a : int32) -> int32 {\n    return a * 2\n}"), (4, "f(41)")])

    def test_brackets_in_strings_chars_and_comments_do_not_count(self):
        self.assertEqual(entries('io.println("a {b (")\nvar c = \'{\' // {\n3'),
                         [(1, 'io.println("a {b (")'), (2, "var c = '{' // {"), (3, "3")])

    def test_a_raw_string_has_no_escape(self):
        self.assertEqual(entries('var s = r"\\d{"\ns'), [(1, 'var s = r"\\d{"'), (2, "s")])

    def test_blank_and_comment_lines_between_entries_are_dropped(self):
        self.assertEqual(entries("// a comment\n\nx\n\n// another\n"), [(3, "x")])

    def test_a_doc_comment_goes_with_its_declaration(self):
        self.assertEqual(entries("/#\n Doc.\n#/\nfn g() {\n}\ng()"),
                         [(1, "/#\n Doc.\n#/\nfn g() {\n}"), (6, "g()")])

    def test_a_block_comment_keeps_the_entry_open(self):
        self.assertEqual(entries("/* a {\n b */\nx"), [(1, "/* a {\n b */\nx")])

    def test_else_catch_finally_go_on_with_the_entry(self):
        code = "if x > 1 {\n    a()\n}\nelse {\n    b()\n}\ntry {\n    c()\n}\ncatch (e : Exception) {\n}\nfinally {\n}"
        self.assertEqual([line for line, _ in entries(code)], [1, 7])

    def test_a_try_used_as_a_value_waits_for_its_catch(self):
        self.assertEqual(entries("var r = try f(1)\ncatch (e : Exception) { 0 }\nr"),
                         [(1, "var r = try f(1)\ncatch (e : Exception) { 0 }"), (3, "r")])

    def test_commands(self):
        self.assertEqual(entries(":doc text\nx"), [(1, ":doc text"), (2, "x")])

    def test_empty(self):
        self.assertEqual(entries(""), [])
        self.assertEqual(entries("\n  \n// only a comment"), [])


class IsComplete(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(is_complete("x + 1"), ("complete", ""))
        self.assertEqual(is_complete("fn f() {\n}"), ("complete", ""))

    def test_open_bracket_indents(self):
        self.assertEqual(is_complete("fn f() {"), ("incomplete", "    "))
        self.assertEqual(is_complete("fn f() {\n    if x {"), ("incomplete", "        "))

    def test_open_block_comment(self):
        self.assertEqual(is_complete("/# doc"), ("incomplete", ""))


if __name__ == "__main__":
    unittest.main()
