# Frozen Memory head QR/GD comparison — actual results V1

## Result and scope

The original 96 ordered invocations completed with **42 accepted candidates and 54 retained typed refusals**. These are outcomes of eight synthetic, fixed-feature problems with six technical repetitions per arm, not 96 independent learning tasks. QR accepted 24/48; the untuned full-batch gradient baseline accepted 18/48. Every selected Rust invocation and its evidence publication completed successfully, including the invocations whose learning candidate was refused.

The result does **not** establish a universal training-time advantage. GD was faster within the measured computation scope on C01 and C02; QR was faster on C03. Complete-command CPU ratios were close to one. C04 exposed a quality difference under the frozen finite iteration budget, so no successful-training time ratio is reported for it.

All 96 original result JSON files, original command logs, fresh and prior JUnit files, original source snapshots, executable bytes, collector exceptions and source bindings are retained in [RAW_EVIDENCE_V1.tar.gz](RAW_EVIDENCE_V1.tar.gz). The independent reviews preceded execution. [FINAL_RECEIPT_V1.json](FINAL_RECEIPT_V1.json) identifies the exact source, artifact, setup, outcomes and packaging verification.

## What was held equal

Both arms started from the same actual HMCELL3 artifact and the same source parameter increment zero. Both received the same raw Q12 inputs, original target logits, exact-preserve constraints, source profiles, whole-head drift budget, floating L2 budget and represented post-quantization L2 budget. Each arm extracted and paid for its own real hidden-feature cache. There was no free cross-arm feature reuse, row removal, different duplicate merging, synthetic abstain target or post-result hyperparameter tuning.

Q used the existing twice-reorthogonalized row-QR editor. G used the preregistered fixed-feature, full-batch, row-normalized gradient rule: zero initial increment, step size one, at most 4096 updates and a complete original-row quality check before the first update and after each actual update. The first floating-feasible candidate was passed exactly once to the common integer pipeline. Neither baseline retried a refused integer candidate.

The actual shared finalization included half-grid-safe word quantization, represented post-quantization L2 checking, full candidate serialization and decode, first-layer identity, a full-head integer output-drift bound, exact integer row checks, and actual full source/candidate prediction on every accepted constraint. PreserveLogits required zero integer residual. The original replacement tolerance in all eight cases was also zero.

The source precision, normalized loss and finite-budget guarantees are stated in the frozen [PROTOCOL_V1.md](../../PROTOCOL_V1.md) and [IMPLEMENTATION_ADDENDUM_V1.md](../../IMPLEMENTATION_ADDENDUM_V1.md). The finite GD baseline is not a comparison with the best optimizer or full-network backpropagation.

## Quality and refusals

| Case | Frozen problem | QR accepted / 6 | GD accepted / 6 | GD updates per run | Actual refusal |
|---|---|---:|---:|---:|---|
| C01 | One-row bias edit | 6 | 6 | 1 | None |
| C02 | Two independent rows with exact preserve | 6 | 6 | 24 | None |
| C03 | 17 rows, eight hidden features, four outputs | 6 | 6 | 277 | None |
| C04 | Nearly collinear but integer-feasible rows | 6 | 0 | 4096 | G: finite_iteration_budget_exhausted |
| C05 | Two raw inputs collide after hidden clipping | 0 | 0 | 0 | Q: ConflictingTargets; G: Affine(ConflictingTargets) |
| C06 | Inconsistent affine constraints | 0 | 0 | 35 | Q: NumericallyUnresolved; G: numerical_stagnation_without_acceptance |
| C07 | Real solution misses the integer output lattice | 0 | 0 | 1 | Q: IntegerResidual; G: IntegerResidual |
| C08 | Required full-head edit exceeds drift budget | 0 | 0 | 24 | Q: DriftBudget; G: DriftBudget |

All six repetitions within each case/arm had the same acceptance classification and GD operation count. In C04, GD completed 4096 updates and 4097 quality checks per run, then returned finite_iteration_budget_exhausted. The actual maximum raw floating-output residual was 4.768226065102123e-7, above the declared floating quality tolerance. This is a finite-budget observation, not a proof that gradient training can never solve C04.

C05 retained both original raw-input identities and rejected their incompatible targets after the real clipped feature map collided. C06 retained the actual QR NumericallyUnresolved refusal and the actual GD numerical-stagnation refusal. These error labels are the observed implementations' results; they are not interchangeable blanket mathematical certificates. C07 reached integer finalization and failed its exact residual requirement. C08 reached integer finalization and failed the whole-head drift budget.

