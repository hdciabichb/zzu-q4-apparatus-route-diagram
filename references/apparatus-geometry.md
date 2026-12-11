# Reading structure out of apparatus text

A rig description is rarely a list of parts. It is usually a methods paragraph that
hides three things at once: **what exists**, **what connects to what**, and **what
was measured**. This note is the recipe for turning that into the model without
adding anything.

## 1. Four passes over the text

| pass | looking for | lands in |
| --- | --- | --- |
| 1. nouns | devices, vessels, instruments, lines, consumables | `nodes` |
| 2. verbs of connection | 经/进入/通过/连接/流入/引出/取自/上方/底部 | `edges` |
| 3. quantities | 两个/×2/三支/双/重复三次/并联 | `count`, or two nodes |
| 4. qualifiers | 保温/控温/伴热/避光/惰性保护 | `note`, `uncertainties`, or a second edge |

Anything you cannot place in one of the four passes does not go into the figure.

## 2. Node or edge? The three tests

1. **Can it have a port?** A vessel, a mass-flow controller, a column, a trap - yes:
   node. "Purified gas" - no: that is what flows, so it is an edge label.
2. **Would a reviewer point at it in the photo?** Yes: node. "The procedure was
   repeated" - no: that is a control-flow note, a `branch`/`recycle` or a footnote.
3. **Does the source name it?** Use the source's term, not a synonym. If the source
   says 汽化器, do not write 蒸发器 because it sounds better.

Common misclassifications:

| text | wrong | right |
| --- | --- | --- |
| "N₂ 经 MFC 进入汽化器" | three nodes and a pipe shaped like a line | nodes `n2`, `mfc`, `vap`; edges `n2→mfc` (gas), `mfc→vap` (gas) |
| "出口接冷凝器" | node "出口" | edge `bed→cond`; the outlet is a port, not a part |
| "两台热电偶" | one node labelled 热电偶 | one node, `count: 2` (or two nodes only if they have different roles) |
| "尾气放空" | an arrow to nowhere | node `vent` with `shape: hexagon`, kind `waste` |
| "系统由质量流量计控制流量" | a control edge from a phantom controller | only if a controller is named; otherwise it is a note |

## 3. Ports: when to declare them

Declare a port when the source names the **side or role**:

- "顶部进气、底部出料" ⇒ `{"id": "top", "side": "top", "role": "进气口"}` and
  `{"id": "bottom", "side": "bottom", "role": "出料口"}`.
- "侧面取样口" ⇒ `{"id": "sample", "side": "right", "role": "取样口"}`.
- "热电偶插入床层" ⇒ a port on the vessel for the thermocouple, side per the text.

Do **not** declare a port when the source only says "connected". The router will pick
a side and the audit records `routing_basis: inferred/inferred`. That is honest:
geometry, not hardware.

## 4. Clusters (subassemblies)

Cluster when the text has a functional block: 进料单元 / 反应单元 / 分离单元 / 分析单元,
or "the rig consists of A, B and C". Two rules:

- A cluster is a **claim about function**, so it needs a `source` too.
- Cluster membership must not contradict the edges: a stream that leaves a cluster
  should have a visible endpoint inside it. If it does not, the cluster is wrong or
  the stream is wrong - resolve, do not fudge.

## 5. Counts, quantities and units

- `count` is for **repeated identical parts**: `×2` on a thermocouple, `×3` on a
  trap. It is a claim; only set it when the source states it.
- Units belong in the label or the subtitle, not in a computed annotation:
  `"水热反应 180 °C / 12 h"` is fine because it is quoted; `"效率提升 12 %"` is not,
  unless the source states exactly that.
- Never round, convert or normalise a source number.

## 6. Energy, signal and information

Three different arrows that are often collapsed into one:

| question | kind |
| --- | --- |
| Does something move and stay? | `material` / `fluid` / `gas` |
| Does energy go in without mass? | `energy` |
| Is a measurement transmitted? | `signal` (sensor → controller) or `data` (result → file/plot) |
| Is a setpoint sent? | `control` |
| Is it only "these two are next to each other"? | `physical` (no arrowhead) |
| Is it only "these two co-occur"? | `association` (no arrowhead) |

A heater connected to a controller is `control` **from controller to heater**; the
thermocouple to the controller is `signal`. Reversing them is the single most common
error in student rig figures - and the one `D1`/`D2` catch.

## 7. Waste and recycle

- Waste leaves the system: `waste`, ending at a `hexagon` sink node (放空/废液/尾气).
- Recycle returns material to an earlier node: `recycle`, and the target must be an
  earlier **step**, not the same node (self-loop is a warning).
- If the source does not say the stream is recycled, it is not: it is waste or it is
  omitted.

## 8. Two-check loop before you render

1. **Read your model as a sentence**: "N₂ goes to MFC, MFC goes to vaporiser, …".
   Every sentence must be findable in the source. If not, delete the edge.
2. **Read the source as a checklist**: every named part, every "经/进入/通过" and every
   count must appear in the model. If not, add it.

Only then render. The self-check verifies geometry and encoding, not your reading -
`T1`/`T2` only prove that you *recorded* a locator, not that the locator says what you
think it says.
