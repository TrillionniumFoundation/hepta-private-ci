# Four-policy evaluator: qualified on all512 existing worlds

The frozen four-policy evaluator passed its single complete qualification run, exit0. It rebuilt the same512 exposed worlds and compared both laws against the original saved action files and exact PMFs. No new world, scientific entropy, training, cloud job or deployment was created. This is engineering equivalence and throughput evidence, not a new population-risk qualification.

## Complete equivalence and honest work counts

| Check or computation | Completed count | Result |
|---|---:|---|
| Rebuilt existing worlds |512,256 IID+256 OOD|All canonical graph bytes identical|
| Original law graphs |1,024|Both laws retained|
| Complete original Actor.predict calls |233,637|Original class and matrix expressions unchanged|
| Continuation/logit words checked directly |934,548|0 mismatches|
| Saved hidden49/output hashes |512 of each|0 mismatches|
| Original single-state residual decoders |734,697|zero159 and the two fixed edits|
| Action vectors / action bytes |2,048 /979,596|0 mismatches|
| Exact label×law×world PMF comparisons |4,096|0 payoff, mass, mean, calls, fees or completion differences|
| Unique exact PMF computations |4,052|Full Fraction PMFs retained|
| Whole-action-vector aliases |44|Counted separately, never reported as new PMF computations|

The physical233,637 states produce244,899 exact fee-augmented states. First-index ties and complete legal masks are handled by the unchanged original policy action function. The three continuation edits share the same original encoder representation, so one original Actor evaluation serves the four policies at each physical state. The original E6 terminal head and the three analytic-terminal policies remain distinct.

## Measured throughput and costs

| Runtime stage | CPU seconds |
|---|---:|
| Original state and two-law graph construction |100.771990|
| Complete original Actor plus feature-head reconstruction |36.665369|
| Fee augmentation, features and four-policy actions |27.915759|
| Exact learned-law parsing |9.715647|
| Other-law parsing and exact fee/topology checks |9.880330|
| Exact PMF execution, including action deduplication |1.221876|
| Compact exact output, including durable action-before-PMF writes |3.592711|
| **Measured evaluator stages** |**189.763682**|

Measured evaluator throughput is **0.370632192 CPU seconds/world**, or **2.698093 worlds/CPU second**. It includes graph reconstruction and complete original Actor execution. Historical-reference reads, graph/action/PMF comparisons and source validation are separately timed. Direct Actor word checks remain inside the Actor stage, making that quoted stage include those checks.

The entire run cost199.819349 CPU seconds and204.151348 wall seconds; freezing the full dependency closure cost0.271693 CPU seconds. The measured freeze+run total is200.091042 CPU seconds before the separate adapter/static seal receipt. Peak resident memory was53,452 KiB. `COST_LEDGER.public.json` records the complete measured qualification total including the final adapter check, the failure ledger and phase scope. Interactive source inspection/editing overhead was not benchmarked.

| Illustrative future total | Four-policy evaluator stages | Linear reference including this entire qualification run | Historical15-label pipeline reference |
|---|---:|---:|---:|
|56,234, root's later v3 full-effect plan|5.7895 CPU h|6.0963 CPU h|10.6182 CPU h|
|68,550, sealed tail v2 full-effect plan|7.0575 CPU h|7.4314 CPU h|12.9437 CPU h|
|128,374, root's v3 half-effect plan|13.2165 CPU h|13.9169 CPU h|24.2397 CPU h|
|320,568, root's v3 quarter-effect plan|33.0036 CPU h|34.7524 CPU h|60.5300 CPU h|

These are linear projections of observed512-world work, not measured future runs or runtime guarantees. The first column was not selected by this worker as a new experiment size. New sampling, provider staging, network overhead and the population-gate interval/moment reducer are outside this evaluator benchmark. Root's independently measured gate cost should be added separately; this receipt does not alter the frozen evaluator cost. CPU hours do not predict remote Colab wall time or availability.

The exact PMF stage is only about0.64% of measured evaluator CPU. This version therefore stops at the requested four-policy qualification and does not add first-divergence/reachable-policy reuse. The older five-policy archival reuse rate is not extrapolated to these four policies.

