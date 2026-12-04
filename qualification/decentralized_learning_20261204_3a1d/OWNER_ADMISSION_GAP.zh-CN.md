# Action / moments learner 与真实 owner admission 的断点

日期：2026-12-04。独立只读审查；未修改产品源码、未新增或重复执行实验。

## 判断

当前固定候选 `3a001eaa79bdfc149d42afbd3120a327c80a1939` 已有带严格上下文的数值 learner，但尚无将其接入真实在线训练 owner 的生产调用。这里的“未发现”是对该候选的相关符号和调用路径的静态检索结论，不是对所有可能动态行为的形式证明。

不能通过把 training-context digest 改称 bundle digest、把 Observe scope 改称 Decide scope，或临时建立一个接受这些伪装字段的 owner 来关闭此项。`propose_cell_update` 本身也不是持久训练 admission 或 model-adoption API。即使满足它的全部前置条件，仍不能推出 Replay、ModelUpdate、重启防重训和实际模型采用已经成立。

## 固定源码及函数锚点

下列 blob 均由该固定 HEAD 的 Git 对象读取，不依赖工作树之后是否修改。行号仅为该快照的定位辅助，以 blob 和函数名为准。

| 文件（均在 `codex-rs/` 下） | Git blob | 锚点及含义 |
| --- | --- | --- |
| `hepta-neuron/src/cell_head_update_action.rs` | `6daadaaf7132337ea1db5bfdd20f8bf87cb8406b` | `CellActionHeadTrainingSpecV1::context_digest`、`build_action_bound`；以 parent binding、source scope、head scope、route/action/target law 形成训练身份；proposal base 是该 context |
| `hepta-neuron/src/cell_head_update_statistics.rs` | `a58eb92ded605ee26d2863aafa27a6a9cd3eb479` | `new_for_action_only_statistics`，第 21 行；进一步绑定统计 context/digest；明确不增加 durable owner、admission 或 consent |
| `hepta-neuron/src/cell_update.rs` | `98450a43ac2306f79dfe309628be23108f020094` | `propose_cell_update`，第 68 行；要求 owner 已承认同一 definition、`scope.cell_id == definition.cell_id`、`base_bundle_digest == definition.bundle_digest`，检查 frontier/generation/budget；fit 后再查 snapshot |
| `hepta-neuron/src/cell_head_update_data.rs` | `b8c15268c705c7e3eac14ebc43350dd6d7a967ba` | `CellHeadUpdateLearnerV1::new`，第 54 行；legacy 路径真正核对 parent artifact、head、canonical runtime feature space、generation 和维度；`build_bound` 绑定实际训练/保留输入 |
| `hepta-neuron/src/cell_head_update.rs` | `ebf824b76fd55f5a1f2326dbae3d4c58c415c818` | `check_request`、`fit`、`CellUpdatePortV1::propose`；一次 learner 实例缓存一次尝试，candidate 为 `DENY_ALL`；host 自负持久 replay 与 consent |
| `hepta-neuron/src/cell_action_head.rs` | `48e4dd5d265799514f03e46f862d3157a77f2221` | `CellActionHeadBindingV1::validate_parent`；实际 artifact 一致性检查不等于来源认证或使用许可 |
| `hepta-neuron/src/cell_types.rs` | `712fe850d16abeea3dc859827e0082bf3343c780` | `CellStateOwnerV1`，第 291 行；接口是 inference admission、snapshot、commit、reconcile，未提供训练 admission |
| `hepta-neuron/src/cell_owner.rs` | `71b69648a67b768e62dd9321e9ec14a43c4651a2` | `CellPartitionOwnerV1::admit`、`check_admission`；维护已经由 host 批准的 inference partition，不认证 caller 任意声明的训练权限 |
| `hepta-neuron/src/cell_journal.rs` | `2807a61ca0345820f3ff1f3a43f1812129d2d4e7` | `CellJournalPartitionV1`，第 46 行；definition/frontier/epoch 是冻结 admission table，变更需 host lifecycle transfer 和 journal replacement，本类不实现迁移 |
| `hepta-neuron/src/cell_head_action_only_source_set.rs` | `8861ffa41e780649b1c5f1b4728a2f957b75b88e` | `from_contributions`、`fit`；多源独立数值 profile，未提供 durable owner、source admission 或 runtime adoption。新增 subtraction 不改变这一接口事实 |
| `hepta-neuron/src/cell_head_update_action_tests.rs` | `46392b1b411f614df58625ec29b69ccd9a93f872` | `independent_action_learner_uses_real_batches_and_cold_candidate`；明确 assert action base 与 source definition bundle 不同、两个 cell id 不同，然后直接调用 `learner.propose` |
| `hepta-memory/src/shared_experience.rs` | `1f366b67081391288a25ab5ea7173e80b25a8414` | `read_shared_experience` 第 274 行、`revalidate_shared_experience` 第 353 行；原 Memory owner 在事务中读取当前 policy 和 source revision；Replay 不授予模型更新 |
| `hepta-contracts/src/authority_lease.rs` | `2de127a11228844d2ef0f446c84399830b1983cc` | `AuthorityLeaseVerifier::verify_use` 第 670 行、`with_verified_use` 第 692 行；原 owner 的 opaque token、完整 binding 与当前活性在真正 consumer-entry 重新核验 |

