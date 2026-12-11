# Fair comparison protocol (A/B, no peeking)

Purpose: make "the Skill helps" a measurement instead of an assertion. Use it with the
three fixed cases, or with your own inputs, but keep the two conditions identical apart
from the Skill.

## 1. Conditions

| | A: baseline agent | B: Skill agent |
| --- | --- | --- |
| Input | identical `task.md` + case JSON + materials | identical |
| System prompt | identical, minus any mention of this Skill | Skill installed at `/skills/weekly-skill` |
| Model / temperature | identical | identical |
| Request budget | identical (record both) | identical |
| Output directory | `/app/output` | `/app/output` |
| Attempts | 3 runs, same inputs | 3 runs, same inputs |

Do **not** give condition B a better prompt, extra time, or a hint about the expected
figure. The only difference is the Skill.

## 2. Ground truth before you run

For each case, write a **checklist** from the source, before seeing either output:

```
parts:      every named component, with counts            (12 items)
ports:      every stated inlet/outlet/role                 (5 items)
links:      every stated connection + its flow type        (14 items)
steps:      every numbered step, branch, recycle, end       (9 items)
must-not:   things the source never says (extra pipes, valves, sensors)
```

The `must-not` list is what makes the comparison honest: an invented valve is a
defect, not creativity.

## 3. Metrics

| metric | how to compute | weight |
| --- | --- | --- |
| **Part recall** | checklist parts present in the figure / total | high |
| **Part precision** | drawn parts that exist in the source / drawn parts | high |
| **Link correctness** | links with the right direction *and* flow type / checklist links | high |
| **Numbering match** | `step` badges that match the protocol numbering / badges drawn | high |
| **Legend consistency** | legend entries that correspond to a visible line and its kind | medium |
| **Editability** | live text present, objects named, colours editable (0–2) | medium |
| **Export integrity** | PDF opens, font embedded, PNG ≥1500 px, SVG parses (0–2) | medium |
| **Defects** | count by class: overlap, clip, tofu, floating arrow, off-canvas | high (inverted) |
| **Wall clock** | end-to-end, from first read to final file | low |
| **Rework rounds** | how many times the agent re-rendered after inspection | medium |
| **Requests used** | count model calls | low |

## 4. Scoring sheet

```
case_id, condition, run, part_recall, part_precision, link_correct, numbering,
legend, editability, export, defects, minutes, rework, requests, notes
```

Rules: score from the delivered files only (not from the transcript). A defect found
after the run still counts against that run. Report medians of three runs, and keep
the raw sheet.

## 5. What a valid claim looks like

> "Across 3 cases × 3 runs, condition B had a median part recall of 1.00 vs 0.79 and a
> median defect count of 0 vs 4; link correctness rose from 11/14 to 14/14. Cost: +0.5
> requests and +0.4 s per render."

Invalid claims: "much better", "the judge will prefer", "obviously more accurate", any
number without the sheet behind it, or a comparison where A had a worse prompt.

## 6. Known asymmetries to disclose

- The Skill guarantees deterministic layout, so B's runs will be near-identical while
  A varies more. Report spread, do not hide it.
- B produces a self-check report; A does not. Do not count "has a report" as a quality
  point twice (it is already inside `export integrity` and `defects`).
- If a case's contract asks for a format the environment cannot produce, both
  conditions fail it; note it as environment-limited, not as a Skill win.
