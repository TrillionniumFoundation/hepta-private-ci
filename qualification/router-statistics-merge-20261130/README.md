# Pinned, disjoint Circuit router statistics merge

Base source: `7c85a33292d97e74d63d0490f4a32bc4641e1263` (#7503).
This is an engineering extension of the existing research router, not a
production learner, decentralized authority or foundation-model result.

## Missing operation and change

The existing router can append new observations to one retained state. It has no
API to combine independently trained, disjoint states. A separate earlier
reference experiment demonstrated mergeable moments; it did not provide this
runtime entry point.

`merge_router_states(states, expected_state_digests, graphs, cells, budget,
output_dir, *, plan, execution_profile="verified_v4")` now merges two to 32
states in the exact same feature, graph, model, source, runtime and objective
coordinates. It sums the unregularized `G = X.T @ X`, `B = X.T @ Y` and
`Y.T @ Y`, then solves `(G + ridge * I) W.T = B` with the global ridge prior
included once. It does not average independently fitted weights or inverses.

Every input is independently pinned and passes the original cold-state restore
and moment-feasibility checks. The merge refuses repeated task IDs, record IDs,
record digests, search/plan batches, direct parents and declared merge parents;
malformed or incomplete multi-parent metadata is rejected. Source order is
canonicalized by its full digest before FP64 reduction. Finite arithmetic,
bounded cumulative rows (4,096), a 16 MiB canonical input budget and the original
numerical consistency checks apply before publication.

Output retains the original online state and frozen-router schemas. Its single
parent is `None`; all merge parents and the separate merge plan are explicit.
The unmodified original append implementation can resume it. Inputs are not
changed and an existing output directory is not overwritten. The new module's
source digest is recorded in the merge plan; existing execution-binding modules
are unchanged.

## Validation and retained failures

The focused router/online/moment run executed **21 tests successfully** in
22.668 seconds. A later independent review added paired lineage-field coverage;
the two affected controls passed in 2.771 seconds. These are separate runs, not
23 distinct test methods. The final new test module contains nine methods.

Controls compare the merge against an independently augmented least-squares
solve on non-IID authored shards, show why averaging weights or adding the ridge
twice is wrong, cold-restore and append, and compare with a centralized fit.
They also cover arrival order, source immutability, replay/alias rejection,
different valid epochs, malformed matrices and a finite-per-parent but
overflowing merged second moment. Graph callbacks in these tests are explicitly
scripted; the numerical matrix operations are real.

The first invocation failed to import the package because its `PYTHONPATH` was
missing. That log and the subsequent corrected runs are retained. No assertion,
test deadline, skip or original gate was weakened. `just fmt`, `just fmt --check`
and `git diff --check` passed. Final formatted source has exactly the same Python
AST as the executed source. Per repository instructions, tests were not rerun
after final formatting; normal CI must validate the published source. The archive
preserves the exact executed source, logs, formatting comparison and file hashes.

## What this does not establish

Mathematical feasibility and a caller's digest do not authenticate the producer,
source consent, row provenance or the truth of historical labels. Statistics can
leak training information and can be maliciously chosen. No privacy, Byzantine
robustness, Sybil resistance, adoption or reward authority is granted.

The graph inventory, lexical feature mapping and Cell weights stay fixed. This
operation combines a narrow router objective; it does not learn new neural
representations, topology or communication codes. Cumulative historical search
costs are retained, and new search calls are zero. Complete cost remains unknown
until a caller measures transport, material verification and its own process.

Run the dedicated controls in a provisioned checkout with:

```sh
PYTHONPATH=scripts python -m unittest cell_experiments.online_v4.test_circuit_router_merge -v
```
