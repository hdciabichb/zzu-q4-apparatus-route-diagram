"""Scene -> SVG (editable) and scene -> PDF (font-embedded) renderers.

Both back ends consume the same scene dictionary from ``layout.py``, so the SVG
and the PDF cannot disagree about positions, text, or arrowheads. The SVG keeps
every object as a named, layered group with live ``<text>`` (``svg.fonttype``
equivalent) so a human can still edit labels and colours; the PDF embeds a real
CJK TrueType face so Chinese text survives in print and in Illustrator.
"""
from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

from layout import HALO, INK, MUTED, BORDER, BAND
from textmetrics import SVG_FONT_STACK, discover

ARROW_LEN = 7.4
ARROW_W = 5.0
LW_EDGE = 1.35
LW_BORDER = 1.05


def _n(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _svg_text(x: float, y: float, text: str, fs: float, fill: str, anchor: str = "middle",
              weight: str = "", family: str = SVG_FONT_STACK) -> str:
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{_n(x)}" y="{_n(y)}" font-family="{family}" font-size="{_n(fs)}"{w} '
            f'fill="{fill}" text-anchor="{anchor}" xml:space="preserve">{escape(text)}</text>')


# ---- path helpers ---------------------------------------------------------
def trim_end(pts: Sequence[Tuple[float, float]], cut: float) -> List[Tuple[float, float]]:
    """Shorten a polyline from its end so an arrowhead does not overhang."""
    out = [tuple(p) for p in pts]
    remaining = cut
    while len(out) >= 2 and remaining > 0:
        x0, y0 = out[-2]
        x1, y1 = out[-1]
        seg = math.dist((x0, y0), (x1, y1))
        if seg <= remaining:
            out.pop()
            remaining -= seg
            continue
        t = (seg - remaining) / seg
        out[-1] = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
        remaining = 0
    return out if len(out) >= 2 else [tuple(pts[0]), tuple(pts[-1])]


def arrow_head(tip: Tuple[float, float], direction: Tuple[float, float],
               length: float = ARROW_LEN, width: float = ARROW_W) -> List[Tuple[float, float]]:
    ux, uy = direction
    d = math.hypot(ux, uy) or 1.0
    ux, uy = ux / d, uy / d
    bx, by = tip[0] - ux * length, tip[1] - uy * length
    px, py = -uy, ux
    return [tip, (bx + px * width, by + py * width), (bx - px * width, by - py * width)]


def path_d(pts: Sequence[Tuple[float, float]]) -> str:
    d = f"M {_n(pts[0][0])} {_n(pts[0][1])}"
    for p in pts[1:]:
        d += f" L {_n(p[0])} {_n(p[1])}"
    return d


# ---- shapes ---------------------------------------------------------------
def shape_svg(n: Dict[str, Any]) -> str:
    x, y, w, h, shape = n["x"], n["y"], n["w"], n["h"], n["shape"]
    fill, stroke = n["fill"], BORDER
    common = f'fill="{fill}" stroke="{stroke}" stroke-width="{_n(LW_BORDER)}"'
    if shape == "diamond":
        pts = [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)]
        return f'<polygon points="{" ".join(f"{_n(px)},{_n(py)}" for px, py in pts)}" {common}/>'
    if shape == "hexagon":
        c = min(10.0, w * 0.18)
        pts = [(x + c, y), (x + w - c, y), (x + w, y + h / 2), (x + w - c, y + h), (x + c, y + h), (x, y + h / 2)]
        return f'<polygon points="{" ".join(f"{_n(px)},{_n(py)}" for px, py in pts)}" {common}/>'
    if shape == "circle":
        return f'<ellipse cx="{_n(x + w / 2)}" cy="{_n(y + h / 2)}" rx="{_n(w / 2)}" ry="{_n(h / 2)}" {common}/>'
    if shape == "cylinder":
        ry = min(5.5, h * 0.12)
        rx = w / 2
        d = (f"M {_n(x)} {_n(y + ry)} A {_n(rx)} {_n(ry)} 0 0 1 {_n(x + w)} {_n(y + ry)} "
             f"L {_n(x + w)} {_n(y + h - ry)} A {_n(rx)} {_n(ry)} 0 0 1 {_n(x)} {_n(y + h - ry)} Z")
        top = (f'<ellipse cx="{_n(x + rx)}" cy="{_n(y + ry)}" rx="{_n(rx)}" ry="{_n(ry)}" '
               f'fill="{fill}" stroke="{stroke}" stroke-width="{_n(LW_BORDER)}"/>')
        return f'<path d="{d}" {common}/>{top}'
    rx = h / 2 if shape == "capsule" else (7.0 if shape == "rounded" else 1.2)
    return f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{_n(rx)}" {common}/>'


