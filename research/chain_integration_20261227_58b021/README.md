# Current-baseline durable Revoke and exact manifest-provenance restoration

This source cohort restores the existing ordinary durable-Revoke implementation on the fixed Hepta baseline while preserving its private-file, inode, link-count, writer, and drain checks. It also adds a bounded restore entry point for a retained original V2/V3 canonical manifest whose immutable sidecar is missing.

Source commit: `b22bd35657f458c8ee699258962f231cf948d40c`.
Source tree: `24f2908e10437d609917c2acd806db929e0f84f7`.
Single parent: `5e69c9d713231f8183bcbe9a71bac6103880fcf4`.
Chain integration source: `4951454836c9330acec7e2984802baefb2d41f34`.

The source commit was created before the scoped native tests. This directory is a later metadata-only child; no test is relabelled as having run on this metadata commit. Complete recorded execution inputs comprise 10,712 materialized Hepta files and 2,815 Chain files. `source-manifest.json` indexes ten exact JSON parts under `inputs/`, each within the repository's 512,000-byte changed-blob limit. Concatenating all parts preserves every input row, names its repository, renames `blob` to `sha`, and sorts by repository/path. Original inventory-file hashes and the canonical projected-row digest are distinct; `receipts/execution-input-projection.json` explains their mapping. This does not claim that the entire repositories or all dependency source bytes were independently downloaded by the reviewer.

## Actual scoped native results

| Original workflow | Observed result |
|---|---|
| Pre-source `just fmt` | Exit 0; original whitespace-only change preserved |
| Pre-source `just fix -p codex-hepta-learning-artifacts --locked --offline` | Exit 0; no further source changes |
| Source commit `just fmt` | Exit 0 on the clean source tree |
| Source commit original `just clippy … -- -D warnings` | Exit 0 |
| Original `just test -p codex-hepta-learning-artifacts --locked --offline --test-threads 1` | Child exit 0; 205 executed and passed, two standalone ignored worker entry points omitted |
| Original Chain integration format and strict Clippy | Exit 0, fixed original manifest and lock |
| Original Chain integration `source_root_current`, `current_source`, `durable_revocation` | 22+1+1 = 24 passed, no failed, ignored or filtered tests |

The 205 cases include seven new sidecar-restore controls, three manifest-provenance controls and five durable-Revoke controls. The original three-target bridge includes the real `authorized_durable_dataset_revocation_closes_original_selected_cell_owner` test. Tests use the original workspace/justfile and Rust 1.96.0; no reduced replacement Cargo manifest was introduced.

## Preserved collection and resource failures

The Hepta child test command succeeded, but the wrapper exited 4 with `SUCCESS_WITHOUT_NEW_JUNIT`: it searched the wrong JUnit directory. The actual same-run XML was subsequently collected from the original just/Nextest path. Its UUID, timestamp interval, all 205 case names and raw stderr agree. `receipts/hepta-just-test.json` is the unchanged original failure receipt; `native-validation.json` uses the original child exit code, not a fabricated wrapper success. The collection and independent review receipts plus original XML are included separately.

The two standalone `#[ignore]` workers are invoked explicitly by their parent tests, both of which passed. They are not counted as two additional top-level tests. XML reports 205 tests and zero skipped XML cases; Nextest reports two omitted standalone entry points.

The first Chain three-target attempt completed one test before the original 2 GiB sampled task-file guard stopped it. Only this task's reproducible incremental cache was then removed after processes ended and the Cargo lock was acquired. Source, locks, executable outputs, dependencies and all evidence were retained. The second attempt used the same source pair, argv and resource limits and completed all 24 cases. The failed attempt, cleanup receipt and original logs remain separate.

## Qualified scope

These results close the selected baseline's ordinary Revoke interface/compilation integration and the specified missing-sidecar recovery controls. Restoration requires the retained exact canonical preimage and its actual V2/V3 commitment; it neither infers missing preimages nor reinterprets V1 dataset-support digests. Corrupt or linked sidecars are refused rather than overwritten.

The source-frontier owner protocol, cross-owner authentication and delivery, in-flight effects and FinalUse, arbitrary power-loss qualification, native full-model loading, independent P2P custody, economic incentives and complete distributed evolution remain separate work. Full CI, production, maintainer approval and whole-network qualifications remain false. Publishing this review branch does not merge main.

Full original source export and native execution artifacts are retained as `Hepta_Revoke_Source_S_b22bd35657f4_20261227.zip` and `Hepta_Revoke_Native_S_b22bd35657f4_20261227.tar.xz`; the latter includes original inventories, process records, cleanup manifest and workflow runners. Failed historical records are preserved without being rewritten as successful runs.
