# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The example notebook (examples/tour.ipynb) run whole by nbclient with the kernel `koloq`:
every cell runs without an error, and its outputs are those it shows."""

import os
import unittest

import nbformat
from nbclient import NotebookClient

HERE = os.path.dirname(os.path.abspath(__file__))
TOUR = os.path.join(HERE, "..", "examples", "tour.ipynb")


def text_of(output):
    if output["output_type"] == "stream":
        return output["text"]
    return output["data"]["text/plain"]


class TourNotebook(unittest.TestCase):
    def test_runs(self):
        nb = nbformat.read(TOUR, as_version=4)
        NotebookClient(nb, kernel_name="koloq", timeout=120).execute()
        code = [c for c in nb.cells if c.cell_type == "code"]
        self.assertEqual([[text_of(o) for o in c.outputs] for c in code], [
            [],
            ["the point: 3, 4\n", "25 : int32"],
            ["[0, 1, 4, 9, 16] : array<int32>"],
            ["int32"],
        ])


if __name__ == "__main__":
    unittest.main()
