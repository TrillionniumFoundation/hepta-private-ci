# Anchored online Memory head learning: finite Rust controls

## Result and exact scope

The registered Rust gate completed once with **326 passed and 1 skipped**. Its 12 new ridge controls all passed, alongside the 28 required existing Memory and affine-edit controls. The original outer collector nevertheless exited 1 because nextest indented the emitted JSON lines by exactly four spaces. Its original `accepted=false` receipt remains unchanged. A separately reviewed collector then recovered all twelve results from the original bound logs and JUnit, with **zero new build, test or model invocations**.

The actual scoped `just fix` returned 0 and changed no source. The registered `just fmt` returned 0 and changed eleven Rust files through formatting and import/module ordering. No test was rerun after either step. The complete 76,991-byte post-test patch is retained with SHA256 `a2db0630deea6354e23a5438779f353438b8d0dfa2df52c78f9e622fd58e05c6`.

This is a finite numerical component for an immutable Memory feature map. It accepts conflicting soft targets, retains exact sufficient statistics, and proposes actual integer HMCELL3 artifacts through the existing integer quality gates. The inputs in these controls are fixed synthetic literals. They are not real user observations, independent utility measurements, source-use grants, serving adoption receipts or useful-work rewards.

The complete source and original evidence are in `RAW_EVIDENCE_V1.tar.gz`; exact members, hashes and publication bindings are recorded by `FINAL_RECEIPT_V1.json` and the compressed manifests.

## Implemented behavior

For an original Q12 feature row with its bias coordinate, raw Q24 target vector, nonnegative integer weight and fixed anchor head words, the state retains checked i128 statistics:

\[
S=\lambda_{raw} I+\sum_i w_i a_i a_i^\mathsf{T},\qquad
B=\lambda_{raw} W_0+\sum_i w_i a_i y_i^\mathsf{T}.
\]

It also retains the scalar constant needed to evaluate the entire quadratic objective exactly on a quantized candidate. The anchor is included exactly once. When expressing the same optimization with normalized features, the regularization conversion is `lambda_raw = 4096² * lambda_normalized`; the raw and normalized coefficients are not interchangeable.

Every new observation uses the actual immutable Memory hidden-feature implementation. Its identity binds the original input, target, weight, source binding and feature epoch. Zero-weight observations still consume identity capacity. Removal subtracts the exact stored contribution and leaves a permanent tombstone within that state. A previously imported live shard cannot resurrect a removed identity. Disjoint merge checks the exact epoch, anchor and feature configuration and rejects partial overlap; it is not approximate duplicate suppression.

The solver uses fresh f64 Cholesky factorization and a fixed finite/residual diagnostic. It does not claim a rank-one RLS update or a rigorous floating-point forward-error certificate. The candidate is then quantized, serialized and decoded through the original Memory editor. Exact preservation, the original hard-target limits, full-head drift, both floating and quantized movement limits, and exact integer objective checks remain in force.

The optimization anchor stays fixed across proposals. The movement gate is measured relative to the supplied active artifact. A declared active generation is included in the request and receipt identity; the numerical API does not independently establish owner authority or publish that generation.

Source anchors: `codex-rs/hepta-neuron/src/memory_ridge.rs`, `memory_ridge_stats.rs`, `memory_ridge_lifecycle.rs`, `memory_ridge_solve.rs` and `memory_ridge_proposal.rs`. The original `memory_head_edit.rs` preparation/finalization path is reused.

## Actual twelve controls