No refusal was omitted from cost accounting. There is no successful-training ratio for C04–C08, and no infinite speedup is assigned to a refusal.

## Actual costs

The following are per-arm medians over all six invocations for that case, including refused outcomes. A refused outcome's cost is a refusal cost, not successful training latency.

| Case / arm | Method through audit (µs) | Harness through durable report (ms) | Complete command wall (ms) | Complete command CPU (ms) |
|---|---:|---:|---:|---:|
| C01 / Q | 49.687 | 9.375 | 259.616 | 193.472 |
| C01 / G | 45.646 | 9.427 | 297.169 | 214.339 |
| C02 / Q | 54.104 | 8.610 | 240.246 | 189.045 |
| C02 / G | 48.334 | 6.217 | 222.086 | 189.439 |
| C03 / Q | 135.958 | 7.122 | 219.521 | 187.383 |
| C03 / G | 235.792 | 4.645 | 221.236 | 192.800 |
| C04 / Q | 56.208 | 4.940 | 215.970 | 186.956 |
| C04 / G | 97.750 | 4.646 | 220.825 | 186.858 |
| C05 / Q | 26.250 | 4.834 | 215.155 | 185.888 |
| C05 / G | 26.562 | 4.257 | 225.060 | 190.950 |
| C06 / Q | 27.791 | 5.449 | 215.603 | 188.885 |
| C06 / G | 27.645 | 8.282 | 228.243 | 190.677 |
| C07 / Q | 41.750 | 4.832 | 228.229 | 189.076 |
| C07 / G | 35.791 | 4.886 | 221.232 | 188.747 |
| C08 / Q | 40.480 | 5.711 | 240.227 | 199.321 |
| C08 / G | 35.458 | 6.029 | 229.395 | 193.778 |

The method scope starts at actual fixture materialization and ends after the full source/candidate prediction audit, or at the first actual refusal. It includes source decode, each arm's feature extraction/cache, optimizer computation, quantization, represented-L2 checks, full-head checks, serialization/decode and actual accepted-candidate validation. It excludes the earlier environment/case parsing and later report encoding/publication.

The durable-harness scope starts at the actual selected Rust entry and ends after the result file and containing directory have been synced. It includes original case parsing, report serialization and durable publication. It excludes printing its own acknowledgement and returning through nextest; the complete-command scope includes those remaining steps.

Complete-command CPU is the kernel wait4 user-plus-system usage for the actual owned just/Cargo/nextest command. It is not a solver CPU estimate. Stage wall times are never added or subtracted to manufacture CPU time. Whole-command wall timing includes process/tool startup and the collector's bounded polling resolution. The host was shared, not exclusively reserved. Six technical repetitions do not justify broad performance estimates.

Only C01–C03 produced six matched accepted pairs. The table below uses medians of the six **paired G/Q ratios**, which are distinct from ratios of separate medians. A value greater than one means Q used less time in that named scope.

| Case | Accepted pairs | G/Q method wall | G/Q durable harness wall | G/Q whole-command wall | G/Q whole-command CPU |
|---|---:|---:|---:|---:|---:|
| C01 | 6 | 0.931 | 0.855 | 1.017 | 1.085 |
| C02 | 6 | 0.871 | 0.908 | 0.937 | 0.998 |
| C03 | 6 | 1.715 | 0.733 | 1.019 | 1.011 |

C03 showed a method-scope QR advantage against this untuned baseline, while its complete-command CPU ratio was 1.011 and its durable-harness ratio favored G. Startup, synchronization, scheduler and filesystem variance are materially larger than these tiny models' computation. C01 and C02 provide counterexamples to a blanket QR-is-faster statement.

The original JSON analysis preserves minimum, median and maximum for all cost scopes and every accepted pair; the readback also preserves actual per-phase distributions without re-running a model. No warmup, additional tuning case or numerical retry was added.

## Actual work and setup

The campaign completed 26748 gradient updates. There were 360 completed prepared rows across the independently charged arms, 252 actual full-source predictions and 252 actual full-candidate predictions. The actual model-port, Cell-owner and HIA-backend call counts were zero. This was a real integer Memory artifact/readout experiment, not evidence of provider adoption, production authority or a learned circuit.

The scoped release conformance command ran the three actual library targets through the repository's original just test and nextest entry. It produced 519 passed tests and nextest reported two skipped tests. All 28 original Memory/head-edit/affine controls were present and passed. The original nextest profile retained its stock retry setting; the raw log contains no actual retry. The campaign explicitly used retries zero.

