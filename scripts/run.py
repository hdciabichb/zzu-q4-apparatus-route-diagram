#!/usr/bin/env python3
"""One command: model.json -> editable SVG + vector PDF + PNG + audit + self-check.

    python scripts/run.py figure.json out/
    python scripts/run.py figure.json out/ --dpi 300 --compare figure-v1.json
    python scripts/run.py figure.json out/ --mode apparatus --strict

Exit codes: 0 delivered, 1 delivered but the self-check has failures, 2 the model
could not be read or rendered at all. Nothing is silently repaired: every warning
lands in ``verify-report.md`` and ``figure-audit.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import traceback
from pathlib import Path
from typing import List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import irmodel  # noqa: E402
import layout  # noqa: E402
import render  # noqa: E402
import verify  # noqa: E402


def _public_model(model: dict) -> dict:
    return {k: v for k, v in model.items() if not k.startswith("_")}


def subset_model(model: dict, ids: List[str], label: str) -> dict:
    """A companion zoom panel: the same evidence, fewer parts, so it prints larger."""
    keep = set(ids)
    out = {k: v for k, v in model.items() if not k.startswith("_")}
    out["nodes"] = [n for n in model["nodes"] if n["id"] in keep]
    out["edges"] = [e for e in model["edges"] if e["from"] in keep and e["to"] in keep]
    out["clusters"] = []
    for c in model["clusters"]:
        members = [m for m in c["members"] if m in keep]
        if members:
            out["clusters"].append({**c, "members": members})
    used = {n["source"] for n in out["nodes"]} | {e["source"] for e in out["edges"]}
    used |= {c["source"] for c in out["clusters"]}
    ids_known = {s["id"] for s in model.get("sources", [])}
    out["sources"] = [s for s in model.get("sources", []) if s["id"] in (used & ids_known)]
    out["mode"] = "apparatus"
    out["title"] = f'{model["title"]} — 局部放大 Detail {label}'
    out["subtitle"] = "Companion panel: magnify this beside the main figure; same node ids and sources."
    out["details"] = []
    return out


def build_audit(model: dict, scene: dict, outputs: dict, report: dict, sha: str) -> dict:
    return {
        "schema": "figure-audit/2",
        "title": model["title"],
        "mode": scene["mode"],
        "model_sha256": sha,
        "canvas": scene["canvas"],
        "scale": scene["scale"],
        "counts": {"nodes": len(scene["nodes"]), "edges": len(scene["edges"]),
                   "clusters": len(scene.get("clusters") or []),
                   "kinds_used": sorted({e["kind"] for e in scene["edges"]})},
        "source_coverage": irmodel.source_coverage(model),
        "node_sources": {n["id"]: {"source": n["source"], "kind": n["kind"],
                                   "label": n["label"], "position": [n["x"], n["y"]]}
                         for n in scene["nodes"]},
        "edge_sources": {e["id"]: {"source": e["source"], "kind": e["kind"],
                                   "from": e["from"], "to": e["to"],
                                   "label": e["label"], "uncertain": e["uncertain"],
                                   "routing": e.get("routing_basis", "layered"),
                                   "crossings": e.get("crossings", 0)}
                         for e in scene["edges"]},
        "uncertainties": model.get("uncertainties", []),
        "assumptions": model.get("assumptions", []),
        "layout_warnings": scene.get("warnings", []),
        "exports": {k: {kk: vv for kk, vv in v.items() if kk != "path"} for k, v in outputs.items()},
        "text_integrity": {"live_text_objects": report["counts"]["pass"],
                           "cjk_present": scene["cjk_present"],
                           "glyph_substitutions": scene.get("glyph_substitutions", {})},
        "verify": {"verdict": report["verdict"], "counts": report["counts"]},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("output")
    ap.add_argument("--dpi", type=int, default=300, help="raster preview resolution (default 300)")
    ap.add_argument("--mode", choices=("route", "flow", "apparatus"), help="override the model's mode")
    ap.add_argument("--compare", help="earlier model to produce a change record against")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--detail", help="comma-separated node ids to render as a zoomed companion panel")
    ap.add_argument("--detail-label", default="A", help="panel letter used as the detail title suffix")
    args = ap.parse_args(argv)

    try:
        model = irmodel.load(args.model)
        if args.mode:
            model["mode"] = args.mode
        public_snapshot = _public_model(model)  # keeps the source characters verbatim
        errors, warnings = irmodel.collect_issues(model)
        if errors:
            raise ValueError("; ".join(errors))
        scene = layout.build(model)
        scene["warnings"].extend(warnings)
        outputs = render.render(scene, args.output, dpi=args.dpi)
        report = verify.run(model, scene, outputs, args.output)
    except Exception as exc:
        hint = {
            "FileNotFoundError": "check the model path; write the JSON with UTF-8 encoding",
            "JSONDecodeError": "the model is not valid JSON (trailing comma or a smart quote?)",
            "ValueError": "fix the model; see references/ir-spec.md for the field contract",
        }.get(type(exc).__name__, "see references/failures.md for recovery steps")
        print(json.dumps({"status": "failed", "error": f"{type(exc).__name__}: {exc}", "hint": hint},
                         ensure_ascii=False))
        if os.environ.get("APPARATUS_DEBUG"):
            traceback.print_exc()
        return 2

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    public = public_snapshot
    (out / "figure-model.json").write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding="utf-8")
    sha = hashlib.sha256((out / "figure-model.json").read_bytes()).hexdigest()
    (out / "figure-audit.json").write_text(
        json.dumps(build_audit(model, scene, outputs, report, sha), ensure_ascii=False, indent=2),
        encoding="utf-8")
    (out / "verify-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "verify-report.md").write_text(verify.to_markdown(report, model, scene), encoding="utf-8")

    change = None
    if args.compare:
        try:
            old = irmodel.load(args.compare)
            change = irmodel.diff_models(old, model)
            (out / "change-record.json").write_text(json.dumps(change, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")
        except Exception as exc:
            scene["warnings"].append(f"change record skipped: {type(exc).__name__}: {exc}")
            change = {"error": f"{type(exc).__name__}: {exc}"}

    detail = None
    if args.detail:
        ids = [i.strip() for i in args.detail.split(",") if i.strip()]
        try:
            sub = irmodel.normalise(subset_model(model, ids, args.detail_label))
            sub_scene = layout.build(sub)
            sub_out = str(Path(args.output) / f"figure-detail-{args.detail_label}")
            sub_outputs = render.render(sub_scene, sub_out, dpi=args.dpi)
            sub_report = verify.run(sub, sub_scene, sub_outputs, sub_out)
            (Path(sub_out) / "figure-audit.json").write_text(
                json.dumps(build_audit(sub, sub_scene, sub_outputs, sub_report,
                                       hashlib.sha256(json.dumps(sub, ensure_ascii=False).encode()).hexdigest()),
                           ensure_ascii=False, indent=2), encoding="utf-8")
            (Path(sub_out) / "verify-report.md").write_text(
                verify.to_markdown(sub_report, sub, sub_scene), encoding="utf-8")
            detail = {"label": args.detail_label, "nodes": len(sub_scene["nodes"]),
                      "edges": len(sub_scene["edges"]), "verdict": sub_report["verdict"],
                      "dir": sub_out}
        except Exception as exc:
            detail = {"label": args.detail_label, "error": f"{type(exc).__name__}: {exc}"}

    summary = {
        "status": "delivered",
        "mode": scene["mode"],
        "nodes": len(scene["nodes"]),
        "edges": len(scene["edges"]),
        "canvas_pt": [scene["canvas"]["width_pt"], scene["canvas"]["height_pt"]],
        "scale": scene["scale"],
        "exports": {k: bool(v.get("path")) and not v.get("error") for k, v in outputs.items()},
        "renderer": {"pdf_font_embedded": outputs.get("pdf", {}).get("font_embedded")},
        "verify": report["counts"] | {"verdict": report["verdict"]},
        "artifacts": sorted(p.name for p in out.glob("*")),
        "warnings": scene["warnings"],
        "detail_panel": detail,
        "change_record": (None if change is None else
                          ("clean" if change.get("is_empty") else
                           {k: {op: len(v[op]) for op in ("added", "removed", "modified")}
                            for k, v in change.items() if isinstance(v, dict) and "added" in v})),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    failed = report["counts"]["fail"] > 0 or not outputs.get("pdf", {}).get("path")
    warned = report["counts"]["warn"] > 0
    return 1 if (failed or (args.strict and warned)) else 0


if __name__ == "__main__":
    sys.exit(main())
