# Copyright (c) 2026 Koloq contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""python -m koloq_kernel -f <connection file>: the kernel, as kernel.json starts it."""

from ipykernel.kernelapp import IPKernelApp

from .kernel import KoloqKernel

IPKernelApp.launch_instance(kernel_class=KoloqKernel)