def shape_pdf(page, n: Dict[str, Any], font: str) -> None:
    x, y, w, h, shape = n["x"], n["y"], n["w"], n["h"], n["shape"]
    fill = _rgb(n["fill"])
    stroke = _rgb(BORDER)
    if shape == "diamond":
        pts = [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)]
        page.draw_polyline(pts + [pts[0]], color=stroke, fill=fill, width=LW_BORDER)
    elif shape == "hexagon":
        c = min(10.0, w * 0.18)
        pts = [(x + c, y), (x + w - c, y), (x + w, y + h / 2), (x + w - c, y + h), (x + c, y + h), (x, y + h / 2)]
        page.draw_polyline(pts + [pts[0]], color=stroke, fill=fill, width=LW_BORDER)
    elif shape == "circle":
        page.draw_oval(_rect(x, y, w, h), color=stroke, fill=fill, width=LW_BORDER)
    elif shape == "cylinder":
        ry = min(5.5, h * 0.12)
        body = _rect(x, y + ry, w, h - 2 * ry)
        page.draw_rect(body, color=stroke, fill=fill, width=LW_BORDER)
        page.draw_rect(_rect(x, y, w, 2 * ry), color=stroke, fill=fill, width=LW_BORDER)
        page.draw_oval(_rect(x, y, w, 2 * ry), color=stroke, fill=fill, width=LW_BORDER)
        page.draw_line((x, y + h - ry), (x, y + ry), color=stroke, width=LW_BORDER)
        page.draw_line((x + w, y + h - ry), (x + w, y + ry), color=stroke, width=LW_BORDER)
        page.draw_line((x, y + h - ry), (x + w, y + h - ry), color=stroke, width=LW_BORDER)
        page.draw_oval(_rect(x, y + h - 2 * ry, w, 2 * ry), color=stroke, fill=None, width=LW_BORDER)
    else:
        # pymupdf takes the corner radius as a fraction of the shorter side (0-0.5)
        short = max(1.0, min(w, h))
        frac = 0.5 if shape == "capsule" else (min(0.5, 7.0 / short) if shape == "rounded" else 0.0)
        page.draw_rect(_rect(x, y, w, h), color=stroke, fill=fill, width=LW_BORDER,
                       radius=(frac if frac > 0 else None))


def _rect(x: float, y: float, w: float, h: float) -> "Any":
    import pymupdf
    return pymupdf.Rect(x, y, x + w, y + h)


def _rgb(color: str) -> Tuple[float, float, float]:
    c = color.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