对应版本可通过 [固定 Neuron 源目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src)、[Memory 原 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-memory/src/shared_experience.rs)、[authority lease owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-contracts/src/authority_lease.rs)检查。

## 实际缺少的连接

1. **真实 admitted head 与模型 family。** 当前独立 action fixture 的 parent 是另一 Decide head，source definition 仍为 Observe cell；feature space 也采用独立投影身份。必须由真实模型/兼容性 owner 认可该 head artifact、encoder ABI、action 顺序和 consumer scope，并与 source scope 明确关联。若要使用 legacy wrapper，就必须满足真正已被 owner 承认的 definition 及 parent 不变量；不能复制 source definition 后改几个 digest 充当入场证据。
2. **每个来源的当前授权及行来源。** Memory 的 Replay 应匹配实际 parameter scope、consumer、source revision 和撤回状态。数值 row/source digest、训练目标 recipe 和 source scope 只是内容绑定；adapter 仍须证明实际每一行及其监督确实由获准来源派生。多源需要对每个来源独立完成，不能把 union 重标为一个来源。
3. **精确 ModelUpdate capability。** 原 authority owner 必须认可实际 principal、operation、destination、scope 和完整 payload。`verify_use` 的 readback 不是稍后拟合的永久许可；必须以同一 original owner 的 live token 进入实际 fit-and-persist closure。这里缺的是产品发行/委托路径及真实 adapter，不是再加一个 `allowed=true` 字段。
4. **训练尝试的持久 admission 与 cold reconciliation。** fit 之前持久绑定完整 request、parent、原 source interpretation、实际输入/统计、训练与保留计划、预算、授权 revision 和原 attempt key。崩溃后若原尝试可能已执行，保留 unknown 并对原操作 reconcile，不能重建 learner 后再拟合一次。当前 learner receipt 只覆盖一个进程内实例；当前 `CellOwnerJournalV1` 保存 inference 事实，不能冒充这类训练记录。
5. **moments / SourceSet 的完整 admission profile。** 当前 learner 的 `statistics` 字段及 statistics constructor 只接受单源 `CellHeadActionOnlyStatisticsV1`；SourceSet 的直接 `fit` 尚未经过同一个 proposal retention/replay 路径。多源扩展须保留每份贡献的完整私有上下文及原行承诺、总量界限、单次 prior 和保留门。序列化标量观察只可作审计材料，不能在冷启动时伪造原 Encoder capability。
6. **当前版本采用与失效传播。** 数值 candidate `DENY_ALL` 不授予发布、选择、最终使用或奖励。真实 owner 仍需重新检查 current source/model/lineage，处理竞争更新、撤回、失败和后继失效，再冷加载实际候选。Neuron inference journal 的冻结 admission table 没有自动 generation+1 迁移；Chain 的 adoption owner 也不能仅因类型都叫 Cell 就接收不兼容 family。

`propose_cell_update` 在 fit 前后比较 scope、definition、source frontier 和 writer epoch；它不写训练 admission，不读取上述两个授权 owner，也不采用候选。不能以此函数成功替代第 2—6 项。它没有比较 inference revision/checkpoint；是否需要这一额外 fence 应由所选训练输入对这些状态的依赖决定，不应未经语义审查把它宣布为独立漏洞。

## 可复用的已有实现与本轮可以诚实关闭的范围

现有 parent/binding 校验、真实 SharedFeatureBatch、完整数据散列、数值预算、保留门、单次尝试 receipt，以及 Memory current-read / authority live-token 机制均可复用。先前 qualification 的 `exact_training_owner_design/implementation_base` 还保留 `CellHeadTrainingJournalV1::{preview,admit}`、`CellHeadTrainingPermitV1::run` 和 `CellHeadModelUpdateLeaseV1::{read_model_update,with_model_update}` 的代码，适合逐项移植审查；它们**不在本次固定 HEAD 中**，不能作为产品已有链路报告。

该旧 training journal 明确只接普通逐行 action-only learner，拒绝 moments-backed learner；其通用 authorization trait 仍要求真实 source owner adapter，lease adapter只负责 model-update 半边且不能签发权限。直接复制文件、提供 fixture authority、或在旧 `propose_cell_update` 之外添一条不受真 owner 管理的新入口，都不足以关闭此项。

因此，小补丁可以修复具体纯数值缺口或增加严格 definition-bound 的 proposal 子路径，但不能单独宣称真实在线训练 owner 已闭合。最小完整交付仍须用同一原尝试贯穿上述实际组件，并保存拒绝/撤回/重启/当前版本的证据；现有短测试不应为制造新计数而重跑。
