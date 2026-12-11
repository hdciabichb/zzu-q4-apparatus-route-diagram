"""Deterministic geometry for apparatus diagrams and technical routes.

Two layout modes share one scene format:

``route``      layered left-to-right flow (steps, milestones, decisions,
               recycle loops) driven by longest-path rank + optional swimlanes.
``apparatus``  cluster-aware component placement plus port-anchored Manhattan
               routing, for physical rigs (vessels, instruments, tubing).

Everything is computed in PostScript points (1 pt = 1/72 inch) so the PDF export
is 1:1 and the SVG export matches it. A single uniform ``scale`` is applied at the
end when the natural canvas is wider than the target paper width; fonts scale with
the geometry, so proportions never drift.
"""
from __future__ import annotations

import hashlib
import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from textmetrics import SVG_FONT_STACK, has_cjk, metrics as M
from irmodel import BACK_KINDS, EDGE_KINDS, UNDIRECTED_KINDS

# ---- visual theme ---------------------------------------------------------
INK = "#1f2a33"
MUTED = "#5d6971"
BORDER = "#7b8992"
BAND = "#f6f8f9"
HALO = "#ffffff"

FILLS = ("#e7f0ee", "#e9eff7", "#f8efe0", "#efe9f6", "#eef2e4", "#e4eff3")
KIND_FILLS = {
    "component": "#e9eff7",
    "apparatus": "#e9eff7",
    "instrument": "#eef2e4",
    "step": "#e7f0ee",
    "operation": "#e7f0ee",
    "decision": "#f8efe0",
    "condition": "#f8efe0",
    "milestone": "#efe9f6",
    "stage": "#efe9f6",
    "reservoir": "#e4eff3",
    "vessel": "#e4eff3",
    "reagent": "#e4eff3",
    "waste": "#f4ece4",
    "note": "#f5f6f7",
}

TOP = 24.0
NODE_FS = 10.2
TITLE_FS = 17.0
SUB_FS = 9.6
LEGEND_FS = 8.6
EDGE_FS = 8.4
BADGE_FS = 7.2
SMALL_FS = 8.2
MIN_FS = 7.2
NODE_PAD = 8.5
GAP_X = 40.0
STACK_GAP = 12.0
BAND_GAP = 16.0
CL_GAP = 15.0
CL_COL_GAP = 30.0
CL_PAD = 13.0
CL_ROW_GAP = 30.0
CL_BAND_GAP = 30.0
PAPER_W = 842.0          # A4 landscape width in points
MAX_SCALE_W = 1188.0     # beyond this we warn instead of shrinking further

_ARROW_LEN = 7.4
_ARROW_W = 5.0


# ---- small geometric helpers ---------------------------------------------
def rect_overlap(a: Sequence[float], b: Sequence[float], pad: float = 0.0) -> bool:
    return not (
        a[0] + a[2] + pad <= b[0]
        or b[0] + b[2] + pad <= a[0]
        or a[1] + a[3] + pad <= b[1]
        or b[1] + b[3] + pad <= a[1]
    )


def seg_rect_hit(p: Tuple[float, float], q: Tuple[float, float],
                 r: Sequence[float], pad: float = 0.0) -> bool:
    """Liang-Barsky clipping test between a segment and an axis-aligned rect."""
    x0, y0, w, h = r[0] - pad, r[1] - pad, r[2] + 2 * pad, r[3] + 2 * pad
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for num, den in ((x0 - p[0], dx), (p[0] - (x0 + w), -dx), (y0 - p[1], dy), (p[1] - (y0 + h), -dy)):
        if abs(den) < 1e-12:
            if num > 0:
                return False
        else:
            t = num / den
            if den > 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def poly_len(pts: Sequence[Tuple[float, float]]) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def point_at(pts: Sequence[Tuple[float, float]], frac: float) -> Tuple[float, float, float, float]:
    """Point + unit tangent at a fraction of the polyline length."""
    total = poly_len(pts) or 1e-6
    target = max(0.0, min(1.0, frac)) * total
    acc = 0.0
    for i in range(len(pts) - 1):
        seg = math.dist(pts[i], pts[i + 1])
        if acc + seg >= target:
            t = (target - acc) / (seg or 1e-6)
            x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t
            y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t
            ux = (pts[i + 1][0] - pts[i][0]) / (seg or 1e-6)
            uy = (pts[i + 1][1] - pts[i][1]) / (seg or 1e-6)
            return x, y, ux, uy
        acc += seg
    x0, y0 = pts[-2]
    x1, y1 = pts[-1]
    d = math.dist((x0, y0), (x1, y1)) or 1e-6
    return x1, y1, (x1 - x0) / d, (y1 - y0) / d


def dedupe(pts: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
    out: List[Tuple[float, float]] = []
    for p in pts:
        if not out or math.dist(out[-1], p) > 0.6:
            out.append((round(p[0], 3), round(p[1], 3)))
    return out


def chamfer(pts: Sequence[Tuple[float, float]], radius: float = 6.0) -> List[Tuple[float, float]]:
    """Replace sharp corners with a 45-degree cut so orthogonal paths read cleanly."""
    pts = dedupe(pts)
    if len(pts) < 3:
        return list(pts)
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        prev, cur, nxt = out[-1], pts[i], pts[i + 1]
        d1 = math.dist(prev, cur)
        d2 = math.dist(cur, nxt)
        r = min(radius, d1 * 0.42, d2 * 0.42)
        if r < 0.8:
            out.append(cur)
            continue
        ax = cur[0] + (prev[0] - cur[0]) / (d1 or 1) * r
        ay = cur[1] + (prev[1] - cur[1]) / (d1 or 1) * r
        bx = cur[0] + (nxt[0] - cur[0]) / (d2 or 1) * r
        by = cur[1] + (nxt[1] - cur[1]) / (d2 or 1) * r
        out.extend([(ax, ay), (bx, by)])
    out.append(pts[-1])
    return dedupe(out)


def crossings(pts: Sequence[Tuple[float, float]], boxes: Iterable[Sequence[float]]) -> int:
    n = 0
    for i in range(len(pts) - 1):
        for box in boxes:
            if seg_rect_hit(pts[i], pts[i + 1], box, pad=2.0):
                n += 1
    return n


# ---- node sizing ----------------------------------------------------------
def _shape_bounds(shape: str, w: float, h: float) -> Tuple[float, float]:
    if shape == "diamond":
        return w * 1.18, h * 1.34
    if shape == "circle":
        d = max(w, h)
        return d, d
    if shape == "cylinder":
        return w, h + 9.0
    if shape == "hexagon":
        return w + 12.0, h
    return w, h


def size_node(node: Dict[str, Any], max_text_w: float, min_w: float, min_h: float) -> Dict[str, Any]:
    fs = NODE_FS
    lines = M.wrap(node["label"], fs, max_text_w)
    while len(lines) > 3 and fs > 8.8:
        fs = round(fs - 0.4, 2)
        lines = M.wrap(node["label"], fs, max_text_w)
    text_w = max((M.width(l, fs) for l in lines), default=0.0)
    w = max(min_w, text_w + 2 * NODE_PAD)
    h = max(min_h, M.wrapped_height(lines, fs) + 13.0)
    w, h = _shape_bounds(node["shape"], w, h)
    return {"w": round(w, 3), "h": round(h, 3), "lines": lines, "fs": fs}


def node_fill(node: Dict[str, Any]) -> str:
    kind = node.get("kind", "step")
    if kind in KIND_FILLS and kind not in ("component", "apparatus"):
        return KIND_FILLS[kind]
    key = node.get("cluster") or node.get("group") or ""
    if kind in ("component", "apparatus") and not key:
        return KIND_FILLS["component"]
    if key:
        return FILLS[int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:2], 16) % len(FILLS)]
    return FILLS[0]


