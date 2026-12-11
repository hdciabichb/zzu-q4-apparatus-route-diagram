# Exports, parameters and the 34 checks

## 1. Export parameters

| Output | Setting | Notes |
| --- | --- | --- |
| `figure.svg` | `width/height` in pt, `viewBox` identical, live `<text>`, `font-family` CJK stack, named groups | editable in Illustrator / Inkscape / Figma; no glyph outlining |
| `figure.pdf` | page = canvas in pt, 1 page, subset-embedded TrueType, real vector shapes | CJK safe: text is extractable and prints |
| `figure.png` | 300 dpi default (`--dpi` 120–600), RGB, white background | derived **from the PDF**, so the preview cannot disagree with the vector |
| `figure-model.json` | normalised model, no private keys | the reproducible input |
| `figure-audit.json` | positions, locators, routing basis, crossings, export status, sha256 | the review record |
| `verify-report.json/.md` | the 34 checks with metrics | the delivery gate |
| `change-record.json` | added / removed / modified nodes, edges, clusters | only with `--compare` |

Why PNG comes from the PDF: a raster produced independently can silently diverge
(fonts, dash phases, clipping). Rendering the vector through MuPDF guarantees the
preview is what the reviewer will see in print.

## 2. Colour and font

- Palette is fixed in `irmodel.EDGE_KINDS` and `layout.FILLS`; no random or
  hash-of-label colours that change between runs.
- Fills are pale (≈10 % tint) with a 1.05 pt `#7b8992` outline; text `#1f2a33`.
- The PDF embeds `Microsoft YaHei` (Windows), `Noto Sans CJK` (Linux) or
  `PingFang` (macOS), whichever is found; `doc.subset_fonts()` keeps the file in the
  ~100 KB range instead of ~23 MB.
- The SVG declares the same stack plus a generic `sans-serif` fallback, so a viewer
  without the exact face still renders Chinese.

## 3. The 34 checks

`verify.py` runs them in order. `fail` ⇒ exit code 1; `warn` ⇒ reported, must be
answered in the write-up; `pass` ⇒ silent.

### Structure `S1–S6`

| id | check | fails when |
| --- | --- | --- |
| S1 | node ids unique | duplicate `id` |
| S2 | edge endpoints resolve | edge points at a missing node |
| S3 | every entity has a visible label | empty `label` |
| S4 | declared ports exist on their node | `from_port`/`to_port` unknown |
| S5 | directed kinds present | at least one arrowed link exists |
| S6 | repeated parts carry an explicit count | informational: how many `×n` pills are drawn |

### Traceability `T1–T3`

| id | check | warn when |
| --- | --- | --- |
| T1 | every element carries a source locator | coverage < 100 % (prints the first six offenders) |
| T2 | locators are registered or pointer-shaped | free text that does not look like a pointer (prose pasted as a locator) |
| T3 | no orphaned source records | a registry id is never referenced |

### Direction `D1–D3`

| id | check | fails when |
| --- | --- | --- |
| D1 | arrowhead style matches the declared kind | rendered style ≠ table (`references/encoding.md`) |
| D2 | endpoints sit on the nodes they name | start/end >4 pt away from its node rect (floating arrow) |
| D3 | undirected links carry no arrowhead | `association`/`physical` drawn with a head |

### Geometry `G1–G6`

| id | check | threshold |
| --- | --- | --- |
| G1 | node boxes do not overlap | any overlap >0.5 pt |
| G2 | nothing falls outside the canvas | any part beyond the page |
| G3 | links do not cut through unrelated parts | counts boxes hit; warn (not fail) because a detour can be worse |
| G4 | flow labels clear of parts and each other | −1 pt tolerance |
| G5 | node text above the legibility floor | `< 7.2 pt` fails |
| G6 | assembly frames enclose their members | 1 pt tolerance |

### Legend `L1–L3`

| id | check | fails when |
| --- | --- | --- |
| L1 | every used kind is in the legend | set difference non-empty |
| L2 | each numbered link is listed with its endpoints | `E<n> ·` missing from the list (warn) |
| L3 | legend carries a visual key, not text alone | zero swatches |

### SVG `R1–R6`

| id | check | fails when |
| --- | --- | --- |
| R1 | editable SVG source exists | file missing/empty |
| R2 | text is live text, not outlined paths | `<text>` count < node lines + edges + 3 |
| R3 | objects are named for editing | `id="node-*"` / `id="edge-*"` count below the model count |
| R4 | CJK-capable font stack declared | no YaHei/Noto/Source Han in the file (warn) |
| R5 | no undefined entities | unescaped `&` outside the five XML entities |
| R6 | SVG opens in a viewer/parser | `ElementTree` cannot parse it |

### Export `X1–X7`

| id | check | threshold |
| --- | --- | --- |
| X1 | vector PDF exported | file missing or error recorded |
| X2 | raster preview exported | `figure.png` missing |
| X3 | preview is not blank | ink coverage outside 0.4 %–75 % (warn) |
| X4 | PDF page matches the designed canvas | >1.5 pt deviation or ≠1 page |
| X5 | a real font is embedded | no font resources (warn) |
| X6 | raster resolution sufficient | <1500 px wide (warn) |
| X7 | every part name survives text export | <90 % of first label lines extractable from the PDF, or a glyph fell back to `?` |

`X7` is the anti-tofu check: if a label was clipped or rendered as glyph paths, the
name will not come back out of the PDF text layer.

**Glyph coverage.** Before layout, every drawn string is tested against the face the PDF
will embed (`Font.has_glyph`). Characters it cannot draw are normalised to ASCII -
`N₂ → N2`, `cm³ → cm3`, `⁻¹ → -1` - and the substitutions are written to
`figure-audit.json → text_integrity.glyph_substitutions` and appended to the `X7`
detail. Ids, sources and locators are never rewritten: they are pointers back to the
evidence. If a character has no sensible ASCII form, it becomes `?` and `X7` fails, so
a silent empty box can never ship.

## 4. Re-running without re-rendering

```bash
python scripts/verify.py out/             # re-check existing artifacts + model
python scripts/verify.py out/ --json      # machine-readable only
```

(`verify.py` imports the same scene builder, so a re-check never disagrees with the
render it is checking.)

## 5. Interpreting a warn

| warn | usually means | acceptable when |
| --- | --- | --- |
| `G3` one edge crosses a frame | a cross-cluster stream | the alternative detour would be longer and less readable |
| `G4` label near a part | dense figure | the label still has ≥2 pt clearance |
| `X3` ink coverage at an edge | very sparse/huge figure | you looked at the PNG and it is fine |
| `T1` one element without locator | the connection is evident from the figure itself | the write-up states it |

Everything else is a defect, not a preference: fix it.
