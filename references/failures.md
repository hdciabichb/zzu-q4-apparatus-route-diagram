# Failure matrix: what goes wrong and what to do

Ordered by how often it actually happens. Every row names the observable symptom, the
cause, the fix, and what must be said in the write-up if the fix is not possible.

## A. Model / input problems

| Symptom | Cause | Fix | If unfixable |
| --- | --- | --- | --- |
| `FileNotFoundError` | wrong path, or a relative path after `cd` | absolute path; write JSON as UTF-8 | report the missing input, do not fabricate a figure |
| `JSONDecodeError` | trailing comma, smart quotes `“ ”`, BOM | re-save as UTF-8 without BOM; use straight `"` | – |
| `edge 1 refers to an unknown node: 'a' -> 'zz'` | typo, or an id renamed in only one place | fix the id (`grep` the label) | – |
| `port 'x' is not declared on node 'y'` | port referenced but not listed | add it to `ports`, or drop the reference and let the router infer | if the source is silent about the port, **drop it** and record the uncertainty |
| `unsupported kind 'telepathy'` | invented flow type | choose one of the 18 kinds | if none fits, use `association` and explain in the caption |
| `cluster lists unknown members` | member id not a node | correct the id | – |
| `provide 1 to 36 source-backed nodes` | too many parts for one panel | split into panels (`--detail` for the zoomed one) | say "split into panels A/B" in the write-up |
| `mode must be route | flow | apparatus` | typo/space in `mode` | fix | – |

## B. Source is incomplete or ambiguous

| Situation | Wrong reaction | Correct reaction |
| --- | --- | --- |
| Part names exist but counts are missing | draw one of each and stay silent | omit `count`, add `uncertainties: "数量未在来源中给出"`; the audit shows the absence |
| Tubing is implied but not described | draw a plausible pipe network | connect only the documented endpoints; mark the connection `uncertain: true` if even the existence is inferred |
| Two documents disagree on direction | pick the newer one silently | draw both claims as separate edges (or the lower-confidence one dashed) and list the conflict in `uncertainties`; the resolution belongs to the author |
| Order of two steps is unstated | serialise them to make a tidy chain | use `association`, or place them as parallel `branch` outputs from the same parent |
| Flow rate, temperature, dimension given | put it in the figure as if measured | optionally in an edge label **only if quoted from the source**; nothing computed, nothing rounded |
| A part appears twice in the text | merge into one node | keep `count: 2` with the same label, or two nodes if they are functionally distinct; state which reading you used |

## C. Rendering problems

| Symptom | Cause | Fix | Fallback |
| --- | --- | --- | --- |
| tofu boxes `□□` for Chinese | the *viewer* lacks a CJK face | the PDF/PNG already embed the font - ship them with the SVG | note "SVG needs a CJK font installed" |
| a subscript or unit renders as `▯` | the embedded face has no glyph for that code point (`U+2082` is missing from Microsoft YaHei) | automatic: the character is normalised (`N₂→N2`) and logged, so re-running is enough | if `X7` reports `unmapped glyph`, rewrite that label in ASCII |
| PDF is tens of MB | full font embedded | `doc.subset_fonts()` is already applied; if it fails, install `fonttools` | ship PNG + SVG only and say so |
| `X2 fail` / no PNG | PyMuPDF absent | `pip install pymupdf` | `rsvg-convert` or `cairosvg` are tried automatically; if all fail, deliver SVG+PDF and report `png: false` |
| `canvas scaled by 0.62` | too many columns/long labels | shorten labels, split, or accept | scale is recorded in the audit; text stays ≥7.2 pt |
| label sits on a line | dense figure, no free slot | shorten the label or drop it (the legend still lists it) | `G4 warn` must be explained |
| an edge crosses a box | router found no cheaper path | widen the gap by adding a cluster/moving a part; `pos` for manual control | `G3 warn` must be explained |
| arrowhead looks detached | endpoint is a port point | check `routing_basis` in the audit - `inferred` means the side was guessed | declare the port if the source supports it |
| text overflows its box | label longer than the wrapped box | the wrapper shrinks to 8.8 pt then wraps; shorten the text | very long labels belong in the legend |

## D. Delivery / packaging

| Rule | Consequence if broken |
| --- | --- |
| Skill resources must be UTF-8 text, ≤50 files, ≤500 KB each, ≤2 MB total, no symlinks | the submission package is rejected |
| PDF/PNG are run outputs, not Skill resources | keep them in the output directory, never in the package |
| No credentials in any file | packages containing key-like strings are refused |
| Every claim must be traceable | an untraceable element is a fairness problem even if it looks right |

## E. When to stop and report instead of iterating

Stop and write an honest "partial" when:

- the source does not define the topology at all (only prose about intent), so any
  drawing would be an invention;
- the required export format cannot be produced in the environment (e.g. no PDF
  engine) - deliver what exists and name the gap;
- two authoritative sources contradict each other and the case gives no precedence
  rule;
- the figure would need >36 nodes and the case demands one panel - deliver the
  split version and explain.

In all four cases the deliverable is: the model, whatever renders succeeded, the
audit showing exactly what exists, and a `status` of `partial` with the blocker named.