# ---- rank computation -----------------------------------------------------
def layered_ranks(ids: Sequence[str], edges: Sequence[Dict[str, Any]],
                  back_kinds: Iterable[str] = ("recycle", "feedback", "return")) -> Dict[str, int]:
    """Longest-path layering with Tarjan SCC collapse; recycle edges are excluded."""
    back = set(back_kinds)
    fwd = [e for e in edges if e["from"] != e["to"] and e["kind"] not in back]
    adj: Dict[str, List[str]] = {i: [] for i in ids}
    for e in fwd:
        adj[e["from"]].append(e["to"])

    index: Dict[str, int] = {}
    low: Dict[str, int] = {}
    on_stack: set = set()
    stack: List[str] = []
    comps: List[List[str]] = []
    counter = [0]

    for root in ids:
        if root in index:
            continue
        work: List[Tuple[str, int]] = [(root, 0)]
        while work:
            v, pi = work.pop()
            if pi == 0:
                index[v] = low[v] = counter[0]
                counter[0] += 1
                stack.append(v)
                on_stack.add(v)
            recurse = False
            for i in range(pi, len(adj[v])):
                w = adj[v][i]
                if w not in index:
                    work.append((v, i + 1))
                    work.append((w, 0))
                    recurse = True
                    break
                if w in on_stack:
                    low[v] = min(low[v], index[w])
            if recurse:
                continue
            if low[v] == index[v]:
                comp: List[str] = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                comps.append(comp)
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[v])

    owner = {nid: c for c, comp in enumerate(comps) for nid in comp}
    deps: Dict[int, set] = {c: set() for c in range(len(comps))}
    for e in fwd:
        a, b = owner[e["from"]], owner[e["to"]]
        if a != b:
            deps[b].add(a)
    depth: Dict[int, int] = {}

    def rank(c: int) -> int:
        if c not in depth:
            depth[c] = 0 if not deps[c] else 1 + max(rank(p) for p in deps[c])
        return depth[c]

    for c in list(deps):
        rank(c)
    if not depth:
        return {nid: 0 for nid in ids}

    # Pull every node as close as possible to its successors ("as late as
    # possible"). Plain longest-path layering parks an input that only feeds a far
    # downstream step in the first column, which draws long misleading links.
    succ: Dict[int, set] = {c: set() for c in deps}
    for e in fwd:
        a, b = owner[e["from"]], owner[e["to"]]
        if a != b:
            succ[a].add(b)
    maxd = max(depth.values())
    latest: Dict[int, int] = {}
    for c in sorted(deps, key=lambda k: depth[k], reverse=True):
        if not succ[c]:
            latest[c] = maxd
        else:
            latest[c] = max(depth[c], min(latest[t] for t in succ[c]) - 1)
    return {nid: latest[owner[nid]] for nid in ids}


