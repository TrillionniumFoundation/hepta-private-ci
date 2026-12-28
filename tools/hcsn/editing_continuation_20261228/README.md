# Head editing with local recurrent-session continuation

This module closes one narrow integration gap left by the direct event stem:
adopting a CPU head patch while retaining the existing recurrent state, then
resuming that edited session in a fresh process. It reuses the frozen actual
HCSNStem loader, finite-anchor patch format and strict state snapshot format.
No existing source or checkpoint is modified.

## Contract

`LocalSession` loads and verifies a real persistent checkpoint. `advance`
executes the same one-event CPU Float32 sequential profile and publishes its
new state only after the complete input segment succeeds. `prepare` receives
an existing explicit head patch and an exact expected session binding; it
builds a separate candidate, persists the patch and an unchanged state under
the next generation, and leaves the live session untouched.

`adopt` holds the same in-process lock used for inference. It compares the
entire source/profile, actual body and head bytes, expected binding, current
cursor and state. It revalidates persisted artifacts and reconstructs another
private head view before the exclusive `ADOPTED.json` publication. A stale
candidate, conflicting publication, changed body or damaged patch cannot
replace the live session. Other callers' existing model views are not patched
in place. Full body hashing is O(parameter count), and its cost is recorded.

`resume` requires a trusted expected adoption-marker SHA-256, complete binding
and next-event cursor. It reloads the original checkpoint, applies the saved
head patch, verifies the actual resulting model, and admits the saved state.
Self-consistent file hashes alone do not provide owner authorization.

The supported transition is **one base-to-edited-head step**. The body,
encoder, preprocessing, projection, source and execution profile stay fixed;
only the explicit head identity and generation advance. Repeated edits,
multiple writers in different processes, body edits, rollback, hardware
migration and production routing are outside this interface.

## Why state preservation is justified

The pinned `HCSNStem.forward` computes the input projection, all renewal
blocks and their next states before evaluating the output heads. Heads do not
feed back into the body. For the same body, initial state and supplied future
input sequence, head changes therefore leave hidden values and state
transitions unchanged. Unedited heads receive those same hidden values.
The qualification checks actual byte agreement within the fixed profile.

This statement is conditional on the same future inputs. If an edited action
changes an external environment and therefore later inputs, the resulting
closed-loop state trajectories need not agree. A finite protected-key solve
preserves only its declared anchors, not every possible old task. The fixture
supplies an explicit numeric delta; it does not learn semantic knowledge.

## Publication and crash boundary

Preparation writes independent immutable artifacts with file and directory
syncs. Adoption exclusively links the already-written `READY.json` to
`ADOPTED.json`, then swaps the in-memory model/binding. That marker is the
recovery boundary: a process crash after publication can be recovered as the
new generation even if the old process did not return a receipt. A directory
sync failure after publication is reported as an adopted transition with
`directory_synced=false`, never as a failed adoption. No distributed fencing,
cross-process compare-and-swap or general power-loss recovery is claimed.

## Qualification

The [protocol](PROTOCOL.json) was written before new model execution. Run:

```bash
python -m tools.hcsn.editing_continuation_20261228.qualify \
  --output research/hcsn_continuation_20261228/editing/results/new_unique_run
```

The default constructs and reloads the genuine 37,212-parameter smoke
checkpoint. Three independent processes produce the baseline and patch,
adopt after three events and continue, then cold-resume the saved edited state
and continue. They compare state, hidden values and all seven heads, exercise
two racing proposals and retain explicit rejection outcomes. An optional
`--model` names an existing read-only direct-stem checkpoint; any 0.1B result
must be separately executed and reported, not extrapolated from smoke.

Every output directory is new. Raw outputs, source snapshots, child stdout
and stderr, failures, generation/identity receipts and counters are retained.
External process wall time includes interpreter startup/imports, checkpoint
validation, execution and writes. Worker timing begins after imports and
runtime configuration; peak RSS includes them. Counters separate actual
body-event calls, isolated head evaluation, validation/hash work and cloning.
Construction time, source transfers, outer supervisor costs and development
effort are not presented as neural training speed.

Results will be indexed under
[the continuation report directory](../../../research/hcsn_continuation_20261228/editing/).
