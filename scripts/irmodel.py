"""Evidence-linked intermediate representation (IR) for apparatus / route figures.

The IR is deliberately small and JSON-only so that a human or an agent can write
it by hand, diff it, review it, and re-render from it. Version 1 models
(``nodes`` + ``edges`` only, as used by the first release) remain valid: every
new field has a documented default.

Schema (v2), all keys optional unless marked *:

    schema      "apparatus-route/2" (v1 accepted, upgraded on load)
    mode        "route" | "apparatus" | "flow" (default "route")
    title*      figure title
    subtitle    secondary line under the title
    sources     [{id, locator, quote}] evidence registry
    langs       "zh" | "en" | "bi"  legend/label language (default "bi")
    nodes*      [{id*, label*, source*, kind, shape, group, lane, order, step,
                  count, cluster, ports[], pos, note}]
    edges*      [{id, from*, to*, kind*, source*, label, from_port, to_port,
                  uncertain}]
    clusters    [{id*, label, members[], source, cols}]
    lanes       [{id*, label}]  (route mode swimlanes)
    kind_labels {kind: "custom label"}  (legend override)
    uncertainties [str]
    assumptions   [str]

This module performs *structural* validation only. It never decides whether a
connection is scientifically justified: a missing port stays missing, and an
edge whose endpoints are unknown is an error rather than a silent guess.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCHEMA_ID = "apparatus-route/2"

#: Every edge kind the renderers know how to draw. Color + dash + arrowhead are
#: double encoded so a figure stays readable in greyscale print.
EDGE_KINDS: Dict[str, Dict[str, Any]] = {
    "material":    {"color": "#1b6ca8", "dash": "",        "arrow": "solid",  "zh": "物料",   "en": "Material"},
    "energy":      {"color": "#d1701f", "dash": "7,4",     "arrow": "solid",  "zh": "能量",   "en": "Energy"},
    "signal":      {"color": "#7b4b94", "dash": "2,3",     "arrow": "solid",  "zh": "信号",   "en": "Signal"},
    "data":        {"color": "#7b4b94", "dash": "2,3",     "arrow": "solid",  "zh": "数据",   "en": "Data"},
    "control":     {"color": "#8a5a1c", "dash": "9,3,2,3", "arrow": "solid",  "zh": "控制",   "en": "Control"},
    "electrical":  {"color": "#8a5a1c", "dash": "9,3,2,3", "arrow": "solid",  "zh": "电气",   "en": "Electrical"},
    "optical":     {"color": "#c23b5a", "dash": "",        "arrow": "solid",  "zh": "光路",   "en": "Optical"},
    "physical":    {"color": "#525d68", "dash": "",        "arrow": "none",   "zh": "物理连接", "en": "Physical"},
    "fluid":       {"color": "#1b6ca8", "dash": "",        "arrow": "solid",  "zh": "流体",   "en": "Fluid"},
    "gas":         {"color": "#2f8f9d", "dash": "1,3",     "arrow": "solid",  "zh": "气路",   "en": "Gas"},
    "recycle":     {"color": "#25745c", "dash": "6,4",     "arrow": "solid",  "zh": "回流",   "en": "Recycle"},
    "waste":       {"color": "#7a4a24", "dash": "3,3",     "arrow": "solid",  "zh": "废料",   "en": "Waste"},
    "sequence":    {"color": "#4b616e", "dash": "",        "arrow": "solid",  "zh": "顺序",   "en": "Sequence"},
    "dependency":  {"color": "#4b616e", "dash": "5,3",     "arrow": "solid",  "zh": "依赖",   "en": "Dependency"},
    "branch":      {"color": "#2c7a7b", "dash": "6,3",     "arrow": "solid",  "zh": "分支",   "en": "Branch"},
    "association": {"color": "#6f777f", "dash": "5,4",     "arrow": "none",   "zh": "关联",   "en": "Association"},
    "activation":  {"color": "#25745c", "dash": "",        "arrow": "solid",  "zh": "激活",   "en": "Activation"},
    "inhibition":  {"color": "#ad454b", "dash": "",        "arrow": "tee",    "zh": "抑制",   "en": "Inhibition"},
}

ARROW_KINDS = {k for k, v in EDGE_KINDS.items() if v["arrow"] != "none"}
UNDIRECTED_KINDS = {k for k, v in EDGE_KINDS.items() if v["arrow"] == "none"}

#: Kinds that mean "this edge closes a loop"; the layered layout draws them as a
#: return path instead of a forward column jump.
BACK_KINDS = {"recycle", "feedback", "return"}

NODE_SHAPES = {"rounded", "box", "diamond", "capsule", "cylinder", "hexagon", "circle"}

DEFAULT_SHAPE_BY_KIND = {
    "component": "box",
    "apparatus": "box",
    "instrument": "rounded",
    "step": "rounded",
    "operation": "rounded",
    "decision": "diamond",
    "condition": "diamond",
    "milestone": "capsule",
    "stage": "capsule",
    "reservoir": "cylinder",
    "vessel": "cylinder",
    "reagent": "cylinder",
    "waste": "hexagon",
    "note": "box",
}


def load(path: str | Path) -> Dict[str, Any]:
    """Read and normalise a model file without mutating the source on disk."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return normalise(raw)


