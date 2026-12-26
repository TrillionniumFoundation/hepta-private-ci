# Remaining S1 consumers: static trace, no new qualification claimed

The actual v1 hot/cold slice exercised `UnitSession.host`, production
`phase_finalize.finish`, file-fsync COST retention and cost-only cold replay.
Importing a module and hashing its source do not qualify its uncalled entry.
The single-stat v2 overlay keeps exactly that scope.

| Consumer and frozen source SHA256 | Actual entry and S1 use | Remaining boundary |
| --- | --- | --- |
| invocations.py, f16d00e8adc11982f3f1d8893d98ddc3f8ccb9dea9d5d90a4d03a2c4deabde42 | `assemble` requires exact `VerifiedCostPrefix`, calls `unit_report`, checks unknown calls, prior budget, and per-generation training reservation before retaining INPUT | Source is in the 26-file bundle but the hot fixture calls `session.host`, never `session.a2` or `assemble`. Input assembly and subsequent real A2 dispatch remain unqualified by this slice. |
| study_driver.py, dbd0bb811962b9a8c8135c0a6c5869f3751123836eccb1c7fbaada8e99321aa4 | `run` creates the root-bound prefix, shares it across the 56-unit orchestration, and `release_and_e` calls `final_compare_with_reference` before release | File is absent from the 26-source runtime bundle. Its selection/setup/chain dependencies, real asset/config admission and whole workflow are not exercised. |
| study_terminal.py, 6e9372b258b4d056ffb6e9d0531620d5268fbd101700e48d63cbc4f9870e3a57 | `retain` compares the whole prefix, snapshots original COST rows, writes scientific/gross/measurement/controller terminals with real EnvelopeBook samples | File is absent from the 26-source runtime bundle. Neither incomplete nor complete terminal paths are exercised by the current hot/cold entries. |

## Invocation path

The existing `assemble` reads the pinned profile, complete head or original
selection, and actual `Window` objects; training also requires `TrainingBatch`.
It consumes an actual outer clock sample, original decreasing prefix cost and
preselected binary/source identities. It writes a finite INPUT artifact, with
`actual_execution=False`; it does not spawn A2 itself. All of its import
dependencies are already present in the 26-source bundle.

A separate finite assembly qualification can therefore cover this consumer
without a Reader dispatch, provided it clearly identifies newly allocated
qualification input artifacts and retains real source/head/profile pins,
original prefix bindings and wall/CPU cost. It must preserve refusal for
pending/unknown prefixes and exhausted budgets, and must not relabel INPUT
creation as numerical execution. It must not promote a replay-only prefix to a
new owner; the actual `UnitSession` binding boundary still matters.

## Terminal path

A small independent slice can add the unchanged `study_terminal.py` and call
its real `retain` with a real `EnvelopeBook`, a freshly bound metadata session,
and actually settled prefix records. A real measured setup interval must be
passed to `bind_prior`; zero cannot replace an unobserved setup cost. The
deliberately incomplete qualification must retain `INCOMPLETE`,
`RETURNED_INCOMPLETE`, and return code 1 from the original terminal function.
Any successful qualification wrapper must record that original result instead
of changing it to scientific success. Full 56-unit/112-generation/E completion
would remain a separate unqualified path.

## Driver path

`study_driver` imports `selection_facts`, `selection_coordinator`,
`study_setup`, `chain_bridge`, and `failure_bridge`; its `run` additionally uses
`science_gate` and `study_terminal`. These are not in the 26-source closure.
Its honest complete qualification is the separately admitted original study
with its frozen assets, all original cost/reservation limits, whole-study
terminal and real runtime receipts. Substituting callbacks or canned chain
states would qualify a stub instead of that entry. No such substitution is
prepared here, and no held-out payload was read during this static trace.

The metadata terminal/assembly extension is a possible independent next slice;
it is not part of this frozen v2 bundle and has not been executed.
