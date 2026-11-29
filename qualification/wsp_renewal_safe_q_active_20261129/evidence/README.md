# Fixed V2 halfspaces: the active-set solver closes the two GEN solver misses

The single predeclared V3 run passed the original complete acceptance chain for
all five restored Renewal parents. V2 passed that chain for three. The V2
targets, protected paths, and every matrix/RHS byte were authenticated before
solving, so this is a solver-only causal comparison on the same historical
GEN contract. It is not new-world confirmation.

| Parent | V3 mean utility gain | Worst world gain | All-graph safety | Global scans | Active SVDs |
|---|---:|---:|---|---:|---:|
|11|0.0011916319495692898|0|pass|5|3|
|23|0.001050272652491106|0|pass|7|6|
|37|0.000034888859113405696|0|pass|4|2|
|53|0.001862919286893752|0|pass|8|6|
|71|0.00015806893859549465|0|pass|3|1|

These are the stored Renewal task utility units, not trading dollars. Every
safe candidate also passed the original exact parameter ball, actual chosen
target/path checks and original quality gate. All five unprotected candidate
model files are byte-identical to the corresponding V2 controls; those still
pass zero of five all-graph safety checks and two of five GEN quality gates.

For parent23, V2's unfinished iterate lost 0.18387358695913997 in its worst
world. The active-set solution removes that loss and keeps the positive target
effect. For parent53, V2 already had the same positive initial mean but failed
the all-graph certificate; V3 also satisfies the previously failing all-graph constraints.
The unchanged V2 sufficient polyhedra therefore contain qualifying candidates.
Their earlier numerical failures were not infeasibility certificates.

## Evidence and cost

The original private RESULT is 54,538 bytes with SHA256
d47348999931300019702e8b34a5bc6761fb7c23591298ae3086439dfdd45668.
The aggregate here is a newly serialized view; its own bytes have a different hash.
The complete raw candidates, action arrays, seals and certificates remain private.

Five parents used 27 global scans, 23 pivots, 18 active SVDs and one blocking-row
deletion. The maximum active support was seven. No exact-dependency fallback
was needed on these actual inputs; its unit controls do not become model results.

Total measured driver CPU was 7.5307656199999995 seconds and wall time
8.004174438000518 seconds. Counts include 480 original head forwards over
217,122 rows, 480 ordered-F64 policy DPs, 640 certificate exact DPs plus
160 exact planning DPs, and 320 exact occupancy passes. Binding the original
matrix/RHS bytes additionally hashed 90,346,304 bytes. There were zero hidden
forwards, neural loss gradients, BP steps, new worlds or production promotions.

This single measured workload is not an equal-quality speedup benchmark
against BP. Numerical KKT convergence is separate from the exact stored-DAG
policy certificate and does not prove the floating solution is the exact QP
minimizer. The original graph law, finite-state coverage and state representation
remain assumptions. The later confirmation cohort was required to retain this
method irrespective of these results; it cannot select only successful parents.

See V3_ACTUAL_SUMMARY.json for every parent, unprotected control, cost and
candidate/action hash; SOURCE_REVIEW.json for the independent review and
source-bound CI. Frozen source: 231a335b0eb58c0df85537e30b7027eb024faaa8.
Frozen protocol SHA256:
584960cf77357bd68b323be9c7e227345caf1e349840514c0583968f87b56030.
