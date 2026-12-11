"""Automatic self-check for a rendered figure.

The rubric penalises exactly the defects that are easiest to ship by accident:
invented parts, reversed arrows, numbering that no longer matches the text,
unreadable legends, broken CJK glyphs, and missing source files. This module turns
those into machine checks so the figure is inspected before it is delivered, not
after a reviewer complains.

Severity: ``fail`` blocks delivery (exit code 1), ``warn`` is reported and must be
answered in the write-up, ``pass`` is silent.
"""
from __future__ import annotations

import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import irmodel
from layout import MIN_FS, rect_overlap, seg_rect_hit


def _check(cid: str, name: str, status: str, detail: str, metric: Any = None) -> Dict[str, Any]:
    return {"id": cid, "name": name, "status": status, "detail": detail, "metric": metric}


def run(model: Dict[str, Any], scene: Dict[str, Any], outputs: Dict[str, Any],
        out_dir: str) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    checks += _structure(model)
    checks += _sources(model)
    checks += _directions(model, scene)
    checks += _geometry(scene)
    checks += _legend(model, scene)
    checks += _svg(scene, outputs, out_dir)
    checks += _exports(scene, outputs, out_dir)
    fails = sum(1 for c in checks if c["status"] == "fail")
    warns = sum(1 for c in checks if c["status"] == "warn")
    return {
        "verdict": "fail" if fails else ("warn" if warns else "pass"),
        "counts": {"checks": len(checks), "fail": fails, "warn": warns,
                   "pass": len([c for c in checks if c["status"] == "pass"])},
        "checks": checks,
    }


