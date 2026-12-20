# 固定主线的完整 Cargo 清单与 Hepta 模块边界

固定主线：`9b849ab60cb26677831b3fcac409317093e9585e`。本项是清单和依赖声明审计；没有据此声称已编译、启用 feature 或观察运行时调用。

完整 Git 树的 **239 份 Cargo.toml** 均已读取并成功解析。其中 237 份声明 package，共 233 个不同 package 名。codex-rs workspace 显式声明 190 个 members；没有执行 Cargo metadata 的依赖解析，因此不将它当作构建通过。

按 package 名前缀计有 70 份 Hepta 命名 manifest，这个数字包含应用、扩展、研究、qualification 和旧执行快照。此前的49专指 `codex-rs/hepta-*/Cargo.toml` 的直接子目录，不能说整个仓库只有49个Hepta相关crate。

## 对架构判断的含义

- 49个直接目录的普通 dependencies 中共有157项 Hepta 依赖声明；这包含 workspace/optional 声明，不是157条实际调用。
- 最常被这些manifest引用的是 hepta-types（37）、hepta-contracts（19）与 hepta-paths（10）。共同合同的改动影响范围较大；应先固定 ABI 与兼容性，再逐算子接入。
- Agentd直接声明29个Hepta依赖，intelligence为14个；neuron为2个。依赖存在只表示可以链接，前述真实caller仍需源码与执行证据。
- memory/prompt/governance扩展不在49个直接目录内，不能遗漏；界面与浏览器应用也属于系统交付边界。
- 同名manifest出现在实验或构建快照不自动说明它是可删除冗余，本次未删除任何快照。

## Hepta 命名 package 的全部路径