| ID | Fixed control | Actual result |
| --- | --- | --- |
| C01 | Two distinct rows with the same feature and conflicting targets 4q and 8q, q=4096 | Produced and decoded a changed integer head with words (2,2). Two actual artifact predictions returned raw Q24 logits 16384 and 0. The latter exactly preserved its hard guard. |
| C02 | Zero-weight rows, retry, raw-input collision and lifetime capacity | Exact current-revision retry retained state; changing the raw input under the same identity refused even when hidden features coincide. Two zero-weight identities filled capacity. |
| C03 | Four fixed rows, two output bits, nonzero anchor, sequential versus disjoint accumulation | S, B, C and the canonical contribution set matched exactly. Merge retained one anchor, including through another merge level. |
| C04 | Imported shard retry, removal and old-shard replay | Exact initial retry was a no-op. Removal subtracted the stored contribution; replay of the original live shard refused. Tombstone capacity was retained. |
| C05 | Partial overlap, empty shard, stale revision, six epoch bindings and changed anchor | Each refusal preserved statistics, identities, imported-shard set and revision. |
| C06 | Input/target/identity/configuration bounds and soft versus hard ranges | Invalid rows/configurations refused. A zero-weight soft target at 2^38 was admitted, while the same value in the original hard replacement API remained InvalidRequest. |
| C07 | H=256, K=16, p=257, lambda=2^48, one weight-65535 row with targets 2^38 | Numeric statistics occupied exactly 596256 bytes. One actual hidden-feature extraction completed and no ridge solve was entered. H=257 and K=17 refused. |
| C08 | Changed feature map, wrong active digest, zero generation and guard binding mismatch | Each proposal refused before a ridge solve. |
| C09 | A soft fit conflicting with exact preservation, zero full-head drift budget and zero float movement | Returned IntegerResidual, DriftBudget and FloatTrustRegion respectively; state stayed unchanged. |
| C10 | Quantization crossing the movement limit and a half-word objective tie | Returned QuantizedTrustRegion and ObjectiveNotImproved. Floating feasibility did not substitute for integer feasibility. |
| C11 | A valid soft target whose solution is outside representable i16 head words | Returned QuantizationRange and retained the original state. |
| C12 | Empty/zero-weight states and explicit private fault injection | Returned NoUpdate twice. Private shape, nonpositive-pivot and checked-overflow faults refused with unchanged state. The injected faults are not public deserialization paths. |

The test files are `memory_ridge_lifecycle_tests.rs`, `memory_ridge_proposal_tests.rs` and their shared literal fixture `memory_ridge_tests.rs`. Their algorithm, literals and thresholds were frozen before the actual gate.

For C01, the original anchor objective was 1,342,177,280 raw squared-logit units, or 80q². The accepted candidate objective was 402,653,184, or 24q², consisting of data error 16q² and anchor penalty 8q². These exact values were asserted during the original Rust test. This is a training-objective result for that synthetic case, not a generalization or independent useful-work result.

C01 also supplied the candidate to a subsequent numerical proposal with declared generation 2; it returned NoUpdate. That demonstrates binding and repeat-solution behavior within this numerical API. It is not a runtime-owner adoption test. The two actual artifact predictions do not establish a canonical provider call. The bit decoder may remain unchanged for these nonnegative logits, so the logit difference is not presented as a demonstrated task-success or bit-classification gain.

## Actual call accounting

The counters are test-only hooks at the real methods. Their scope includes fixture decoding, refusals and all work performed on the control's own test thread.

| Operation class | Entered | Completed | Refused or unwound |
| --- | ---: | ---: | ---: |
| Artifact decode | 29 | 29 | 0 |
| Hidden-feature extraction | 51 | 49 | 2 |
| Cached readout | 18 | 18 | 0 |
| Full artifact prediction | 2 | 2 | 0 |
| Head-word quantization | 18 | 17 | 1 |
| Ridge solve | 12 | 10 | 2 |

These are nested operation classes: a full prediction includes feature extraction and readout. Adding the columns across classes would double-count work. The new twelve controls do not invoke the Memory model-port owner, a production provider, HIA backend, or a live distributed transport. Other existing regression tests within the same gate have their own broader runtime scopes.

The bound original command consumed 23.940716875 seconds of elapsed wall time, 40.644034 seconds of user CPU and 2.959104 seconds of system CPU, totaling 43.603138 seconds. Those are kernel wait4 measurements for the entire owned build/test command, including compilation and all 326 tests. Its maximum-RSS field is retained as the raw host value 1397604352, without normalization or subtraction.

C01's one recorded proposal reports 23,000 ns total wall time with test instrumentation active; its factorization, solve, diagnostic, guard, finalization and objective fields are preserved verbatim in the analysis. This single small control is not a performance benchmark. Phase wall durations are not summed into CPU, and no training speed ratio is inferred.

