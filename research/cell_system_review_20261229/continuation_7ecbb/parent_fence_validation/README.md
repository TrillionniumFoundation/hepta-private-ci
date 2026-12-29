# Durable TemporalTraceV2 parent fence

The source journal now durably freezes a selected committed parent snapshot, reconstructs the same exact child-genesis material on retry, and rejects further work on the fenced parent before encoder, model or learner contact. A separate sibling partition remains usable. A public receipt remains an observation rather than independent mutation or import authority.

The seven source commits end at [`4bd95ed9091f4657aa868a58d91cbdee7f5ce5bb`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4bd95ed9091f4657aa868a58d91cbdee7f5ce5bb). Their tested baseline was `c8ed4b55da43c9161be5411b0a8474c326533a9f`. Before publication, all 22 affected paths were compared with the fresh upstream source; concurrent work was retained. Every final source file was then fetched from the published commit and compared byte for byte with the validated final source.

## Actual verification

| Phase | Actual result |
| --- | --- |
| Controlled cold-replay mutation | Compiled and exited 100 at the intended `Ok` versus `PartitionFenced` assertion; exactly 1 test run and 1 failed. |
| Restored frozen candidate | 391 tests run, 391 passed, 0 skipped; all 11 new functions observed passing. |
| New process regression | Producer PID 1793100 and fresh consumer PID 1793104. One parent test and two distinct OS processes. |
| Scoped `just fix` | Exit 0 and no source byte changes. |
| `just fmt` | Exit 0; 13 files changed through formatting. |
| `git diff --check` | Exit 0 on the final source diff. |
| Tests after fix or fmt | Zero, following the repository instruction. |

The single controlled mutation replaced `return fence_codec::apply_record(payload, specs, owner, frame);` with `return Ok(());`. The wrapper restored the original journal in a `finally` block and verified all 22 frozen hashes before running the complete neuron suite. A compiler failure was not accepted as a counterexample.

The new tests cover old tokens and pre-contact rejection, conflicting and stale selections, source pending work, sibling progress, shared capacity, complete-frame lost acknowledgements, incomplete unacknowledged tails, witnessed deletion or corruption, invalid records with valid hashes, history access, population entry points and fresh-process recovery. The consumer's one model call belongs to the permitted sibling; its learner count is zero. Nextest's `immediate-final` option prints the same process pair twice; it does not represent a second run.

## Original native evidence and exact source identities

- [validation-v1-results.tar.gz](native/validation-v1-results.tar.gz) is the original remote archive: 212,798 bytes, SHA-256 `047ac979b61917a2bb7713065379eaee41e0c21b7971aeed949eb4a444628b57`. Its 67 regular files preserve all 18 command stdout/stderr pairs, exact candidate inputs, the dependency source closure, final source and formatting changes.
- [RESULT.json](native/RESULT.json) is unchanged: SHA-256 `e89dfd1de935b349e33d3f39164b582ac38017199613dbe04d5a891f75531d0b`. It records every argv, working directory, exit code, wall time, CPU/RSS observation and source snapshot.
- [Mutant output](native/10_cold_fence_replay_mutant.stderr.log), [full test output](native/11_full_neuron.stderr.log) and [fix output](native/12_fix.stderr.log) are exact extracts, including the existing warnings.
- [POSTFMT_DIFF.patch](native/POSTFMT_DIFF.patch) is the full 70,001-byte tested-to-final formatting diff. [FIX_DIFF.patch](native/FIX_DIFF.patch) is the original empty file.
- [FREEZE.json](native/FREEZE.json), [SOURCE_BASE.json](native/SOURCE_BASE.json), [original candidate archive](native/frozen_source.tar.gz) and [ROOT_PRETEST_REVIEW.json](native/ROOT_PRETEST_REVIEW.json) retain the original source and pre-execution review identities.
- [EXTERNAL_SOURCE_CLOSURE.json](native/EXTERNAL_SOURCE_CLOSURE.json) binds the 25 external packages checked before and after validation. The wrapper also checked all 163 baseline neuron files, five control files and the actual Rust compiler identities.
- [VALIDATE_REMOTE.py](native/VALIDATE_REMOTE.py) is the exact executed wrapper. [Recovered setup archive](setup/recovered-setup-v1.tar.gz) retains all 22 original setup files; [its manifest](setup/FILE_MANIFEST.json) records their remote identities. This setup archive was newly assembled during recovery, while its members retain their original bytes.
- [FINAL_SOURCE_MANIFEST_RECOVERED.json](recovery/FINAL_SOURCE_MANIFEST_RECOVERED.json) links every tested and final source identity. [REMOTE_SOURCE_BYTE_CHECK.json](recovery/REMOTE_SOURCE_BYTE_CHECK.json) records the actual 22-file GitHub byte comparison.
- [SOURCE_PUBLICATION_CHAIN.json](recovery/SOURCE_PUBLICATION_CHAIN.json) identifies the seven ordered commits. Their changed-line counts are 230, 283, 425, 275, 215, 187 and 286. The intermediate stages were not individually compiled; the combined frozen candidate was tested.

