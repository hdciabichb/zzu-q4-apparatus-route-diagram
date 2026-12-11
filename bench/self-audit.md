# Self-audit: v1 (matplotlib only) vs v2 (model + SVG/PDF + checks)

**What this is.** A reproducible, local comparison on the *synthetic* examples shipped
with this Skill. It is not a platform score, not a judge verdict, and not a claim about
the hidden cases. Its purpose is to show, with commands anyone can re-run, which defects
the new pipeline removes and what it costs.

**How to reproduce**

```bash
# v1: the previous single-file renderer (kept as diagram.py, now delegating to v2)
python diagram.py example.json out-v1
# v2
python scripts/run.py example.json out-v2 --dpi 300
python scripts/run.py examples/example-apparatus.json out-rig --dpi 300
```

## 1. Same input, same figure, two pipelines

Input: `example.json` - 4 nodes, 4 edges (material / sequence / data / recycle).

| Observable | v1 | v2 | How it was checked |
| --- | --- | --- | --- |
| On-figure edge labels | **0 of 4** (numbers only, text list at the bottom) | **4 of 4** ("Slurry", "Catalyst batch", "Conversion metrics", "Refine recipe") | reading the PNG |
| Badge numerals legible | **0 of 4** - the four badges rendered as empty boxes because the resolved face (`DengXian`) produced no glyph for the digits | **4 of 4** | PNG at 1:1 and 300 dpi crop |
| Legend visual key | **0 swatches** (a single text line listing kinds) | **4 swatches** + per-edge numbered cross-reference | SVG `legend-kind-*` groups |
| Group label collision | **2 of 3** stage labels sat on the return path | **0 of 3** (labels moved above the box) | PNG inspection |
| Arrowhead placement | the return path's head was obscured by the group label at its target | all 4 heads on the declared face | `D2` check (endpoint ≤4 pt from the node rect) |
| Automated checks | **0** (`figure-audit.json`: 12 informational keys, no verdict) | **34 checks, 0 fail, 0 warn** | `verify-report.md` |
| CJK safety | font resolved per-platform; Chinese went through the matplotlib text path | **subset-embedded TrueType in the PDF**, live `<text>` in the SVG | `X5`, `X7`, `R2` |

## 2. Capability that did not exist in v1

v1 could draw a **dependency route**. An apparatus had to be hand-authored as SVG by
the agent - no port anchoring, no cluster frames, no routing, no checks.

| Task | v1 | v2 |
| --- | --- | --- |
| 13-part rig, 4 subassemblies, 12 connections, 2 declared ports | not supported by the script | rendered in **4.1 s**, 34 checks pass |
| Zoom companion panel of one subassembly | manual SVG | `--detail furnace,bed,tc1,tc2,tctrl` in the same run |
| Re-render after one source change | re-write the model and eyeball the difference | `--compare`, `change-record.json` names the changed node/edge |
| Port-vs-geometry honesty | not recorded | every endpoint labelled `declared` or `inferred` in the audit |

## 3. Cost

| Run | v1 | v2 |
| --- | --- | --- |
| 4-node route, 300 dpi | 1.75 s | 2.20 s |
| 9-node route with 2 swimlanes | – | 3.24 s |
| 13-node apparatus + 4 clusters | – | 4.11 s |

Median of 3 runs, same machine, cold process each time. v2 is **0.5–2.4 s slower** per
render and produces a ~95 KB PDF (the v1 PDF was 25 KB without an embedded subset font).
The trade is deliberate: a few hundred milliseconds buy the 34 checks and a printable
font. No extra model requests are involved in either pipeline.

## 4. Defects found by the checks while building this version

These are real regressions the self-check caught, listed because they are the kind of
thing that silently ships:

| Defect | How it was caught | Fix |
| --- | --- | --- |
| SVG `<line>` for the legend swatch left unclosed → file was not well-formed XML | `R6` (ElementTree) | append `/>` |
| PDF page matched the canvas but text extraction returned nothing (font not embedded properly) | `X7` | embed + `subset_fonts()` |
| A 20 pt canvas width overshoot clipped `E12`'s badge behind a label plate | visual + `L2` | two-pass placement (badges first), dynamic badge width |
| Cluster grid used each member's own width per column → overlapping boxes in the reactor block | `G1` | per-column widths / per-row heights |
| Lane title drawn but missing in the PDF back end (only added to SVG) | visual comparison of SVG and PDF | same scene → both back ends |
| 23 MB PDF from an unsubsetted 20 MB CJK face | file size check | `doc.subset_fonts()` → 95 KB |
| `N₂`/`cm³` drawn as an empty box although the text layer was correct | 700 dpi crop of the PDF (X7 cannot see glyphs) | pre-layout glyph coverage test + ASCII normalisation, logged in the audit |

## 5. Limits of this audit

- Inputs are synthetic demos with invented sources; they exercise geometry and
  encoding, not scientific reading.
- No third-party agent was run as a baseline, so "baseline" here means **v1 of this
  Skill**, not another team's agent. A cross-agent comparison needs
  `bench/compare-protocol.md` and real case material.
- Single machine, single font stack (Windows, Microsoft YaHei). Linux without
  `fonts-noto-cjk` will legitimately report `cjk_font_found: false`; the PDF would then
  fall back and the audit says so.
- Timings include Python start-up (~0.35 s of the total).

## 6. What is claimed, precisely

> On the two shipped synthetic examples, v2 removes four classes of delivery defect
> (missing on-figure labels, illegible badge glyphs, text-only legend, label/path
> collisions) that v1 produced, adds an apparatus engine and 34 automated checks, and
> costs 0.5–2.4 s more compute per render. No claim is made about the graded cases.
