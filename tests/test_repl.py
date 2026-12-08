# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The start of a session: the greeting of koloq-repl --json is checked, its protocol version
first. A stand-in for koloq-repl (a shell script) writes the greeting under test."""

import os
import stat
import tempfile
import unittest

from koloq_kernel.repl import MIN_BUILD, PROTOCOL, Repl, ReplError


def stand_in(directory, first_line):
    """A script that writes `first_line`, then waits for its input to end."""
    path = os.path.join(directory, "koloq-repl")
    with open(path, "w") as f:
        f.write("#!/bin/sh\nprintf '%s\\n' '{}'\ncat >/dev/null\n".format(first_line))
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


class Greeting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def test_the_protocol_it_speaks(self):
        r = Repl(stand_in(self.dir.name, '{"koloq-repl": "9.9.9", "protocol": %d}' % PROTOCOL))
        self.assertEqual(r.version, "9.9.9")
        r.stop()

    def test_another_protocol_is_refused(self):
        with self.assertRaises(ReplError) as e:
            Repl(stand_in(self.dir.name, '{"koloq-repl": "9.9.9", "protocol": %d}' % (PROTOCOL + 1)))
        self.assertIn("speaks the protocol %d" % (PROTOCOL + 1), str(e.exception))

    def test_a_recent_build(self):
        v = "1.0.0 (build %d, release)" % MIN_BUILD
        r = Repl(stand_in(self.dir.name, '{"koloq-repl": "%s", "protocol": %d}' % (v, PROTOCOL)))
        self.assertEqual(r.version, v)
        r.stop()

    def test_an_older_build_is_refused(self):
        v = "1.0.0-rc.1 (build %d, release)" % (MIN_BUILD - 1)
        with self.assertRaises(ReplError) as e:
            Repl(stand_in(self.dir.name, '{"koloq-repl": "%s", "protocol": %d}' % (v, PROTOCOL)))
        self.assertIn("build %d or later" % MIN_BUILD, str(e.exception))

    def test_not_koloq_repl(self):
        with self.assertRaises(ReplError) as e:
            Repl(stand_in(self.dir.name, "hello"))
        self.assertIn("is not koloq-repl --json", str(e.exception))


if __name__ == "__main__":
    unittest.main()
