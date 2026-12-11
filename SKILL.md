---
name: apparatus-route-diagram
description: Turn apparatus lists, assembly notes and method paragraphs into evidence-linked, editable apparatus diagrams, process flows and technical route figures - layered/swimlane or port-anchored cluster layout, double-encoded legend, real SVG + vector PDF + PNG, and an automatic 34-point self-check. Use for 装置图 / 流程图 / 技术路线图, component-port extraction, material-energy-signal flow, or a verified redraw after an input change.
---

# Apparatus & Technical Route Diagram

Draw what the source actually says, keep every part and every arrow traceable to a
locator, and hand over something a human can still edit.

## Use this skill when

- A list, assembly note, BOM-like paragraph or methods section must become an
  **apparatus / rig schematic** (parts, ports, tubing, feed and waste outlets).
- A protocol or plan must become a **process flow** (ordered steps, parallel
  branches, decision points, recycle loops, termination).
- A proposal or thesis needs a **technical route** (stages, milestones, inputs and
  outputs, dependencies between work packages).
- An existing figure must be **regenerated after the source changed**, with a
  record of exactly which node or edge moved.

Do **not** use it for data plotting, curve fitting, statistical claims, judging
whether the science is sound, or journal page layout. It does not invent parts,
ports or connections.

## Deliverables (per run)

| File | Purpose |
| --- | --- |
| `figure.svg` | editable source: named groups `node-*`, `edge-*`, live `<text>` |
| `figure.pdf` | vector, subset-embedded CJK font, page = designed canvas |
| `figure.png` | raster preview at 300 dpi (240–600 via `--dpi`) |
| `figure-model.json` | the normalised evidence-linked model (re-render from this) |
| `figure-audit.json` | per-node/edge source locator, positions, routing basis, export status |
| `verify-report.md` / `.json` | 34 automated checks with pass/warn/fail and metrics |
| `change-record.json` | only with `--compare`: what changed between two revisions |
| `figure-detail-<L>/` | only with `--detail`: a zoom companion panel of a subassembly |

## Procedure

1. **Read before drawing.** Load `task.md` / `case.json`, the methods text and any
   supplied figure. Note the case's `output_contract`; it is the boss, not this
   file. Record page/line/Fig locators as you read, not afterwards.
2. **Extract, do not embellish.** For apparatus: every part with its documented
   name, count and role; every connection the source supports. For a flow: every
   step, its inputs/outputs, branch conditions, recycle and waste streams. Mark a
   connection `uncertain: true` instead of guessing; missing information goes to
   `uncertainties`, never into a drawn pipe.
3. **Write the model** (`model.json`, UTF-8) with `sources` + `nodes` + `edges`
   (+ `clusters`, `lanes`). One node per real entity, one edge per real link,
   `source` on every one of them. See `references/ir-spec.md`.
4. **Render**: `python "$SKILL/scripts/run.py" model.json /app/work/out`. Add
   `--compare old.json` when a previous revision exists, so the change is recorded.
   The script recomputes the layout from the graph every run - never patch
   coordinates by hand unless the source gives real geometry (`pos`).
5. **Fix what the self-check flags.** `verify-report.md` names the defect by id.
   Typical repairs: split an over-long label, add the missing `source`, declare a
   port, move an edge to `association` when direction is unsupported, shorten the
   legend text. Re-run; do not hand-edit the SVG to hide a failure.
6. **Look at the PNG.** Confirm the check list did not miss a visual defect
   (arrowhead landing on the wrong face, a label over a junction, a line that
   reads as a pipe when it is a signal).
7. **Write `result.json`** by copying the case's original schema and filling it:
   keep every original key and `case_id`, add the artifact paths, source coverage,
   uncertainties and status. Then state limits honestly in the write-up.

## Commands

```bash
# SKILL = the directory holding this file; the harness installs it at /skills/weekly-skill
SKILL="${SKILL:-/skills/weekly-skill}"
python "$SKILL/scripts/run.py" model.json out/            # route / flow / apparatus
python "$SKILL/scripts/run.py" model.json out/ --mode apparatus --dpi 300
python "$SKILL/scripts/run.py" card-v2.json out/ --compare card-v1.json
python "$SKILL/scripts/run.py" rig.json out/ --detail furnace,bed,tc1 --detail-label A
python "$SKILL/scripts/verify.py" out/                    # re-check an existing output dir
python "$SKILL/scripts/selftest.py"                       # render all examples, assert 34/34
```