# ---- SVG ------------------------------------------------------------------
def to_svg(scene: Dict[str, Any]) -> str:
    W, H = scene["width"], scene["height"]
    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{_n(W)}pt" height="{_n(H)}pt" viewBox="0 0 {_n(W)} {_n(H)}">',
        f'<title>{escape(scene["title"])} - editable apparatus/route figure</title>',
        '<desc>Generated from an evidence-linked JSON model. Every node, edge, label and legend '
        'entry is a named object; edit text or colours directly or edit the model and re-render.</desc>',
        f'<g id="background"><rect x="0" y="0" width="{_n(W)}" height="{_n(H)}" fill="#ffffff"/></g>',
    ]

    # swimlane bands
    if scene.get("bands"):
        parts.append('<g id="swimlanes">')
        for b in scene["bands"]:
            bg = (f'<rect x="{_n(b["x"])}" y="{_n(b["y"])}" width="{_n(b["w"])}" height="{_n(b["h"])}" '
                  f'fill="{BAND}" stroke="none"/>'
                  f'<line x1="{_n(b["x"])}" y1="{_n(b["y"])}" x2="{_n(b["x"] + b["w"])}" y2="{_n(b["y"])}" '
                  f'stroke="#dfe5e8" stroke-width="0.8"/>')
            if b.get("label"):
                tw = _approx_width(b["label"], 8.4)
                bg += (f'<rect x="{_n(b["x"] + 4)}" y="{_n(b["y"] + 2.5)}" width="{_n(tw + 6)}" '
                       f'height="12.6" rx="2.5" fill="#ffffff" fill-opacity="0.9"/>')
                bg += _svg_text(b["x"] + 6, b["y"] + 12.0, b["label"], 8.4, MUTED, "start", "700")
            parts.append(f'<g id="lane-{escape(str(b["id"]) or "main")}">{bg}</g>')
        parts.append("</g>")

    # clusters
    if scene.get("clusters"):
        parts.append('<g id="clusters">')
        for c in scene["clusters"]:
            parts.append(
                f'<g id="cluster-{escape(str(c["id"]))}">'
                f'<rect x="{_n(c["x"])}" y="{_n(c["y"])}" width="{_n(c["w"])}" height="{_n(c["h"])}" rx="6" '
                f'fill="none" stroke="{BORDER}" stroke-width="0.9" stroke-dasharray="5,3" opacity="0.85"/>'
                + (_svg_text(c["x"] + 8, c["y"] + 12.4, c["label"], 8.4, MUTED, "start", "700")
                   if c.get("label") else "")
                + "</g>")
        parts.append("</g>")

    # edges
    parts.append('<g id="edges">')
    for e in scene["edges"]:
        pts = e["points"]
        line = trim_end(pts, ARROW_LEN * 0.75 if e["arrow"] == "solid" else 0.0)
        dash = f' stroke-dasharray="{e["dash"]}"' if e["dash"] else ""
        parts.append(f'<g id="edge-{escape(e["id"])}" data-kind="{e["kind"]}" data-from="{escape(e["from"])}" '
                     f'data-to="{escape(e["to"])}" data-source="{escape(e["source"])}">')
        parts.append(f'<path d="{path_d(line)}" fill="none" stroke="{e["color"]}" stroke-width="{_n(LW_EDGE)}"{dash} '
                     f'stroke-linecap="round" stroke-linejoin="round"/>')
        if e["arrow"] == "solid":
            tip = pts[-1]
            ux, uy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            tri = arrow_head(tip, (ux, uy))
            parts.append(f'<polygon points="{" ".join(f"{_n(px)},{_n(py)}" for px, py in tri)}" fill="{e["color"]}"/>')
        elif e["arrow"] == "tee":
            tip = pts[-1]
            ux, uy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            d = math.hypot(ux, uy) or 1.0
            px, py = -uy / d * 5.2, ux / d * 5.2
            parts.append(f'<line x1="{_n(tip[0] + px)}" y1="{_n(tip[1] + py)}" x2="{_n(tip[0] - px)}" '
                         f'y2="{_n(tip[1] - py)}" stroke="{e["color"]}" stroke-width="2.1"/>')
        # index badge
        bx, by = e["badge_pos"]
        bw_ = e.get("badge_w", 19.0)
        parts.append(
            f'<g id="badge-{escape(e["id"])}"><rect x="{_n(bx - bw_ / 2)}" y="{_n(by - 6.6)}" width="{_n(bw_)}" height="13.2" '
            f'rx="5.5" fill="#ffffff" stroke="{e["color"]}" stroke-width="0.8"/>'
            f'{_svg_text(bx, by + 2.6, e["id"], 7.2, e["color"], "middle", "700")}</g>')
        # label with white plate for legibility
        if e["label_lines"]:
            lx, ly = e["label_pos"]
            bx0, by0, bw, bh = e["label_box"]
            parts.append(f'<g id="edge-label-{escape(e["id"])}">'
                         f'<rect x="{_n(bx0 - 2)}" y="{_n(by0 - 1)}" width="{_n(bw + 4)}" height="{_n(bh + 2)}" '
                         f'rx="2.5" fill="{HALO}" fill-opacity="0.92"/>')
            for i, ln in enumerate(e["label_lines"]):
                yy = ly - (len(e["label_lines"]) - 1) * 5.0 + i * 10.0 + 3.0
                parts.append(_svg_text(lx, yy, ln, 8.4, e["color"], "middle"))
            parts.append("</g>")
        parts.append("</g>")
    parts.append("</g>")

    # nodes
    parts.append('<g id="nodes">')
    for n in scene["nodes"]:
        parts.append(f'<g id="node-{escape(n["id"])}" data-kind="{n["kind"]}" data-source="{escape(n["source"])}">')
        parts.append(shape_svg(n))
        lh = round(n["fs"] * 1.34, 3)
        block_h = len(n["lines"]) * lh
        top = n["y"] + n["h"] / 2.0 - block_h / 2.0 + lh * 0.5
        for i, ln in enumerate(n["lines"]):
            parts.append(f'<text id="node-{escape(n["id"])}-l{i}" x="{_n(n["x"] + n["w"] / 2.0)}" '
                         f'y="{_n(top + i * lh + n["fs"] * 0.34)}" font-family="{SVG_FONT_STACK}" '
                         f'font-size="{_n(n["fs"])}" fill="{INK}" text-anchor="middle" '
                         f'xml:space="preserve">{escape(ln)}</text>')
        if n["step"]:
            cx, cy = n["x"] + 1.0, n["y"] + 1.0
            parts.append(f'<g id="node-{escape(n["id"])}-step"><circle cx="{_n(cx)}" cy="{_n(cy)}" r="7.4" '
                         f'fill="{INK}"/>' + _svg_text(cx, cy + 2.6, n["step"], 7.4, "#ffffff", "middle", "700") + "</g>")
        if n["count"] not in (None, ""):
            tx = n["x"] + n["w"] - 2.0
            ty = n["y"] + n["h"] - 2.0
            label = f'×{n["count"]}'
            parts.append(f'<g id="node-{escape(n["id"])}-count">'
                         f'<rect x="{_n(tx - 22)}" y="{_n(ty - 13)}" width="22" height="13" rx="6.5" '
                         f'fill="#ffffff" stroke="{BORDER}" stroke-width="0.7"/>'
                         + _svg_text(tx - 11, ty - 3.6, label, 7.4, MUTED, "middle") + "</g>")
        if n.get("group_label"):
            parts.append(_svg_text(n["x"] + n["w"] / 2.0, n["y"] - 4.2, n["group_label"], 7.8, MUTED,
                                   "middle", "", SVG_FONT_STACK).replace("<text ", f'<text id="node-{escape(n["id"])}-group" ', 1))
        parts.append("</g>")
    parts.append("</g>")

    # legend
    legend = scene["legend"]
    ly0 = H - sum(f["h"] for f in scene["footnotes"]) - legend["height"] - 6.0
    parts.append(f'<g id="legend"><g id="legend-frame">'
                 f'<line x1="{_n(legend["x"])}" y1="{_n(ly0)}" x2="{_n(legend["x"] + legend["w"])}" y2="{_n(ly0)}" '
                 f'stroke="#dfe5e8" stroke-width="0.8"/>'
                 + _svg_text(legend["x"], ly0 + 11.0, "图例 Legend", 8.8, INK, "start", "700") + "</g>")
    row_y = ly0 + legend["head"] + 4.0
    for row in legend["swatch_rows"]:
        x = legend["x"] + 2.0
        for k in row:
            parts.append(f'<g id="legend-kind-{escape(k["kind"])}">'
                         f'<line x1="{_n(x)}" y1="{_n(row_y)}" x2="{_n(x + 22)}" y2="{_n(row_y)}" '
                         f'stroke="{k["color"]}" stroke-width="{_n(LW_EDGE)}"'
                         + (f' stroke-dasharray="{k["dash"]}"' if k["dash"] else "") + "/>")
            if k["arrow"] == "solid":
                tri = arrow_head((x + 22, row_y), (1, 0), 6.2, 4.2)
                parts.append(f'<polygon points="{" ".join(f"{_n(px)},{_n(py)}" for px, py in tri)}" fill="{k["color"]}"/>')
            elif k["arrow"] == "tee":
                parts.append(f'<line x1="{_n(x + 22)}" y1="{_n(row_y - 4)}" x2="{_n(x + 22)}" y2="{_n(row_y + 4)}" '
                             f'stroke="{k["color"]}" stroke-width="1.9"/>')
            parts.append(_svg_text(x + 27, row_y + 3.0, k["label"], legend["fs"], MUTED, "start") + "</g>")
            x += 30.0 + _approx_width(k["label"], legend["fs"]) + 14.0
        row_y += legend["lh"] + 1.0
    # edge index list, two columns
    col_y = row_y + 5.0
    col_x = [legend["x"] + 2.0, legend["x"] + 2.0 + legend["col_w"] + legend["col_gap"]]
    ci, used = 0, 0
    for item, lines in zip(legend["items"], legend["wrapped"]):
        if used >= legend["rows_per_col"] and ci == 0:
            ci, used = 1, 0
        for i, ln in enumerate(lines):
            parts.append(f'<text x="{_n(col_x[ci])}" y="{_n(col_y + (used + i) * legend["lh"] + 6.0)}" '
                         f'font-family="{SVG_FONT_STACK}" font-size="{_n(legend["fs"])}" fill="{MUTED}" '
                         f'xml:space="preserve">{escape(ln)}</text>')
        used += len(lines)
    parts.append("</g>")

    # footnotes
    fy = H - 8.0
    parts.append('<g id="notes">')
    for f in reversed(scene["footnotes"]):
        fy -= f["h"] - 2.0
        for i, ln in enumerate(f["lines"]):
            parts.append(f'<text x="{_n(legend["x"] + 2)}" y="{_n(fy + (i + 1) * 10.4)}" '
                         f'font-family="{SVG_FONT_STACK}" font-size="{_n(f["fs"])}" fill="{MUTED}" '
                         f'xml:space="preserve">{escape(ln)}</text>')
    parts.append("</g>")

    # title
    parts.append(f'<g id="title">{_svg_text(24, 30, scene["title"], 17.0, INK, "start", "700")}')
    if scene.get("subtitle"):
        parts.append(_svg_text(24, 44, scene["subtitle"], 9.6, MUTED, "start"))
    parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts)


