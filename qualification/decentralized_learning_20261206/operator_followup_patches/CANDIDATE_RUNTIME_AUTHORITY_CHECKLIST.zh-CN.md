# CellHead candidate → current runtime：只读接线与 authority 清单

## 范围与结论

本轮只读审计基于共同源 `780177fcc42ea65f4410d14116d9c342ab3dc871` / tree `ddf853e51f8ec459b81dc8c7804b140f361fc3da`，以及独立 Mac predictor checkout 的 9 个已封存改动。所引 Artifact/Agentd/Neuron 文件不在这 9 项中，仍是该基线字节。检索范围为共同源 `codex-rs/hepta-*/**/*.rs`；这不能证明仓库之外没有部署实现。没有执行新模型、训练、测试、签发或运行时切换。

已经闭合的窄边界是：历史候选的严格字节解码、固定 profile/ordered action 语义、真实 FrozenCellActionHead 数值调用及只读成本回执。它不包含当前 Memory 使用授权复验、Artifact CURRENT 服务、正式选择或生产路由变更。数值预测通过不能补出这些能力。

| 层 | 已有真实 API / 位置 | 当前状态和最小剩余输入 |
|---|---|---|
| 1. CellHead 数值解释 | `hepta-neuron/src/cell_action_head.rs::{FrozenCellActionHeadV1, CellActionHeadPortV1}`；`cell_activation_identity.rs::from_activation_identity_bytes`；新增 `operator_candidate_prediction.rs` | 已限定验证：实际 1 个 CLI integration、6 个历史合成输入/独立整数 oracle，一次 encoder/head per row；DENY_ALL、adopt=false、provider=0。未说这些是前瞻 holdout 或真实用户收益。 |
| 2. 当前源使用权限 | `hepta-agentd/src/cell_head_memory_source.rs::with_cell_head_memory_replay_v1` 和 `cognitive_current_cut_host.rs::with_replay` | 训练编排已有真实同用户 Memory/lease/current-cut 路径。新 predictor 明示没有重开这些 owners，因此不报告 current-source permission。生产 consumer 需针对原 target/rows/exact SharedExperienceUse 在实际使用时复验，保留内层结果和 source_postcheck。 |
| 3. Dense CellHead → Artifact publication | `LearningArtifactOwnerService::{open,publish}`；`LearningArtifactPublishRequestV1`；`WithdrawalBoundArtifactAdmissionV3` | 通用 durable owner 已有。当前 operator 没有 Dense CellHead 的 publication adapter；`shared_terminal_cell.rs` 是 `TabularOperatorArtifactV1` 专用，不能把 CellHead JSON 改标签塞进它。需按真实训练 lineage、payload bytes、profile 和 source uses 构造相应 manifest/admission，再交原 owner。 |
| 4. owner 正式初始化与恢复 | `owner_service.rs:39–46` config；`owner_host.rs::{open_with_required_current_head,begin_publication,ensure_payload_durable,ensure_registry_durable,ensure_witness_durable,acknowledge}` | 需独立保存的实际 trust、signed writer lease、storage binding、withdrawal frontier、signed current head。冷开不能以疑似回滚目录内的头自证 current。新的单用户 operator 可初始化自身作用域和真实 key，但必须明确同一 controller；多个 key 不证明跨用户/独立第三方。 |
| 5. 已发布 payload 的 current-use consumer | `pinned.rs::{VerifiedCurrentRegistryViewV1, RevalidatingCandidate::with_current_result}`；`owner_service.rs::current_registry_view` | 可直接复用，且失败会永久关闭 cached consumer。每次使用取得真实 CURRENT；该函数只提供短只读 callback，没有全局 lock，实际 effect/cutover 边界仍需宿主序列化。不能复用旧 verified view 绕过更新/撤销。 |
| 6. Artifact selection | `selection.rs::{ArtifactSelectionVerifierV1::verify,record_verified_selection,load_selected_candidate}` | 有可执行验证器，要求 owner trust 一致、真实当前 head/witness、manifest exact match、有效期/epoch/revocation、签名及角色/key 分离。验证产物仍是 DENY_ALL，record 只写 Selected，不激活。当前查到调用主要在 qualification/test；没有在 operator 自动接入。自建 selector key 不产生独立质量证据。 |
| 7. 同 Cell 参数版本 owner | `cell_parameter_bundle_owner.rs::CellParameterBundleOwnerV1::{publish,current,rollback_to_old_bundle}` | 它是内存 `Vec/BTreeMap` 的 immutable CAS owner，receipt DENY_ALL。按 API 名称不能宣称 durable install 或活跃消费者已改用。当前需单独定义/实现真正宿主 current-generation 切换、持久恢复和撤销观察；若只是同 Cell head 更新，不应无理由强行当 Cell Split。 |
| 8. 结构性 child / route 切换 | `cell_split_owner.rs::{CellSplitPlanV1, CellSplitExecutionPortsV1, CellSplitExecutionOwnerV1::drive}` | 现成 orchestration seam 有 7 步：ArtifactCas→StateMigration→ShadowChild→IndependentSelection→FinalUseReady→SupervisorFence→CnsRouteCutover。检索仅找到 `MockOwners` 与 `MockRecoveryObserver` 实现；没有生产 ports。必须真正连接 Artifact/CNS/Supervisor/evaluator/issuer，不得填回执假装所有步骤执行。 |
| 9. 切换的选择和效力权限 | `cell_split_owner.rs:128–154,217–286,546–650` | 原 plan 绑定 objective/no-change baseline/dataset/future-window/lineage/FinalUse。Missing 独立 selection 或 grant 时 `drive` 返回 Unapproved，不代签；pending 前先保留独立 anchor，未知不能当 Missing 重发。切换必须在实际 CNS CAS 边界重验同一 selection 并消费真实 FinalUse，而非看到签名文件就算安装。 |
| 10. 跨用户 utility / Chain PoUW | 上述各 receipt 的 DENY_ALL 与当前单用户 profile | 未闭合。相同 controller 的 source、issuer、clock、Artifact owner 可以构成诚实本地自训练工程链，但不推出独立 usefulness、Sybil 抵抗、跨用户采用或 Chain reward。原 13 个 HOLD 不因本轮接口存在而改变。 |

