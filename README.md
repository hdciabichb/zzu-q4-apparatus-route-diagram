# apparatus-route-diagram

A small, dependency-light toolkit that turns **evidence-linked JSON** into an
**editable apparatus diagram, process flow or technical route figure**, and then
checks its own work.

Two things make it different from "draw me a diagram":

1. **The figure is a projection of a data model.** Parts, ports, flows, stages and
   every connection are first written down as a JSON model with a source locator
   each. Layout is recomputed from that model on every run, so the picture cannot
   drift away from the evidence, and a material change shows up as a diff.
2. **The deliverable is inspected before it is called finished.** 34 automated
   checks cover structure, traceability, arrow direction, endpoint attachment,
   geometry collisions, legend coverage, SVG text fidelity, XML validity, PDF font
   embedding and raster resolution.

---

## 1. Install

```bash
python -m pip install pymupdf          # required: PDF export, font metrics, PNG
python -c "import pymupdf; print(pymupdf.__version__)"
```

- Python **3.10+**. No LaTeX, no Node, no Graphviz, no ImageMagick.
- A **CJK font** is required for Chinese text: Windows `Microsoft YaHei`
  (`msyh.ttc`) is found automatically; on Linux install `fonts-noto-cjk` or
  `fonts-wqy-zenhei`. See `scripts/textmetrics.py` for the search order.
- `rsvg-convert` or `cairosvg` are optional last-resort exporters if PyMuPDF is
  absent.

```bash
git clone <this repo>                       # or copy the directory
cd apparatus-route-diagram
python scripts/selftest.py                  # renders all examples, asserts 34/34 checks
python scripts/run.py example.json /tmp/out && ls /tmp/out
```

Expected console (abridged):

```json
{"status": "delivered", "mode": "route", "nodes": 4, "edges": 4,
 "canvas_pt": [760.0, 241.21], "scale": 1.0,
 "exports": {"svg": true, "pdf": true, "png": true},
 "verify": {"checks": 34, "fail": 0, "warn": 0, "pass": 34, "verdict": "pass"}}
```

---

## 2. Sixty-second tour

```bash
# 1. a technical route with swimlanes, a branch, a decision and a recycle loop
python scripts/run.py examples/example-route-zh.json out/route

# 2. a rig: clusters (feed / reactor / separation / analysis), vessels, ports
python scripts/run.py examples/example-apparatus.json out/rig

# 3. a zoom companion panel for one subassembly
python scripts/run.py examples/example-apparatus.json out/rig \
       --detail furnace,bed,tc1,tc2,tctrl --detail-label A

# 4. what changed after the source was revised?
python scripts/run.py model-v2.json out/v2 --compare model-v1.json
cat out/v2/change-record.json
```

Every run writes: `figure.svg`, `figure.pdf`, `figure.png`,
`figure-model.json`, `figure-audit.json`, `verify-report.json`,
`verify-report.md` (+ `change-record.json` with `--compare`).

---

## 3. Two layout modes

### `route` / `flow` - steps and stages

Nodes are placed in columns by **longest-path rank**, then pulled as late as
possible so an input is not parked far away from the step it feeds. Optional
`lanes` become horizontal swimlanes, so "materials preparation" and
"characterisation" can run in parallel bands. `diamond` nodes are decisions,
`capsule` nodes milestones, `step` adds a numbered badge that can be matched to the
protocol numbering. `recycle` / `feedback` edges close a loop and are routed as a
return bus under the lanes.

```json
{"mode": "route",
 "lanes": [{"id": "prep", "label": "材料制备"}, {"id": "eval", "label": "性能评价"}],
 "nodes": [{"id": "mix", "label": "前驱体配制", "lane": "prep", "step": "1", "source": "S1"},
           {"id": "judge", "label": "比容量 ≥ 300 mAh/g ?", "kind": "decision", "lane": "eval", "step": "7", "source": "S5"}],
 "edges": [{"id": "E9", "from": "judge", "to": "mix", "kind": "recycle", "label": "未达标：调整配比", "source": "S5"}]}
```

### `apparatus` - a physical rig

Nodes are grouped into **clusters** (subassemblies). Each cluster is laid out by its
own internal dependencies, so the cluster itself reads as a chain; clusters are then
snake-packed along the process order of the whole rig. Every endpoint is anchored on
a **declared port** (`"ports": [{"id": "out", "side": "right"}]`) when the source
gives one, otherwise on the side facing the counterpart - and the audit records which
of the two happened (`routing_basis: "declared/inferred"`). Connections are routed as
Manhattan polylines that avoid unrelated parts; crossing a *neighbouring* assembly
frame is allowed but penalised, so the router prefers a clean detour when one exists.

Shapes: `rounded`, `box`, `diamond`, `capsule`, `cylinder`, `hexagon`, `circle`.
`count` prints a `×n` pill - the fastest way to prove "two thermocouples, not one".
`pos: [x, y]` switches to manual placement for every node that declares it.

---

## 4. The model (short reference)