| package | manifest 路径 |
|---|---|
| hepta-servo-worker | `apps/hepta-browser/servo-worker/Cargo.toml` |
| hepta-control-core | `apps/hepta-control-ui/rust/core/Cargo.toml` |
| hepta-control-web | `apps/hepta-control-ui/rust/web/Cargo.toml` |
| codex-hepta-governance | `codex-rs/ext/hepta-governance/Cargo.toml` |
| codex-hepta-memory-extension | `codex-rs/ext/hepta-memory/Cargo.toml` |
| codex-hepta-prompt-extension | `codex-rs/ext/hepta-prompt/Cargo.toml` |
| codex-hepta-agent-protocol | `codex-rs/hepta-agent-protocol/Cargo.toml` |
| codex-hepta-agentd | `codex-rs/hepta-agentd/Cargo.toml` |
| codex-hepta-authbus-p1-3-qualification | `codex-rs/hepta-authbus-p1-3-qualification/Cargo.toml` |
| codex-hepta-authbus | `codex-rs/hepta-authbus/Cargo.toml` |
| codex-hepta-automation | `codex-rs/hepta-automation/Cargo.toml` |
| codex-hepta-bao-adapter | `codex-rs/hepta-bao-adapter/Cargo.toml` |
| codex-hepta-bellman-operator | `codex-rs/hepta-bellman-operator/Cargo.toml` |
| codex-hepta-codex-adapter | `codex-rs/hepta-codex-adapter/Cargo.toml` |
| codex-hepta-cognitive-read | `codex-rs/hepta-cognitive-read/Cargo.toml` |
| codex-hepta-cognitive-store | `codex-rs/hepta-cognitive-store/Cargo.toml` |
| codex-hepta-cognitive-types | `codex-rs/hepta-cognitive-types/Cargo.toml` |
| hepta-cognitive-types-fuzz | `codex-rs/hepta-cognitive-types/fuzz/Cargo.toml` |
| codex-hepta-compact-engine | `codex-rs/hepta-compact-engine/Cargo.toml` |
| codex-hepta-compiled-use | `codex-rs/hepta-compiled-use/Cargo.toml` |
| codex-hepta-context-compiler | `codex-rs/hepta-context-compiler/Cargo.toml` |
| codex-hepta-contracts | `codex-rs/hepta-contracts/Cargo.toml` |
| codex-hepta-control-plane | `codex-rs/hepta-control-plane/Cargo.toml` |
| codex-hepta-evidence | `codex-rs/hepta-evidence/Cargo.toml` |
| codex-hepta-fleet | `codex-rs/hepta-fleet/Cargo.toml` |
| codex-hepta-infer-core | `codex-rs/hepta-infer-core/Cargo.toml` |
| codex-hepta-infer-worker-host | `codex-rs/hepta-infer-worker-host/Cargo.toml` |
| codex-hepta-inferd | `codex-rs/hepta-inferd/Cargo.toml` |
| codex-hepta-intelligence-eval | `codex-rs/hepta-intelligence-eval/Cargo.toml` |
| codex-hepta-intelligence | `codex-rs/hepta-intelligence/Cargo.toml` |
| codex-hepta-intuition | `codex-rs/hepta-intuition/Cargo.toml` |
| codex-hepta-intuition-fuzz | `codex-rs/hepta-intuition/fuzz/Cargo.toml` |
| codex-hepta-kg | `codex-rs/hepta-kg/Cargo.toml` |
| codex-hepta-learning-artifacts | `codex-rs/hepta-learning-artifacts/Cargo.toml` |
| codex-hepta-learning-ledger | `codex-rs/hepta-learning-ledger/Cargo.toml` |
| codex-hepta-matrix-protocol | `codex-rs/hepta-matrix-protocol/Cargo.toml` |
| codex-hepta-matrix-sdk | `codex-rs/hepta-matrix-sdk/Cargo.toml` |
| codex-hepta-matrix-store | `codex-rs/hepta-matrix-store/Cargo.toml` |
| codex-hepta-matrixd | `codex-rs/hepta-matrixd/Cargo.toml` |
| codex-hepta-memory-federation | `codex-rs/hepta-memory-federation/Cargo.toml` |
| codex-hepta-memory-retrieval | `codex-rs/hepta-memory-retrieval/Cargo.toml` |
| codex-hepta-memory | `codex-rs/hepta-memory/Cargo.toml` |
| codex-hepta-native-gateway | `codex-rs/hepta-native-gateway/Cargo.toml` |
| codex-hepta-ndu | `codex-rs/hepta-ndu/Cargo.toml` |
| codex-hepta-neuron | `codex-rs/hepta-neuron/Cargo.toml` |
| codex-hepta-objective | `codex-rs/hepta-objective/Cargo.toml` |
| codex-hepta-operations | `codex-rs/hepta-operations/Cargo.toml` |
| codex-hepta-operator-acceptance | `codex-rs/hepta-operator-acceptance/Cargo.toml` |
| codex-hepta-paths | `codex-rs/hepta-paths/Cargo.toml` |
| codex-hepta-plasticity | `codex-rs/hepta-plasticity/Cargo.toml` |
| codex-hepta-prompt-optimizer | `codex-rs/hepta-prompt-optimizer/Cargo.toml` |
| codex-hepta-prompt-registry | `codex-rs/hepta-prompt-registry/Cargo.toml` |
| codex-hepta-runtime | `codex-rs/hepta-runtime/Cargo.toml` |
| codex-hepta-shadow-qualification | `codex-rs/hepta-shadow-qualification/Cargo.toml` |
| codex-hepta-supervisor | `codex-rs/hepta-supervisor/Cargo.toml` |
| codex-hepta-types | `codex-rs/hepta-types/Cargo.toml` |
| codex-hepta-wire | `codex-rs/hepta-wire/Cargo.toml` |
| hepta-wire-fuzz | `codex-rs/hepta-wire/fuzz/Cargo.toml` |
| hepta-pen-phase-reader | `qualification/hcsn_boundary_telemetry_20261201/pen_phase_reader/Cargo.toml` |
| hepta-hnmf-adversarial-reference | `qualification/hnmf-adversarial-reference/Cargo.toml` |
| hepta-hnmf-contract-reference | `qualification/hnmf-contract-reference/Cargo.toml` |
| hepta-hnmf-reference | `qualification/hnmf-reference/Cargo.toml` |
| hepta-pen-phase-reader | `qualification/wsp_hcsn_phase_repair_20261201/Cargo.toml` |
| hepta-homogeneous-belief-circuit-public | `qualification/wsp_homogeneous_belief_circuit_20261201/Cargo.toml` |
| hepta-homogeneous-roundoff-public | `qualification/wsp_homogeneous_roundoff_20261201/Cargo.toml` |
| hepta-renewal-dyadic-endpoint-reserve-research | `qualification/wsp_native_dyadic_endpoint_reserve_20261201/Cargo.toml` |
| hepta-rrsnn-native-research | `research/rrsnn_v4/hepta/Cargo.toml` |
| hepta-runtime | `tools/hcsn/wsp_native_value_20261105/native_certificate/evidence/qualification/native-certificate-attempt-1/source_snapshot/Cargo.toml` |
| hepta-runtime | `tools/hcsn/wsp_native_value_20261105/native_certificate/evidence/qualification/native-certificate-build-attempt-1/source-1/Cargo.toml` |
| hepta-runtime | `tools/hcsn/wsp_native_value_20261105/native_certificate/evidence/qualification/native-certificate-build-attempt-1/source-2/Cargo.toml` |

## 数据与核验

`ALL_CARGO_MANIFEST_INVENTORY.json`保留全部239份manifest的Git blob、SHA-256、package、普通/开发/构建依赖、target依赖与feature声明；对应原文按仓库相对路径保留。`MANIFEST_INVENTORY.json`是49个直接目录的单独视图。

这里的摘要计算只用于文件身份和复查。目录名、manifest与实际生产行为分别记录，不由文件数量推导完成度。