def _approx_width(text: str, fs: float) -> float:
    from textmetrics import metrics
    return metrics.width(text, fs)


# ---- PDF ------------------------------------------------------------------
def to_pdf(scene: Dict[str, Any], path: str, dpi: int = 300) -> Dict[str, Any]:
    import pymupdf

    fonts = discover()
    reg = fonts.get("regular")
    bold = fonts.get("bold") or reg
    W, H = scene["width"], scene["height"]
    doc = pymupdf.open()
    page = doc.new_page(width=W, height=H)
    ok_font = True
    try:
        page.insert_font(fontname="F0", fontfile=reg)
        page.insert_font(fontname="F1", fontfile=bold)
    except Exception:
        ok_font = False

    def text(pt, s, size, color, font="F0"):
        try:
            page.insert_text(pt, s, fontname=font if ok_font else "helv", fontsize=size, color=_rgb(color),
                             render_mode=0)
        except Exception:
            page.insert_text(pt, s, fontname="helv", fontsize=size, color=_rgb(color))

    def ctext(cx, baseline, s, size, color, font="F0"):
        w = 0.0
        try:
            f = pymupdf.Font(fontfile=bold if font == "F1" else reg) if ok_font else None
            w = f.text_length(s, size) if f is not None else 0.0
        except Exception:
            w = len(s) * size * 0.55
        text((cx - w / 2.0, baseline), s, size, color, font)

    # swimlane bands
    for b in scene.get("bands") or []:
        page.draw_rect(_rect(b["x"], b["y"], b["w"], b["h"]), color=None, fill=_rgb(BAND), width=0)
        page.draw_line((b["x"], b["y"]), (b["x"] + b["w"], b["y"]), color=_rgb("#dfe5e8"), width=0.8)
        if b.get("label"):
            tw = _approx_width(b["label"], 8.4)
            page.draw_rect(_rect(b["x"] + 4, b["y"] + 2.5, tw + 6, 12.6), color=None,
                           fill=_rgb("#ffffff"), width=0, fill_opacity=0.9)
            text((b["x"] + 6, b["y"] + 12.0), b["label"], 8.4, MUTED, "F1")

    # clusters
    for c in scene.get("clusters") or []:
        page.draw_rect(_rect(c["x"], c["y"], c["w"], c["h"]), color=_rgb(BORDER), fill=None, width=0.9,
                       dashes="[5 3] 0", radius=0.06)
        if c.get("label"):
            text((c["x"] + 8, c["y"] + 12.4), c["label"], 8.4, MUTED, "F1")

    # edges
    for e in scene["edges"]:
        pts = e["points"]
        line = trim_end(pts, ARROW_LEN * 0.75 if e["arrow"] == "solid" else 0.0)
        page.draw_polyline(line, color=_rgb(e["color"]), fill=None, width=LW_EDGE,
                           dashes=("[%s] 0" % e["dash"].replace(",", " ")) if e["dash"] else None,
                           lineCap=1, lineJoin=1)
        if e["arrow"] == "solid":
            ux, uy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            tri = arrow_head(pts[-1], (ux, uy))
            page.draw_polyline(tri, color=_rgb(e["color"]), fill=_rgb(e["color"]), width=0.4, lineJoin=1)
        elif e["arrow"] == "tee":
            ux, uy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            d = math.hypot(ux, uy) or 1.0
            px, py = -uy / d * 5.2, ux / d * 5.2
            page.draw_line((pts[-1][0] + px, pts[-1][1] + py), (pts[-1][0] - px, pts[-1][1] - py),
                           color=_rgb(e["color"]), width=2.1)
        # badge
        bx, by = e["badge_pos"]
        bw_ = e.get("badge_w", 19.0)
        page.draw_rect(_rect(bx - bw_ / 2, by - 6.6, bw_, 13.2), color=_rgb(e["color"]), fill=_rgb("#ffffff"),
                       width=0.8, radius=0.4)
        ctext(bx, by + 2.6, e["id"], 7.2, e["color"], "F1")
        # label
        if e["label_lines"]:
            lx, ly = e["label_pos"]
            bx0, by0, bw, bh = e["label_box"]
            page.draw_rect(_rect(bx0 - 2, by0 - 1, bw + 4, bh + 2), color=None, fill=_rgb(HALO), width=0,
                           fill_opacity=0.92)
            for i, ln in enumerate(e["label_lines"]):
                yy = ly - (len(e["label_lines"]) - 1) * 5.0 + i * 10.0 + 3.0
                ctext(lx, yy, ln, 8.4, e["color"])

    # nodes
    for n in scene["nodes"]:
        shape_pdf(page, n, "F0")
        lh = round(n["fs"] * 1.34, 3)
        block_h = len(n["lines"]) * lh
        top = n["y"] + n["h"] / 2.0 - block_h / 2.0 + lh * 0.5
        for i, ln in enumerate(n["lines"]):
            ctext(n["x"] + n["w"] / 2.0, top + i * lh + n["fs"] * 0.34, ln, n["fs"], INK, "F0")
        if n["step"]:
            cx, cy = n["x"] + 1.0, n["y"] + 1.0
            page.draw_circle((cx, cy), 7.4, color=None, fill=_rgb(INK), width=0)
            ctext(cx, cy + 2.6, n["step"], 7.4, "#ffffff", "F1")
        if n["count"] not in (None, ""):
            tx, ty = n["x"] + n["w"] - 2.0, n["y"] + n["h"] - 2.0
            page.draw_rect(_rect(tx - 22, ty - 13, 22, 13), color=_rgb(BORDER), fill=_rgb("#ffffff"),
                           width=0.7, radius=0.5)
            ctext(tx - 11, ty - 3.6, f'×{n["count"]}', 7.4, MUTED, "F0")
        if n.get("group_label"):
            ctext(n["x"] + n["w"] / 2.0, n["y"] - 4.2, n["group_label"], 7.8, MUTED, "F0")

    # legend
    legend = scene["legend"]
    ly0 = H - sum(f["h"] for f in scene["footnotes"]) - legend["height"] - 6.0
    page.draw_line((legend["x"], ly0), (legend["x"] + legend["w"], ly0), color=_rgb("#dfe5e8"), width=0.8)
    text((legend["x"], ly0 + 11.0), "图例 Legend", 8.8, INK, "F1")
    row_y = ly0 + legend["head"] + 4.0
    for row in legend["swatch_rows"]:
        x = legend["x"] + 2.0
        for k in row:
            page.draw_line((x, row_y), (x + 22, row_y), color=_rgb(k["color"]), width=LW_EDGE,
                           dashes=("[%s] 0" % k["dash"].replace(",", " ")) if k["dash"] else None)
            if k["arrow"] == "solid":
                tri = arrow_head((x + 22, row_y), (1, 0), 6.2, 4.2)
                page.draw_polyline(tri, color=_rgb(k["color"]), fill=_rgb(k["color"]), width=0.3)
            elif k["arrow"] == "tee":
                page.draw_line((x + 22, row_y - 4), (x + 22, row_y + 4), color=_rgb(k["color"]), width=1.9)
            text((x + 27, row_y + 3.0), k["label"], legend["fs"], MUTED, "F0")
            x += 30.0 + _approx_width(k["label"], legend["fs"]) + 14.0
        row_y += legend["lh"] + 1.0

    col_y = row_y + 5.0
    col_x = [legend["x"] + 2.0, legend["x"] + 2.0 + legend["col_w"] + legend["col_gap"]]
    ci, used = 0, 0
    for item, lines in zip(legend["items"], legend["wrapped"]):
        if used >= legend["rows_per_col"] and ci == 0:
            ci, used = 1, 0
        for i, ln in enumerate(lines):
            text((col_x[ci], col_y + (used + i) * legend["lh"] + 6.0), ln, legend["fs"], MUTED, "F0")
        used += len(lines)

    # footnotes
    fy = H - 8.0
    for f in reversed(scene["footnotes"]):
        fy -= f["h"] - 2.0
        for i, ln in enumerate(f["lines"]):
            text((legend["x"] + 2, fy + (i + 1) * 10.4), ln, f["fs"], MUTED, "F0")

    text((24, 30), scene["title"], 17.0, INK, "F1")
    if scene.get("subtitle"):
        text((24, 44), scene["subtitle"], 9.6, MUTED, "F0")

    try:
        doc.subset_fonts()
    except Exception:
        pass
    doc.set_metadata({"title": scene["title"], "producer": "apparatus-route-diagram skill",
                      "creator": "apparatus-route-diagram", "subject": "Evidence-linked schematic"})
    doc.save(path, deflate=True, garbage=3)
    doc.close()
    return {"pdf": path, "font_embedded": ok_font, "font_file": reg}