The 596256-byte figure in C07 describes the S/B/C numeric payload only. It excludes identity records, stored original inputs, targets, feature rows, temporary arrays, allocator overhead and process memory. Only one maximum-shape observation was executed; neither 4096 such observations nor a maximum-shape solve was executed.

## Source, execution and retained failures

The tested source head is `172440677563ab701d5d05192323e813c3230f2f`. The initial source freeze binds 234 complete crate files and 25 other files, together 259 exact worktree/Git/snapshot objects, plus six leaf configuration mappings. The independent root readback verified all 259 and all six mappings before execution.

The three-crate leaf retains the registered locked 27-package dependency closure. The actual gate targeted `codex-hepta-neuron --lib`; it did not rerun the old 96-trial comparison. The final formatted Rust source head is `707805e9e360666d475f3000e69b3a9fd56a4567`. The two mechanical formatting commits changed 456 and 549 lines, and the complete tested/final tree difference is retained.

| Item | Original identity or result |
| --- | --- |
| Prepare durable job | `1a2bc7aede1-49c7-7cd9`, exit 0 |
| Gate durable job | `1a2bc7bbda4-49c7-7d01`, outer exit 1 due to collector; actual just child exit 0 |
| Original stderr | 137432 bytes, SHA256 `5170b9007b2fc3c24d864d9da3143808a5f1a52682d007fe1dcd349adf61f0ee` |
| Original JUnit | 64970 bytes, SHA256 `2db54899a1701db093fa09373d17e1aaa0a3b2402ba638d3d7b628447dcef812` |
| Actual test executable | 4721392 bytes, SHA256 `68abef978f0a8f1ed9c29a05112ddba78626bbce872141101eddb80efaf6bc17` |
| Read-only recovery job | `1a2bc7ffd6f-49c7-7db4`, exit 0, no new build/test/model calls |
| Scoped fix job | `1a2bc803347-49c7-7dc4`, exit 0, zero source changes |
| Formatting job | `1a2bc80ef02-49c7-7dea`, exit 0, eleven source files formatted |

JUnit contains 326 passed entries and zero skipped entries. Nextest's own summary reports one additional skipped test, `memory_model::head_comparison::fixed_feature_head_comparison_trial_v1`, whose original source attribute says it requires the separately reviewed fixed 96-invocation experiment protocol. Its absence from JUnit does not turn it into a pass. There were no observed retry lines in the original nextest log.

The evidence retains the earlier metadata-freeze FileNotFound caused by sparse checkout, the exact Git-blob materialization that resolved it before execution, the original four-space collector failure, and both versions of the recovery metadata. The first recovery manifest had an incorrect qualified name for the ignored test; V2 corrected that name from the real module declaration before the recovery ran. No algorithm, sample, threshold or model result was changed for these collection corrections.

Eight original Cargo metadata warnings are retained. No dependencies were updated, no Rust process was killed, no production service was opened, and no old experiment was replayed.

## Remaining integration boundary

The implemented state is an in-process numerical state with bounded permanent identity tracking and private exact statistics. It does not provide a durable distributed owner or a network shard protocol. The stated source and feature digests are content bindings; they are not evidence that an external source-use authority granted Replay or training.

A real ingress must still obtain the actual owner-produced source-use receipt, construct a defensible target projection from authorized observations, retain identity across crashes and epochs, and enforce current authority at real use. A serving owner must independently fence and adopt the candidate, and an independent observer must measure its task utility. Those obligations are not satisfied by the synthetic labels, a request's generation field, a lower regularized objective or the existence of an artifact file.

Removal establishes exact subtraction only for the stored contribution under this fixed anchor and feature map. If the anchor or encoder itself depended on a subsequently revoked sample, subtracting this row does not unlearn that dependency. A new feature map cannot generally reconstruct its needed cross-statistics from the old S/B/C alone.

This work closes the finite fixed-feature noisy-target and exact-merge numerical component. It does not establish replacement of whole-network backpropagation, optimal-optimizer speed, unrestricted online training, decentralized consensus, or a new foundation model.
