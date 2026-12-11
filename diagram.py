#!/usr/bin/env python3
"""Compatibility entry point.

The renderer moved to ``scripts/`` in v2. This wrapper keeps the v1 invocation
working, including its argument order:

    python diagram.py model.json output-dir

Everything else (``--compare``, ``--detail``, ``--dpi``, ``--mode``) is passed
straight through to ``scripts/run.py``.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))

import run  # noqa: E402

if __name__ == "__main__":
    sys.exit(run.main(sys.argv[1:]))