| Object | Required | Notes |
| --- | --- | --- |
| `mode` | no | `route` (default), `flow`, `apparatus` |
| `title`, `subtitle` | title | subtitle is a second line in 9.6 pt |
| `langs` | no | `bi` (default, "物料 Material"), `zh`, `en` |
| `sources[]` | no | `{id, locator, quote}` evidence registry |
| `nodes[]` | yes | `id`, `label`, `source`; optional `kind`, `shape`, `group`, `lane`, `order`, `step`, `count`, `cluster`, `ports[]`, `pos` |
| `edges[]` | yes | `from`, `to`, `kind`, `source`; optional `id`, `label`, `from_port`, `to_port`, `uncertain` |
| `clusters[]` | no | `{id, label, members[], source, cols}` |
| `lanes[]` | no | `{id, label}` - route mode swimlanes |
| `kind_labels` | no | override legend text per kind |
| `uncertainties[]`, `assumptions[]` | no | printed as footnotes **in the figure** |

`source` accepts a registry id (`"S3"`) or a free-text locator (`"methods.md L12"`,
`"paper.pdf p.4 Fig.2B"`). Free text is counted but flagged for review, because only
registry ids can be cross-checked. Full contract: `references/ir-spec.md`.

---

## 5. What the self-check actually tests

`verify-report.md` is a table of 34 checks in seven groups. Failures block delivery
(exit code 1); warnings must be answered in the write-up.

| Group | Examples |
| --- | --- |
| Structure `S*` | unique ids, resolvable endpoints, every entity labelled, declared ports exist, counts explicit |
| Traceability `T*` | 100 % of elements carry a locator, no orphan source, no prose-shaped locator |
| Direction `D*` | arrowhead style matches the flow kind; endpoints sit on the nodes they name; undirected kinds have no arrow |
| Geometry `G*` | no box overlap, nothing off-canvas, no link through an unrelated part, labels clear of parts, ≥7.2 pt text, frames enclose members |
| Legend `L*` | every used kind appears, every numbered link is listed with its endpoints, legend has real swatches |
| SVG `R*` | live `<text>` not outlines, named objects, CJK stack declared, XML parses |
| Export `X*` | PDF exists, PNG exists and is not blank, page = canvas, font embedded, node names extractable as text, raster ≥1500 px |

Thresholds and the exact probe for each check: `references/exports-and-checks.md`.

---

## 6. Using it inside a graded case

The runner is deliberately ignorant of any platform schema. When a case supplies
`/input/case.json` with an `output_contract`:

1. Read the contract **first** and keep every original key and `case_id`.
2. Build the model in `/app/work`, render into `/app/output`.
3. Fill `result.json` with the contract fields plus, per artifact, the relative path,
   the audit's source coverage, `uncertainties`, and `status`
   (`complete` / `partial` / `blocked`).
4. Never drop a contract field because the model has no value for it - write `null`
   and explain in `notes`. Never claim a render that `figure-audit.json` does not
   list.

A worked template: `references/result-json.md`.

---

## 7. Budget-friendly working style

- Rendering costs **no model requests**; iterate on the model instead of re-reading
  the sources.
- Write the model incrementally: nodes first (they validate alone), then edges, then
  clusters/lanes. `run.py` fails fast on structural errors with an actionable hint.
- Keep labels short. A label that needs three lines usually belongs in the legend or
  the caption.
- If a figure exceeds about 20 nodes, plan two panels up front; retrofitting a split
  costs more than starting with one.

---

## 8. Troubleshooting

| Message | Cause | Fix |
| --- | --- | --- |
| `edge 1 refers to an unknown node` | typo in `from`/`to` | fix the id; ids are case-sensitive |
| `port 'x' is not declared on node 'y'` | edge names an undeclared port | declare it in `ports`, or drop the reference |
| `unsupported kind` | invented flow kind | pick one of the 18 in `references/encoding.md` |
| `canvas scaled by 0.86` | natural width > paper | split panels, shorten labels, or accept the scale (fonts stay ≥7.2 pt) |
| `X2 fail` | no PNG | install `pymupdf`, or ship SVG+PDF and say so |
| `X7 fail` | a node name missing from PDF text | the label was clipped; shorten it and re-run |
| `G3 warn` | a link crosses an unrelated box | move the parts apart, add a cluster, or accept and explain |
| tofu boxes in a viewer | viewer lacks a CJK face | ship the PDF/PNG (font is embedded) alongside the SVG |

Deeper matrix, including ambiguous processes and conflicting ports:
`references/failures.md`.

---

## 9. Honest limits

- Schematic, not CAD: no dimensions, tolerances, scale bars or 3-D.
- ≤36 nodes per panel; layout is tuned for 4–24.
- Deterministic layout cannot resolve every aesthetic trade-off; manual `pos`
  exists for the cases where the author knows better.
- No scientific validation: an edge is drawn because the model says so, not because
  the claim is true.
- PDF/PNG are **run outputs**, not Skill resources; the packaged skill stays UTF-8
  text (≤50 files, ≤500 KB each, ≤2 MB total, no symlinks).

---

## 10. Extending

- **New flow kind**: add one entry to `EDGE_KINDS` in `scripts/irmodel.py`
  (colour, dash, arrow, zh/en label). It automatically appears in the legend,
  the checks and the audit.
- **New shape**: add the outline in `shape_svg()` and `shape_pdf()`
  (`scripts/render.py`) and the min-size rule in `_shape_bounds()`
  (`scripts/layout.py`).
- **New paper size**: change `PAPER_W` / `MAX_SCALE_W` in `scripts/layout.py`.
- **Localised edit of an existing native diagram**: keep the untouched objects and
  save a separate copy - never flatten an author's figure into a redrawn one.

Version history and the rationale for each change: `CHANGELOG.md`.
