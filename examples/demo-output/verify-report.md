# Figure self-check — 固定床催化评价装置流程图

- mode: `apparatus`  nodes: 13  edges: 12
- canvas: 724.0 × 811.77 pt (255.4 × 286.4 mm)
- scale applied: 1.0
- verdict: **pass**  (34 pass / 0 warn / 0 fail)

| id | check | status | detail |
| --- | --- | --- | --- |
| S1 | node ids unique | PASS | 13 nodes |
| S2 | edge endpoints resolve | PASS | 12/12 edges point at declared nodes |
| S3 | every entity has a visible label | PASS | 13/13 labelled |
| S4 | declared ports exist on their node | PASS | 5 edge endpoint(s) use a named port |
| S5 | directed kinds present | PASS | 11 arrowed link(s), 1 undirected |
| S6 | repeated parts carry an explicit count | PASS | 13 node(s) show ×n |
| T1 | every element carries a source locator | PASS | 29/29 elements located; missing: none |
| T2 | locators are registered or pointer-shaped | PASS | 0 free-text locator(s) need review |
| T3 | no orphaned source records | PASS | unused: none |
| D1 | arrowhead style matches the declared flow kind | PASS | 12 links rendered with the legend's arrow style |
| D2 | edge endpoints sit on the nodes they name | PASS | all endpoints anchored to a node boundary |
| D3 | undirected links carry no arrowhead | PASS | E12 use association/physical style |
| G1 | node boxes do not overlap | PASS | 13 boxes cleanly separated |
| G2 | nothing falls outside the canvas | PASS | canvas 724.0×811.77 pt |
| G3 | links do not cut through unrelated parts | PASS | no link crosses an unrelated box |
| G4 | flow labels keep clear of parts and of each other | PASS | 12 label(s) placed clear |
| G5 | node text stays above the legibility floor | PASS | smallest label 10.2 pt (floor 7.2 pt) |
| G6 | assembly frames enclose their members | PASS | 4 frame(s) verified |
| L1 | every flow kind used in the figure is in the legend | PASS | missing: none |
| L2 | each numbered link is listed with its endpoints | PASS | unlisted: none |
| L3 | legend carries a visual key, not text alone | PASS | 9 colour+dash+arrow swatch(es) |
| R1 | editable SVG source exists | PASS | 39382 bytes |
| R2 | text is live text, not outlined paths | PASS | 80 <text> elements (needed ≥28) |
| R3 | SVG objects are named for editing | PASS | 39 node ids, 24 edge ids |
| R4 | CJK-capable font stack declared | PASS | font stack present |
| R5 | no undefined entities that break XML parsers | PASS | XML escaping verified |
| R6 | SVG opens in a viewer/parser | PASS | parses as well-formed XML |
| X1 | vector PDF exported | PASS | 184465 bytes |
| X2 | raster preview exported | PASS | 3017×3383 px at 300 dpi |
| X3 | preview is not blank | PASS | ink coverage 0.1332 |
| X4 | PDF page matches the designed canvas | PASS | 1 page(s), 724.0×811.8 pt |
| X5 | a real font is embedded (CJK safe) | PASS | embedded: Microsoft YaHei Bold, Microsoft YaHei Regular |
| X7 | every part name survives text export | PASS | 13/13 names extractable as text; missing: none; glyph fallback ₂->2 |
| X6 | raster resolution sufficient for print | PASS | 3017 px wide (≥1500 recommended) |

## Uncertainties carried into the figure

- 来源未说明反应器出口至冷凝器的管路材质与保温方式，图中按管线连接表达，不表示具体材料。
- E9 的信号线走向在同一来源段落中未明确，标为未确认虚线。

## Assumptions

- 按来源顺序假定物流自上而下经汽化器—反应器—冷凝器—分离器，未添加来源未提及的阀门与旁路。
