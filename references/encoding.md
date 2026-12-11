# Encoding: flow kinds, shapes, legend rules

Every flow kind is encoded **three times**: colour, line style and arrowhead. That
way the figure survives greyscale printing, a colour-blind reviewer and a bad
photocopier. The legend is generated from the kinds actually used - never a fixed
list that lies about the figure.

## 1. Flow kinds

| kind | colour | line | arrow | zh | en | use for |
| --- | --- | --- | --- | --- | --- | --- |
| `material` | `#1b6ca8` blue | solid | filled | 物料 | Material | solids, liquids, product, sample transfer |
| `fluid` | `#1b6ca8` blue | solid | filled | 流体 | Fluid | liquid stream when the distinction matters |
| `gas` | `#2f8f9d` teal | dots | filled | 气路 | Gas | gas feed, purge, vent lines |
| `energy` | `#d1701f` orange | long dash | filled | 能量 | Energy | heating, cooling, irradiation, power to a load |
| `signal` | `#7b4b94` purple | dots | filled | 信号 | Signal | sensor → controller, analogue/digital signal |
| `data` | `#7b4b94` purple | dots | filled | 数据 | Data | results, files, metadata |
| `control` | `#8a5a1c` brown | dash-dot | filled | 控制 | Control | controller → actuator setpoint |
| `electrical` | `#8a5a1c` brown | dash-dot | filled | 电气 | Electrical | power wiring |
| `optical` | `#c23b5a` red | solid | filled | 光路 | Optical | beam path |
| `physical` | `#525d68` grey | solid | **none** | 物理连接 | Physical | touching, mounted on, no direction |
| `association` | `#6f777f` grey | long dash | **none** | 关联 | Association | co-location or correlation only |
| `recycle` | `#25745c` green | dash | filled | 回流 | Recycle | loop back (return bus in route mode) |
| `waste` | `#7a4a24` brown | short dash | filled | 废料 | Waste | bleed, purge to waste, effluent |
| `sequence` | `#4b616e` slate | solid | filled | 顺序 | Sequence | step → next step |
| `dependency` | `#4b616e` slate | dash | filled | 依赖 | Dependency | stage B cannot start before A |
| `branch` | `#2c7a7b` teal | dash | filled | 分支 | Branch | parallel split |
| `activation` | `#25745c` green | solid | filled | 激活 | Activation | promotes / enables (biology, catalysis) |
| `inhibition` | `#ad454b` red | solid | **tee** | 抑制 | Inhibition | blocks / suppresses |

Rules enforced by `verify.py`:

- `association` and `physical` must have **no** arrowhead (`D1`, `D3`).
- Everything else must have one, and the style must equal the table above.
- Direction must follow the physical or logical flow. If the source does not state
  a direction, use `association` and say so in `uncertainties` - do not pick a
  direction to make the picture look tidy.

## 2. Shapes and what they claim

| shape | min size (pt) | reads as | typical `kind` |
| --- | --- | --- | --- |
| `rounded` | 88 × 42 | generic operation / instrument | `step`, `instrument` |
| `box` | 88 × 42 | component, module, work package | `component` |
| `capsule` | 88 × 42 | stage, milestone, start/end | `milestone` |
| `diamond` | 96 × 54 → ×1.18/1.34 | decision or condition with ≥2 exits | `decision` |
| `cylinder` | 80 × 54 + caps | vessel, reservoir, column, reactor | `vessel`, `reservoir` |
| `hexagon` | 80 × 42 + 12 | sink: waste, vent, disposal | `waste` |
| `circle` | max(w,h) square | port, junction, small sensor | `instrument` |

Do not use `diamond` for a plain step, and do not use `cylinder` for anything that
is not a vessel - the shape is a claim about the object.

## 3. Legend contract

1. **Swatches, not prose.** Each used kind gets a 22 pt line sample with its real
   colour, dash pattern and arrowhead, plus the bilingual name.
2. **Numbered cross-reference.** Every edge carries a badge (`E1`, `E2`, …) and the
   legend lists `E1 · kind · from → to（label）`. The badge is the anchor that lets a
   reader move from drawing to text and back.
3. **Uncertainty is visible.** If any edge is `uncertain`, the legend adds a
   dashed "未确认 uncertain" entry and the edge itself is dashed with a `?` in its
   legend line.
4. **Footnotes stay in the figure.** `uncertainties` and `assumptions` are printed
   under the legend at 8.2 pt, so a reader who only sees the PNG still learns what
   was not in the source.
5. **Never a legend entry without a use.** Unused kinds are dropped; a missing kind
   is a hard failure (`L1`).

## 4. Numbering and the text

- `step` badges (`①②③`-style filled circles) come from the model, never from layout
  order. Copy the numbers from the protocol; if the protocol has `4a`/`4b`, keep
  them.
- One claim per edge. Two claims ("heat and stir") need two edges of different
  kinds, or one edge plus a label that names both - and the label must come from the
  source.
- Number the edges in reading order (left→right, top→bottom) so the legend list can
  be scanned; `run.py` numbers them by declaration order to stay deterministic.
- If the text says "step 3", the badge must say `3`. Mismatch between badge and text
  is one of the defects this skill is built to prevent.

## 5. Colour-blind safety

The palette avoids red/green as the only distinction: each pair that could be
confused differs in both hue and dash pattern. Printing the figure in greyscale is a
legitimate check - do it once before delivering.