# ---- route layout ---------------------------------------------------------
def build_route(model: Dict[str, Any]) -> Dict[str, Any]:
    nodes = model["nodes"]
    edges = model["edges"]
    ids = [n["id"] for n in nodes]
    ranks = layered_ranks(ids, edges)

    declared = [l["id"] for l in model["lanes"]]
    lane_label = {l["id"]: l["label"] for l in model["lanes"]}
    lane_keys: List[str] = []
    for n in nodes:
        key = str(n["lane"]) if n["lane"] not in (None, "") else ""
        if key not in lane_keys:
            lane_keys.append(key)
    lane_keys.sort(key=lambda k: declared.index(k) if k in declared else len(declared))

    boxed: Dict[str, Dict[str, Any]] = {}
    for n in nodes:
        boxed[n["id"]] = size_node(n, 116.0, 96.0, 40.0)
        boxed[n["id"]]["lane"] = str(n["lane"]) if n["lane"] not in (None, "") else ""
        boxed[n["id"]]["rank"] = ranks[n["id"]]

    n_cols = max(ranks.values()) + 1
    col_w = [0.0] * n_cols
    for nid, b in boxed.items():
        col_w[b["rank"]] = max(col_w[b["rank"]], b["w"])

    # Reserve enough gutter for the widest flow label that has to sit between two
    # columns; otherwise a long label is clipped at the canvas edge or lands on a box.
    gap = [GAP_X] * max(1, n_cols - 1)
    for e in edges:
        r0, r1 = ranks[e["from"]], ranks[e["to"]]
        if r1 == r0 + 1 and e.get("label"):
            wmax = max(M.width(l, EDGE_FS) for l in M.wrap(e["label"], EDGE_FS, 132.0))
            gap[r0] = max(gap[r0], min(150.0, wmax + 34.0))

    left = 24.0
    x_of_col = []
    x = left
    for r in range(n_cols):
        x_of_col.append(x)
        x += col_w[r] + (gap[r] if r < len(gap) else GAP_X)
    content_w = x - (gap[-1] if gap else GAP_X) + left

    # lane band heights: worst-case stack in any column of that lane
    stacks: Dict[str, Dict[int, List[str]]] = {k: {} for k in lane_keys}
    for nid, b in boxed.items():
        stacks[b["lane"]].setdefault(b["rank"], []).append(nid)
    lane_labeled = any(next((l["label"] for l in model["lanes"] if l["id"] == k), "") for k in lane_keys)
    label_strip = 26.0 if lane_labeled else 0.0
    band_h: Dict[str, float] = {}
    for k in lane_keys:
        worst = 0.0
        for r, members in stacks[k].items():
            total = sum(boxed[m]["h"] for m in members) + STACK_GAP * (len(members) - 1)
            worst = max(worst, total)
        band_h[k] = max(52.0, worst + label_strip)

    y = TOP + (SUB_FS + 10.0 if model.get("subtitle") else 0.0) + 26.0
    band_top: Dict[str, float] = {}
    for k in lane_keys:
        band_top[k] = y
        y += band_h[k] + BAND_GAP
    content_bottom = y - BAND_GAP

    placed: List[Dict[str, Any]] = []
    for n in nodes:
        b = boxed[n["id"]]
        k = b["lane"]
        members = stacks[k][b["rank"]]
        order = members.index(n["id"])
        stack_h = sum(boxed[m]["h"] for m in members) + STACK_GAP * (len(members) - 1)
        top = band_top[k] + label_strip + (band_h[k] - label_strip - stack_h) / 2.0
        for m in members[:order]:
            top += boxed[m]["h"] + STACK_GAP
        cx = x_of_col[b["rank"]] + (col_w[b["rank"]] - b["w"]) / 2.0
        shape = n["shape"]
        pad = 5.0 if shape in ("diamond", "hexagon") else 0.0
        placed.append({
            "id": n["id"],
            "label": n["label"],
            "x": round(cx, 3),
            "y": round(top, 3),
            "w": b["w"],
            "h": b["h"],
            "shape": shape,
            "fs": b["fs"],
            "lines": b["lines"],
            "fill": node_fill(n),
            "step": n["step"],
            "count": n["count"],
            "group_label": n["group"] if (n["group"] and not n["lane"]) else "",
            "lane": k,
            "kind": n["kind"],
            "source": n["source"],
            "pad": pad,
        })

    scene_nodes = {n["id"]: n for n in placed}
    boxes = [(n["x"], n["y"], n["w"], n["h"]) for n in placed]

    # return-path bus sits under all bands
    bus_y0 = content_bottom + 16.0
    n_back = sum(1 for e in edges if ranks[e["to"]] <= ranks[e["from"]])
    scene_edges: List[Dict[str, Any]] = []
    for i, e in enumerate(edges, 1):
        a, b = scene_nodes[e["from"]], scene_nodes[e["to"]]
        r0, r1 = ranks[e["from"]], ranks[e["to"]]
        obstacles = [bx for bx in boxes if bx not in ((a["x"], a["y"], a["w"], a["h"]), (b["x"], b["y"], b["w"], b["h"]))]
        if r1 > r0:
            y0 = a["y"] + a["h"] / 2.0 + (i % 3 - 1) * 3.0
            y1 = b["y"] + b["h"] / 2.0 + (i % 3 - 1) * 3.0
            x0 = a["x"] + a["w"]
            x1 = b["x"]
            if abs(y0 - y1) < 0.7:
                pts = [(x0, y0), (x1, y1)]
            else:
                gap = max(10.0, (x1 - x0) * 0.5)
                xm = x0 + gap + (i % 4 - 2) * 4.0
                pts = [(x0, y0), (xm, y0), (xm, y1), (x1, y1)]
        elif r1 == r0:
            # lateral link inside a column: out of the right edge, around, into the right edge
            y0 = a["y"] + a["h"] / 2.0
            y1 = b["y"] + b["h"] / 2.0
            xr = max(a["x"] + a["w"], b["x"] + b["w"]) + 16.0 + (i % 3) * 6.0
            pts = [(a["x"] + a["w"], y0), (xr, y0), (xr, y1), (b["x"] + b["w"], y1)]
        else:
            bus = bus_y0 + (i - 1 - min(i - 1, n_back - 1)) * 0.0 + (i % 3) * 7.0
            x0 = a["x"] + a["w"] / 2.0 + (i % 2) * 6.0
            x1 = b["x"] + b["w"] / 2.0
            y0 = a["y"] + a["h"]
            y1 = b["y"] + b["h"]
            pts = [(x0, y0), (x0, bus), (x1, bus), (x1, y1)]
        cost = crossings(pts, obstacles)
        scene_edges.append(_edge_record(e, i, chamfer(pts), cost, a, b))

    use_bands = any(k for k in lane_keys) or len(model["lanes"]) > 1
    return _scene(model, placed, scene_edges,
                  bands=(lane_keys, band_top, band_h, content_w) if use_bands else None,
                  content_bottom_override=None if use_bands else content_bottom)


def _edge_record(e, index, pts, cost, a, b) -> Dict[str, Any]:
    from irmodel import EDGE_KINDS
    spec = EDGE_KINDS[e["kind"]]
    return {
        "id": e["id"],
        "index": index,
        "from": e["from"],
        "to": e["to"],
        "kind": e["kind"],
        "label": e["label"],
        "color": spec["color"],
        "dash": spec["dash"],
        "arrow": spec["arrow"],
        "points": [(round(p[0], 2), round(p[1], 2)) for p in pts],
        "crossings": cost,
        "uncertain": e["uncertain"],
        "source": e["source"],
        "from_label": a["label"],
        "to_label": b["label"],
    }


# ---- apparatus layout -----------------------------------------------------
def _cluster_layout(members: List[str], boxed: Dict[str, Dict[str, Any]],
                    internal: Sequence[Dict[str, Any]], cols_hint: Optional[int] = None,
                    col_gap: float = 0.0) -> Dict[str, Any]:
    """Rank members inside a sub-assembly so the cluster itself reads as a chain.

    Members are placed in columns by longest-path rank over their *internal*
    connections; members that share a rank stack vertically. A cluster with no
    internal links falls back to a compact row-major grid, because a tall stack of
    unrelated instruments is harder to scan than a 2-column block.
    """
    if len(members) == 1:
        bk = members[0]
        return {"grid": {bk: (0, 0)}, "cols": 1, "col_w": [boxed[bk]["w"]],
                "row_h": [boxed[bk]["h"]], "block_w": boxed[bk]["w"],
                "block_h": boxed[bk]["h"], "rows": 1}

    if internal:
        ranks = layered_ranks(members, internal)
        buckets: Dict[int, List[str]] = {}
        for m in members:
            buckets.setdefault(ranks[m], []).append(m)
        n_cols = max(buckets) + 1
        ordered_cols = [buckets.get(c, []) for c in range(n_cols)]
    else:
        cols = cols_hint or (2 if len(members) <= 4 else 3)
        cols = min(cols, len(members))
        ordered_cols = [members[i::cols] for i in range(cols)]

    n_rows = max(len(c) for c in ordered_cols)
    col_w = [max((boxed[m]["w"] for m in col), default=0.0) for col in ordered_cols]
    row_h = [max((boxed[col[r]]["h"] for col in ordered_cols if r < len(col)), default=0.0)
             for r in range(n_rows)]
    grid: Dict[str, Tuple[int, int]] = {}
    for c, col in enumerate(ordered_cols):
        for r, m in enumerate(col):
            grid[m] = (c, r)
    gap = col_gap or CL_COL_GAP
    block_w = sum(col_w) + gap * (len(ordered_cols) - 1)
    block_h = sum(row_h) + CL_GAP * (n_rows - 1)
    return {"grid": grid, "cols": len(ordered_cols), "col_w": col_w, "row_h": row_h,
            "block_w": block_w, "block_h": block_h, "rows": n_rows}

