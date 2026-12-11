#!/usr/bin/env python3
"""Smoke test: render every shipped example and assert the self-check passes.

    python scripts/selftest.py            # writes to a temp dir, prints one line per case
    python scripts/selftest.py --keep DIR # keep the renders for eyeballing

Exit code 0 = all cases delivered with 0 failed checks. No network, no fixtures to
download: the examples are in the repository, so this doubles as a regression test for
layout, export and checking after any change.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import run  # noqa: E402

CASES = (
    ("example.json", []),
    ("examples/example-route-zh.json", []),
    ("examples/example-apparatus.json", ["--detail", "furnace,bed,tc1,tc2,tctrl", "--detail-label", "A"]),
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keep", help="directory to keep renders in (default: temp dir, removed)")
    args = ap.parse_args(argv)

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    workdir = args.keep or tempfile.mkdtemp(prefix="apparatus-selftest-")
    ok = True
    for model, extra in CASES:
        out = os.path.join(workdir, os.path.splitext(os.path.basename(model))[0])
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = run.main([os.path.join(root, model), out, "--dpi", "150", *extra])
        if code == 2:
            print(buf.getvalue()[:400])
        verdict = "?"
        if os.path.exists(os.path.join(out, "verify-report.json")):
            import json
            with open(os.path.join(out, "verify-report.json"), encoding="utf-8") as fh:
                report = json.load(fh)
            c = report["counts"]
            verdict = f'{report["verdict"]} ({c["pass"]} pass / {c["warn"]} warn / {c["fail"]} fail)'
        print(f'[{"OK " if code == 0 else "BAD"}] {model}: {verdict}')
        ok = ok and code == 0
    if not args.keep:
        shutil.rmtree(workdir, ignore_errors=True)
    else:
        print(f"renders kept in {workdir}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
