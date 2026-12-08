# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""python -m koloq_kernel.install [--user | --prefix <dir>]: installs the kernel spec `koloq`
(kernel.json), which starts this Python with -m koloq_kernel."""

import argparse
import json
import os
import sys
import tempfile

from jupyter_client.kernelspec import KernelSpecManager


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m koloq_kernel.install")
    p.add_argument("--user", action="store_true", help="into the user's Jupyter directory")
    p.add_argument("--prefix", help="into <prefix>/share/jupyter/kernels (a virtual environment's sys.prefix)")
    args = p.parse_args(argv)
    spec = {
        "argv": [sys.executable, "-m", "koloq_kernel", "-f", "{connection_file}"],
        "display_name": "Koloq",
        "language": "koloq",
        "interrupt_mode": "signal",
    }
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "kernel.json"), "w") as f:
            json.dump(spec, f, indent=2)
        prefix = args.prefix if args.prefix else (None if args.user else sys.prefix)
        where = KernelSpecManager().install_kernel_spec(d, "koloq", user=args.user, prefix=prefix)
    print("installed the kernel spec koloq in " + where)


if __name__ == "__main__":
    main()
