# IR specification (`apparatus-route/2`)

The model is the contract between "what the source says" and "what the figure
shows". It is plain JSON, UTF-8, meant to be written by an agent, reviewed by a
human, diffed in git and re-rendered at will.

**Backwards compatible:** a v1 model (`title` + `nodes` + `edges` only) loads
unchanged. Every new field below has a documented default.

```json
{
  "schema": "apparatus-route/2",
  "mode": "route",
  "title": "…",
  "subtitle": "…",
  "langs": "bi",
  "sources": [{"id": "S1", "locator": "methods.md L12", "quote": "…"}],
  "kind_labels": {"material": "料流 Material"},
  "lanes": [{"id": "prep", "label": "材料制备"}],
  "clusters": [{"id": "feed", "label": "进料单元", "members": ["n2"], "source": "S1", "cols": 2}],
  "nodes":  [{"id": "n2", "label": "N₂ 钢瓶", "source": "S1", "kind": "reservoir", "shape": "cylinder", "count": 1, "ports": [{"id": "out", "side": "right", "role": "出口"}]}],
  "edges":  [{"id": "E1", "from": "n2", "to": "mfc", "kind": "gas", "label": "N₂", "source": "S1", "from_port": "out", "to_port": "in", "uncertain": false}],
  "uncertainties": ["管径未给出，图中不标注尺寸。"],
  "assumptions": ["按来源顺序假定自上而下流动。"]
}
```

## Top level

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `schema` | string | forced to `apparatus-route/2` | written back on load |
| `mode` | `route` \| `flow` \| `apparatus` | `route` | selects the layout engine |
| `title` | string | `"Figure"` | drawn top-left, 17 pt bold |
| `subtitle` | string | – | second line, 9.6 pt; use it for units, scope or a caveat |
| `langs` | `bi` \| `zh` \| `en` | `bi` | legend language (`bi` = "物料 Material") |
| `sources` | array | `[]` | evidence registry, ids are referenced by elements |
| `kind_labels` | object | `{}` | override legend text, e.g. `{"material": "料流"}` |
| `uncertainties` | array | `[]` | printed as a footnote under the legend |
| `assumptions` | array | `[]` | printed as a footnote; keeps inference out of the drawing |

## `sources[]`

| Key | Required | Meaning |
| --- | --- | --- |
| `id` | yes | short handle, referenced as `source: "S1"` |
| `locator` | yes | page / line / figure pointer, e.g. `paper.pdf p.4, Fig.2B` |
| `quote` | no | the sentence the element came from; makes review possible without the PDF |

A plain string entry (`"methods.md L12"`) is accepted and becomes
`{"id": "S1", "locator": "methods.md L12"}`.

## `nodes[]`

| Key | Required | Default | Meaning |
| --- | --- | --- | --- |
| `id` | yes | – | unique, used in SVG as `node-<id>` |
| `label` | yes | – | visible text; wrapping is automatic |
| `source` | recommended | `""` | registry id **or** free-text locator |
| `kind` | no | `step` (route) / `component` (apparatus) | semantic class; drives fill colour and default shape |
| `shape` | no | from `kind` | `rounded`, `box`, `diamond`, `capsule`, `cylinder`, `hexagon`, `circle` |
| `group` | no | `""` | stage name; drawn **above** the box and tints alternate groups |
| `lane` | no | – | swimlane key (route mode only) |
| `order` | no | declaration order | sort key inside a column / cluster |
| `step` | no | `""` | protocol step number, drawn as a filled circle badge (`"3"`, `"4b"`) |
| `count` | no | `null` | documented quantity → `×n` pill; omit when the source gives none |
| `cluster` | no | `""` | subassembly key (apparatus mode); can also come from `clusters[].members` |
| `ports` | no | `[]` | `{id, side, role}` - only ports the source documents |
| `pos` | no | `null` | `[x, y]` in pt, top-left; switches to manual placement |
| `note` | no | `""` | kept in the model for the write-up; not drawn |

**Ports are evidence, not decoration.** If the source says "gas inlet at the top",
declare `{"id": "in", "side": "top"}`. If it only says "connected to", leave ports
out: the router will pick a side and the audit will call it `inferred`.

## `edges[]`

| Key | Required | Default | Meaning |
| --- | --- | --- | --- |
| `from`, `to` | yes | – | node ids; must exist |
| `kind` | yes | `sequence` | one of the 18 flow kinds (`references/encoding.md`) |
| `source` | recommended | `""` | locator for the connection itself |
| `id` | no | `E1…` | badge text; keep short (`E1`…`E99`) |
| `label` | no | `""` | what flows, in ≤3 words; long text belongs in the legend |
| `from_port`, `to_port` | no | – | must exist on the node, else validation fails |
| `uncertain` | no | `false` | forces a dashed pen and a `?` in the legend |

## `clusters[]` and `lanes[]`

| Key | Required | Meaning |
| --- | --- | --- |
| `clusters[].id` | yes | subassembly id; also used as `node.cluster` |
| `clusters[].label` | no | drawn inside the dashed frame, top-left |
| `clusters[].members` | yes | node ids; unknown ids are an error |
| `clusters[].source` | no | locator for the grouping claim |
| `clusters[].cols` | no | force a column count for the internal grid |
| `lanes[].id` / `label` | yes / no | swimlane key and its row title |

## Ordering rules that affect meaning

- Column order in `route` mode is **derived from edges**, never from array order.
  `order` only breaks ties inside a column.
- In `apparatus` mode the cluster internal order is also derived; `order` breaks
  ties.
- `recycle` / `feedback` edges are excluded from ranking on purpose: they are return
  paths, not new stages.
- If two elements disagree (two edges claim opposite directions), the model keeps
  both; the figure shows both; the write-up must resolve it. The tool will not pick
  a winner.

## Validation errors (all fatal, all with a hint)

| Message | Meaning |
| --- | --- |
| `duplicate node id` | ids must be unique across the figure |
| `edge refers to an unknown node` | `from`/`to` typo |
| `port is not declared on node` | port referenced but not listed |
| `unsupported kind` | flow kind not in the 18 |
| `provide 1 to 36 source-backed nodes` | too many/few nodes for one panel |
| `cluster lists unknown members` | member id not a node |
| `mode must be route | flow | apparatus` | typo in `mode` |