def build_apparatus(model: Dict[str, Any]) -> Dict[str, Any]:
    nodes = model["nodes"]
    edges = model["edges"]

    # --- grouping: cluster list first, then node.cluster / node.group ---------
    groups: List[str] = []
    cluster_label: Dict[str, str] = {}
    for c in model["clusters"]:
        groups.append(c["id"])
        cluster_label[c["id"]] = c["label"]
        for m in c["members"]:
            for n in nodes:
                if n["id"] == m and not n["cluster"]:
                    n["cluster"] = c["id"]
    for n in nodes:
        key = n["cluster"] or n["group"] or ""
        if key and key not in groups:
            groups.append(key)
            cluster_label.setdefault(key, key)
    if any(n["pos"] for n in nodes):
        return _apparatus_manual(model, groups, cluster_label)
    if "" not in groups and any(not (n["cluster"] or n["group"]) for n in nodes):
        groups.insert(0, "")

    boxed: Dict[str, Dict[str, Any]] = {}
    for n in nodes:
        min_w = 80.0 if n["shape"] in ("circle", "cylinder") else 88.0
        min_h = 54.0 if n["shape"] in ("circle", "cylinder") else 42.0
        b = size_node(n, 92.0, min_w, min_h)
        b["key"] = n["cluster"] or n["group"] or ""
        boxed[n["id"]] = b

    declared_cluster = {c["id"]: c for c in model["clusters"]}
    c_members: Dict[str, List[str]] = {k: [] for k in groups}
    for n in nodes:
        c_members[boxed[n["id"]]["key"]].append(n["id"])
    order_index = {n["id"]: i for i, n in enumerate(nodes)}
    for k, members in c_members.items():
        members.sort(key=lambda m: (
            0 if next(n for n in nodes if n["id"] == m)["order"] is not None else 1,
            next(n for n in nodes if n["id"] == m)["order"] or 0,
            order_index[m]))

    inside = {k: set(members) for k, members in c_members.items()}
    internal: Dict[str, List[Dict[str, Any]]] = {k: [] for k in groups}
    for e in edges:
        ka, kb = boxed[e["from"]]["key"], boxed[e["to"]]["key"]
        if ka == kb and e["from"] in inside[ka] and e["to"] in inside[ka]:
            internal[ka].append(e)

    cl: Dict[str, Dict[str, Any]] = {}
    for k, members in c_members.items():
        if not members:
            cl[k] = {"block_w": 0.0, "block_h": 0.0, "cols": 1, "grid": {}, "col_w": [],
                     "row_h": [], "rows": 0}
            continue
        hint = declared_cluster.get(k, {}).get("cols")
        widest = 0.0
        for e in internal[k]:
            if e.get("label"):
                widest = max(widest, max(M.width(l, EDGE_FS) for l in M.wrap(e["label"], EDGE_FS, 132.0)))
        cl[k] = _cluster_layout(members, boxed, internal[k], cols_hint=int(hint) if hint else None,
                                col_gap=min(112.0, max(CL_COL_GAP, widest + 26.0)))
        cl[k]["gap"] = min(112.0, max(CL_COL_GAP, widest + 26.0))

    # --- order clusters along the process, then snake-pack them --------------
    cedges: List[Tuple[str, str]] = []
    for e in edges:
        ka, kb = boxed[e["from"]]["key"], boxed[e["to"]]["key"]
        if ka != kb and e["kind"] not in BACK_KINDS:
            cedges.append((ka, kb))
    corder = _topo_order(groups, cedges)

    pad_c, head = CL_PAD, 18.0
    row_limit = 750.0
    gap_labels = 0.0
    for e in edges:
        ka, kb = boxed[e["from"]]["key"], boxed[e["to"]]["key"]
        if ka != kb and e.get("label"):
            gap_labels = max(gap_labels, max(M.width(l, EDGE_FS) for l in M.wrap(e["label"], EDGE_FS, 132.0)))
    row_gap = min(120.0, max(CL_ROW_GAP, gap_labels + 28.0))
    rows: List[List[str]] = [[]]
    row_w = 0.0
    for k in corder:
        w = cl[k]["block_w"] + 2 * pad_c + row_gap
        if rows[-1] and row_w + w > row_limit:
            rows.append([])
            row_w = 0.0
        rows[-1].append(k)
        row_w += w
    chain_ws = [sum(cl[k]["block_w"] + 2 * pad_c + row_gap for k in row) - row_gap
                for row in rows]
    max_chain = max(chain_ws, default=0.0)

    placed: List[Dict[str, Any]] = []
    cluster_boxes: List[Dict[str, Any]] = []
    y_cursor = TOP + 30.0 + (SUB_FS + 8.0 if model.get("subtitle") else 0.0)
    for r_i, row in enumerate(rows):
        row_h = max((cl[k]["block_h"] + head + 2 * pad_c for k in row), default=0.0)
        x_cursor = 24.0 + ((max_chain - chain_ws[r_i]) if r_i % 2 else 0.0)
        for k in row:
            cw = cl[k]["block_w"] + 2 * pad_c
            bh = cl[k]["block_h"] + head + 2 * pad_c
            cx0 = x_cursor
            cy0 = y_cursor + (row_h - bh) / 2.0
            if k:
                cluster_boxes.append({
                    "id": k, "label": cluster_label.get(k, k), "x": round(cx0, 3), "y": round(cy0, 3),
                    "w": round(cw, 3), "h": round(bh, 3), "members": c_members[k],
                })
            content_x = cx0 + pad_c
            for m in c_members[k]:
                b = boxed[m]
                col, rowi = cl[k]["grid"][m]
                gx = content_x + sum(cl[k]["col_w"][:col]) + cl[k]["gap"] * col
                gx += (cl[k]["col_w"][col] - b["w"]) / 2.0
                gy = cy0 + head + pad_c + sum(cl[k]["row_h"][:rowi]) + CL_GAP * rowi
                gy += (cl[k]["row_h"][rowi] - b["h"]) / 2.0
                n = next(n for n in nodes if n["id"] == m)
                placed.append({
                    "id": m, "label": n["label"], "x": round(gx, 3), "y": round(gy, 3),
                    "w": b["w"], "h": b["h"], "shape": n["shape"], "fs": b["fs"],
                    "lines": b["lines"], "fill": node_fill(n), "step": n["step"],
                    "count": n["count"], "group_label": "", "lane": "", "kind": n["kind"],
                    "source": n["source"], "pad": 4.0 if n["shape"] in ("diamond", "hexagon") else 0.0,
                })
            x_cursor += cw + row_gap
        y_cursor += row_h + CL_BAND_GAP
    content_bottom = y_cursor - CL_BAND_GAP
    content_w = max([c["x"] + c["w"] for c in cluster_boxes] +
                    [n["x"] + n["w"] for n in placed] + [700.0]) + 24.0

    scene_nodes = {n["id"]: n for n in placed}
    boxes = {n["id"]: (n["x"], n["y"], n["w"], n["h"]) for n in placed}

    sides = _assign_ports(model, scene_nodes)
    scene_edges: List[Dict[str, Any]] = []
    for i, e in enumerate(edges, 1):
        a, b = scene_nodes[e["from"]], scene_nodes[e["to"]]
        p0, n0, basis0 = _port_point(a, sides, e, "from")
        p1, n1, basis1 = _port_point(b, sides, e, "to")
        hard = [r for nid, r in boxes.items() if nid not in (e["from"], e["to"])]
        own = {boxed[e["from"]]["key"], boxed[e["to"]]["key"]}
        soft = [(c["x"], c["y"], c["w"], c["h"]) for c in cluster_boxes if c["id"] not in own]
        pts, cost = _route_ports(p0, n0, p1, n1, hard, soft, track=(i % 4) - 2)
        scene_edges.append(_edge_record(e, i, pts, cost, a, b))
        scene_edges[-1]["routing_basis"] = f"{basis0}/{basis1}"
        scene_edges[-1]["ports"] = {"from": e["from_port"], "to": e["to_port"]}

    return _scene(model, placed, scene_edges, clusters=cluster_boxes,
                  content_w_override=content_w, content_bottom_override=content_bottom)


