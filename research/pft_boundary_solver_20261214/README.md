# PFT boundary solving and Hepta Cell integration

Research and native implementation work dated 2026-12-14.

Start with the [Chinese research report](REPORT.zh-CN.md). It records repository scope, the distinction between training-state boundary data and model input/output, new code and proofs, real execution results, and remaining full-model goals.

## 2026-12-17 continuation

The [current audit](continuation_20261217/AUDIT.zh-CN.md) and [inverse-field derivation](continuation_20261217/INVERSE_FIELD_DERIVATION.zh-CN.md) continue the original research line. New work covers complete finite-profile exact PSD admission, automatic witnesses, original-objective native integration and exact real-row and n=1/n=2 bounded-integer Gram/RHS realizability, quantified endpoint ambiguity, and measured witness communication costs. Native, numerical, task-quality and adoption evidence retain separate scopes. See the continuation directory for current receipts; historical records below keep their original identities.

## Native additions

- [Moment-to-head ridge compiler](../../codex-rs/hepta-neuron/src/head_ridge.rs): exact global Q24 moments, one bound prior, an immutable existing `CellHeadV1`, and an exact integer residual-based parameter error bound. [Derivation](NATIVE_SOLVER.zh-CN.md).
- [Explicit input-box analysis](../../codex-rs/hepta-neuron/src/cell_head_box.rs): owner-bound feature-domain declaration and exact native output extrema for every action, value, and uncertainty row. [Derivation and execution](NATIVE_INPUT_BOX.zh-CN.md).
- [Rust execution evidence](validation/rust/README.zh-CN.md) and [box execution evidence](validation/box/VALIDATION.json), obtained through HeptaRuntime on ROG Linux.
- [Actual peer-to-native conformance](peer_native_compile/PROTOCOL.zh-CN.md): the real peer moments, a separately reconstructed synthetic row witness, the existing Rust solver and actual head consumer. [Original native output](validation/native_peer/attempt2/extracted/conformance-results/results.json).
- [Statistics-only native ingress](stats_only_import/API.zh-CN.md): a separate checked symmetric diagonally dominant quadratic type, exact shard merging and the shared ridge compiler. [Proof](stats_only_import/theory/THEORY.zh-CN.md), [actual native execution](validation/native_sdd/VALIDATION.json) and [independent 36-check readback](stats_only_import/independent_native_readback/REVIEW.zh-CN.md).
- [Bounded integer congruence ingress](congruence_import/README.zh-CN.md): accepts additional singular or positive non-SDD Gram matrices using an exact change-of-basis PSD check, while solving the unchanged original objective. Actual ROG source `a06881f` passed all 338 crate tests; [original execution](validation/native_congruence/README.zh-CN.md) and [independent actual readback](congruence_import/independent_actual_review/ACTUAL_NATIVE_REVIEW.zh-CN.md) retain pre/post-format source identities.

## Mathematical and cloud evidence

- [Affine coordinate transport](affine_transport/AFFINE_THEORY.zh-CN.md), exact reference implementation, independent raw-row oracle, and original counterexamples.
- [Non-conservative reward/JVP uniformization](reward_uniformization/README.zh-CN.md), single-step and global substep proofs, fixed source manifests, and retained developmental failures.
- [Outward interval reference](interval_oracle/THEORY.zh-CN.md), exact rational exponential/tail bounds and machine-output error enclosure under explicit binary64 semantics.
- [Collected Colab interval run](validation/cloud_interval/CURRENT_STATE.zh-CN.md) and [independent exact readback](interval_oracle/cloud_readback_review.json), preserving the original expired request separately from the successful fallback.
- [Coupled-state reachability](CONTROL_REACHABILITY.zh-CN.md) with a [six-problem exact qualification](reachability/PROTOCOL.zh-CN.md).
- [Coefficient-to-boundary perturbation bounds](reachability_perturbation/THEORY.zh-CN.md), exact four-problem qualification and [independent full source review](reachability_perturbation/ROOT_REVIEW.zh-CN.md).
- [Collected Colab affine/reward run](validation/cloud_affine_reward/README.zh-CN.md), raw archive, deployment/collection observations, and independent source/result reviews.
- [Collected Colab reachability run](validation/cloud_reachability/ARTIFACT_VERIFICATION.json) and [independent source/result review](reachability/CLOUD_REVIEW.json).
- [Physical ROG/Colab peer round](peer_round/PROTOCOL.zh-CN.md), [actual-packet raw-row oracle](peer_round/actual_oracle/results.actual.json), and [final replica verification](peer_round/PEER_FINAL_ROG_AUDIT.json).
- [Observed peer orchestration spans](validation/peer_round/CONTROL_SPANS.json), separating scientific core time, control time, recorded payloads and unmeasured WAN traffic.
- [Lossless allocated-ID transport](allocated_id_codec/README.zh-CN.md), applied to the two actual returned packets under an independently pinned common allocation.
- [Repository inventory](audit/repository_snapshot.json), [expanded discovery scope](audit/expanded_discovery.json), [runtime/HIA audit](audit/RUNTIME_HIA_AUDIT.zh-CN.md), and [decentralization audit](audit/DECENTRALIZATION_AUDIT.zh-CN.md).

## Reproduce selected checks

Use a fresh output path so a historical result is not overwritten. The mathematical Python work does not require a model checkpoint.

```bash
python3 research/pft_boundary_solver_20261214/affine_transport/qualify_affine_transport.py --output /tmp/pft-affine-new.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/pft_boundary_solver_20261214/reward_uniformization/validate.py --output /tmp/pft-reward-new.json
python3 research/pft_boundary_solver_20261214/reachability/qualify_reachability.py /tmp/pft-reachability-new.json
```

Reward qualification requires NumPy, SciPy and mpmath; its exact environment and original results are retained. The affine and reachability qualifiers use the standard library. Run native checks through the repository's `just test` entry and pinned Rust toolchain, as specified by `AGENTS.md`.

The code generates candidates, numerical bounds and research evidence. Full nonlinear parameter recovery, held-out model quality, complete distributed training cost and live adoption remain separate, explicitly tracked goals.

- [非二次参数边界控制：精确模型、首次结果与独立读回](finite_boundary_control/README.zh-CN.md)。

- [近似反向势到完整路径和原控制目标的误差界](approximate_boundary_control/README.zh-CN.md)，含五个首次解析案例、刷新和快照反例。
- [指定 owner 数据的统计恒等式抽查](moment_identity_audit/README.zh-CN.md)，含独立随机挑战、固定点位宽证明、实际正负控制与独立读回。

- [低宽度终端因子图求解与联合终点分解](factor_graph_control/README.zh-CN.md)，三个固定模型、精确 cavity/控制边/端点核验和显式消息成本。
- [新原生 ELF 的 ROG 资格与 Kaggle 原状态](validation/native_sdd_compact/README.zh-CN.md)，保留严格元数据检查失败、旧输入权限拒绝和新提交未知，不声称云端通过。
