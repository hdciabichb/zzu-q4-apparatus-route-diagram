# Changelog

Versioning: `MAJOR.MINOR` in `SKILL.md`'s description is implied by behaviour; models are
tagged `schema: apparatus-route/2` and v1 models load unchanged.

## 2.0 — model + dual back end + self-check

Rebuilt around a JSON intermediate representation. The figure is now a projection of an
evidence-linked model, and the pipeline checks its own output.

**Added**

- `scripts/irmodel.py` — schema `apparatus-route/2`, normalisation with defaults, source
  coverage, `diff_models()` change records, structural issues.
- `scripts/layout.py` — two engines:
  - route/flow: longest-path rank with SCC collapse, **late-pull** pass, swimlane bands
    with a label strip, gutter reservation sized to the longest edge label, return bus
    for `recycle`/`feedback`;
  - apparatus: cluster rank layout, snake packing, declared-port anchoring with
    `inferred` fallback, Manhattan routing with part/frame crossing penalties.
- `scripts/render.py` — SVG with named groups and live text, vector PDF with a
  subset-embedded CJK face, PNG rasterised **from the PDF**, `rsvg-convert`/`cairosvg`
  fallbacks, ink-coverage probe.
- `scripts/verify.py` — 34 checks (`S`, `T`, `D`, `G`, `L`, `R`, `X` groups) and a
  Markdown report; exit code 1 on failure.
- `scripts/run.py` — one command; `--compare` for change records; `--detail` for a zoom
  companion panel; `--mode` override; JSON summary; actionable error + hint.
- `scripts/textmetrics.py` — font discovery (Windows/Linux/macOS) and measurement with
  the *same* face the PDF embeds, so boxes and labels cannot drift.
- 18 double-encoded flow kinds (`fluid`, `gas`, `optical`, `physical`, …), 7 shapes.
- `references/` (8 notes), `examples/` (2 models + a generated SVG), `bench/` (A/B
  protocol + self-audit), `SUBMISSION.md`.

**Fixed (all found by the new checks)**

- Legend `<line>` was written unclosed → invalid XML (`R6`).
- Badge text clipped for ids longer than two characters (`E12`) — width is now measured.
- Cluster grid used per-member widths, allowing box overlap in dense clusters (`G1`).
- A stage label collided with the return path; labels now sit above the box.
- Lane titles existed in the SVG but not in the PDF back end.
- 23 MB PDF from a full CJK face → `subset_fonts()` (~95 KB).
- PDF text layer was empty after the font handling change (`X7`).
- `N₂` and `cm³` rendered as empty boxes in the PDF: U+2082 has no glyph in Microsoft
  YaHei, and the subset has nothing to fall back to. Drawn strings are now tested
  against the embedded face before layout; unmappable characters are normalised to
  ASCII and logged (`text_integrity.glyph_substitutions`), and a character with no
  sensible ASCII form fails `X7` instead of shipping as tofu.

**Changed**

- Coordinates in points, canvas = PDF page, one uniform `scale` to the paper width
  (announced in the audit instead of silently shrinking).
- Labels get a white plate and a ten-offset search; badges are placed first.
- `diagram.py` remains as a thin wrapper so `python diagram.py model.json out/` keeps
  working.

**Removed**

- Matplotlib dependency (no longer needed; the SVG path is deterministic and editable).
- The old free-text-only legend.

## 1.0 — first release

- Matplotlib renderer for dependency routes, pure-SVG fallback, `figure-audit.json`
  with positions and source locators, `example.json`.
- Known defects at this stage: no on-figure edge labels, legend without swatches,
  platform-dependent CJK font resolution, no apparatus geometry, no self-check.