def _apparatus_manual(model: Dict[str, Any], groups: List[str], cluster_label: Dict[str, str]) -> Dict[str, Any]:
    """Honour explicit ``pos`` coordinates; only fill in sensible defaults."""
    placed = []
    for n in model["nodes"]:
        b = size_node(n, 92.0, 78.0, 40.0)
        x, y = n["pos"] if n["pos"] else (40.0, 40.0)
        placed.append({
            "id": n["id"], "label": n["label"], "x": round(x, 3), "y": round(y, 3),
            "w": b["w"], "h": b["h"], "shape": n["shape"], "fs": b["fs"], "lines": b["lines"],
            "fill": node_fill(n), "step": n["step"], "count": n["count"], "group_label": "",
            "lane": "", "kind": n["kind"], "source": n["source"],
            "pad": 4.0 if n["shape"] in ("diamond", "hexagon") else 0.0,
        })
    scene_nodes = {n["id"]: n for n in placed}
    boxes = [(n["x"], n["y"], n["w"], n["h"]) for n in placed]
    clusters = []
    for k in groups:
        members = [n for n in placed if (next(x for x in model["nodes"] if x["id"] == n["id"])["cluster"] or
                                         next(x for x in model["nodes"] if x["id"] == n["id"])["group"] or "") == k]
        if not members:
            continue
        x0 = min(m["x"] for m in members) - 13.0
        y0 = min(m["y"] for m in members) - 32.0
        x1 = max(m["x"] + m["w"] for m in members) + 13.0
        y1 = max(m["y"] + m["h"] for m in members) + 13.0
        clusters.append({"id": k, "label": cluster_label.get(k, k), "x": x0, "y": y0,
                         "w": x1 - x0, "h": y1 - y0, "members": [m["id"] for m in members]})
    sides = _assign_ports(model, scene_nodes)
    scene_edges = []
    for i, e in enumerate(model["edges"], 1):
        a, b = scene_nodes[e["from"]], scene_nodes[e["to"]]
        p0, n0, basis0 = _port_point(a, sides, e, "from")
        p1, n1, basis1 = _port_point(b, sides, e, "to")
        obstacles = [bx for bx in boxes if bx not in ((a["x"], a["y"], a["w"], a["h"]), (b["x"], b["y"], b["w"], b["h"]))]
        pts, cost = _route_ports(p0, n0, p1, n1, obstacles, track=(i % 4) - 2)
        scene_edges.append(_edge_record(e, i, pts, cost, a, b))
        scene_edges[-1]["routing_basis"] = f"{basis0}/{basis1}"
    content_w = max((c["x"] + c["w"] for c in clusters), default=760.0) + 24.0
    content_bottom = max((c["y"] + c["h"] for c in clusters), default=520.0) + 10.0
    return _scene(model, placed, scene_edges, clusters=clusters, content_w_override=content_w,
                  content_bottom_override=content_bottom)


def _topo_order(groups: Sequence[str], edges: Sequence[Tuple[str, str]]) -> List[str]:
    order: List[str] = [g for g in groups]
    indeg = {g: 0 for g in order}
    adj = {g: [] for g in order}
    for a, b in edges:
        if a in adj and b in indeg:
            adj[a].append(b)
            indeg[b] += 1
    ready = [g for g in order if indeg[g] == 0]
    out: List[str] = []
    while ready:
        g = ready.pop(0)
        out.append(g)
        for h in adj[g]:
            indeg[h] -= 1
            if indeg[h] == 0:
                ready.append(h)
    out += [g for g in order if g not in out]
    return out


