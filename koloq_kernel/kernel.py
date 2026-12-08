# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The Jupyter kernel of Koloq: a wrapper kernel (ipykernel) around koloq-repl --json.

A cell goes to koloq-repl whole (a `cell` request), which cuts it into its entries and runs them,
the session's state kept from one cell to the next. What the entries write is streamed to the
cell's output as it comes; what they show with the display module becomes display_data; the
value of the cell's last entry is its result; a compilation error or an exception stops the
cell and is shown as its error; an interrupt (the notebook's stop button) reaches the entry
running. Tab completion asks koloq-repl (a `complete` request).
"""

import json
import re

from ipykernel.kernelbase import Kernel

from . import cells
from .repl import Repl, ReplError

__version__ = "0.1.0"

# A name, dotted or not, that ends at the cursor (or around it) for an inspection.
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")


class KoloqKernel(Kernel):
    implementation = "koloq_kernel"
    implementation_version = __version__
    language = "koloq"
    language_info = {
        "name": "koloq",
        "mimetype": "text/x-koloq",
        "file_extension": ".kq",
        "codemirror_mode": "text/x-csrc",
        "pygments_lexer": "text",
    }
    banner = "Koloq (koloq-repl --json)"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.repl = Repl()
        self.banner = "Koloq " + self.repl.version
        self.language_info = dict(self.language_info, version=self.repl.version.split(" ")[0])

    # -- running a cell ---------------------------------------------------------------------

    def _stream(self, name, text, silent):
        if text and not silent:
            self.send_response(self.iopub_socket, "stream", {"name": name, "text": text})

    def _error(self, ename, evalue, traceback, silent):
        content = {"ename": ename, "evalue": evalue, "traceback": traceback}
        if not silent:
            self.send_response(self.iopub_socket, "error", content)
        return dict(content, status="error", execution_count=self.execution_count)

    def _run_cell(self, code, silent):
        """Sends the cell to koloq-repl, which cuts it into entries and runs them; what they write
        is streamed to the cell as it comes. An interrupt (the notebook's stop button) while it
        runs is sent on to koloq-repl, and the cell's response read as usual."""
        on_stream = lambda line: self._stream(line.get("stream", "stdout"), line.get("text", ""), silent)
        self.repl.send({"cell": code, "stream": True})
        while True:
            try:
                r = self.repl.read()
            except KeyboardInterrupt:
                self.repl.interrupt()
                continue
            if "stream" in r and "kind" not in r:
                on_stream(r)
                continue
            return r

    def do_execute(self, code, silent, store_history=True, user_expressions=None,
                   allow_stdin=False, *, cell_meta=None, cell_id=None):
        try:
            r = self._run_cell(code, silent)
        except ReplError as e:
            return self._error("koloq-repl", str(e), [str(e)], silent)
        if r.get("kind") == "error" and "entries" not in r:      # the request itself refused
            return self._compile_error(cells.Entry(code, 1), r.get("diagnostics", []), silent)
        entries = r.get("entries", [])
        # what was written before the cell, when no entry ran
        self._stream("stdout", r.get("stdout", ""), silent)
        self._stream("stderr", r.get("stderr", ""), silent)
        for k, e in enumerate(entries):
            # what was written before the cell comes in its first entry's output
            self._stream("stdout", e.get("stdout", ""), silent)
            self._stream("stderr", e.get("stderr", ""), silent)
            for d in e.get("displays", []):
                if not silent:
                    self.send_response(self.iopub_socket, "display_data", {
                        "data": d.get("data", {}), "metadata": d.get("metadata", {})})
            kind = e.get("kind")
            if kind == "error":
                entry = cells.Entry(e.get("text", ""), e.get("line", 1))
                return self._compile_error(entry, e.get("diagnostics", []), silent)
            if kind == "exception":
                exc = e.get("exception") or {}
                stack = ["    at " + f for f in exc.get("stack", [])]
                msg = exc.get("message", "")
                return self._error("exception", msg, ["exception: " + msg] + stack, silent)
            if kind == "interrupted":
                return self._error("interrupted", "the entry was interrupted", ["interrupted"], silent)
        last = entries[-1] if entries else {}
        if last.get("kind") in ("value", "type") and not silent:
            text = last.get("type", "") if last["kind"] == "type" else \
                "{} : {}".format(last.get("value", ""), last.get("type", ""))
            self.send_response(self.iopub_socket, "execute_result", {
                "execution_count": self.execution_count,
                "data": {"text/plain": text},
                "metadata": {"koloq": {"type": last.get("type", "")}},
            })
        return {"status": "ok", "execution_count": self.execution_count,
                "payload": [], "user_expressions": {}}

    def _compile_error(self, entry, diagnostics, silent):
        """A compilation error, placed in the cell: the line of each diagnostic, under it a
        caret at its column."""
        lines = entry.text.split("\n")
        tb = []
        for d in diagnostics:
            code = d.get("code") or ""
            head = "{}{}: {}".format(d.get("severity", "error"), "[" + code + "]" if code else "", d.get("message", ""))
            tb.append(head)
            ln, col = d.get("line", 0), d.get("column", 0)
            if 1 <= ln <= len(lines):
                tb.append("{:>4} | {}".format(entry.line + ln - 1, lines[ln - 1]))
                tb.append("     | " + " " * max(col - 1, 0) + "^")
            for note in d.get("notes", []):
                tb.append("     = " + str(note))
        first = diagnostics[0] if diagnostics else {}
        return self._error(first.get("code") or "error", first.get("message", ""), tb, silent)

    # -- the other requests -----------------------------------------------------------------

    def do_is_complete(self, code):
        status, indent = cells.is_complete(code)
        return {"status": status, "indent": indent} if status == "incomplete" else {"status": status}

    def do_complete(self, code, cursor_pos):
        try:
            r = self.repl.request({"complete": code, "cursor": cursor_pos})
        except ReplError:
            r = {}
        return {"status": "ok", "matches": r.get("matches", []),
                "cursor_start": r.get("start", cursor_pos), "cursor_end": r.get("end", cursor_pos),
                "metadata": {}}

    def do_inspect(self, code, cursor_pos, detail_level=0, omit_sections=()):
        name = _name_at(code, cursor_pos)
        found, data = False, {}
        if name:
            try:
                r = self.repl.run(":doc " + name)
            except ReplError:
                r = {}
            text = (r.get("stdout") or "").strip()
            if text and r.get("kind") == "command" and not r.get("stderr"):
                found, data = True, {"text/plain": text}
        return {"status": "ok", "found": found, "data": data, "metadata": {}}

    def do_shutdown(self, restart):
        if restart:
            self.repl.restart()
        else:
            self.repl.stop()
        return {"status": "ok", "restart": restart}


def _name_at(code, cursor_pos):
    """The dotted name the cursor is in or just after, "" when none."""
    for m in _NAME.finditer(code):
        if m.start() <= cursor_pos <= m.end():
            return m.group(0)
    return ""