## What changed and why exactness is retained

Only four policies run: `e6`, `zero159`, `teacher_occupancy_direct__budget_bias`, `teacher_occupancy_adam__budget_bias`. Teacher DP and unrelated labels are absent. All policy/model words are fixed before the run; no score fitting or policy selection occurs.

The complete original Actor.predict runs once per physical state. Its returned mass/bank binary64 words are reused with the original public-feature function to execute the same single-state head expressions. There is no batched matrix multiplication or approximate numerical fast path. Direct head-word checks and all saved hidden/output hashes establish equality on the complete fixture.

The exact PMF algorithm keeps original Fraction occupancy, normalized source probabilities, fee words, terminal outcomes and edge ordering. It looks up augmented destinations only for edges actually selected at positive occupancy, instead of repeatedly rebinding every legal action at every state. By induction in the same topological augmented-key order, each reachable occupancy and fee increment is the same exact rational value as in the original recurrence. Zero-occupancy states still have their actions checked for legality. The full512-world equality check independently verifies every requested resulting PMF and scalar.

Evaluation is bounded per world; qualification temporarily holds the current reference/rebuilt graph pair. It writes one compressed stream with each world's immutable actions durably recorded before its PMFs. Exact action vectors and exact PMFs appear once per unique value within that world's corresponding grouping, with aliases for reused labels. No graphs or old15-label PMF files are copied into the new output. The retained exact stream is610,516 bytes compressed,4,244,983 logical bytes, with1,024 records. Its data remains private evidence.

## Population-gate adapter, separate from the measured core freeze

`stream_adapter.py` is a separately pinned packaging addition after the four-policy run. `iter_records(path)` reads the compact exact stream and yields dictionaries with `index`, `split` and `laws`; each law contains the four policy labels and the original `payoff`, `mean`, `calls`, `fees`, `completion` schema. Rational strings are passed through unchanged. Aliases expand to shared references without a copied PMF or recomputation.

```python
from stream_adapter import iter_records

for record in iter_records(exact_stream_path):
    population_gate.update(record)
```

`population_gate` construction, design identity, fixed sampling and final report scope are the caller's responsibility. The evaluator qualification does not claim to have run the separately developed gate, nor does an adapter result constitute production approval. The adapter/static verification checks every emitted record against the private qualification receipts and is charged separately in the cost ledger. It never changes the measured core source or its result.

## Reproduction and immutable inputs

Python3.11, NumPy2.3.5 and the exact pinned NumPy/BLAS images are bound in `SOURCE_FREEZE.json`. Five own source/protocol files and34 external files cover the original source closure, truth table, E6 checkpoint, feature/PMF definitions, original manifests and the two parameter matrices. No whole repository or large model was copied.

The completed command was `python -B run.py --output run1`, exit0. A permitted reproduction uses a fresh output directory within this isolated project, e.g. `python -B run.py --output run2`; it obeys the cumulative600CPU/900wall budget and records all attempts. `INPUTS.private.json` supplies local evidence locations and stays private. `freeze.py --help` lists the portable preparation arguments for a clean checkout; freezing must precede execution. Do not recreate or overwrite an existing source freeze.

The final packaging command is `python -B seal.py`. It pins its own adapter/packaging sources before checking the retained stream, verifies the frozen core sources and writes create-only qualification, cost and publication receipts. It does not repeat Actor, graph or PMF evaluation.

| Receipt | SHA256 |
|---|---|
| Core SOURCE_FREEZE.json |a615bad487adec4fce64d3c40f3374ba2696639010a476a7de128b6aaf6a64a7|
| run1/RESULT.public.json |367a8aea0f8836e413f379992015eef333c696983a31b98be80ed838564a46c5|
| Retained private exact stream, hash only |5adff8e72cd024250c8fdfd4984ad84350f570f7dc8c09afa2652ce824ff27fb|

`ALLOWLIST.public.json` gives the exact policy/model allowlist. `PUBLICATION_ALLOWLIST.json` pins the public source/hash/aggregate files and excludes input locations, private per-world records and the raw exact stream. No Git, Library, deployment, production owner or cloud runtime was modified. Sealed tail-risk v1/v2 and all older experiments remain unchanged.