def _assign_ports(model: Dict[str, Any], scene_nodes: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Resolve an anchor on each node side for every edge endpoint.

    Declared ports win. Undeclared endpoints get a geometric anchor on the side
    facing the other node - that is a drawing decision, not a claim about the
    hardware, and it is reported as ``inferred`` in the audit.
    """
    wants: Dict[str, Dict[str, List[Tuple[str, Optional[str]]]]] = {}
    for n in model["nodes"]:
        wants[n["id"]] = {"from": [], "to": []}
    for e in model["edges"]:
        wants[e["from"]]["from"].append((e["to"], e.get("from_port")))
        wants[e["to"]]["to"].append((e["from"], e.get("to_port")))

    resolved: Dict[str, Dict[str, Any]] = {}
    for nid, spec in wants.items():
        node = scene_nodes[nid]
        declared = {p["id"]: p for p in next(x for x in model["nodes"] if x["id"] == nid)["ports"]}
        slots: Dict[str, List[Tuple[str, str, str, Optional[str]]]] = {"left": [], "right": [], "top": [], "bottom": []}
        for role in ("from", "to"):
            for other, port_id in spec[role]:
                if port_id and port_id in declared:
                    side = declared[port_id]["side"]
                    slots[side].append((other, role, port_id, port_id))
                else:
                    side = _infer_side(node, scene_nodes[other])
                    slots[side].append((other, role, "", None))
        anchors = {}
        for side, items in slots.items():
            for i, (other, role, port_id, _) in enumerate(items):
                t = (i + 1) / (len(items) + 1)
                anchors[(other, role, port_id)] = (side, t)
        resolved[nid] = {"anchors": anchors, "declared": declared}
    return resolved


def _infer_side(a: Dict[str, Any], b: Dict[str, Any]) -> str:
    acx, acy = a["x"] + a["w"] / 2.0, a["y"] + a["h"] / 2.0
    bcx, bcy = b["x"] + b["w"] / 2.0, b["y"] + b["h"] / 2.0
    dx, dy = bcx - acx, bcy - acy
    if abs(dx) >= abs(dy):
        return "right" if dx >= 0 else "left"
    return "bottom" if dy >= 0 else "top"


def _port_point(node: Dict[str, Any], sides: Dict[str, Dict[str, Any]],
                edge: Dict[str, Any], role: str) -> Tuple[Tuple[float, float], Tuple[float, float], str]:
    other = edge["to"] if role == "from" else edge["from"]
    port_id = edge.get("from_port") if role == "from" else edge.get("to_port")
    key = (other, role, port_id or "")
    anchors = sides[node["id"]]["anchors"]
    if key in anchors:
        side, t = anchors[key]
        basis = "declared" if port_id else "inferred"
    else:
        fallback = [v for k, v in anchors.items() if k[1] == role]
        side, t = fallback[0] if fallback else ("right", 0.5)
        basis = "inferred"
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    if side == "left":
        return (x, y + h * t), (-1.0, 0.0), basis
    if side == "right":
        return (x + w, y + h * t), (1.0, 0.0), basis
    if side == "top":
        return (x + w * t, y), (0.0, -1.0), basis
    return (x + w * t, y + h), (0.0, 1.0), basis


def _bounds(boxes: Sequence[Sequence[float]]) -> Optional[Tuple[float, float, float, float]]:
    if not boxes:
        return None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return x0, y0, x1, y1


def _route_ports(p0, n0, p1, n1, hard: Sequence[Sequence[float]],
                 soft: Sequence[Sequence[float]] = (), track: float = 0.0
                 ) -> Tuple[List[Tuple[float, float]], int]:
    """Manhattan routing between two port normals, cheapest of several candidates.

    ``hard`` boxes (parts) are expensive to cross, ``soft`` boxes (assembly frames)
    are cheap, so a line leaves its own frame but prefers not to cut through a
    neighbouring sub-assembly. Cost = length + crossings, so a detour only wins
    when it actually removes a collision.
    """
    esc = 13.0
    a = (p0[0] + n0[0] * esc, p0[1] + n0[1] * esc)
    b = (p1[0] + n1[0] * esc, p1[1] + n1[1] * esc)
    h0 = abs(n0[0]) > 0.5
    h1 = abs(n1[0]) > 0.5
    off = track * 5.0
    cands: List[List[Tuple[float, float]]] = []

    if h0 and h1:
        same_dir = (n0[0] * n1[0]) > 0
        if abs(a[1] - b[1]) < 0.8 and not same_dir:
            cands.append([p0, p1])
        xm = (a[0] + b[0]) / 2.0 + off
        if same_dir:
            xm = (max(a[0], b[0]) + 14.0 + abs(off)) if n0[0] > 0 else (min(a[0], b[0]) - 14.0 - abs(off))
        cands.append([p0, a, (xm, a[1]), (xm, b[1]), b, p1])
        ymid = (a[1] + b[1]) / 2.0 + off
        cands.append([p0, a, (a[0], ymid), (b[0], ymid), b, p1])
    elif (not h0) and (not h1):
        if abs(a[0] - b[0]) < 0.8 and (n0[1] * n1[1]) < 0:
            cands.append([p0, p1])
        ymid = (a[1] + b[1]) / 2.0 + off
        cands.append([p0, a, (a[0], ymid), (b[0], ymid), b, p1])
        xmid = (a[0] + b[0]) / 2.0 + off
        cands.append([p0, a, (xmid, a[1]), (xmid, b[1]), b, p1])
    elif h0 and not h1:
        cands.append([p0, a, (b[0], a[1]), b, p1])
        midx = (a[0] + b[0]) / 2.0 + off
        cands.append([p0, a, (midx, a[1]), (midx, b[1]), b, p1])
    else:
        cands.append([p0, a, (a[0], b[1]), b, p1])
        midy = (a[1] + b[1]) / 2.0 + off
        cands.append([p0, a, (a[0], midy), (b[0], midy), b, p1])

    bb = _bounds(list(hard))
    if bb:
        x0, y0, x1, y1 = bb
        pad = 14.0
        # around the whole part field, top/bottom, then left/right
        cands.append([p0, (p0[0], y0 - pad), (p1[0], y0 - pad), p1])
        cands.append([p0, (p0[0], y1 + pad), (p1[0], y1 + pad), p1])
        cands.append([p0, (x0 - pad, p0[1]), (x0 - pad, p1[1]), p1])
        cands.append([p0, (x1 + pad, p0[1]), (x1 + pad, p1[1]), p1])

    best: Optional[List[Tuple[float, float]]] = None
    best_cost = float("inf")
    best_hard = 0
    for cand in cands:
        pts = chamfer(cand, 6.0)
        h = crossings(pts, hard)
        s = crossings(pts, soft) if soft else 0
        cost = poly_len(pts) + 190.0 * h + 26.0 * s
        if cost < best_cost:
            best, best_cost, best_hard = pts, cost, h
    if best is None:
        best = chamfer([p0, p1])
    return best, best_hard


# ---- scene assembly -------------------------------------------------------
def _scene(model: Dict[str, Any], nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]],
           clusters: Optional[List[Dict[str, Any]]] = None,
           bands: Optional[Tuple[List[str], Dict[str, float], Dict[str, float], float]] = None,
           content_w_override: Optional[float] = None,
           content_bottom_override: Optional[float] = None) -> Dict[str, Any]:
    nodes = [dict(n) for n in nodes]
    width = content_w_override or 760.0
    width = max(width, max((n["x"] + n["w"] for n in nodes), default=0.0) + 24.0)
    width = max(width, 620.0)
    content_bottom = content_bottom_override or max((n["y"] + n["h"] for n in nodes), default=0.0) + 20.0
    if bands:
        content_bottom = max(content_bottom, max((y + h for y, h in zip(bands[1].values(), bands[2].values())), default=0.0))

    _place_edge_decor(edges, nodes, width)

    legend = _legend(model, edges, width)
    footnotes = _footnotes(model, width)
    legend_h = legend["height"]
    foot_h = sum(f["h"] for f in footnotes)
    height = content_bottom + 24.0 + legend_h + foot_h + 16.0

    scale = 1.0
    natural_w = width
    if natural_w > PAPER_W:
        scale = round(PAPER_W / natural_w, 4)
        if natural_w > MAX_SCALE_W:
            scale = round(MAX_SCALE_W / natural_w, 4)
    if scale != 1.0:
        _apply_scale(nodes, edges, clusters, bands, legend, footnotes, scale)
        width, height, content_bottom = width * scale, height * scale, content_bottom * scale

    scene = {
        "mode": model["mode"],
        "title": model["title"],
        "subtitle": model.get("subtitle", ""),
        "width": round(width, 2),
        "height": round(height, 2),
        "nodes": nodes,
        "edges": edges,
        "clusters": clusters or [],
        "legend": legend,
        "footnotes": footnotes,
        "bands": None,
        "scale": scale,
        "natural_width": round(natural_w, 2),
        "font_stack": SVG_FONT_STACK,
        "cjk_present": has_cjk(model["title"] + "".join(n["label"] for n in nodes) +
                               "".join(e["label"] for e in edges) + json_dump(model)),
        "content_bottom": round(content_bottom, 2),
        "canvas": {"width_pt": round(width, 2), "height_pt": round(height, 2),
                   "width_mm": round(width * 25.4 / 72.0, 1), "height_mm": round(height * 25.4 / 72.0, 1)},
        "glyph_substitutions": dict(M.substitutions),
    }
    if bands:
        lane_ids, band_top, band_h, _ = bands
        scene["bands"] = [
            {"id": k,
             "label": next((l["label"] for l in model["lanes"] if l["id"] == k), k),
             "y": round(band_top[k] * scale, 2),
             "h": round(band_h[k] * scale, 2),
             "x": 8.0,
             "w": round(width - 16.0, 2)}
            for k in lane_ids
        ]
    return scene


def json_dump(obj: Any) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False, default=str)


def _place_edge_decor(edges: List[Dict[str, Any]], nodes: List[Dict[str, Any]], width: float) -> None:
    """Two passes: pin the numbered badges, then place labels clear of everything.

    Badges are the index that ties the figure to the legend, so they get first
    claim on space; labels then dodge both the parts and the badges.
    """
    boxes = [(n["x"], n["y"], n["w"], n["h"]) for n in nodes]
    taken: List[Tuple[float, float, float, float]] = []
    BH, BF = 13.2, BADGE_FS

    for e in edges:
        bw = max(19.0, M.width(e["id"], BF) + 8.5)
        e["badge_w"] = round(bw, 2)
        placed = None
        for frac in (0.30, 0.35, 0.25, 0.42, 0.20, 0.5):
            bx, by, ux, uy = point_at(e["points"], frac)
            for d in (0.0, -8.0, 8.0, -14.0, 14.0):
                cx, cy = bx - uy * d, by + ux * d
                rect = (cx - bw / 2.0, cy - BH / 2.0, bw, BH)
                if rect[0] < 2 or rect[0] + bw > width - 2:
                    continue
                if any(rect_overlap(rect, b, pad=1.0) for b in boxes):
                    continue
                if any(rect_overlap(rect, t, pad=1.5) for t in taken):
                    continue
                placed = (cx, cy, rect)
                break
            if placed:
                break
        if placed is None:
            bx, by, _, _ = point_at(e["points"], 0.30)
            cx = min(max(bx, bw / 2.0 + 3), width - bw / 2.0 - 3)
            placed = (cx, by, (cx - bw / 2.0, by - BH / 2.0, bw, BH))
        e["badge_pos"] = (round(placed[0], 2), round(placed[1], 2))
        taken.append(tuple(round(v, 2) for v in placed[2]))

    for e in edges:
        pts = e["points"]
        fs = EDGE_FS
        lines = M.wrap(e["label"], fs, 132.0) if e["label"] else []
        tw = max((M.width(l, fs) for l in lines), default=0.0) + 4
        th = M.wrapped_height(lines, fs) if lines else 0.0
        best = None
        for frac in (0.62, 0.5, 0.72, 0.42, 0.82, 0.34):
            ax, ay, ux, uy = point_at(pts, frac)
            perp = (-uy, ux)
            for dist in (9.0, -9.0, 16.0, -16.0, 23.0, -23.0, 30.0, -30.0, 40.0, -40.0):
                cx, cy = ax + perp[0] * dist, ay + perp[1] * dist
                if not lines:
                    rect = (cx - 3, cy - 3, 6, 6)
                else:
                    rect = (cx - tw / 2.0, cy - th / 2.0, tw, th)
                if rect[0] < 2 or rect[0] + rect[2] > width - 2:
                    continue
                if any(rect_overlap(rect, b, pad=1.5) for b in boxes):
                    continue
                if any(rect_overlap(rect, t, pad=2.0) for t in taken):
                    continue
                best = (cx, cy, rect)
                break
            if best:
                break
        if best is None:
            ax, ay, ux, uy = point_at(pts, 0.62)
            perp = (-uy, ux)
            cx = min(max(ax + perp[0] * 9.0, tw / 2.0 + 3), width - tw / 2.0 - 3)
            cy = ay + perp[1] * 9.0
            best = (cx, cy, (cx - tw / 2.0, cy - th / 2.0, tw, th))
        e["label_pos"] = (round(best[0], 2), round(best[1], 2))
        e["label_lines"] = lines
        e["label_box"] = tuple(round(v, 2) for v in best[2])
        taken.append(e["label_box"])


def _legend(model: Dict[str, Any], edges: List[Dict[str, Any]], width: float) -> Dict[str, Any]:
    from irmodel import EDGE_KINDS, kind_label

    kinds: List[Dict[str, Any]] = []
    seen = []
    for e in edges:
        if e["kind"] not in seen:
            seen.append(e["kind"])
    for k in seen:
        spec = EDGE_KINDS[k]
        kinds.append({"kind": k, "label": kind_label(model, k), "color": spec["color"],
                      "dash": spec["dash"], "arrow": spec["arrow"]})
    if any(e["uncertain"] for e in edges):
        kinds.append({"kind": "uncertain", "label": "未确认 uncertain", "color": MUTED,
                      "dash": "4,4", "arrow": "none"})

    items = []
    for e in edges:
        parts = [f'{e["id"]}', kind_label(model, e["kind"]) if model.get("langs") != "en" else EDGE_KINDS[e["kind"]]["en"]]
        text = f'{e["id"]} · {parts[1]} · {_short(e["from_label"])} → {_short(e["to_label"])}'
        if e["label"]:
            text += f'（{e["label"]}）'
        if e["uncertain"]:
            text += " ?"
        items.append(text)

    margin = 20.0
    col_gap = 16.0
    col_w = (width - 2 * margin - col_gap) / 2.0
    wrapped = [M.wrap(t, LEGEND_FS, col_w) for t in items]
    total_lines = sum(len(w) for w in wrapped)
    rows_per_col = int(math.ceil(total_lines / 2.0)) if total_lines > 6 else total_lines
    lh = M.line_height(LEGEND_FS)
    head = 16.0
    swatch_rows = 0
    swatch_lines: List[List[Dict[str, Any]]] = [[]]
    sw_w = 0.0
    for k in kinds:
        need = 30.0 + M.width(k["label"], LEGEND_FS) + 14.0
        if swatch_lines[-1] and sw_w + need > width - 2 * margin:
            swatch_lines.append([])
            sw_w = 0.0
        swatch_lines[-1].append(k)
        sw_w += need
    swatch_rows = len(swatch_lines)
    height = head + swatch_rows * (lh + 1.0) + 6.0 + rows_per_col * lh + 4.0
    return {
        "x": margin,
        "y": 0.0,
        "w": width - 2 * margin,
        "height": round(height, 2),
        "kinds": kinds,
        "swatch_rows": swatch_lines,
        "items": items,
        "wrapped": wrapped,
        "rows_per_col": rows_per_col,
        "col_w": round(col_w, 2),
        "col_gap": col_gap,
        "fs": LEGEND_FS,
        "lh": lh,
        "head": head,
    }


def _short(label: str, limit: int = 22) -> str:
    return label if len(label) <= limit else label[: limit - 1] + "…"


def _footnotes(model: Dict[str, Any], width: float) -> List[Dict[str, Any]]:
    out = []
    for title, key in (("不确定 Uncertain", "uncertainties"), ("假设 Assumption", "assumptions")):
        items = model.get(key) or []
        if not items:
            continue
        text = "；".join(items) if model.get("langs") != "en" else "; ".join(items)
        head = f"{title}："
        lines = M.wrap(head + text, SMALL_FS, width - 40.0)
        out.append({"title": title, "lines": lines, "fs": SMALL_FS,
                    "h": len(lines) * M.line_height(SMALL_FS) + 2})
    return out


def _apply_scale(nodes, edges, clusters, bands, legend, footnotes, s: float) -> None:
    for n in nodes:
        n["x"] = round(n["x"] * s, 2)
        n["y"] = round(n["y"] * s, 2)
        n["w"] = round(n["w"] * s, 2)
        n["h"] = round(n["h"] * s, 2)
        n["fs"] = round(n["fs"] * s, 2)
    for e in edges:
        e["points"] = [(round(x * s, 2), round(y * s, 2)) for x, y in e["points"]]
        e["badge_pos"] = (round(e["badge_pos"][0] * s, 2), round(e["badge_pos"][1] * s, 2))
        e["badge_w"] = round(e.get("badge_w", 19.0) * s, 2)
        e["label_pos"] = (round(e["label_pos"][0] * s, 2), round(e["label_pos"][1] * s, 2))
        e["label_box"] = tuple(round(v * s, 2) for v in e["label_box"])
    for c in clusters or []:
        for k in ("x", "y", "w", "h"):
            c[k] = round(c[k] * s, 2)
    legend["fs"] = round(legend["fs"] * s, 2)
    legend["lh"] = round(legend["lh"] * s, 2)
    legend["height"] = round(legend["height"] * s, 2)
    legend["head"] = round(legend["head"] * s, 2)
    legend["col_w"] = round(legend["col_w"] * s, 2)
    for f in footnotes:
        f["fs"] = round(f["fs"] * s, 2)
        f["h"] = round(f["h"] * s, 2)


def _sanitize_texts(model: Dict[str, Any]) -> None:
    """Make every drawn string drawable by the face the PDF will embed.

    Ids, sources and locators are deliberately left untouched: they are pointers back
    to the evidence and must keep their exact characters.
    """
    model["title"] = M.fit(model["title"])
    model["subtitle"] = M.fit(model.get("subtitle", ""))
    for n in model["nodes"]:
        n["label"] = M.fit(n["label"])
        n["group"] = M.fit(n["group"])
        n["kind"] = M.fit(n["kind"])
    for e in model["edges"]:
        e["label"] = M.fit(e["label"])
        e["id"] = M.fit(e["id"])
    for c in model["clusters"]:
        c["label"] = M.fit(c["label"])
    for lane in model["lanes"]:
        lane["label"] = M.fit(lane["label"])
    for k, v in list(model["kind_labels"].items()):
        model["kind_labels"][k] = M.fit(v)
    model["uncertainties"] = [M.fit(u) for u in model["uncertainties"]]
    model["assumptions"] = [M.fit(a) for a in model["assumptions"]]


def build(model: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch on ``model['mode']`` and return the finished scene."""
    mode = model["mode"]
    _sanitize_texts(model)
    scene = build_apparatus(model) if mode == "apparatus" else build_route(model)
    scene["mode"] = mode
    scene["warnings"] = list(scene.get("warnings", []))
    if scene["scale"] < 1.0:
        scene["warnings"].append(
            f"canvas scaled by {scene['scale']:.3f} to fit the target paper width "
            f"(natural width {scene['natural_width']} pt)"
        )
    worst = max((e["crossings"] for e in scene["edges"]), default=0)
    if worst:
        scene["warnings"].append(f"{sum(1 for e in scene['edges'] if e['crossings'])} edge(s) cross unrelated boxes")
    min_fs = min((n["fs"] for n in scene["nodes"]), default=10.0)
    if min_fs < MIN_FS:
        scene["warnings"].append(f"smallest node font is {min_fs:.1f} pt (< {MIN_FS} pt); shorten labels")
    return scene
