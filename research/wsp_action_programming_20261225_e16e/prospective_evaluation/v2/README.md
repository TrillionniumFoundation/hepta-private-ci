# Reachable-only four-policy evaluator v2

The single full512-world qualification completed with exit0,16.907055 CPU seconds and17.215606 wall seconds. Runtime evaluation plus exact output used8.742385363 CPU seconds:0.0170749714/world,58.565252 worlds/CPU second. No new scientific world, entropy, training, cloud request or deployment was created. V1 remains sealed and unchanged.

## Complete equivalence

| Evidence | Count | Result |
|---|---:|---|
| Existing worlds / laws / policies |512 /2 /4|Complete fixed fixture|
| Exact PMFs computed and compared |4,096|Payoff/mass, mean, calls, fees and completion all equal|
| Positive-occupancy decisions compared to old full action maps |29,112|0 action differences|
| Original Actor.predict calls |5,406|21,624 head words checked,0 differences|
| Own/evaluator posterior words compared |7,806|0 differences|
| Selected normalized edges and source fee words compared |9,826|0 differences|
| Unique physical / exact-fee augmented states |5,406 /5,411|Full canonical state and separate Fraction fee preserved|
| Zero-probability branches excluded |0|All9,826 generated branch words were positive in this fixture|
| Runtime full-graph construction |0|Full fixtures read only after each world's lazy evaluation|
| PMF reuse across policies or first divergence |0|All4,096 PMFs actually computed|

The maximum observed physical and augmented counts were104 per world. Caps were frozen at5,461 physical and32,768 augmented states before execution; neither was adjusted after seeing results. Cached actions are keyed by policy, full canonical state and exact accumulated fee. Actor results use the full physical state. Charges, elapsed words and complete history remain in the key. The five additional fee contexts demonstrate that exact fee was not collapsed into rounded state charges.

## Runtime contract

`ReachableWorld(public, interfaces, actor, risk, feature_rows, policy, parameters, eta, limits).all_policies()` accepts a public schedule and fixed source/model definitions. It receives no full graph, saved action map or PMF. It calls the original `Oracle`, `OwnTableLaw`, `legal`, `outcomes`, `successor`, public features and complete Actor only where needed. Original single-state head/decoder expressions remain unchanged.

Risk159 action selection always uses the learned-law posterior, even when evaluating the independent law. Terminal outcome mass uses the chosen evaluation law's posterior. These caches are explicitly separate. Every selected row retains all raw probability words for exact normalization, including zeros; zero words are excluded before constructing successor states. Every positive branch is followed.

The exact occupancy recurrence runs in tick order, keyed additionally by Fraction fee. Calls include the current decision. Edge fees remain exact sums of the original binary64 fee words. Exact Fraction arithmetic makes a different ordering within a tick harmless to values; all returned PMFs independently matched the fixed full-graph oracle. There is no approximate PMF, unreachable-state action completion, full-action-vector reuse or first-divergence optimization.

## Measured costs and projections

| Additive measured stage | CPU seconds |
|---|---:|
| Lazy world initialization, including both source Oracles |1.422060|
| Four policies under both laws |5.922416|
| Exact flat-schema output and sparse decision digest |1.397909|
| **Runtime evaluator total** |**8.742385**|
| Full-fixture qualification reads and comparisons |7.212966|
| Source/runtime/manifest validation |0.299706|
| Entire qualification process, including remaining overhead |16.907055|

Within the5.922416-second policy stage, the recorded Actor/head time is1.155283, own posterior/features/actions1.493822, and occupancy flow including transition lookup2.899687. The0.964510-second source-transition substage is nested inside occupancy flow; it must not be added twice. Peak resident memory was59,468 KiB. The retained private exact stream is422,639 compressed bytes.

| Illustrative future total | V2 evaluator CPU hours | Linear reference including all qualification overhead |
|---|---:|---:|
|56,234|0.266721|0.515816|
|68,550|0.325136|0.628786|
|128,374|0.608884|1.177532|
|320,568|1.520469|2.940463|

These projections use observed fixed-fixture throughput, not a future runtime guarantee. They exclude future sampling/history filtering, provider work and the separately qualified population reducer. Root reported3.188 CPU seconds/512 worlds for that reducer; adding that separate estimate to the56,234-world runtime projection gives about21.84 CPU minutes. It was not remeasured or integrated into this core run. The later fixed131,072-world protocol belongs to `future_v1`, not this qualification.

## Files, execution and publication

The real command was `python -B run.py --output run1`, exit0. `run1/SOURCE_FREEZE.json` and its source snapshot were written before any qualification Actor, transition or PMF execution. The source binds the sealed v1 dependency closure and the fixed public-world manifest. A reproduction requires a new output directory and obeys the600CPU/900wall cumulative v2 limit. `ATTEMPTS.public.jsonl` retains every attempt; this version has one successful attempt and no failed qualification attempt.

`EXACT_STREAM.private.jsonl.gz` contains one flat JSON record per world with `name`, `index`, `split` and `laws`; each law contains the four policies with exact rational-string payoff/mass, mean, calls, fees and completion. This is directly consumable by `PopulationGate.update(record)`. No adapter or PMF recomputation is needed. The separate reducer was not called by this qualification. Sparse reached-decision traces are retained privately for review.

The authoritative local runtime is Python3.12.16, NumPy2.3.5 with the pinned NumPy and OpenBLAS images in the parent source freeze. The sealed v1 README's mention of Python3.11 was a documentation typo; its machine-readable runtime pin was always3.12.16. V1 is preserved, and this correction changes no source, result or numerical contract.

| Receipt | SHA256 |
|---|---|
| run1/SOURCE_FREEZE.json |70ab2029c39ffcd89e28926392c77e90c19b67d1c6c4eed82c043d21bff0554a|
| run1/RESULT.public.json |f678cf4454d422241533d41d2fc53c2dcd569a94947b07aa6c27babfcd759959|
| Private exact stream, hash only |4312807b67fec8f2afa6d8e82490a148803381c3b0b21a8bec742826c8ea037f|

`python -B seal.py` verifies the frozen sources, old v1 seal and retained stream receipts, then writes create-only public qualification, cost and file allowlist receipts. Public files contain source, hashes and aggregates only. Private exact PMFs, reached-state traces and local input paths remain excluded. Statistical population qualification, future sampling provenance and production approval remain external requirements.
