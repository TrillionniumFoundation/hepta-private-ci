# Future fit53 cost-ledger patch

This is a **future-experiment metadata fix** derived from the completed experiment's frozen source. It does not modify the frozen original, completed data, scientific protocol, weights, candidate selection or entropy sequence. Old records are not backfilled.

## What changes

- Preserve the existing source/context load counters in a new `cost_ledger` field on both candidate-freeze and final-test receipts.
- Record the source/context load duration and the larger initialization duration, with explicit nested measurement boundaries.
- Write a separate `world_XX_preparation.json` for each successfully prepared world, including phase, index, world ID, split, state count, feature-extraction flag and CPU/wall time. This includes training worlds that do not receive an ordinary score result.
- Include the world's preparation timing in its score result and retain all completed preparation entries in the phase's cost ledger.
- State which work is shared across candidate families and which timings overlap. No scientific objective or evaluation is added.

The patch adds metadata only. The old fields remain present with their previous meaning.

## Timing contract and limitations

`total_cpu_seconds` and `total_wall_seconds` retain their existing origin: after protocol, parent-checkpoint and source-pin reads, immediately before the original context loader. They do not include Python/import startup, those preceding input reads, final receipt serialization, wrapper startup or outer archive creation. The outer wrapper's phase and total wall timers therefore have different boundaries.

Source/context timing is a subset of initialization timing; both are included in process totals. World preparation includes state enumeration, both law graphs, optional training features/targets and input serialization. Its timer ends before its own preparation-ledger write; that write is still included in the process total. Score timers exclude preparation and include all supplied candidates and both value recurrences. A preparation that fails before its ledger write does not produce a successful-world entry.

These overlapping fields **must not be summed** into a synthetic total. Each phase creates its own Runner, so its source/context load is counted once in that phase. The existing counter named `execution_source_and_truth_byte_reads` counts file-read operations, not the number of bytes.

Context, graphs, features and probes are shared preparation. Candidate fitting timers exclude some shared setup: the quadratic arrays are prepared outside fit timers, and the exact section's eigendecompositions also determine the gradient step size. Equal eight-candidate validation budgets do not equal total wall time, FLOPs, LLM work or full-model training budgets. This patch makes that boundary visible; it does not manufacture a retrospective complete cost ledger.

## Source binding and use

Frozen base SHA-256:

`216eb7c6b3db086ac328823103dc96f594900d2919d7ddebf17168e80cb29964`

Future source SHA-256:

`d5f6827673e21e7296e5969ea02fcb54fd0fe25e4e2c4279e260cb2aa8c2f22a`

Patch SHA-256:

`669313c8f1a47054c39b6758e80830cb70d6571494feb784eae266734e394945`

`run_experiment_cost_ledger.patch` applies to a copy of the bound `run_experiment.py`. The complete proposed file is also supplied as `run_experiment_cost_ledger.py`. `prepare_cost_patch.py` recreates both artifacts and rejects any base source whose SHA differs; it refuses to overwrite an existing generated file.

Use a new isolated experiment directory. A future runnable bundle must bind the new source hash in a new input manifest and receive its own freeze before new sampling. The completed v3 input bundle and its old manifests must remain unchanged. This patch is not a request to rerun the completed holdout.

## Necessary qualification performed

`qualify_metadata.py` used exactly one previously exposed physical schedule with signature SHA-256:

`e2243d27c842370365b8ed3519989650542f5580da126aff48e3de71f3120f88`

That is the same 368-state fixture used by the original preflight. It ran preparation with feature extraction, then a no-edit-only complete Actor score to check result metadata wiring. It made 736 original Actor calls, constructed no candidate, drew no entropy and generated no new world. Entropy, generation, probe/fitting and full prepare/test entry points were guarded against use in the qualification process.

The receipt confirms source/context counters, finite nonnegative timings, nested timing order, the preparation-file/ledger equality, score-result preparation metadata, JSON roundtrip, and one cost-ledger call in each future phase's receipt construction. The original frozen source, protocol, candidate-freeze and test-result files were hashed before and after and remained unchanged. This is metadata qualification, not a new model-quality experiment.

The fixture qualification took approximately 0.467 seconds inside its measured body on this run. It is not a performance benchmark. Generated fixture files remain in `qualification_work/` for local audit; they are not needed in the minimal patch distribution.

## Files for integration

- `run_experiment_cost_ledger.patch`
- `run_experiment_cost_ledger.py`
- `prepare_cost_patch.py`
- `qualify_metadata.py`
- `PATCH_MANIFEST.json`
- `METADATA_QUALIFICATION.json`
- `PATCH_APPLICATION_VERIFICATION.json`
- this README

No production control plane or remote host was accessed for this fix.

