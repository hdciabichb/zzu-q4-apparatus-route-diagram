# Agent playbook (budget-aware)

The evaluation budget is tight (order of 64 model requests, ~15 minutes wall clock,
16 384 output tokens per response). The layout engine costs **zero** requests, so the
expensive resource is *reading and deciding*, not drawing. Spend the budget on
extraction, and let the script do the drawing.

## Step 0 — Orient (1–2 requests)

1. `task.md`, `case.json`: what is the required artifact, which `output_contract`
   keys must exist, what formats, which language.
2. Skim the supplied figure(s) if any: are you redrawing, or authoring from text?
3. Decide the mode now: `apparatus` (a rig), `route` (stages/steps), `flow`
   (protocol). The mode decides the rest.

Output of this step: a one-line plan, e.g. "apparatus, 12 parts, 4 clusters, PDF+PNG
required, Chinese labels".

## Step 1 — Extract into a flat list (2–5 requests)

Write the list before drawing anything. Two columns: **element**, **locator**.

```
node 高纯 N2 钢瓶        methods.md L4
node 质量流量计 MFC      methods.md L4
edge N2 -> MFC (gas)     methods.md L4 "高纯 N2 经质量流量计计量"
count 热电偶 ×2          methods.md L18 "两台 K 型热电偶"
```

Rules: source wording for labels; no synonyms; a count only if stated; every row has a
locator. If a row has no locator, it does not exist yet.

## Step 2 — Model v0 (1 request to write, 1 run to validate)

Write `model.json` with nodes only, `mode`, `title`. Run:

```bash
python "$SKILL/scripts/run.py" /app/work/model.json /app/work/out-v0
```

Nodes-only validation catches id/label/source mistakes cheaply, and gives you a first
look at the box sizes (labels that wrap to three lines are usually too long).

## Step 3 — Add edges, clusters / lanes (1 request)

Add edges in the order they appear in the text; that keeps the legend readable and
`E1..En` aligned with the paragraph. Add `clusters` for a rig, `lanes` for a plan with
parallel workstreams. Re-run into a new directory (`out-v1`) so you keep the previous
render for the change record.

```bash
python "$SKILL/scripts/run.py" /app/work/model.json /app/work/out-v1 \
       --compare /app/work/model-v0.json
```

`change-record.json` is your proof that the figure follows the model, not your memory.

## Step 4 — Read the verify report, fix, re-run (0–2 requests)

Work top-down by severity; ignore aesthetics until the failures are gone.

| order | look at | typical fix |
| --- | --- | --- |
| 1 | `fail` rows | missing locator, declared-port mismatch, arrow style, off-canvas |
| 2 | `G3/G4 warn` | shorten a label; move a part between clusters; accept with a note |
| 3 | `X7` | a label got clipped - shorten it |
| 4 | canvas scale | if `<0.9`, consider splitting: the text is getting small |

Do **not** patch `figure.svg` by hand to silence a check; the next run would undo it
and the audit would no longer describe the file.

## Step 5 — Look at the PNG (1 request, mandatory)

The checks cannot see meaning. Look for:

- an arrowhead on the wrong face of a vessel (inlet drawn at the outlet);
- a `signal` line that visually reads as a pipe (both blue-ish, both thick);
- two parts that look connected but are not (adjacency without an edge);
- a legend entry that does not correspond to any visible line;
- Chinese punctuation that became `?` or a box.

If you find one, fix the model, not the picture.

## Step 6 — Deliverables and `result.json` (1 request)

Copy the output directory's files into `/app/output` (or render straight there), then
write `result.json` following `references/result-json.md`: original contract keys,
`case_id`, artifact paths, coverage, uncertainties, status.

## Step 7 — Self-review before you stop

Answer these five in one sentence each; if you cannot, you are not done:

1. Which source sentence justifies each cluster boundary?
2. Which parts have a count, and where is it stated?
3. Which connections are marked uncertain, and why?
4. What did the self-check warn about, and why is that acceptable?
5. What would a reviewer need to redraw this figure - and is it all in the package?

## Re-render after a change (the common follow-up)

1. Copy `figure-model.json` to `model-v2.json` (never edit the delivered model in
   place if a previous version was already shipped).
2. Change exactly what the new source changes: one node, one edge, one count.
3. `run.py model-v2.json out-v2 --compare model-v1.json`.
4. Check `change-record.json` lists **only** that change. If it lists more, your edit
   touched something else (a typo in an id will show up as remove+add).
5. Ship `out-v2` plus the change record; keep the old render for comparison.

## Two-panel figures

- Panel A: the whole rig (`apparatus`). Panel B: the crowded subassembly
  (`--detail a,b,c --detail-label B`), rendered as its own page.
- Both must carry the same node ids and sources - that is what makes the zoom a zoom
  and not a second, inconsistent drawing.
- In the caption, point from the frame to the panel: "Detail B: reactor block".

## What not to spend requests on

- Re-reading the same paragraph to "make sure": extract once, into the flat list.
- Asking the model to imagine the layout: the engine already has one.
- Rewriting the JSON from scratch after a small fix: edit the diff.
- Producing a second figure for the same panel "in case": one well-checked figure
  beats two unchecked ones.
