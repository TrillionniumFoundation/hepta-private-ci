# R18 v2 complete Direct comparison

This execution protocol is written after the retained v1/v2 state observations,
before the full Direct comparison. It is an adaptive continuation on the same
exposed historical panel, not a fresh model-quality or user-utility experiment.
The v2 source and preceding qualification/timing manifests remain unchanged.

The declared gate was complete numerical qualification and improved width-256
state cost. The retained v2 qualification passed all 35,945 event versions and
440 independent boundary rebuilds. Its three width-256 paired CPU ratios
dense/vector were 1.207580823, 1.451457992 and 1.395809451. Width 1 was slower,
width 8 and 64 did not show a consistent gain, and all those runs remain evidence.
These observations justify measuring the full path; they do not predict its
result. Prior result SHA256 identities are recorded in DIRECT_FROZEN.json.

## Unchanged path and two arms

Run the pinned R17 direct_guard.direct_run unchanged. Select only its in-process
IntegerRidgeState factory: the original dense R17 A state, or frozen v2
VectorSparseState. Restore the original factory after every invocation. This is
a local numerical consumer, not a production owner, authorized adoption,
concurrency implementation, routing change or global resource budget.

Use the same 15,607 sample IDs, integer feature/label arrays, ridge 16, event
stream and original solve/quantize/witness/decide implementations. Compare widths
8 and 256, three repeats each, both arms in each repeat: 12 full Direct runs.
Shuffle the two arms with random.Random(18022), in width/repeat order, as already
declared in the original R18 protocol. No arm-specific warmup, prebuilt support
index, discarded slow run or rerun selected by observed timing is allowed.
Every run must exactly match all frozen prediction, proposal and status arrays,
including unresolved decisions. Retain the full arrays, their hashes, refusal
IDs and the original 88 independently rebuilt state boundaries per run.

## Timing and accounting

Use one sequential process with the same four BLAS/OpenMP thread limits set to
one before numerical imports. Preserve direct_run's original CPU/wall timing
boundaries and component counters, including integer_state_update_ns. Its main
CPU timer excludes some initial array allocations and its post-run boundary
rebuild diagnostics. Therefore also record each invocation's enclosing CPU/wall
time, which includes those allocations, diagnostics, equality checks and archive
writing; source verification/loading and per-width event preparation are shared
and recorded separately. Record the full entrypoint CPU/wall time as well.
Support construction, validation, owned storage, withdrawal and membership
maintenance remain inside each arm's ordinary state methods.

Report all paired ratios and each arm's median, including zero/negative gains.
The primary descriptive outcome is width-256 full-path CPU, accompanied by the
state-update component and enclosing cost. Width 8 is a retained control.
Three repeats describe this execution, not a population confidence guarantee.
There is no new RLS, float or BP arm; do not mix times with prior hosts or infer
a BP advantage, foundation-model improvement or network scaling result.

## Frozen execution and failure retention

Freeze this protocol, runner and nested implementation identities before any
full Direct invocation. Validate the complete pinned R17 offline input layout
using the existing R18 loader. Use the read-only prepare_inputs.py to reproduce
that layout from published historical inputs; do not rewrite prior manifests.

Prefer a currently eligible HeptaRuntime Colab/Kaggle CPU resource. A new request
identity belongs to this new comparison. Plan against current observations and
retain the original request, source and output receipts. Do not replay any old
unknown request or switch accounts after an ambiguous submission. Keep partial
results and errors if the run fails. A wrapper timeout is bounded at 550 seconds
and the provider request at 600 seconds; neither is a target compute duration.
The cloud bundle contains only frozen inputs/code and needs no external network
or package installation. The wrapper must retain stdout, stderr, result arrays,
result JSON and its own transport/collection evidence where available.