## Environment reset and recovery boundary

The local execution environment reset after validation and before source commits were created. The remote native archive, original setup directory and already-uploaded Git blobs survived. The archive was read again using its original immutable version, checked chunk by chunk, and verified against the original SHA. No scientific driver, unit test, fix or fmt command was rerun during recovery.

Some unsent local design notes, derived delivery documents and tool envelopes did not survive. [PRE_RESET_ARTIFACT_RECOVERY.json](recovery/PRE_RESET_ARTIFACT_RECOVERY.json) records the former intended files, their known identities and which exact bytes were recovered; unavailable entries are not represented as present. [PRE_RESET_PUBLICATION_PLAN.json](recovery/PRE_RESET_PUBLICATION_PLAN.json) is the retained historical plan, not a list of files guaranteed to exist in this directory.

The original final-review file, SHA-256 `a3d36d9da2f5ab85b1139770a6cfa4953c2b4e76eb5cf694bd88f51b6c0724cd`, was not recovered. [ROOT_REVIEW_RECOVERY.json](recovery/ROOT_REVIEW_RECOVERY.json) is a new, explicitly labelled record of that review and its limits. It is not the missing original. The original pretest review was recovered from the native archive.

The [recovered delivery](recovery/DELIVERY_RECOVERED.json), [transfer checks](recovery/RECOVERY_TRANSFER_CHECK.json) and current reads of the durable [setup](recovery/RECOVERED_setup_STATUS.json) and [validation](recovery/RECOVERED_validation_STATUS.json) job states identify the retained evidence. [EVIDENCE_FILES.json](EVIDENCE_FILES.json) lists the actual published evidence files and their exact hashes, excluding itself.

## Costs, warnings and scope

The original run used Rust 1.96.0, four build jobs, offline mode, disabled incremental compilation and zero dev/test debug info. The requested envelope was CPU 400%, 4 GiB RAM, nice 5 and a 1,800-second timeout. The recorded command wall times were 9.337621 seconds for the controlled test, 15.281638 seconds for the full suite, 9.686822 seconds for fix and 0.320345 seconds for fmt. These are command-level observations, not isolated model inference costs. The full native log retains the unused `imbl` patch warning and existing `type_complexity` and `cloned_ref_to_slice_refs` warnings in the unchanged `cell_temporal_split_fault_tests.rs`.

`CellStateOwnerV1::require_writable` is a new required method without a permissive default. `CellExecutionError::PartitionFenced` is a new variant. External implementations or exhaustive matches may need updating. The baseline repository reference audit found two production owner implementations and one mock inside neuron; the external uses examined did not require a broader workspace build.

This validates the durable bare TemporalTraceV2 parent-freeze boundary. It does not establish target readiness, production routing CAS, a unique physical replica, lineage-wide budgets, external exactly-once effects, role-bound or mixed migration, or recursive self-improvement. Recovery still relies on the independent witness and authentic scope/definition inputs. No power-loss simulation was performed. Raw logs and generated patches retain all their original bytes, including whitespace that a general added-file check may flag.
