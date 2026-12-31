# Explicit Active Cell consumption V1

This directory preserves one completed NumPy software qualification of a nonempty readout edit, explicit activation, a new lease, and its next event after normal close and cold reopen.

The fixed upstream profile is `b4f42878a20de6822085c27014262e7e42d4ca0b`. The new `active_cell.py` is separately bound by its full SHA-256. The field `upstream_profile_ref` names the prior profile; source binding is a trusted-process file check, not machine execution attestation.

## Actual qualification

| Stage | Cases | Predicates | Stem normal returns | Real solver normal returns | Parent elapsed |
|---|---:|---:|---:|---:|---:|
| edit/adopt/lease | 12 | 53 | 5 | 3 | 2.783362999 s |
| cold consumption | 6 | 27 | 2 | 0 | 1.891872252 s |
| independent verifier | — | 1,883 | 0 | 0 | 0.536825425 s |

Each phase was dispatched once. All three original parents exited 0, reaped their direct children, observed empty owned groups, recorded no timeout/signal/error, and passed 68 source/data guards. Predicate counts describe finite checks rather than general code coverage. The independent root post-review additionally passed 156 read-only reconciliation checks.

The standard-library verifier imports no candidate, Owner, Stem, NumPy, SciPy or solver and makes no new model call. Exact outputs are in [the original verifier result](actual-v1/verify/RESULTS.json), [the complete summary](COMPLETE_ACTUAL_SUMMARY_V1.json), and the full parent terminals.

## Real edit and original adopt

Only F32 `readout[8,70]` changes, from positive zero to `1/16`. All other arrays, the core, runtime and contract remain identical.

- Model0: `18c8b3ddd023388f02e6f7ab41d611070a6fa5a3d450d5a5fe68c2b972abc3bf`.
- Model1: `ad480fa7f4a8cf2d7e999ef2b803da65a866f31ec5b1a16217bc5eee91c87fd1`.

All three edit cases use the original `Stem.edit` and real F64 solver, with no stub or replacement. Both refusal controls first record a normal F64 solver return. The finite `2^129` proposal then fails the original F32-finiteness gate. The second proposal passes its F64 norm budget but exceeds that unchanged budget after actual F32 rounding. Early solver rejection would fail these controls.

The original `Owner.adopt` is entered four times: stale epoch rejection, evaluated non-improvement rejection, successful adoption, and stale-parent rejection. Exactly two callbacks consume four already recorded Stem outputs from two authored probes. The positive oracle is defined from the parent's observed first PRED score plus a fixed `1/16`; actual losses and retention are computed from those outputs.

This oracle demonstrates software lifecycle wiring. It does not establish natural-task, IID or unseen heldout improvement. The original evaluator trust boundary remains.

## New lease and actual next event

Activation puts model1 at cell epoch1. The old session keeps model0/epoch0. `open_active` checks expected epoch and expected model inside the original transaction, then creates an explicit typed lease with identical full core/contract state and cursor.

A separate process copies the committed phase1 database and cold reopens it with an empty Owner cache. The saved lease is restored byte for byte. Its next actual event uses model1/epoch1; the same event under the old lease uses model0/epoch0. Complete before/after states, features and 27 retained outputs match.

The edited output's observed difference is independently bounded around `1/16`; it is not asserted to equal that rational exactly. Full Fraction error bounds are preserved.

After an explicit rollback to model0/epoch2, a duplicate under the new lease returns the original model1 receipt with zero new Stem calls. Explicit model1 revocation and old-session closure each reject their corresponding duplicate. A forged lease model is rejected before any Stem call.

Only continued identical-core-contract mode was dynamically qualified. Initial mode, concurrent races, process-crash recovery, whole-database rollback detection, and general task quality remain open.

## Complete evidence and version boundaries

The `actual-v1/` tree contains all 62 original text artifacts: stdout/stderr, immediate JSONL and final trace JSON, all 18 cases, evaluator observations, three full native receipts and all three parent terminals. Every file is published with its original bytes.

The two complete databases and model1 NPZ remain in the full private Library archive. [LIBRARY_ARTIFACTS_V1.json](LIBRARY_ARTIFACTS_V1.json) provides original member paths, complete byte counts/hashes, archive version and identity. The archive also retains all fixed inputs, original NPZs, root approval/review, recovery provenance and original source snapshots. The root post-review has its own saved Library identity.

Published source bytes preserve their frozen pre-execution comments. Completion is established by the actual results and terminals. Source comments and formatting participate in the full source hash; this interface provides no implicit migration after source changes.

The frozen [plan](RUN_PLAN_V1.json) records the original isolated path and exact inputs. It documents this completed one-run qualification, not a portable retry command. Any later execution needs its own reviewed namespace/input plan and must preserve this history. No rerun is necessary to inspect the result.

The [protocol](FROZEN_PROTOCOL_V1_ZH.md) and [source binding](SOURCE_BINDING_V1.json) retain the full contract. The latter confirms all 33 previous inputs and 15 unchanged original runtime files. The ordinary Owner/Stem interfaces were not replaced, and the historical 2×28 field was not coerced into a Stem readout.

## Observed artifact cost

Three full JSON receipts occupy 59,524 bytes. Six before/after state occurrences contain 22,087 raw NPZ bytes, represented as 44,174 hex characters, with three unique state blobs. The active lease is 1,352 bytes.

A four-byte parameter change retains a complete 156,744-byte NPZ. Database sizes are 200,704 bytes at the retained base, 397,312 after activation/new lease, and 442,368 after both next events and controls. [The cost record](ACTUAL_READONLY_COSTS_V1.json) preserves all identities.

These are full-snapshot artifact costs, not P2P traffic, a storage-delta protocol or sustained TPS. Parent timings include finite input/startup/evidence work. No training, random trajectory, historical observer/readout, HIA execution, external action, Cargo build or distributed consensus qualification was performed.
