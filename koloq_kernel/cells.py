# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""A notebook cell cut into the entries koloq-repl takes one at a time.

koloq-repl --json takes one entry a request: a declaration, an import, a statement or an
expression, on several lines while its brackets are open. A cell holds several; they are cut
as koloq-repl's text mode cuts its standard input (an entry ends on a line where its brackets are
closed), with what a cell needs more: a block comment (/* */, /# #/) keeps the entry open, a
line that starts with `else`, `catch` or `finally` goes on with the entry before it, and blank
and comment-only lines between entries are dropped.
"""

from dataclasses import dataclass

# A line that starts with one of these goes on with the entry before it.
CONTINUATIONS = ("else", "catch", "finally")


@dataclass
class Entry:
    """An entry of a cell: its text and the cell's line (1 first) it starts on."""

    text: str
    line: int


@dataclass
class Scan:
    """What a scan of some text leaves open at its end."""

    depth: int = 0          # brackets open: { [ ( less those closed
    comment: str = ""       # the end of the block comment open ("*/", "#/"), "" when none


def scan(text, state=None):
    """Scans `text` from `state` (a fresh one by default) and returns the state at its end:
    the brackets it leaves open and the block comment it is in, outside strings, characters
    and line comments, as koloq-repl counts them."""
    st = Scan(state.depth, state.comment) if state else Scan()
    i, n = 0, len(text)
    while i < n:
        if st.comment:
            end = text.find(st.comment, i)
            if end < 0:
                return st
            i = end + 2
            st.comment = ""
            continue
        c = text[i]
        if c == "r" and i + 1 < n and text[i + 1] == '"' and (i == 0 or not _word(text[i - 1])):
            # a raw string: no escape inside
            end = text.find('"', i + 2)
            i = n if end < 0 else end + 1
            continue
        if c in "\"'":
            i += 1
            while i < n and text[i] != c and text[i] != "\n":
                if text[i] == "\\":
                    i += 1
                i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
            continue
        elif text.startswith("/*", i):
            st.comment = "*/"
            i += 2
            continue
        elif text.startswith("/#", i):
            st.comment = "#/"
            i += 2
            continue
        elif c in "{[(":
            st.depth += 1
        elif c in "}])":
            st.depth -= 1
        i += 1
    return st


def _word(c):
    return c.isalnum() or c == "_"


def _try_value_open(text):
    """Whether `text` holds a `try` used as a value (after `=` or `return`): its `catch` may
    follow on the next lines, as koloq-repl lets it."""
    for raw in text.split("\n"):
        line = raw.strip()
        if line.startswith("return try ") or "= try " in line:
            return True
    return False


def _is_blank(line, state):
    """Whether `line` holds nothing but a line comment or blanks (outside a block comment)."""
    s = line.strip()
    return not state.comment and (s == "" or s.startswith("//"))


def is_complete(code):
    """Whether `code` can run as it is: its brackets and block comments are closed. Gives
    ("complete" | "incomplete", the indent for the next line)."""
    st = scan(code)
    if st.depth > 0 or st.comment:
        last = code.split("\n")[-1]
        indent = last[: len(last) - len(last.lstrip())]
        return "incomplete", indent + ("    " if st.depth > 0 else "")
    return "complete", ""


def _starts_with_continuation(line):
    word = line.strip().split(" ")[0].split("{")[0]
    return word in CONTINUATIONS


def split(code):
    """The entries of a cell, in order. Comments before an entry go with it."""
    entries = []
    cur = []          # the lines of the entry being read
    start = 0         # its first line (0-based)
    st = Scan()
    for k, line in enumerate(code.split("\n")):
        text = "\n".join(cur)
        closed = (st.depth <= 0 and not st.comment
                  and not (_try_value_open(text) and "catch" not in text))
        if not cur:
            if _is_blank(line, st):
                continue
            cur, start = [line], k
        elif closed and not _starts_with_continuation(line) and not _only_comments(text):
            entries.append(Entry(text.rstrip(), start + 1))
            cur = []
            if _is_blank(line, st):
                continue
            cur, start = [line], k
        else:
            cur.append(line)
        st = scan(line + "\n", st)
    if cur:
        entries.append(Entry("\n".join(cur).rstrip(), start + 1))
    return [e for e in entries if not _only_comments(e.text)]


def _only_comments(text):
    """Whether an entry is nothing but comments: koloq-repl has nothing to run."""
    st = Scan()
    for line in text.split("\n"):
        if not _is_blank(line, st):
            stripped = line.strip()
            if not (st.comment or stripped.startswith("/*") or stripped.startswith("/#")):
                return False
        st = scan(line + "\n", st)
    return True
