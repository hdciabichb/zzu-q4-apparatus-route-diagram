# Layout rules and why they exist

Layout is computed from the graph on every run. Same model ⇒ same geometry, so any
difference between two renders is a content difference, not a rendering mood.

Units are PostScript points (1 pt = 1/72 in). The PDF page equals the canvas, so
nothing is ever resampled or re-scaled behind your back. A single uniform `scale` is
applied at the end when the natural canvas is wider than the target paper.

## 1. Route / flow: layered, then pulled late

1. **Rank** — longest path over the condensation of the forward edges (Tarjan SCC).
   `recycle` / `feedback` edges are excluded: they close loops, they do not open
   stages.
2. **Pull late** — each node is then moved as far right as its successors allow
   (`latest = min(latest[succ]) − 1`). Without this pass, an input that only feeds a
   distant step sits in column 0 and drags a long, misleading arrow across the
   figure.
3. **Column width** — the widest box in the column, so columns are visually flush.
4. **Lane bands** — nodes with the same `lane` occupy one horizontal band; the band
   height is the worst-case stack in any column. A 26 pt strip at the top of each
   band holds the lane title on a white plate, so a return path crossing the band
   does not eat the text.
5. **Gutter reservation** — for every forward edge whose source and target are in
   adjacent columns, the gutter is widened to `label width + 34 pt` (capped at
   150 pt). This is why a long flow label is not clipped at the canvas edge: space is
   reserved before anything is drawn.
6. **Routing**
   - same row ⇒ straight horizontal;
   - different rows, forward ⇒ Z-shape through the reserved gutter;
   - same column ⇒ lateral detour on the right;
   - `recycle` / `feedback` ⇒ return bus under the last band, one track per edge,
     entering the target from below.
7. **Corner treatment** — every orthogonal corner is chamfered by ≤6 pt (`chamfer()`),
   which reads as a hand-drawn elbow rather than a CAD right angle.

## 2. Apparatus: cluster first, then the rig

1. **Cluster assignment** — `clusters[].members` wins, then `node.cluster`, then
   `node.group`, otherwise the node belongs to the unnamed cluster.
2. **Internal layout** — members are ranked by their *internal* edges, so a
   subassembly reads as its own little chain. Members sharing a rank stack
   vertically. A cluster with no internal edges falls back to a 2–3 column grid, with
   per-column widths and per-row heights (no overlap is possible by construction).
3. **Cluster order** — topological order of the inter-cluster graph, so feed comes
   before reactor, reactor before separation.
4. **Snake packing** — clusters are packed into rows of ≤750 pt; every other row is
   right-aligned, which turns a 2×2 block into a continuous S-shaped flow instead of
   a long diagonal.
5. **Port anchoring**
   - declared port ⇒ exact side, evenly distributed by index along that side;
   - undeclared ⇒ side facing the counterpart, recorded as `inferred`;
   - `pos` on any node ⇒ manual placement for the whole figure (no auto layout).
6. **Manhattan routing** — candidate paths are generated per normal-pair
   (horizontal/vertical, same/opposite direction, plus four detours around the whole
   part field). Cost = `length + 190 × part crossings + 26 × frame crossings`.
   The cheapest wins, so a line leaves its own frame (excluded from the penalty list)
   but prefers not to cut through a neighbour's.
7. **Port geometry** — a port point sits exactly on the node boundary with an outward
   normal; the first segment always starts 13 pt outside it, so an arrowhead never
   overlaps its own box.

## 3. Label and badge placement (shared)

Two passes, badges first:

1. **Badges** (`E1`…) are pinned at 30 % of the path (fallbacks 25–50 %), nudged
   perpendicular if they hit a part, always inside the canvas. Badges get first claim
   because they are the index that ties the drawing to the legend.
2. **Labels** then search six positions along the path × ten perpendicular offsets,
   rejecting any box that collides with a part, a badge or another label. A label sits
   on a 92 %-white plate so it stays readable when it must cross a line.
3. If nothing is free, the nearest position inside the canvas is used and the fact is
   reported (`G4 warn`) rather than hidden.

## 4. Canvas and scaling policy

| Quantity | Value | Rationale |
| --- | --- | --- |
| `PAPER_W` | 842 pt | A4 landscape width; a figure that fits prints 1:1 |
| `MAX_SCALE_W` | 1188 pt | beyond this the figure would need <7.2 pt text, so it is scaled anyway |
| top margin | 24 pt + title block | title 17 pt, subtitle 9.6 pt |
| node text | 10.2 pt, floor 7.2 pt | journal body text is 8–10 pt |
| edge text | 8.4 pt | one step below node text |
| legend | 8.6 pt, two columns | fits ≤18 edges without a second legend block |
| arrows | 7.4 × 5.0 pt | visible at 100 % and at 50 % zoom |

Scaling multiplies coordinates **and** font sizes, so proportions never drift; the
scale factor is written to `figure-audit.json` and announced as a layout warning.

## 5. Determinism and manual control

- No randomness, no iteration to a fixed point, no fonts-dependent wrapping beyond
  the measured face. Two runs produce byte-identical SVG.
- `pos: [x, y]` is the escape hatch: real geometry (a bench drawing, a P&ID excerpt)
  can be reproduced exactly while everything else stays automatic.
- The renderer never re-uses a cached layout: the geometry is always recomputed from
  the current graph, which is what makes "change one edge and re-render" trustworthy.