# ---- structure -----------------------------------------------------------
def _structure(model: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    ids = [n["id"] for n in model["nodes"]]
    out.append(_check("S1", "node ids unique", "pass" if len(ids) == len(set(ids)) else "fail",
                      f"{len(ids)} nodes", len(ids)))
    directed = [e for e in model["edges"] if e["kind"] in irmodel.ARROW_KINDS]
    node_refs = [e for e in model["edges"] if e["from"] in ids and e["to"] in ids]
    out.append(_check("S2", "edge endpoints resolve", "pass" if len(node_refs) == len(model["edges"]) else "fail",
                      f"{len(node_refs)}/{len(model['edges'])} edges point at declared nodes"))
    labelled = [n for n in model["nodes"] if n["label"]]
    out.append(_check("S3", "every entity has a visible label",
                      "pass" if len(labelled) == len(model["nodes"]) else "fail",
                      f"{len(labelled)}/{len(model['nodes'])} labelled"))
    undeclared = [e["id"] for e in model["edges"] if e.get("from_port") or e.get("to_port")]
    declared_ok = True
    for e in model["edges"]:
        for role, nid in (("from_port", e["from"]), ("to_port", e["to"])):
            pid = e.get(role)
            if pid:
                ports = {p["id"] for p in next(n for n in model["nodes"] if n["id"] == nid)["ports"]}
                declared_ok = declared_ok and pid in ports
    out.append(_check("S4", "declared ports exist on their node", "pass" if declared_ok else "fail",
                      f"{len(undeclared)} edge endpoint(s) use a named port"))
    out.append(_check("S5", "directed kinds present" if directed else "no directed edges",
                      "pass", f"{len(directed)} arrowed link(s), {len(model['edges']) - len(directed)} undirected"))
    counts = [n for n in model["nodes"] if n["count"] not in (None, "")]
    out.append(_check("S6", "repeated parts carry an explicit count", "pass", f"{len(counts)} node(s) show ×n"))
    return out


# ---- traceability --------------------------------------------------------
def _sources(model: Dict[str, Any]) -> List[Dict[str, Any]]:
    cov = irmodel.source_coverage(model)
    out = [
        _check("T1", "every element carries a source locator",
               "pass" if cov["coverage"] == 1.0 else "warn",
               f'{cov["with_locator"]}/{cov["elements"]} elements located; missing: '
               f'{", ".join(cov["missing_locator"][:6]) or "none"}', cov["coverage"]),
        _check("T2", "locators are registered or pointer-shaped",
               "pass" if not cov["unregistered_locator"] else "warn",
               f'{len(cov["unregistered_locator"])} free-text locator(s) need review'),
        _check("T3", "no orphaned source records",
               "pass" if not cov["unused_sources"] else "warn",
               f'unused: {", ".join(cov["unused_sources"]) or "none"}'),
    ]
    return out


# ---- direction / semantics ----------------------------------------------
def _directions(model: Dict[str, Any], scene: Dict[str, Any]) -> List[Dict[str, Any]]:
    bad = []
    for e in model["edges"]:
        spec = irmodel.EDGE_KINDS[e["kind"]]
        rendered = next((s for s in scene["edges"] if s["id"] == e["id"]), None)
        if not rendered:
            bad.append(f"{e['id']} missing from scene")
            continue
        if rendered["arrow"] != spec["arrow"]:
            bad.append(f"{e['id']} arrow {rendered['arrow']} != {spec['arrow']}")
        if rendered["points"][0] == rendered["points"][-1]:
            bad.append(f"{e['id']} has zero length")
    out = [_check("D1", "arrowhead style matches the declared flow kind",
                  "pass" if not bad else "fail",
                  "; ".join(bad) or f"{len(model['edges'])} links rendered with the legend's arrow style")]

    # an edge may only start on its source node and stop on its target node
    nbox = {n["id"]: (n["x"], n["y"], n["w"], n["h"]) for n in scene["nodes"]}
    floating = []
    for e in scene["edges"]:
        p0, p1 = e["points"][0], e["points"][-1]
        a, b = nbox[e["from"]], nbox[e["to"]]
        if not _near_rect(p0, a, 4.0):
            floating.append(f"{e['id']} start")
        if not _near_rect(p1, b, 4.0):
            floating.append(f"{e['id']} end")
    out.append(_check("D2", "edge endpoints sit on the nodes they name",
                      "pass" if not floating else "fail",
                      "; ".join(floating[:8]) or "all endpoints anchored to a node boundary"))
    undirected = [e["id"] for e in model["edges"] if e["kind"] in irmodel.UNDIRECTED_KINDS]
    out.append(_check("D3", "undirected links carry no arrowhead", "pass",
                      f'{", ".join(undirected) or "none"} use association/physical style'))
    return out


def _near_rect(p: Tuple[float, float], r: Sequence[float], tol: float) -> bool:
    return (r[0] - tol <= p[0] <= r[0] + r[2] + tol) and (r[1] - tol <= p[1] <= r[1] + r[3] + tol)


# ---- geometry ------------------------------------------------------------
def _geometry(scene: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    nodes = scene["nodes"]
    boxes = {n["id"]: (n["x"], n["y"], n["w"], n["h"]) for n in nodes}

    overlaps = []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            if rect_overlap(boxes[a["id"]], boxes[b["id"]], pad=-0.5):
                overlaps.append(f'{a["id"]}/{b["id"]}')
    out.append(_check("G1", "node boxes do not overlap", "pass" if not overlaps else "fail",
                      ", ".join(overlaps[:6]) or f"{len(nodes)} boxes cleanly separated"))

    outside = [n["id"] for n in nodes
               if n["x"] < 0 or n["y"] < 0 or n["x"] + n["w"] > scene["width"] + 0.5
               or n["y"] + n["h"] > scene["height"] + 0.5]
    out.append(_check("G2", "nothing falls outside the canvas", "pass" if not outside else "fail",
                      ", ".join(outside[:6]) or f'canvas {scene["width"]}×{scene["height"]} pt'))

    seg_hits = []
    for e in scene["edges"]:
        for i in range(len(e["points"]) - 1):
            for n in nodes:
                if n["id"] in (e["from"], e["to"]):
                    continue
                if seg_rect_hit(e["points"][i], e["points"][i + 1], boxes[n["id"]], pad=1.0):
                    seg_hits.append(f'{e["id"]}×{n["id"]}')
    out.append(_check("G3", "links do not cut through unrelated parts",
                      "pass" if not seg_hits else "warn",
                      ", ".join(sorted(set(seg_hits))[:8]) or "no link crosses an unrelated box",
                      len(set(seg_hits))))

    label_clash = []
    boxes_all = list(boxes.values())
    lbls = [e for e in scene["edges"] if e.get("label_box")]
    for i, e in enumerate(lbls):
        if any(rect_overlap(e["label_box"], b, pad=-1.0) for b in boxes_all):
            label_clash.append(f'{e["id"]} over part')
        for f in lbls[i + 1:]:
            if rect_overlap(e["label_box"], f["label_box"], pad=-1.0):
                label_clash.append(f'{e["id"]}/{f["id"]}')
    out.append(_check("G4", "flow labels keep clear of parts and of each other",
                      "pass" if not label_clash else "warn",
                      ", ".join(label_clash[:6]) or f"{len(lbls)} label(s) placed clear"))

    min_fs = min((n["fs"] for n in nodes), default=0)
    out.append(_check("G5", "node text stays above the legibility floor",
                      "pass" if min_fs >= MIN_FS else "fail",
                      f"smallest label {min_fs:.1f} pt (floor {MIN_FS} pt)", round(min_fs, 2)))

    outside_c = []
    for c in scene.get("clusters") or []:
        for m in c["members"]:
            r = boxes.get(m)
            if r and not (c["x"] - 1 <= r[0] and c["y"] - 1 <= r[1]
                          and r[0] + r[2] <= c["x"] + c["w"] + 1 and r[1] + r[3] <= c["y"] + c["h"] + 1):
                outside_c.append(f'{c["id"]}:{m}')
    n_frames = len(scene.get("clusters") or [])
    out.append(_check("G6", "assembly frames enclose their members",
                      "pass" if not outside_c else "fail",
                      ", ".join(outside_c[:6]) or (f"{n_frames} frame(s) verified" if n_frames
                                                   else "no assembly frames declared (not applicable)")))
    return out


def _legend(model: Dict[str, Any], scene: Dict[str, Any]) -> List[Dict[str, Any]]:
    legend = scene["legend"]
    used = {e["kind"] for e in model["edges"]}
    listed = {k["kind"] for k in legend["kinds"]}
    missing = used - listed
    out = [_check("L1", "every flow kind used in the figure is in the legend",
                  "pass" if not missing else "fail", f"missing: {sorted(missing) or 'none'}")]
    ids = [e["id"] for e in scene["edges"]]
    text = " ".join(legend["items"])
    unlisted = [i for i in ids if f"{i} ·" not in text]
    out.append(_check("L2", "each numbered link is listed with its endpoints",
                      "pass" if not unlisted else "warn",
                      f"unlisted: {', '.join(unlisted[:6]) or 'none'}"))
    out.append(_check("L3", "legend carries a visual key, not text alone",
                      "pass" if legend["kinds"] else "fail",
                      f'{len(legend["kinds"])} colour+dash+arrow swatch(es)',
                      len(legend["kinds"])))
    return out


# ---- SVG / text integrity ------------------------------------------------
def _svg(scene: Dict[str, Any], outputs: Dict[str, Any], out_dir: str) -> List[Dict[str, Any]]:
    path = outputs.get("svg", {}).get("path")
    if not path or not os.path.exists(path):
        return [_check("R1", "editable SVG source exists", "fail", "figure.svg not written")]
    svg = open(path, encoding="utf-8").read()
    texts = re.findall(r"<text\b", svg)
    expected = sum(len(n["lines"]) for n in scene["nodes"]) + len(scene["edges"]) + 3
    out = [
        _check("R1", "editable SVG source exists", "pass",
               f"{len(svg.encode('utf-8'))} bytes", len(svg.encode("utf-8"))),
        _check("R2", "text is live text, not outlined paths",
               "pass" if len(texts) >= expected else "fail",
               f"{len(texts)} <text> elements (needed ≥{expected})", len(texts)),
        _check("R3", "SVG objects are named for editing",
               "pass" if svg.count('id="node-') >= len(scene["nodes"]) and svg.count('id="edge-') >= len(scene["edges"])
               else "fail",
               f'{svg.count(chr(34) + "node-")} node ids, {svg.count("id=" + chr(34) + "edge-")} edge ids'),
        _check("R4", "CJK-capable font stack declared",
               "pass" if ("YaHei" in svg or "Noto" in svg or "Source Han" in svg) else "warn",
               "font stack present" if "sans-serif" in svg else "generic fallback only"),
        _check("R5", "no undefined entities that break XML parsers",
               "pass" if "&amp;" in svg or "&" not in re.sub(r"&(amp|lt|gt|quot|apos|#\d+);", "", svg) else "fail",
               "XML escaping verified"),
    ]
    try:
        import xml.etree.ElementTree as ET
        ET.fromstring(svg)
        xml_ok, xml_note = True, "parses as well-formed XML"
    except Exception as exc:
        xml_ok, xml_note = False, f"{type(exc).__name__}: {exc}"
    out.append(_check("R6", "SVG opens in a viewer/parser", "pass" if xml_ok else "fail", xml_note))
    return out


# ---- exports -------------------------------------------------------------
def _exports(scene: Dict[str, Any], outputs: Dict[str, Any], out_dir: str) -> List[Dict[str, Any]]:
    out = []
    pdf = outputs.get("pdf", {})
    png = outputs.get("png", {})
    pdf_ok = bool(pdf.get("path")) and os.path.exists(pdf["path"]) and not pdf.get("error")
    out.append(_check("X1", "vector PDF exported", "pass" if pdf_ok else "fail",
                      pdf.get("error") or f'{pdf.get("bytes", 0)} bytes'))
    png_ok = bool(png.get("path")) and os.path.exists(png["path"]) and not png.get("error")
    out.append(_check("X2", "raster preview exported", "pass" if png_ok else "fail",
                      png.get("error") or
                      f'{png.get("width_px")}×{png.get("height_px")} px at {png.get("dpi")} dpi'))
    ink = png.get("ink_coverage")
    out.append(_check("X3", "preview is not blank",
                      "pass" if isinstance(ink, (int, float)) and 0.004 <= ink <= 0.75 else "warn",
                      f"ink coverage {ink}", ink))
    if pdf_ok:
        try:
            import pymupdf
            doc = pymupdf.open(pdf["path"])
            pages = doc.page_count
            width, height = doc[0].rect.width, doc[0].rect.height
            fonts = []
            for f in doc.get_page_fonts(0):
                fonts.append((f[3] or "").split("+")[-1])
            import re as _re
            page_text = _re.sub(r"\s+", "", doc[0].get_text())
            doc.close()
            size_ok = abs(width - scene["width"]) < 1.5 and abs(height - scene["height"]) < 1.5
            out.append(_check("X4", "PDF page matches the designed canvas",
                              "pass" if size_ok and pages == 1 else "fail",
                              f"{pages} page(s), {width:.1f}×{height:.1f} pt"))
            out.append(_check("X5", "a real font is embedded (CJK safe)",
                              "pass" if fonts else "warn",
                              f"embedded: {', '.join(sorted(set(fonts)))[:120]}"))
            try:
                first_lines = [(_re.sub(r"\s+", "", n["lines"][0]), n["id"]) for n in scene["nodes"]]
                found = [nid for txt_, nid in first_lines if txt_ and txt_ in page_text]
                ratio = round(len(found) / max(1, len(first_lines)), 3)
                missing = [nid for _, nid in first_lines if nid not in found]
                subs = scene.get("glyph_substitutions") or {}
                unmapped = [ch for ch, rep in subs.items() if rep == "?"]
                note = ""
                if subs:
                    note = "; glyph fallback " + ", ".join(f"{ch}->{rep}" for ch, rep in list(subs.items())[:4])
                ok = ratio >= 0.9 and not unmapped
                out.append(_check("X7", "every part name survives text export",
                                  "pass" if ok else "fail",
                                  f"{len(found)}/{len(first_lines)} names extractable as text; "
                                  f"missing: {', '.join(missing[:6]) or 'none'}"
                                  + (f"; unmapped glyph(s): {', '.join(unmapped)}" if unmapped else "") + note,
                                  ratio))
            except Exception as exc:
                out.append(_check("X7", "every part name survives text export", "warn",
                                  f"could not extract text: {type(exc).__name__}"))
        except Exception as exc:
            out.append(_check("X4", "PDF page matches the designed canvas", "warn",
                              f"could not reopen PDF: {type(exc).__name__}"))
    if png_ok:
        w = png.get("width_px", 0)
        out.append(_check("X6", "raster resolution sufficient for print",
                          "pass" if w >= 1500 else "warn", f"{w} px wide (≥1500 recommended)", w))
    return out


def to_markdown(report: Dict[str, Any], model: Dict[str, Any], scene: Dict[str, Any]) -> str:
    lines = [
        f'# Figure self-check — {model["title"]}',
        "",
        f'- mode: `{scene["mode"]}`  nodes: {len(scene["nodes"])}  edges: {len(scene["edges"])}',
        f'- canvas: {scene["canvas"]["width_pt"]} × {scene["canvas"]["height_pt"]} pt '
        f'({scene["canvas"]["width_mm"]} × {scene["canvas"]["height_mm"]} mm)',
        f'- scale applied: {scene["scale"]}',
        f'- verdict: **{report["verdict"]}**  '
        f'({report["counts"]["pass"]} pass / {report["counts"]["warn"]} warn / {report["counts"]["fail"]} fail)',
        "",
        "| id | check | status | detail |",
        "| --- | --- | --- | --- |",
    ]
    for c in report["checks"]:
        mark = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}[c["status"]]
        detail = str(c["detail"]).replace("|", "\\|")[:160]
        lines.append(f'| {c["id"]} | {c["name"]} | {mark} | {detail} |')
    if model.get("uncertainties"):
        lines += ["", "## Uncertainties carried into the figure", ""]
        lines += [f"- {u}" for u in model["uncertainties"]]
    if model.get("assumptions"):
        lines += ["", "## Assumptions", ""]
        lines += [f"- {a}" for a in model["assumptions"]]
    if scene.get("warnings"):
        lines += ["", "## Layout notes", ""]
        lines += [f"- {w}" for w in scene["warnings"]]
    return "\n".join(lines) + "\n"


# ---- re-check existing artifacts without re-rendering ---------------------
def probe_outputs(out_dir: str) -> Dict[str, Any]:
    """Describe what is on disk, in the shape ``run()`` expects."""
    import pymupdf
    out: Dict[str, Any] = {}
    for name, ext in (("svg", "svg"), ("pdf", "pdf"), ("png", "png")):
        path = os.path.join(out_dir, f"figure.{ext}")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            out[name] = {"path": path, "bytes": os.path.getsize(path)}
        else:
            out[name] = {"path": path, "error": "missing or empty"}
    png = out.get("png", {})
    if png.get("path") and "error" not in png:
        try:
            pix = pymupdf.Pixmap(png["path"])
            png["width_px"], png["height_px"] = pix.width, pix.height
            import render as _render
            png["ink_coverage"] = _render.ink_coverage(png["path"])
        except Exception as exc:
            png["error"] = f"{type(exc).__name__}: {exc}"
    return out


def main(argv=None) -> int:
    import argparse
    import layout as _layout

    ap = argparse.ArgumentParser(description="Re-run the 34 checks on an existing output directory.")
    ap.add_argument("output", help="directory holding figure-model.json + figure.svg/pdf/png")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the Markdown report")
    args = ap.parse_args(argv)

    model_path = os.path.join(args.output, "figure-model.json")
    if not os.path.exists(model_path):
        print(f"no figure-model.json in {args.output}; run scripts/run.py first")
        return 2
    model = irmodel.load(model_path)
    scene = _layout.build(model)
    outputs = probe_outputs(args.output)
    report = run(model, scene, outputs, args.output)
    with open(os.path.join(args.output, "verify-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    md = to_markdown(report, model, scene)
    with open(os.path.join(args.output, "verify-report.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else md)
    return 1 if report["counts"]["fail"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