## 可以直接实施的下一层，按依赖顺序

1. 先做 Dense CellHead 专用的 **publication + per-use current revalidation** 小层，接受真实训练 candidate/源凭据和已初始化 Artifact owner，复用原 `publish`、`VerifiedCurrentRegistryViewV1`、`RevalidatingCandidate`。它不自行生成 evaluator/selector 或生产效力。既有 Tabular adapter 可以提供流程参考，不能复用其不兼容的 artifact 类型。
2. 再把该受当前 owner 保护的只读 consumer 接到明确的 shadow runtime 槽，使用原固定 profile/ordered candidates，保存实际 generation/artifact/current-view 对应关系。先后状态应是“已发布、可受控读取、shadow 中实际消费”；每一项分别给证据。当前 predictor 仍保持显式历史数值模式，不能悄悄改成重新授予源权限。
3. 同 Cell production replacement 需一个明确的宿主 cutover contract：原 generation、candidate hash、独立选择/既定 operator rollout policy、current source/artifact 状态、FinalUse 与原效力边界、durable Pending→真实 CAS→readback。存在多个候选和 revoked/source failure 时默认停用或保持原版本，不能静默回退为另一模型。
4. 只有任务确实涉及拆分成 child 或改变 CNS route，才适用现有 CellSplit 的 7 个真实 owner ports。当前只有 tests 实现，不能把一份新 port/schema 清单当闭合；先选一个可接真实 owner 的步骤，保留准确 Pending/Unknown 原 identity。

第 1、2 项可在同用户私有作用域独立实现和验证，不需要先宣称多用户 independent evaluator。第 3、4 项的 production 权限与外部证明是另一层，不应由本地数值预测或新的随机 key 自动升级。

## 精确源码证据

- 基线固定链接前缀：`https://github.com/TrillionniumFoundation/hepta-private-ci/blob/780177fcc42ea65f4410d14116d9c342ab3dc871/codex-rs/`。
- `hepta-learning-artifacts/src/owner_service.rs:39–56,100–147`：必需 config 和真实 publish request；CURRENT/withdrawal 的 owner 数据不能由候选普通 JSON 替代。
- `hepta-learning-artifacts/src/selection.rs:173–253,260–346`：trust、角色、key、签名与当前头验证；`350–396` 明确 record 不激活、load 仍受每次 current 保护。
- `hepta-learning-artifacts/src/pinned.rs:137–185,199–285`：private verified view；每次只读消费及失败永久关闭；注释明确无全局 lock。
- `hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs:21–43,78–137`：in-memory storage 与 DENY_ALL receipt，不能等同 durable runtime install。
- `hepta-agentd/src/shared_terminal_cell.rs:9–35,261–429`：现成 publication/load/predict 是 Tabular family，且原 Memory/ledger revalidation 仍独立。
- `hepta-agentd/src/cell_split_owner.rs:128–154,165–186,217–308,546–650`：选择绑定、7 步真实 ports、外部 anchor、Unknown/reconcile 与实际 cutover 顺序。
- 全部 Rust 检索 `CellSplitExecutionPortsV1 for` / `CellSplitRecoveryObserverV1 for` 仅命中 `hepta-agentd/src/cell_split_owner_tests.rs` 的 `MockOwners` / `MockRecoveryObserver`。该结果只覆盖本次固定源，不证明其它仓库/部署不存在实现。

本清单是静态代码审计。除先前已封存的 predictor qualification 外，本次没有执行任何测试、训练、模型调用或新的 owner 初始化。
