# SUBMISSION — apparatus-route-diagram

Challenge: 郑州大学第二站 p2 · 04 实验装置图与技术路线图 (`challenge-9034312d`).
This file explains what the work is, why it is a Skill rather than a sample answer, and
how a reviewer can verify it in five minutes.

## 1. The good task

A methods paragraph names parts ("N₂ 经质量流量计进入汽化器") and hides structure: which
part is a vessel, which line is a signal, which step depends on which. Turning that into
a figure is not a drawing problem, it is an **extraction + encoding + verification**
problem, and the failure modes are specific: parts that do not exist, arrows pointing
the wrong way, numbering that no longer matches the text, legends that disagree with the
lines, Chinese that breaks on export, and "editable" figures that are one flat picture.

## 2. The work

A Skill that makes the figure a **projection of an evidence-linked JSON model**:

- `scripts/irmodel.py` — schema, normalisation, source coverage, structural diff.
- `scripts/layout.py` — two layout engines: layered + swimlane (route/flow) and
  cluster + port- anchored Manhattan (apparatus), with gutter reservation for labels,
  two-pass badge/label placement, and one uniform scale to the paper.
- `scripts/render.py` — one scene → editable SVG (live text, named groups) and a vector
  PDF with a **subset-embedded CJK face**; PNG is rasterised from that PDF.
- `scripts/verify.py` — **34 checks**: structure, traceability, arrow direction,
  endpoint attachment, collisions, legend coverage, SVG text fidelity, XML validity,
  font embedding, text extractability, raster resolution.
- `scripts/run.py` — one command, plus `--compare` (change record) and `--detail`
  (zoom companion panel).

## 3. Why it is better than a picture

| Rubric concern | How this work answers it |
| --- | --- |
| 任务完成度 | the run produces real SVG + PDF + PNG + model + audit, not advice |
| 结果正确性 | ports, counts, kinds and directions are model fields; `D1/D2/S4` fail the build if they drift |
| 结果完整性 | parts, clusters, ports, flows, legend, footnotes, editable source, three formats |
| 结果可核验性 | every element carries a locator; the audit repeats positions and `routing_basis` |
| 质量增益 | same input, v1 produced 0/4 labels, 4/4 illegible badges, 0 swatches (see `bench/self-audit.md`) |
| 效率增益 | re-render after a change is one command with a change record; no manual re-draw |
| 增益可验证性 | `bench/compare-protocol.md` + the self-audit's before/after table and timings |
| 新增能力 | intermediate representation, automatic two-mode layout, self-check, source coverage |
| 方法改进 | late-pulled layering, gutter reservation, cluster rank layout, badge-first placement, subset font |
| 创新证据 | six real regressions caught by the checks are listed in the self-audit |
| 调用与易用性 | one command, two flags, exit codes, actionable error + hint |
| 运行稳定性 | deterministic layout, 1–36 nodes validated, repeated runs byte-identical |
| 异常处理 | `references/failures.md`: missing counts, ambiguous direction, port conflicts, no font, export failure, overflow |
| 文档完整性 | `README.md` + eight `references/` notes + changelog |
| 资源可复用性 | the 18-kind encoding table, shape set, checks and protocol are reusable on any rig/route |
| 分享推广价值 | failure matrix and "read the model as a sentence" test transfer directly to teaching |

## 4. Five-minute verification

```bash
python -m pip install pymupdf
python scripts/run.py examples/example-apparatus.json /tmp/rig --dpi 300 \
       --detail furnace,bed,tc1,tc2,tctrl --detail-label A
cat /tmp/rig/verify-report.md        # 34 checks, verdict
cat /tmp/rig/figure-audit.json       # per-node/edge locator, routing_basis, exports
open /tmp/rig/figure.png             # look at it
open /tmp/rig/figure.pdf             # text is selectable, Chinese intact
```

Then break it on purpose: delete a `source`, invent a port, set `kind: "telepathy"`.
Each attempt stops the run with a named error and a hint — that is the safety property
this Skill is built around.

## 5. Boundaries stated plainly

- Examples are synthetic (`demo.md`, `route-demo.md` are invented), not case answers.
- The tool does not judge science, fit data, or resolve contradictory sources.
- Schematic geometry only: no dimensions, no CAD, no 3-D.
- ≤36 nodes per panel; larger figures are composed as panels by the author.
- Numbers in `bench/` are local measurements on synthetic inputs, not platform scores.

## 6. Repository map

```
SKILL.md              entry point read by the harness
README.md             full manual
references/           IR spec, encoding, layout rules, checks, failures, workflow, result.json
scripts/              the engine (6 modules, standard library + PyMuPDF only)
examples/             two synthetic models + a generated SVG sample
bench/                A/B protocol and the honest self-audit
```