def pdf_to_png(pdf_path: str, png_path: str, dpi: int = 300) -> Dict[str, Any]:
    import pymupdf
    doc = pymupdf.open(pdf_path)
    pix = doc[0].get_pixmap(dpi=dpi, alpha=False)
    pix.save(png_path)
    info = {"width_px": pix.width, "height_px": pix.height, "dpi": dpi}
    doc.close()
    return info


def ink_coverage(png_path: str) -> float:
    """Fraction of non-white pixels - a cheap 'is the figure actually drawn' test."""
    try:
        import pymupdf
        pix = pymupdf.Pixmap(png_path)
        samples = pix.samples
        n = pix.width * pix.height
        stride = max(1, n // 40000)
        dark = 0
        total = 0
        for i in range(0, n, stride):
            o = i * pix.n
            if samples[o] < 245 or samples[o + 1] < 245 or samples[o + 2] < 245:
                dark += 1
            total += 1
        return round(dark / max(1, total), 4)
    except Exception:
        return -1.0


def render(scene: Dict[str, Any], out_dir: str, dpi: int = 300) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, "figure.svg")
    pdf_path = os.path.join(out_dir, "figure.pdf")
    png_path = os.path.join(out_dir, "figure.png")
    svg = to_svg(scene)
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    status: Dict[str, Any] = {"svg": {"path": svg_path, "bytes": len(svg.encode("utf-8"))}}
    try:
        meta = to_pdf(scene, pdf_path)
        status["pdf"] = {"path": pdf_path, "bytes": os.path.getsize(pdf_path),
                         "font_embedded": meta["font_embedded"], "font_file": meta["font_file"]}
        try:
            info = pdf_to_png(pdf_path, png_path, dpi=dpi)
            status["png"] = {"path": png_path, "bytes": os.path.getsize(png_path), **info,
                             "ink_coverage": ink_coverage(png_path)}
        except Exception as exc:
            status["png"] = {"path": png_path, "error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        status["pdf"] = {"path": pdf_path, "error": f"{type(exc).__name__}: {exc}"}
        status["png"] = {"path": png_path, "error": "skipped because PDF export failed"}
        _svg_fallbacks(svg_path, pdf_path, png_path, status)
    return status


def _svg_fallbacks(svg_path: str, pdf_path: str, png_path: str, status: Dict[str, Any]) -> None:
    """Last resort: try rsvg-convert or cairosvg when the native PDF path fails."""
    import shutil
    import subprocess
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", pdf_path, svg_path], check=False)
        subprocess.run(["rsvg-convert", "-f", "png", "-z", "3", "-o", png_path, svg_path], check=False)
        if os.path.exists(pdf_path):
            status["pdf"] = {"path": pdf_path, "bytes": os.path.getsize(pdf_path),
                             "font_embedded": False, "fallback": "rsvg-convert"}
        if os.path.exists(png_path):
            status["png"] = {"path": png_path, "bytes": os.path.getsize(png_path),
                             "fallback": "rsvg-convert", "ink_coverage": ink_coverage(png_path)}
        return
    try:
        import cairosvg  # type: ignore
        cairosvg.svg2pdf(url=svg_path, write_to=pdf_path)
        cairosvg.svg2png(url=svg_path, write_to=png_path, scale=3)
        status["pdf"] = {"path": pdf_path, "bytes": os.path.getsize(pdf_path),
                         "font_embedded": False, "fallback": "cairosvg"}
        status["png"] = {"path": png_path, "bytes": os.path.getsize(png_path),
                         "fallback": "cairosvg", "ink_coverage": ink_coverage(png_path)}
    except Exception:
        return