Exit codes: `0` delivered, `1` delivered with a failed check, `2` model unusable
(JSON shows `error` + `hint`). Budget-friendly: render early, refine later; one run
costs no model requests.

## Model in one screen

```json
{
  "mode": "apparatus",
  "title": "固定床评价装置",
  "sources": [{"id": "S1", "locator": "methods.md L12", "quote": "N2 经 MFC 进入汽化器"}],
  "clusters": [{"id": "feed", "label": "进料单元", "members": ["n2", "mfc", "vap"], "source": "S1"}],
  "nodes": [
    {"id": "n2", "label": "N₂ 钢瓶", "kind": "reservoir", "shape": "cylinder", "count": 1, "source": "S1"},
    {"id": "mfc", "label": "质量流量计", "kind": "instrument", "source": "S1",
     "ports": [{"id": "out", "side": "right", "role": "出口"}]}
  ],
  "edges": [{"id": "E1", "from": "n2", "to": "mfc", "kind": "gas", "label": "N₂", "source": "S1"}],
  "uncertainties": ["管径未在来源中给出，图中不标注尺寸。"]
}
```

Route mode adds `lanes` (swimlanes), `step` (numbered badge), `shape: diamond` for
decisions; `recycle` closes a loop. Full field contract and all 18 edge kinds:
`references/ir-spec.md`, `references/encoding.md`.

## Guarantees

- Layout is **deterministic**: same model in, same geometry out, so a diff means a
  real content change.
- Every drawn object carries `id`, `data-kind` and `data-source`; the audit repeats
  them with coordinates.
- Text stays **live text** in the SVG and a **real embedded font** in the PDF, so
  Chinese labels survive printing, Illustrator and copy-out.
- Colour is **double-encoded** with line style and arrowhead, so the figure still
  reads in greyscale and for colour-blind readers.
- Nothing is auto-invented: no ports, no pipes, no numbers beyond the source.

## Failure handling (short form)

| Symptom | Action |
| --- | --- |
| `unsupported kind 'x'` | use a kind from `references/encoding.md`; do not invent one |
| `port 'p' is not declared` | declare it on the node, or drop the port and let the router pick a side |
| label clipped / overlaps | shorten the label, or set `label` on the edge only when it adds information |
| `canvas scaled by 0.x` | natural width exceeded the paper; split panels or shorten labels |
| no CJK font found | install `fonts-noto-cjk`; the SVG still renders with the viewer's font stack |
| `X2 fail` (no PNG) | PyMuPDF missing: `pip install pymupdf`; otherwise ship SVG + PDF and say so |
| very dense figure | `--detail` a subassembly as a companion panel; keep ≤36 nodes per panel |

Detailed matrix: `references/failures.md`.

## Limits

- ≤36 nodes per panel (validation refuses more - split instead of shrinking).
- One canvas per run; multi-panel journals are composed by the author.
- Geometry is schematic, not CAD: no dimensions, no scale bar, no 3-D.
- The script never decides whether a connection is scientifically valid.
- Binaries (PDF/PNG) belong in the run output directory, never in the Skill
  resource package, which stays UTF-8 text only.

## Files

```
SKILL.md  README.md  CHANGELOG.md  SUBMISSION.md  GITHUB_URL.txt
diagram.py                 compatibility wrapper (python diagram.py model.json out/)
example.json               smallest route model (4 nodes)
scripts/  run.py  irmodel.py  layout.py  render.py  verify.py  textmetrics.py
references/ ir-spec.md  encoding.md  layout-rules.md  exports-and-checks.md  failures.md
            apparatus-geometry.md  workflow.md  result-json.md
examples/ example-route-zh.json  example-apparatus.json  demo-output/{figure.svg,verify-report.md}
bench/    compare-protocol.md  self-audit.md
```

`examples/*` are synthetic demonstrations with invented sources (`demo.md`,
`route-demo.md`). They are **not** benchmark cases and their content is not a
scientific claim.
