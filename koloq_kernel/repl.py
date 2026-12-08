# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""koloq-repl --json driven as a child process: one JSON request a line, one response a line
(the koloq-repl specification, chapter 7)."""

import json
import os
import re
import shutil
import signal
import subprocess


class ReplError(Exception):
    """koloq-repl could not be started, or ended."""


# The version of the koloq-repl --json protocol this kernel speaks (its greeting's "protocol").
# Within a version, a request or a key added stays optional: a newer koloq-repl still serves this
# kernel; another version is refused at the start, with a message saying what to install.
PROTOCOL = 1

# The first Koloq kit: its koloq-repl --json has every request this kernel sends (`cell`, a
# streamed request, `complete`).
MIN_BUILD = 32


class Repl:
    """A session of koloq-repl --json. `run` sends an entry and gives its response (a dict, as
    the specification lists its keys); `interrupt` sends SIGINT to the entry running."""

    def __init__(self, command=None):
        self.command = command or os.environ.get("KOLOQ_REPL") or shutil.which("koloq-repl")
        if not self.command:
            raise ReplError("koloq-repl is not found: put the Koloq kit's bin on the PATH, or set KOLOQ_REPL")
        self.proc = None
        self.next_id = 0
        self.greeting = None
        self.start()

    def start(self):
        # Its own session: a SIGINT the notebook sends to the kernel's process group does
        # not reach koloq-repl at the prompt; the kernel forwards it while an entry runs.
        self.proc = subprocess.Popen(
            [self.command, "--json"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1, start_new_session=True)
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read()
            raise ReplError("koloq-repl --json did not start: " + (err.strip() or "no greeting"))
        try:
            greeting = json.loads(line)
        except ValueError:
            greeting = None
        if not isinstance(greeting, dict) or "koloq-repl" not in greeting:
            self.stop()
            raise ReplError("{} is not koloq-repl --json: its first line is {!r}".format(self.command, line.strip()))
        if greeting.get("protocol") != PROTOCOL:
            self.stop()
            raise ReplError(
                "koloq-repl {} speaks the protocol {} of koloq-repl --json; this kernel ({}) speaks {}: "
                "install the kernel that goes with your Koloq kit, or a kit it supports".format(
                    greeting.get("koloq-repl", "?"), greeting.get("protocol"), __package__, PROTOCOL))
        build = re.search(r"\(build (\d+)", str(greeting.get("koloq-repl", "")))
        if build and int(build.group(1)) < MIN_BUILD:
            self.stop()
            raise ReplError(
                "koloq-repl {} is too old for this kernel ({}): it needs a Koloq kit of build {} "
                "or later".format(greeting.get("koloq-repl"), __package__, MIN_BUILD))
        self.greeting = greeting

    @property
    def version(self):
        return (self.greeting or {}).get("koloq-repl", "")

    def run(self, entry):
        """Sends one entry and waits for its response."""
        return self.request({"entry": entry})

    def send(self, request):
        """Sends a request (its id added) without waiting; gives the id."""
        if self.proc is None or self.proc.poll() is not None:
            raise ReplError("koloq-repl has ended")
        self.next_id += 1
        self.proc.stdin.write(json.dumps(dict(request, id=self.next_id)) + "\n")
        self.proc.stdin.flush()
        return self.next_id

    def read(self):
        """The next line koloq-repl writes: a response, or a stream line of a streamed request."""
        line = self.proc.stdout.readline()
        if not line:
            raise ReplError("koloq-repl ended while it ran the request")
        return json.loads(line)

    def request(self, request, on_stream=None):
        """Sends a request and gives its response; with `on_stream`, the request is streamed
        and each stream line given to it as it comes."""
        if on_stream is not None:
            request = dict(request, stream=True)
        self.send(request)
        while True:
            r = self.read()
            if "stream" in r and "kind" not in r:
                if on_stream is not None:
                    on_stream(r)
                continue
            return r

    def interrupt(self):
        if self.proc is not None and self.proc.poll() is None:
            os.kill(self.proc.pid, signal.SIGINT)

    def stop(self):
        if self.proc is None:
            return
        try:
            if self.proc.poll() is None:
                self.proc.stdin.close()
                self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()
        self.proc = None

    def restart(self):
        self.stop()
        self.next_id = 0
        self.start()
