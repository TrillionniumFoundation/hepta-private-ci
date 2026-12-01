# Dense Agentd original-workspace integration evidence

## Exact subject and commands

- Tested semantic source: `a755056c3b8d4def860c56834bc3a72398099c8e`.
- Diagnostic workflow head: `3846cf3e8d4b813c69d9229c12a4b2501066a0de`.
- [Actual run 46540742400 / job 142278450006](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46540742400/job/142278450006).
- Current complete formatted candidate: `6bd7fa074846b7f322da618dd7a85d4495e54c72`; tree `d78cd1eb819a99e011046532727c0053cb92578a`.
- Original workspace, pinned Cargo.lock, Rust 1.96.0, fresh runner target, two build jobs, no test retries.

The executed commands were:

```text
just test --locked -p codex-hepta-agentd --test shared_dense_source --test shared_dense_cell --test shared_dense_consumer --retries 0
just fix -p codex-hepta-agentd --locked
just fmt --base 83884a2ece451ec8ada0f2bae952a1b91dfd7467
git diff --check
```

All commands exited 0. Test build plus execution took 452.843 seconds; the six tests took 1.847 seconds. Scoped fix took 217.324 seconds, formatting 0.553 seconds and the diff check 0.061 seconds. Overall diagnostic body time was 671.740 seconds. These are finite CI observations, not performance qualifications.

| Binary | Method | Result | Execution seconds |
| --- | --- | --- | --- |
| shared_dense_source | signed_terminal_values_use_explicit_nearest_even_not_clipping | PASS | 0.443 |
| shared_dense_source | source_projection_uses_real_consent_signed_ledger_and_durable_readback | PASS | 0.333 |
| shared_dense_source | source_projection_refuses_missing_permission_wrong_source_and_overlap | PASS | 1.404 |
| shared_dense_cell | actual_shared_source_updates_native_parent_through_owner_and_replays_exactly | PASS | 0.712 |
| shared_dense_cell | native_admission_and_failure_replay_keep_scope_budget_and_retention_closed | PASS | 1.161 |
| shared_dense_consumer | dense_artifact_cold_load_and_advisory_use_revalidate_each_real_owner | PASS | 0.997 |

Total: **6 methods passed, 0 skipped**, across three integration binaries. Iterations and adversarial controls inside methods are not inflated into an additional test count.

## Preserved original artifact

`EVIDENCE.zip` is the exact GitHub artifact `15438055672`, containing 141 members, not a reconstruction:

- Bytes: **594150**.
- SHA-256: **56f35c833371eb7099d20911535ce8e926ef601ed49999c6ce200eab057a6ef6**.
- Original native test log: 120502 bytes, SHA-256 `d0d74b06a504a1a3dd330353f2359d54784d855b87e1a19e167b82ff1e7c163d`.
- Original scoped fix log: 98749 bytes, SHA-256 `b4400285f4e4855653b775761431315c69a954e1c986c25ed3adca1b3b89dd0f`.

The archive retains source manifests, tested-file hashes, all command logs and timings, FIX.patch, FINAL.patch and final formatter sources. It was downloaded to a fresh dedicated directory on the configured desktop host, independently checked against the GitHub artifact SHA-256, read using an immutable file-version pin and uploaded unchanged. Accepted download job: `1a22efa29b3-4d5a-24a`.

No test was rerun after fix or formatting. Test results apply to the original pinned semantic source. The current candidate contains the exact ten owned FORMAT_SOURCE blobs from that execution.

Scoped fix mechanically converted the dense source outcome branch into a guarded match; the same short-circuit validation and map insertion remain. It also removed two redundant clones in pre-existing cell_split_owner_tests.rs and collapsed a pre-existing condition in cognitive_context.rs. Those two unrelated files were **not** imported into the candidate. Their complete original changes remain in FIX.patch.

## What the real integration exercised

The tests use actual CognitiveStore instances, Replay consent checks, independently signed decisions and terminal outcomes, durable LedgerWriter/witness recovery, CellPartitionOwner, both SharedEncoderOwner generations, the real native ridge/anchored update adapter, canonical Q24 artifact codec, ArtifactRegistry and its transitive lineage revocation, create-only payload/registry files, pinned file reload and native CellHead evaluation.

One Agent owns the source Memory and a separate Agent owns the consumer context. Direct source reads through the consumer's own store and through the source store with the wrong private accessor reject. Training scope derives the native family plus exact Cell identity. Parent manifest, source/frontier, dataset, encoder, generations, owner snapshot, mask, plan and retention checks remain bound through the actual candidate path.

Both ordinary ridge and parent-output-anchor objectives are exercised. Replay returns the same candidate rather than refitting. Source withdrawal, current owner/parent mismatch, capacity and retention failure refuse. Candidate and ancestor artifact revocation, tampered bytes, wrong generation/Cell, source withdrawal and a real signed ledger correction refuse before a further encoder call.

The source projector derives targets from actual authenticated ledger actions/outcomes. Signed Q32 utility conversion checks nearest-ties-even positive/negative ties and out-of-range refusal. Initial admission recomputes a supplied receipt against the current owner snapshot and enforces the 4096 source-record cap before owner access.

## Limits retained

This is a narrow native dense fixture: one-dimensional inputs, two action coordinates and an explicit identity-feature test driver. The surrounding owners, storage, consent, codec and fitter are real. It does not establish a semantic text encoder, real other-Agent token/tool trajectory learning, accuracy improvement on an external task, production scaling or foundation-model capability.

Input vectors are explicitly **AuthorizedSourceAssertion**. Signed ledger episode/run identity does not authenticate original input words absent from that ledger. The independent ordinary ObjectiveStart capture PR #7731 is not part of this execution and must be validated separately.

The cold artifact/registry bytes were actually written and reopened, but the opaque source/candidate admission handle remained in the process. Full process-restart reconstruction, durable training deduplication, distributed coordination and exported-weight unlearning remain open.

Host elapsed checks are refusal gates at stage boundaries, not hard cancellation. The initial full ledger snapshot cost is not bounded by the 4096 receipt cap. Budgets do not measure process RSS or total CPU.

Retained behavior is tested on the declared retention rows; this is not global old-capability preservation. Candidate registration and typed advisory prediction grant **DENY_ALL**. No live release selection, Neuron drive translation, adoption, FinalUse, Chain reward or daemon dense dispatch is established.

## Stack

- #7715: consent and actual signed-ledger source projection.
- #7719: native training admission/session and instance-local replay.
- #7723: exact registry/canonical cold load and current advisory consumer.
- #7708 and its retained native-head ancestors supply the underlying optimizer/codec.

The complete current source is the #7723 head above. This evidence branch adds only this report and the unchanged original archive.
