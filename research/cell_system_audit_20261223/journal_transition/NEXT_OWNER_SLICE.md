# 下一切口：一个真实 Agentd neural slot 的持久 owner

**范围：先把一个已选定 source/profile 的 SequenceReader cell 接入真实 ObjectiveStart 和后续评分；随后以独立 V2 journal 加入一个持久 MEM pair 核。不要先扩七种 enum。** 审查基线为 `e55140041978c97454b0ba0d66f7b6b833e97850` 加本轮 journal 校验补丁；下文新增类型和接线均是待实现计划。本次只读，没有运行测试。

## 真实调用链与断点

源码位置均相对 `codex-rs/`：`hepta-agentd/src/objective_runtime.rs:359` → `state.rs:654` 的 `start_canonical_intelligence` → `intelligence_product_runner.rs:92` / `:164` → `prepare_intelligence_run` → `intelligence_product.rs:413` 的 `collect_neural_signal`。最后一步目前接收 `SparseConfig/SparseTick/Option<SparseCheckpoint>`，直接 `sparse_tick`，丢弃新 checkpoint，只返回其摘要。它没有使用 Cell journal。

两个可复用缝已经存在：`hepta-intelligence/src/canonical_continuation.rs:73` 的 `suspend_after_ndu` 保留真实 Objective/NDU prefix、原 ports/oracle 和绝对截止时间；`hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs:66` / `:158` 分别提供真实 deferred dispatch 与只读恢复。全 checkout 的非测试 Rust 调用检索未找到 Agentd 使用二者；也未找到 `AgentdIntelligenceInvocationProviderV1` 的非测试具体实现。`main.rs:121` 只安装 runner，`config.rs:552` 提供 provider 注入缝。因此生产入口存在，但不能宣称完整部署已接通。

另一个必要消费断点：`state.rs:689` 在 neural 执行前克隆 intuition request；`intelligence_product.rs:463` 使用预构造的 candidate scores。仅把一个新摘要写进 envelope，不算数值输出参与实际决策。

## 最小实施顺序

1. **一个具体宿主适配器。** 由现有 Agentd configuration 安装真实 invocation provider 和长期持有的 neural owner service；输入来自当前 artifact/source/lease owner。service 保有固定 Cell cohort、journal/witness、普通 `DurableInferenceControl` 的实际 submit/reserve/assign、原 authorizer/worker、稳定 attempt 路径和可恢复时钟 epoch。`SequenceReaderHostV2` 本身不提供这些准入事实；禁止用测试 fixture 补齐。先保留现有 512 个 feature 值上限和显式 scalar-axis/zero-prediction profile，不能称其为异质状态核或已学习预测头。
2. **接上既有 continuation。** 在原有有界 blocking worker 中执行 `suspend_after_ndu`，通过容量 1 的请求/结果通道把 `neural_input()` 交给 async owner service；worker 保持其 permit 和原绝对截止时间。service 调用 `prepare_deferred_step` → `dispatch_prepared_cell`；已有/未知请求只走 `recover_cell_step`。新 opaque `CommittedCellNeuralStageV1` 只允许由 owner readback 构造，绑定 run/snapshot/objective/candidate-set/NDU predecessor、source/profile 和完整 receipt。`collect_neural_signal` 消费该结果，再 `resume` 原 prefix；不重跑 Objective/NDU，不延长窗口。resume 的剩余 `budget_micros` 会变小，绑定固定身份及绝对 deadline，不错误要求两次 remaining budget 相等。
3. **把值交给真正评分 owner。** 增加宿主的二阶段 invocation completion：在上述 receipt 之后，按已选定 scorer/profile 生成实际候选分数与 `ScoringCommitmentV2`（`hepta-intuition/src/production.rs:158`），其 feature snapshot 绑定消费的 cell/source 版本，并取得原有 runtime evidence。runner 返回这份实际消费的 request/product material；`state.rs` 用它调用既有 `authenticate_canonical_intuition`。不修改旧签名覆盖的分数、不把 Cell 的 Q24/ppm 直接冒充已校准策略概率。该步骤未完成时只能关闭 owner/恢复接线缺口，不能关闭产品因果消费缺口。

## 异质第二核需要的新增合同

以下为建议命名，均尚未实现。`hepta-types::CellDefinitionV2` 和 `CellStepReceiptV1` 已是角色描述/摘要合同，不能冒充新的状态执行 ABI。

| 层 | 当前绑定 | 所需最小新增内容 |
| --- | --- | --- |
| request | `CellStepInputV1` + `SparseTick` | `CellKernelStepV2`：显式 kernel/ABI、operation、原前驱、source/read-set、时间/预算；MEM 为完整 WRITE/HOLD/READ/RESET frame |
| checkpoint | `CellOwnerSnapshotV1` / proposal 内 `SparseCheckpoint` | `CellStateEnvelopeV2`：kernel/schema/codec、epoch/revision、前驱、有限 payload；首批 `SparseV1` 与 `MemPairV1` 两种真实布局，不能以摘要重建丢失状态 |
| receipt/proposal | `CellDecisionReceiptV1` 的 drive/prediction/完整 policy | `CellKernelReceiptV2` + proposal：typed output、精确输入/输出状态、读来源、真实成本、明确 abstain/unknown；MEM read 值不得伪装 action policy |
| record/validation | V1 tag 0 保存 SparseTick 并重算 | `CellKernelRecordV2`：保留可重放的原输入/模型结果、kernel/profile、完整 receipt；每种核共用同一纯 `validate_transition` 守 live append 和 cold replay，并比较完整后继状态 |
| owner | `CellPartitionOwnerV1` / `CellOwnerJournalV1` / `CellPopulationRunV1` | 同一 `neuron.runtime` 下的 `CellKernelOwnerV2` / `CellOwnerJournalV2`：保留 admission、pending、CAS、witness、exact replay 和 readback；Agentd service 显式选择版本 |

**兼容结论：journal/核可以新增 V2 实现并保留 V1；端到端不能靠仅新增一个未被调用的 V2 模块完成。** V1 的 `HPTACJ03`、tags、bytes、固定表和 decoder 保持原义；V2 使用独立版本头、记录域与 witness scope，未知版本拒绝。Sparse adapter 调用原 `sparse_tick` 并保持完整状态；本轮 `validate_commit` 仍是 Sparse 专用，不能直接用于 MEM。首次范围不做隐式 V1→V2 迁移；需要迁移时，在 pending 清空且 owner 停写后显式转移，保留原证据。接线必然涉及 runner/port/宿主配置及实际评分消费。

## 完成出口

通过实际 signed ObjectiveStart 路由，使用真实 source、artifact、ordinary inference owner 和 Cell journal；记录评分实际消费的 cell 版本。须观察合法提交的 live/cold 完整状态与 receipt 一致，重复请求不再物理执行，unknown 保持 pending，过期 epoch/source/ABI 拒绝且不写盘，错结果在 append 前拒绝，实际 issuer/queue/kernel/持久化成本可见。第二核必须在同一产品路径发生跨调用 WRITE→HOLD/READ/RESET 和恢复，其读值确实被后续 scorer 使用。仅 helper 单测、独立 benchmark 或 envelope 摘要变化不算出口。按 canonical SPEC §6/§7/§13，owner 集成、HIA 原生执行、任务收益和 RSI 分别验收。