def normalise(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Fill documented defaults so downstream code never branches on absence."""
    m = dict(raw or {})
    m["schema"] = SCHEMA_ID
    mode = str(m.get("mode") or "route").lower()
    if mode not in {"route", "flow", "apparatus"}:
        raise ValueError(f"mode must be route | flow | apparatus, got {mode!r}")
    m["mode"] = mode
    m["title"] = str(m.get("title") or "Figure")
    m["langs"] = str(m.get("langs") or "bi")

    sources: List[Dict[str, Any]] = []
    for i, s in enumerate(m.get("sources") or [], 1):
        if isinstance(s, str):
            sources.append({"id": f"S{i}", "locator": s, "quote": ""})
        else:
            sources.append({
                "id": str(s.get("id") or f"S{i}"),
                "locator": str(s.get("locator") or ""),
                "quote": str(s.get("quote") or ""),
            })
    m["sources"] = sources

    nodes: List[Dict[str, Any]] = []
    seen = set()
    for i, n in enumerate(m.get("nodes") or [], 1):
        nid = str(n.get("id") or f"n{i}").strip()
        if nid in seen:
            raise ValueError(f"duplicate node id {nid!r}; ids must be unique")
        seen.add(nid)
        kind = str(n.get("kind") or ("component" if mode == "apparatus" else "step")).lower()
        node = {
            "id": nid,
            "label": str(n.get("label") or "").strip(),
            "source": str(n.get("source") or "").strip(),
            "kind": kind,
            "shape": str(n.get("shape") or DEFAULT_SHAPE_BY_KIND.get(kind, "rounded")).lower(),
            "group": str(n.get("group") or "").strip(),
            "lane": n.get("lane"),
            "order": n.get("order"),
            "step": str(n.get("step")).strip() if n.get("step") not in (None, "") else "",
            "count": n.get("count"),
            "cluster": str(n.get("cluster") or "").strip(),
            "note": str(n.get("note") or "").strip(),
            "ports": [],
            "pos": None,
        }
        if isinstance(n.get("pos"), (list, tuple)) and len(n["pos"]) == 2:
            try:
                node["pos"] = (float(n["pos"][0]), float(n["pos"][1]))
            except (TypeError, ValueError):
                raise ValueError(f"node {nid!r}: pos must be two numbers")
        for p in n.get("ports") or []:
            side = str(p.get("side") or "").lower()
            if side not in {"left", "right", "top", "bottom"}:
                raise ValueError(f"node {nid!r}: port side must be left/right/top/bottom, got {side!r}")
            node["ports"].append({
                "id": str(p.get("id") or f"p{len(node['ports']) + 1}"),
                "side": side,
                "role": str(p.get("role") or "").strip(),
            })
        nodes.append(node)
    if not (1 <= len(nodes) <= 36):
        raise ValueError("provide 1 to 36 source-backed nodes; split larger figures into panels")
    m["nodes"] = nodes

    by_id = {n["id"]: n for n in nodes}
    edges: List[Dict[str, Any]] = []
    for i, e in enumerate(m.get("edges") or [], 1):
        frm, to = str(e.get("from") or ""), str(e.get("to") or "")
        if frm not in by_id or to not in by_id:
            raise ValueError(f"edge {i} refers to an unknown node: {frm!r} -> {to!r}")
        kind = str(e.get("kind") or "sequence").lower()
        if kind not in EDGE_KINDS:
            raise ValueError(f"edge {frm}->{to}: unsupported kind {kind!r}; see references/ir-spec.md")
        eid = str(e.get("id") or f"E{len(edges) + 1}")
        if any(x["id"] == eid for x in edges):
            eid = f"E{len(edges) + 1}"
        fp, tp = e.get("from_port"), e.get("to_port")
        for port, node_ref in ((fp, by_id[frm]), (tp, by_id[to])):
            if port and port not in {p["id"] for p in node_ref["ports"]}:
                raise ValueError(
                    f"edge {eid}: port {port!r} is not declared on node {node_ref['id']!r}; "
                    "declare it in the node's ports or drop the port reference"
                )
        edges.append({
            "id": eid,
            "from": frm,
            "to": to,
            "kind": kind,
            "source": str(e.get("source") or "").strip(),
            "label": str(e.get("label") or "").strip(),
            "from_port": fp,
            "to_port": tp,
            "uncertain": bool(e.get("uncertain") or False),
        })
    m["edges"] = edges

    clusters: List[Dict[str, Any]] = []
    for i, c in enumerate(m.get("clusters") or [], 1):
        members = [str(x) for x in (c.get("members") or [])]
        unknown = [x for x in members if x not in by_id]
        if unknown:
            raise ValueError(f"cluster {c.get('id')!r} lists unknown members: {unknown}")
        clusters.append({
            "id": str(c.get("id") or f"C{i}"),
            "label": str(c.get("label") or ""),
            "members": members,
            "source": str(c.get("source") or ""),
            "cols": c.get("cols"),
        })
    m["clusters"] = clusters

    m["lanes"] = [{"id": str(l.get("id")), "label": str(l.get("label") or l.get("id"))}
                  for l in (m.get("lanes") or []) if isinstance(l, dict) and l.get("id")]
    m["kind_labels"] = {str(k).lower(): str(v) for k, v in (m.get("kind_labels") or {}).items()}
    m["uncertainties"] = [str(x) for x in (m.get("uncertainties") or [])]
    m["assumptions"] = [str(x) for x in (m.get("assumptions") or [])]
    m["details"] = [d for d in (m.get("details") or []) if isinstance(d, dict) and d.get("members")]
    m["_order"] = [n["id"] for n in nodes]
    return m


def kind_label(model: Dict[str, Any], kind: str) -> str:
    """Legend text for an edge kind, honouring per-model overrides."""
    override = model.get("kind_labels", {}).get(kind)
    if override:
        return override
    spec = EDGE_KINDS[kind]
    langs = model.get("langs", "bi")
    if langs == "zh":
        return spec["zh"]
    if langs == "en":
        return spec["en"]
    return f'{spec["zh"]} {spec["en"]}'


def source_coverage(model: Dict[str, Any]) -> Dict[str, Any]:
    """How much of the figure is anchored to a registered source.

    A source locator is accepted either as a registry id ("S3") or as a free
    text locator ("methods.md L12"). Free text is counted but flagged, because
    only registry ids can be cross-checked against the source list.
    """
    ids = {s["id"] for s in model.get("sources", [])}
    elements = [("node", n["id"], n["source"]) for n in model["nodes"]]
    elements += [("edge", e["id"], e["source"]) for e in model["edges"]]
    elements += [("cluster", c["id"], c["source"]) for c in model["clusters"]]
    missing = [f"{t}:{i}" for t, i, s in elements if not s]
    unregistered = [f"{t}:{i}" for t, i, s in elements if s and s not in ids and not _looks_like_locator(s)]
    referenced = {s for _, _, s in elements if s in ids}
    unused = sorted(ids - referenced)
    total = len(elements)
    return {
        "elements": total,
        "with_locator": total - len(missing),
        "coverage": round((total - len(missing)) / total, 3) if total else 1.0,
        "missing_locator": missing,
        "unregistered_locator": unregistered,
        "unused_sources": unused,
    }


def _looks_like_locator(text: str) -> bool:
    """Free-text locators are accepted when they look like a pointer, not prose."""
    t = text.strip()
    if len(t) > 90:
        return False
    return any(tok in t for tok in ("p.", "L", "Fig", "Table", "§", "#", ":", "第", "页", "行", "图", "表"))


def diff_models(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    """Structural change record between two revisions of the same figure.

    The record is intentionally explicit about *what changed*, so a reviewer can
    re-draw the figure from either model and see exactly which claim moved.
    """
    def index(model, key):
        return {item["id"]: item for item in model.get(key, [])}

    out: Dict[str, Any] = {"nodes": {}, "edges": {}, "clusters": {}}
    for key, fields in (("nodes", ("label", "kind", "group", "count", "step", "source", "shape")),
                        ("edges", ("from", "to", "kind", "label", "source", "uncertain")),
                        ("clusters", ("label", "members"))):
        a, b = index(old, key), index(new, key)
        out[key]["added"] = sorted(set(b) - set(a))
        out[key]["removed"] = sorted(set(a) - set(b))
        modified = []
        for eid in sorted(set(a) & set(b)):
            changed = {f: {"from": a[eid].get(f), "to": b[eid].get(f)}
                       for f in fields if a[eid].get(f) != b[eid].get(f)}
            if changed:
                modified.append({"id": eid, "changes": changed})
        out[key]["modified"] = modified
    out["title_changed"] = {"from": old.get("title"), "to": new.get("title")}
    out["uncertainties_added"] = [u for u in new.get("uncertainties", []) if u not in old.get("uncertainties", [])]
    out["uncertainties_removed"] = [u for u in old.get("uncertainties", []) if u not in new.get("uncertainties", [])]
    out["counts"] = {
        "nodes": {"from": len(old.get("nodes", [])), "to": len(new.get("nodes", []))},
        "edges": {"from": len(old.get("edges", [])), "to": len(new.get("edges", []))},
    }
    out["is_empty"] = not any(
        out[k][op] for k in ("nodes", "edges", "clusters") for op in ("added", "removed", "modified")
    )
    return out


def collect_issues(model: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Non-fatal findings: things a competent author should look at twice."""
    errors: List[str] = []
    warnings: List[str] = []
    cov = source_coverage(model)
    if cov["missing_locator"]:
        warnings.append(f"{len(cov['missing_locator'])} element(s) carry no source locator")
    if cov["unused_sources"]:
        warnings.append(f"registered source(s) unused: {', '.join(cov['unused_sources'])}")
    for n in model["nodes"]:
        if n["shape"] not in NODE_SHAPES:
            errors.append(f"node {n['id']}: unknown shape {n['shape']!r}")
        if n["count"] is not None:
            try:
                if int(n["count"]) < 1:
                    errors.append(f"node {n['id']}: count must be >= 1")
            except (TypeError, ValueError):
                errors.append(f"node {n['id']}: count must be an integer")
        if n["ports"] and model["mode"] == "route":
            warnings.append(f"node {n['id']}: ports are ignored in route mode")
    for e in model["edges"]:
        if e["from"] == e["to"]:
            warnings.append(f"edge {e['id']}: self loop ({e['from']}) - render as a note unless the source says so")
        if e["kind"] in UNDIRECTED_KINDS and e["label"]:
            pass
    if not model["edges"]:
        warnings.append("no edges: the figure will be a component table, not a diagram")
    return errors, warnings
