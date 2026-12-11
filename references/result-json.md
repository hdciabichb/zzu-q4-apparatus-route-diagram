# Writing `result.json` against an unknown contract

The case supplies `output_contract`; the skill never invents a schema. The rule is
simple and absolute: **the contract wins**. Copy it, fill it, and never replace a key
with one of your own.

## 1. Procedure

1. Read `case.json` → `case_id`, `output_contract`, required formats, language.
2. Build a dict that already contains **every** key of the contract, in the same
   nesting, with the case's own value types.
3. Fill the values from the model and the audit.
4. Add, do not replace, the provenance block described below.
5. Validate: no contract key missing, `case_id` present, every listed artifact exists
   on disk (`os.path.exists`).

```python
import json, os
case = json.load(open("/input/case.json", encoding="utf-8"))
contract = case["output_contract"]          # keep a copy of the structure
result = {k: None for k in contract}        # every key present from the start
result["case_id"] = case["case_id"]
```

## 2. Minimal shape that satisfies most contracts

```json
{
  "case_id": "as given - never renumber",
  "status": "complete",
  "figure": {
    "title": "固定床催化评价装置流程图",
    "model": "figure-model.json",
    "svg": "figure.svg",
    "pdf": "figure.pdf",
    "png": "figure.png",
    "audit": "figure-audit.json",
    "detail": ["figure-detail-A/figure.png"]
  },
  "content": {
    "nodes": 13,
    "edges": 12,
    "clusters": 4,
    "kinds_used": ["gas", "material", "waste", "data", "signal", "control", "energy", "association"]
  },
  "provenance": {
    "source_coverage": 1.0,
    "elements_without_locator": [],
    "sources": [{"id": "S1", "locator": "methods.md L4"}],
    "uncertainties": ["管径未给出，图中不标注尺寸。"],
    "assumptions": ["按来源顺序假定自上而下流动。"]
  },
  "verification": {
    "verdict": "pass",
    "checks": 34,
    "fail": 0,
    "warn": 0,
    "report": "verify-report.md"
  },
  "notes": "Free text: what is covered, what is not, what a reviewer should check first."
}
```

## 3. Field semantics

| field | meaning | allowed values |
| --- | --- | --- |
| `status` | did the run produce what the contract asked for | `complete` / `partial` / `blocked` |
| `source_coverage` | share of drawn elements with a locator | 0–1, from `figure-audit.json` |
| `elements_without_locator` | the ones to check first | list of `node:<id>` / `edge:<id>` |
| `uncertainties` | copied verbatim from the model - do not summarise away a caveat | list of strings |
| `assumptions` | what you inferred to make the drawing possible | list of strings |
| `verification.verdict` | from `verify-report.json` | `pass` / `warn` / `fail` |
| `notes` | the honest boundary: what is partial, what was not attempted | string |

`status: partial` is not a failure to hide: it is the correct answer when an export
format is unavailable or a source is silent. Name the blocker in `notes`.

## 4. Rules that get submissions rejected

- Replacing a contract key with a "nicer" one (`figure` instead of the required
  `outputs`).
- Dropping a key because you have no value: write `null` and explain.
- Claiming a render that the audit does not list (`png: "figure.png"` when
  `figure-audit.json` says `"png": {"error": ...}`).
- Inventing scores, timings or "the judge will see" statements.
- Absolute paths inside the JSON: use paths relative to the output directory.
- Copying a previous case's `case_id`.

## 5. Checklist before you stop

```
[ ] every contract key present, same nesting, same types
[ ] case_id equal to the case's, character for character
[ ] every artifact path exists and is non-empty
[ ] provenance.source_coverage equals the audit's value
[ ] uncertainties and assumptions are the model's own words
[ ] status reflects reality (partial/blocked are legitimate)
[ ] no credentials, no absolute paths, no fabricated numbers
```