The two source-declared ignored tests were:

- memory_model::head_comparison::fixed_feature_head_comparison_trial_v1 — requires the separately reviewed fixed 96-invocation experiment protocol. It was not counted as a conformance pass; it was subsequently executed once in each of the 96 explicitly selected campaign commands.
- durable_control::history_tests::bounded_single_writer_history_emits_append_update_recovery_memory_and_disk_curve — explicit bounded real-filesystem history measurement. It remained unexecuted in this campaign.

The conformance JUnit contains 519 actual test cases and does not list the ignored cases. The raw nextest summary's two skipped cases are therefore recorded separately rather than converted into passes.

The complete release build plus conformance command took 45.553108 seconds of wall time, 64.249526 seconds of user CPU and 4.354334 seconds of system CPU. This one-time setup cost is reported separately, without amortizing it across an invented production workload. It is a scoped three-crate leaf, not a successful build/test of the entire monorepo.

## Provenance, corrections and warnings

Numerical execution used source freeze SHA-256 ee0ef494301fcb00e543939c4fc315d1e33d1c1b57758424c76547ff8afc6501 at Git 118d6a25fa4e4dd7156c159ff99b8d6d9080561a. The prepared leaf copied 225 original crate files and six explicitly bound configuration inputs. The original workspace package, lint, profile and used dependency values were preserved, and leaf dependency versions/checksums were checked against the original lockfile. Only unreachable nextest package overrides were removed from the leaf projection.

The actual test executable had 4533360 bytes and SHA-256 94ad532e66770f51c37eae48ab3d28303607f864595a80c08b12fd5bca3b6e00. Its original bytes are archived. The old V1 and corrected V2 source freezes both remain available; the V2 collection amendments changed neither Rust algorithms nor the original cases. They fixed the known nextest JUnit store location and added owned-child exception/terminal accounting before execution.

One additional, read-only post-campaign receipt parser failed with AttributeError when it assumed a refused QR result's optimizer field was a dictionary. The original field was null. The complete failed stdin, 131-byte traceback, empty stdout and terminal record are preserved under raw/job-records-v1/readback-v1-failure/. The V2 reader distinguishes absent optimizer metadata without fabricating zero QR work. This was a metadata-reader correction; no numerical invocation, analysis result or original output was replaced or rerun.

Scoped just fix and just fmt both exited zero after the completed numerical campaign. Their exact 5948-byte combined delta is archived at raw/post-test-style-v1/POST_TEST_STYLE.patch, SHA-256 6fd8184414a0b8c49939d6f5939caeeb8f3bda676d7e72d9a6204c9142760f56. The changes are Rust formatting plus two equivalent nonzero-width divisibility expressions rewritten to is_multiple_of. Final source style commit: 67aebcdc8300406e83e1b92b2adf5bbe967e4d65. Tests were not rerun after fix/fmt, in accordance with AGENTS.md. The actual tested bytes and final bytes are separately bound.

The original build warnings about package IDs absent from Cargo metadata, the existing SequenceFeatureCacheV3 len_without_is_empty warning, and the three production no-op observer payload dead-code warnings remain in raw logs. They were not hidden or reclassified as tests.

## Remaining blocker and next scope

This exact-constraint compiler is useful for small, representable, explicitly bounded readout edits. It is not yet an online learner for noisy or conflicting human-agent trajectories. C05–C08 show why strict row editing alone cannot supply that role.

A separate next design will consider anchored ridge learning over actual frozen Memory features, exact bounded sufficient statistics, sample/source identity, explicit source-use authorization, deduplication and safe shard merging, followed by the same real integer artifact checks. It will keep the original 96-run evidence unchanged. Statistical removal of a contribution will not be called unlearning when the encoder or anchor itself may still depend on revoked data. Real trajectory ingress, independent outcome quality, ordinary provider adoption and circuit-level utility require their own evidence.

## Reading the evidence archive

ARCHIVE_MANIFEST_V1.json.gz lists every raw archive member's byte length and SHA-256. Packaging read every tar member back and compared its original bytes against that manifest. Absolute paths inside original receipts identify the actual execution workspace; archive names provide portable relative locations. The original target and mutated leaf build directories are not copied wholesale: the full frozen source snapshots, all six leaf inputs, actual executable, all commands, all 96 result sets and post-test deltas are preserved instead.
