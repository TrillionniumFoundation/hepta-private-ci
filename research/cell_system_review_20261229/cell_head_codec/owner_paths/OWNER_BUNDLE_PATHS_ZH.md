# 材料化之后接入既有 owner 的路径审阅

本短审阅仅阅读源码，不执行或修改 owner。核心文件固定于 `020b9a30f3dc038aefcd845c997dde8fd1054387`，完整 Rust 符号搜索固定于 `e3a50300889b060d951a11b6919aeb951e90e157`；逐文件 blob、完整/局部审读范围及搜索命令记录于 `OWNER_BUNDLE_AUDIT.json`。材料化随后发布在 `db82b5af77c018c494a44560387b2a820bea6e40`，其完成不代表以下采用链已经完成。

## 可以复用的真实边界

| 边界 | 实际实现与限制 |
| --- | --- |
| `hepta-learning-artifacts/src/owner_host.rs` | `LearningArtifactOwnerHost` 已有真实 File/目录持久化、writer fence、当前 lease 验证、不可变 payload、registry、signed witness/current head、checkpoint 和恢复。应复用 `begin_publication` → `stage_compatibility_registration` → `ensure_payload_durable` → `ensure_registry_durable` → `ensure_witness_durable` → `acknowledge`，不另建账本。原始 head bytes 本身不能代替受验证 manifest、withdrawal、writer lease 和 current-head 输入。 |
| `hepta-learning-artifacts/src/selection.rs` | `ArtifactSelectionVerifierV1::verify` 绑定实际 CURRENT registry/manifest，检查独立 selector 与来源、时效和签名。`record_verified_selection` 记录 Selected，明确不激活；`load_selected_candidate` 仍要求每次使用的新鲜认证 CURRENT view。不能把候选构造者改名为 selector。 |
| `hepta-learning-artifacts/src/cell_bundle.rs` | `CellCompatibilityBundleV1` 绑定 base、adapters、heads、composition、encoder、tokenizer、normalizer、calibration、numeric/output/state schema 和 state semantics。`prepare_cell_bundle_cutover_v1` 只封装计划，`validate_cell_bundle_readback_v1` 只核对已认证回执；均不执行 state-owner 采用。 |
| `hepta-learning-artifacts/src/learning_iteration*.rs` | 现成协调合同覆盖 Experience → Dataset → Training → Evaluation → Proposal → Selection → NextUse；候选须绑定下一代、原 bundle、实际 dataset、预先冻结的 evaluation profile 和真实预算计数。NextUse 必须是另一 run 的 committed step 和 cutover receipt。它是无权限的观察协调器，不能自行生成这些事实。 |
| `hepta-neuron/src/cell_update.rs` | `propose_cell_update` 已检查真实 owner scope、definition、frontier、writer epoch、bundle、相邻代际、mask 和预算；返回仍是提案，不改变 live weights。新 head materializer 可以作为将来 learner 的内部数值步骤，不能据此填造 `executed_steps`、dataset、credit profile 或 authority。 |

这些主张对应以下固定源码：[持久 artifact owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-learning-artifacts/src/owner_host.rs)、[selection](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-learning-artifacts/src/selection.rs)、[compatibility/cutover](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs)、[iteration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)、[update proposal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-neuron/src/cell_update.rs)。

## 不能混为一谈的两组合同

`CellParameterBundleOwnerV1` 是另一套 composition/CAS 记录，实际字段为 `Vec`、`BTreeMap`，回执保持 DENY_ALL，没有本身的持久化 File。全 `codex-rs` 中对应类型的 58 行符号命中只落在该模块、其测试和 lib 导出。它可以提供参考合同，不能被当成已经连接生产的持久采用 owner。[固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs)

同样，`learning_iteration.rs` 的注释提及 Agentd 的 opt-in owner，但本轮对 Agentd 的 `LearningIterationCoordinatorV1`、`LearningIterationObservationV1`、`LearningIterationOwnersV1` 精确符号搜索均无命中；对 Agentd/runtime/operator-acceptance 的 compatibility-bundle/cutover 类型搜索也无命中。cutover 相关 42 行命中位于 artifacts 合同、tests、iteration 和 lib。这些是明确搜索覆盖，不是对任意命名实现的全仓不存在证明；也不能据注释宣称调用链已经接通。

## generation 与状态采用的实际限制

`CellHeadV1::evaluate` 要求 `head.generation == SharedFeatureBatchV1.generation`。`CellCircuitRoutePolicyV1::build` 更早要求 router 和所有分支的 encoder、generation、input width 相容。因此只把一个 head 从 g 升为 g+1，不能与旧 router/分支混成原共享批次；材料化回归确实保留了旧 batch 的拒绝。[路由源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)

这不是整个框架所有 Cell 共用一个全局代际的证明。通用 `CellPopulationRunV1<K>` 接受逐 Cell 完整定义表和 version vector，`open_with_kernel` 本身没有强制所有 Cell generation 相等。它保留原 journal 的完整定义表；恢复不能把另一套定义表当成原 run。直接 affine head 路径与其驱动 `drive_q24/prediction_q24` 的 generic kernel/NeuronRuntime 路径也不是同一个输出合同。[population 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3a50300889b060d951a11b6919aeb951e90e157/codex-rs/hepta-neuron/src/cell_population.rs)

现有 cutover 的 `Preserve` 要求 **全部 components 相等**。只要 heads digest 改变，shape 相同也不能使用 Preserve；必须由真实 owner 选择 Reset，或提供变换、前后 checkpoint 和 qualification 的 Migrate。不能把 `reset_at_frontier` 或新文件冒称模型采用。[cutover 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs)

`NeuronRuntimeConfigV1` 还绑定 model manifest、encoder/head/weights、tokenizer/preprocessor/quantization、runtime/device、normalization、native config、维度、同代际 calibration 和实测 resource envelope。新 head 的 shape 不能生成这些真实材料。`NeuronRuntimeBindingV2` 把这组配置绑定到新 native 身份和独立持久记录，明确不升级旧 V1 journal，也不授予模型调用权限。[配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-neuron/src/runtime_types.rs)、[V2 binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/codex-rs/hepta-neuron/src/runtime_binding.rs)

## 下一最小闭合点

已确定且无需代决 owner 权限的缺口是：为现有 head canonical bytes 增加有界、严格、绑定外部预期摘要的 decoder，并把实际材料化 bytes 解码后交给原 evaluate。该 codec 不创建新的 artifact schema、不代替 publication 或 selector，也不选择状态迁移。

后续真正采用仍需提供实际冻结的完整 successor bundle、共享 encoder/head roster、校准与 runtime 配置、真实 dataset/训练/独立评价材料、已有 writer/selection 授权，以及原 state owner 的 checkpoint 和 Reset/Migrate 输入。接入点应是已有持久 artifact host 加既有 state-owner 执行/回执，再由原 iteration 合同观察另一个 run 的真实 NextUse；本轮未得到这些权威上游，未伪造它们。
