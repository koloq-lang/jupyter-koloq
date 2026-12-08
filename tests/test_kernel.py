# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The kernel's messages, through jupyter_client: jupyter_kernel_test's conformance suite,
then what a Koloq cell gives (its state, streams, errors, an interrupt). The kernel spec
`koloq` must be installed (python -m koloq_kernel.install) and koloq-repl on the PATH, with the
standard library it needs (KOLOQ_STD_LIB)."""

import time
import unittest

import jupyter_kernel_test
from jupyter_client.manager import start_new_kernel


class KoloqKernelConformance(jupyter_kernel_test.KernelTests):
    kernel_name = "koloq"
    language_name = "koloq"
    file_extension = ".kq"

    code_hello_world = 'io.println("hello, world")'
    code_stderr = 'io.eprintln("on stderr")'
    code_generate_error = "undefined_name + 1"
    code_execute_result = [
        {"code": "6 * 7", "result": "42 : int32"},
        {"code": "var v = 40\nv + 2", "result": "42 : int32"},
        {"code": '"ab" + "c"', "result": '"abc" : string'},
    ]
    code_inspect_sample = "encoding.json.parse"
    completion_samples = [
        {"text": "privat", "matches": {"private"}},
        {"text": "encoding.js", "matches": {"encoding.json", "encoding.jsonrpc"}},
    ]
    code_display_data = [
        {"code": 'import display\ndisplay.html("<b>hi</b>", "hi")', "mime": "text/html"},
        {"code": 'import display\ndisplay.svg("<svg/>")', "mime": "image/svg+xml"},
    ]
    complete_code_samples = ["1 + 1", "fn f() {\n}", "/# doc #/\nfn g() {\n}"]
    incomplete_code_samples = ["fn f() {", "var a = [1,", "/# doc"]


class KoloqKernelCells(unittest.TestCase):
    """What a cell gives, message by message."""

    @classmethod
    def setUpClass(cls):
        cls.km, cls.kc = start_new_kernel(kernel_name="koloq")

    @classmethod
    def tearDownClass(cls):
        cls.kc.stop_channels()
        cls.km.shutdown_kernel(now=True)

    def run_cell(self, code, interrupt_after=None):
        """Runs `code`; gives its reply's status and its outputs, in order."""
        msg_id = self.kc.execute(code)
        if interrupt_after is not None:
            time.sleep(interrupt_after)
            self.km.interrupt_kernel()
        out = []
        while True:
            m = self.kc.get_iopub_msg(timeout=60)
            if m["parent_header"].get("msg_id") != msg_id:
                continue
            t, c = m["msg_type"], m["content"]
            if t == "status" and c["execution_state"] == "idle":
                break
            if t == "stream":
                out.append((c["name"], c["text"]))
            elif t == "display_data":
                out.append(("display", c["data"]))
            elif t == "execute_result":
                out.append(("result", c["data"]["text/plain"]))
            elif t == "error":
                out.append(("error", c["ename"], c["evalue"], c["traceback"]))
        reply = self.kc.get_shell_msg(timeout=60)
        return reply["content"]["status"], out

    def test_state_across_cells(self):
        self.assertEqual(self.run_cell("var kept = 20"), ("ok", []))
        self.assertEqual(self.run_cell("fn twice(a : int32) -> int32 {\n    return a * 2\n}\ntwice(kept) + 2"),
                         ("ok", [("result", "42 : int32")]))

    def test_streams_then_result(self):
        status, out = self.run_cell('io.println("out")\nio.eprintln("err")\n"done"')
        self.assertEqual(status, "ok")
        self.assertEqual(out, [("stdout", "out\n"), ("stderr", "err\n"), ("result", '"done" : string')])

    def test_only_the_last_value_is_the_result(self):
        self.assertEqual(self.run_cell("1\n2"), ("ok", [("result", "2 : int32")]))

    def test_compile_error_stops_the_cell(self):
        status, out = self.run_cell('var before = 1\nnot_declared + 1\nio.println("not reached")')
        self.assertEqual(status, "error")
        self.assertEqual(len(out), 1)
        _, ename, evalue, tb = out[0]
        self.assertEqual(ename, "KQC-E204")
        self.assertIn("not_declared", evalue)
        self.assertEqual(tb[1:], ["   2 | not_declared + 1", "     | ^"])

    def test_exception_with_its_stack(self):
        code = ("fn inner() -> int32 {\n    var b : array<int32> = []\n    return b[0]\n}\n"
                "fn outer() -> int32 {\n    return inner()\n}\nouter()")
        status, out = self.run_cell(code)
        self.assertEqual(status, "error")
        _, ename, evalue, tb = out[0]
        self.assertEqual(ename, "exception")
        self.assertIn("out of bounds", evalue)
        self.assertTrue(tb[1].startswith("    at inner"), tb)
        self.assertTrue(tb[2].startswith("    at outer"), tb)

    def test_interrupt_keeps_the_session(self):
        status, out = self.run_cell("var spins = 0\nwhile true {\n    spins = spins + 1\n}", interrupt_after=3)
        self.assertEqual(status, "error")
        self.assertEqual(out[0][1], "interrupted")
        self.assertEqual(self.run_cell("spins > 0"), ("ok", [("result", "true : bool")]))

    def test_output_while_the_entry_runs(self):
        self.run_cell("import time")
        msg_id = self.kc.execute('io.println("first")\ntime.sleep(time.Duration.from_millis(1500))\nio.println("second")')
        first_at = idle_at = None
        while idle_at is None:
            m = self.kc.get_iopub_msg(timeout=60)
            if m["parent_header"].get("msg_id") != msg_id:
                continue
            c = m["content"]
            if m["msg_type"] == "stream" and "first" in c["text"] and first_at is None:
                first_at = time.monotonic()
            if m["msg_type"] == "status" and c["execution_state"] == "idle":
                idle_at = time.monotonic()
        self.kc.get_shell_msg(timeout=60)
        self.assertIsNotNone(first_at)
        self.assertGreater(idle_at - first_at, 1.0)

    def test_display_then_result(self):
        status, out = self.run_cell('import display\ndisplay.html("<b>bold</b>", "bold")\ndisplay.is_rich()')
        self.assertEqual(status, "ok")
        self.assertEqual(out, [("display", {"text/html": "<b>bold</b>", "text/plain": "bold"}),
                               ("result", "true : bool")])

    def test_complete_in_a_line(self):
        self.run_cell("fn twice_it(a : int32) -> int32 {\n    return a * 2\n}")
        self.kc.complete("var y = twi + 1", 11)
        reply = self.kc.get_shell_msg(timeout=60)["content"]
        self.assertEqual(reply["matches"], ["twice_it"])
        self.assertEqual((reply["cursor_start"], reply["cursor_end"]), (8, 11))

    def test_type_command(self):
        self.assertEqual(self.run_cell(":type 1 + 2"), ("ok", [("result", "int32")]))

    def test_inspect_doc(self):
        self.kc.inspect("encoding.json.parse", 10)
        reply = self.kc.get_shell_msg(timeout=60)["content"]
        self.assertTrue(reply["found"])
        self.assertIn("fn parse(", reply["data"]["text/plain"])

    def test_inspect_unknown(self):
        self.kc.inspect("no_such_module_here", 3)
        reply = self.kc.get_shell_msg(timeout=60)["content"]
        self.assertFalse(reply["found"])


if __name__ == "__main__":
    unittest.main()
