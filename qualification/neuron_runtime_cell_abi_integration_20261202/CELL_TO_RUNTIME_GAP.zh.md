# Cell owner 到 Neuron V2 导出的实际边界

## 已经存在的机制

Cell 的耐久 owner 已有独立见证。`CellOwnerJournalV1<W: AnchorWitnessStore>` 持有独占日志文件、独立 `witness`、冻结的 partition 定义、内存 owner、日志 `header/head` 和健康状态。`persist` 先写帧并 `sync_all`，再对见证做 CAS；`recover` 在修复未完成尾部之前确认全部已见证历史。其 header 绑定每个 partition 的 scope、完整 definition digest、初始 source frontier 和 writer epoch。不能把这一能力记成“缺少 witness”。

`CellDefinitionV1::semantic_digest` 已承诺模型 manifest、encoder/head/weights、tokenizer/preprocessor/normalization/quantization、runtime/device、校准、资源约束等完整定义。`CellPartitionOwnerV1` 单独使用时是有界内存 owner；耐久保证来自 journal 实现。

代码依据：[Cell journal](../../codex-rs/hepta-neuron/src/cell_journal.rs)、[Cell definition binding](../../codex-rs/hepta-neuron/src/cell_binding.rs)、[Cell owner](../../codex-rs/hepta-neuron/src/cell_owner.rs)、[独立文件见证](../../codex-rs/hepta-neuron/src/witness.rs)。

## 同名类型不能直接转换

| 项目 | Cell owner/journal | Neuron V2 runtime |
|---|---|---|
| 当前状态 | `CellOwnerSnapshotV1` 按 scope 保存 definition、source frontier、writer epoch、revision 和 sparse checkpoint | 独立 `SparseJournal` 的当前 checkpoint |
| 见证的序号 | 整个共享 journal 的帧序号；admission、queue-cost、reset 和不同 partition 的 commit 都推进它 | 单个 Neuron 的 sparse tick 序号 |
| `JournalAnchor.checkpoint_digest` | 包含 header/前一帧/当前 payload 的 `hepta.cell.journal.frame.v1` 链摘要 | 当前 `SparseCheckpoint::digest()` |
| sparse model identity | V1 定义要求 `native.model_digest == runtime.head_digest` | `NeuronRuntimeBindingV2` 将 native model identity 替换为完整 runtime tuple 摘要，再计算 native config digest |
| scope | `CellScopeV1` 的 agent/cell/run/principal 复合摘要 | `subject_scope_digest(subject_id)`；由 runtime 对注册 journal scope 检查 |
| body | `CellDefinitionV1.bundle_digest` | head、generation 和可选 body generation 的独立 domain 摘要 |
| 导出入口 | 有 snapshot/lookup/reconcile；当前没有对应的 V2 canonical export 入口 | `NeuronRuntime::canonical_checkpoint` 要求真实 V2 binding、无 pending commit、当前独立见证与自己的 checkpoint anchor 一致 |

两边复用了 `JournalAnchor` 这个 Rust 类型，但序号和摘要所证明的对象不同。把 Cell journal 的 anchor 复制给 Neuron witness 会违反目标 runtime 的身份检查。把 Cell 的旧 checkpoint 配上新 V2 config 也会被 native config digest 拒绝；即使数值向量相同，scope/body/input/config 的承诺也不同。

此外，`CellDecisionReceiptV1` 与 `NeuronTickReceiptV1` 的测量字段不同。Cell 的 model latency 不能冒充 Neuron 的实际 execution time，Cell 的可变共享 journal 帧不能套用 Neuron 的固定写入成本公式。不能靠构造虚假的 tick/resource receipt 来调用内部 canonical helper。

代码依据：[Cell contracts](../../codex-rs/hepta-neuron/src/cell_types.rs)、[Cell step](../../codex-rs/hepta-neuron/src/cell.rs)、[runtime config 校验及 scope/body 摘要](../../codex-rs/hepta-neuron/src/runtime_types.rs)、[V2 tuple binding](../../codex-rs/hepta-neuron/src/runtime_binding.rs)、[V2 生命周期入口](../../codex-rs/hepta-neuron/src/runtime_bound.rs)、[canonical export guard](../../codex-rs/hepta-neuron/src/runtime.rs)、[内部 wire projection](../../codex-rs/hepta-neuron/src/protocol.rs)。

## 生产调用点搜索的结果

本次完整 `codex-rs` checkout 的类型与构造调用搜索已保存为 `production_callsite_search.json` 和 `owner_type_callsite_search.json`。排除测试后，当前命中位于 `hepta-neuron` 库内部；未找到把 Cell owner 接到 `NeuronRuntime::bootstrap_bound_v2`/`canonical_checkpoint` 的普通 daemon 调用链。因此同树包测试证明两组实现能够共同编译并执行回归，不证明 daemon 已有这条生产通路。

具体状态所有者是 `cell_journal.rs::CellOwnerJournalV1` 及其内部 `CellPartitionOwnerV1`；后者的 `Partition` 持有 snapshot、receipt 历史和 pending admission。`runtime.rs::NeuronRuntime` 另行持有自己的 journal/witness/pending/binding。它们当前没有共享一个可直接导出的状态所有者。

## 可安全推进的最小步骤

第一步可以限定为 **Cell 自己的带见证只读导出**。入口应放在实际的 `CellOwnerJournalV1` 上，而非接收任意外部 snapshot 的自由函数：检查 journal 健康、目标 partition 没有 pending inference、实时 `witness.current()` 等于 journal 自己的 head，再从该 owner 同时取 scope、definition、source frontier、writer epoch、revision、checkpoint 和匹配的已提交 receipt。导出对象明确携带全局帧 anchor 与 partition checkpoint 两种身份，并沿用现有 journal 回放核验完整关系。现有 `snapshot` 仅调用 `require_healthy`，不能把它当成已经执行了这一额外的当前见证检查。

这一小步骤可复用已有耐久机制，形成准确的 Cell 证据类型。它不应标记为 Neuron V2 checkpoint，也不授予模型使用、外部动作或奖励权限。需覆盖的实际反例包括：见证不可读或改变、pending/uncertain 状态、错误 scope/definition/source frontier/epoch、过期 receipt、跨 partition anchor 混用和冷恢复后的一致性。

若目标必须是 **Neuron V2 runtime 的 canonical checkpoint**，还需要显式的新一代生命周期：宿主认可并持久化 Cell scope 到 Neuron subject/config/generation 的映射；创建新的 V2 binding、独立空 journal 与独立 witness；通过目标 runtime 自己的真实 tick 提交和见证，再调用其 canonical export。原 Cell journal 可保留为来源关系，不能直接变成目标 V2 日志。对于 reset、source withdrawal、不同模型或 feature ABI，迁移、重放或重置策略必须先定义并验证。旧 V1 state 的标签改写不构成迁移。

在这些语义和宿主映射尚未实现时，保持该生产接线 blocker 为开放状态。此次集成不改变 FinalUse、release 或 rewards，也不把接口可连接性当成授权。
