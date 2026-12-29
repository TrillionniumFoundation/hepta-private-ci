# TemporalTrace V2 精确分裂与持久迁移设计

日期：2026-12-29。审阅树（已发布的相同文件树）：`4d328bcbf01400e869a8cb0206411a577e471ec0`。
这里涉及的 split、V2、owner 和 journal 机制与基线 `a8119162` 相同。
这是源码约束下的设计及验收计划；没有把计划中的接口记为已实现。

## 1. 判断与最小交付边界

保留 Q61 低位的数值投影很小，完整持久迁移却不是增加一组 i128 字段。
当前 journal 不接受外部初态，也不保存可直接解码的 V2 checkpoint。
它从空态开始，重放已记录的 tick 和 receipt，重新计算整个 checkpoint。
因此只增加 `split_q61()` 或一个无人消费的 migration payload 不能关闭缺口。

可独立验收的最小功能应当是：真实父 owner 的已提交状态 → 精确分裂 →
新 child journal 的显式 genesis → 现有 `CellPopulationRunV1.step` 消费 →
冷重开后同一后继状态。该交付需要 owner、codec、恢复和执行入口同步变化。

这可以作为一个专门的持久状态功能开发，不能并入已冻结的三文件准入补丁。
首版可以限制到同类型的 bare TemporalTrace V2 cohort 和全新的 child journal；
mixed 与 role-bound 支持必须分别完成真实委托与回归后再宣称可用。
生产 Agentd 的 split 切流还依赖未安装的实际 owner ports，不能由该局部交付闭合。

## 2. 当前真实消费路径与缺口

|位置|当前行为|迁移所缺内容|
|---|---|---|
|`cell_split.rs::CellStateSplitChildV1`|五组 i64 Q24 向量的纯 payload|没有 V2 完整 Q61、时钟或 typed checkpoint 构造|
|`SparseCheckpoint::split_state_v1`、`PopulationSparseCheckpointV2::split_state_v1`|校验并投影旧向量|不写 journal、不生成 child checkpoint|
|`TemporalTraceCheckpointV2`|私有 Q61 状态和谱系；由 transition 创建|没有迁移构造、完整状态编码/解码|
|`CellPartitionOwnerV1::admit`|revision=0、checkpoint=None|没有一次性的 typed genesis 准入|
|`CellOwnerJournalV1::open` / `initial_owner`|固定定义表，所有分区从空态重放|定义表无 seed，恢复也不消费迁移状态|
|`encode_commit` / `apply_record`|记录 tick、回执，调用 `native.step` 重建 checkpoint|没有 genesis record 与对应 replay 分支|
|`CellPopulationRunV1::open_with_kernel`|安装上述空态/重放 journal|没有把父迁移材料送入 journal 的入口|
|`CellOwnerJournalReadbackV1`|当前独立只读 owner 仍固定 Sparse 类型|若用于生产 typed 观察，还需显式泛型化|
|`CellSplitExecutionPortsV1::migrate_child`|要求真实迁移回执的外部 trait|源码中仅测试 MockOwners 实现，启动未安装|

`CellHistoricalCheckpointV1<K>` 和当前 `witnessed_checkpoint` 已保留 checkpoint 类型，
可以提供真实源状态。独立 `CellOwnerJournalReadbackV1` 与这些 typed 方法是不同接口。
旧 Q24 split 的 canonical domain 明确带 `q24.v1`，应保持历史字节意义。

## 3. 精确性条件与可证明的范围

V2 存储单位为 Q61，Q24 读出为 `trunc_zero(h / 2^37)`。
存储值 1 与 2 都读为 0，却是两个不同的下一步初态。
真实 transition 可以产生这些低位；测试无需暴露私有构造器来伪造它们。

本轮用 Python 整数计算核对了一个可达反例：tau=86,400,000,000 微秒，
先以 drive=0 初始化，再每隔 1 微秒输入 drive_q24=1，Q61 依次为 0、1、2、3。
在状态 2 处经 Q24 投影再重建会得到 0，下一步成为 1，正确下一步为 3。
这是整数递推的核对结果，不计为 Rust owner/migration 已运行。

设 `P_j` 为按显式有序索引取出第 j 个子向量的操作，所有索引恰好覆盖父宽度一次。
迁移直接复制 `i128`：`child[j].trace_q61 = P_j(parent.trace_q61)`。
反向按索引散射后必须逐元素还原父向量，不能经过 Q24 读出或浮点转换。

V2 每个坐标执行同一个独立整数递推：

`T(h,u) = trunc_zero((tau*h + dt*2^37*u)/(tau+dt))`。

在相同 tau、dt、单位和相应输入坐标下，`P_j(T(h,u)) = T(P_j(h),P_j(u))`。
这给出后继 Q61 的逐位等价。实际实现仍使用已有的防溢出 `integrate_q61`。
若 tau、表征坐标含义或归一化改变，只能声称迁移时复制了整数，不能声称未来动力学等价。
动作候选与模型输出头另有语义，状态投影证明也不等于整个决策系统等价。

## 4. 拟议 API 与实际消费者

下面名称为设计草案，不是当前已导出的 Rust API。
保持 `CellStateSplitChildV1`、原 `open`、原 journal 及原转换行为兼容。

|拟议入口|必须消费的真实材料|实际产出/下游|
|---|---|---|
|源 `CellOwnerJournalV1::prepare_split_genesis`|本 owner 的 scope、operation、request identity；完整 split contract、分区索引、child 定义表|经验证且字段私有的 `CellSplitGenesisV1<K>`|
|`CellPopulationRunV1::open_with_split_genesis`|新 child 文件、独立 witness、原 child 定义表、完整 genesis|调用同一个 `CellOwnerJournalV1` 的 bootstrap 路径|
|journal 的 genesis append/replay|版本化 canonical bytes、目标空分区、被绑定的源证据和 child 定义|一次提交全部 child 初态及单独 migration receipt|
|现有 `CellPopulationRunV1::step`|上述真正持久化的 child snapshot|原 prepare → inference → decide → commit，不另造执行链|
|冷重开及迁移观察|原文件/witness、完整原定义和 genesis 身份材料|精确原 migration receipt 或原后继决策回执|

源入口应直接调用本 owner 的 `witnessed_checkpoint`，不能把任意公开字段的
`CellWitnessedCheckpointV1` 副本当作已认证输入。公开观察数据可以被调用者构造。
对历史源的重建需要真实 `witnessed_history` 及原 commit identity，不能以“latest”代替。

`CellSplitGenesisV1<K>` 的序列化加载仍只验证字节和绑定关系；
真实源 owner 身份、独立 witness 和原定义材料由宿主保留，digest 本身不是认证。
目标恢复应读取已经保存的 Q61 材料，不能依赖仍在内存中的私有对象。

## 5. 首版应收紧的可执行合同

1. 源为实际 V2 kernel，不接受 V1/Sparse checkpoint 的重新标记或数值转码。
2. 源 operation 必须对应当前 committed checkpoint；目标源分区没有 pending inference。
3. 校验源 definition、bundle、native config、generation、scope、frontier 和 witness anchor。
4. 首版限制同 agent/principal、objective、source frontier；数据分区的不同前沿另行定义。
5. child generation 是确切后继；全部 child id/scope 唯一且不同于 parent。
6. 分区总宽度等于父宽度；无空子向量、重叠、遗漏、越界或隐含重排。
7. child runtime/native width 等于子索引数；候选 activation index 采用 child 本地坐标。
8. 直接保留 Q61，且每个值继续受 V2 的 `[-2^64,2^64]` 状态边界约束。
9. 维持 tau 与 normalization；实际模型/表征兼容材料必须由 artifact owner 解析。
10. 保留父 monotonic clock epoch 和时刻；child 首次正常 tick 必须严格晚于该时刻。
11. 首版保留父 numerical sequence，正常下一步由现有 prepare 取 `sequence+1`。
12. 校验下一 sequence 和合法后续时间可表示，避免导入无法继续执行的末端状态。
13. 全部目标分区必须 pristine：revision=0、checkpoint=None、无 receipt、无 pending。
14. byte/child/width/frame/record 上限在分配及持久写入前检查；不放大现有 journal 上限。

V2 没有 Sparse 的 threshold、activity、eligibility；不得填零向量伪装这些状态存在。
`CellSplitV1.state` 中不存在的状态域须以明确的 empty/reset schema 表示，
而不是复用旧 Q24 helper 强制要求的 eligibility Partition。
optimizer 的 reset 仍由真正拥有 optimizer 的 owner 执行，recurrent 迁移不能替它出具回执。

## 6. checkpoint 与 migration receipt 的谱系

child seed 绑定 child 的 native config、scope、bundle 和 objective；
其 Q61 向量、sequence、monotonic time 来自经过验证的父状态与显式分区。
源 checkpoint digest 和 migration binding 必须进入新的状态谱系，不能静默变成空态根。

建议在版本化 genesis record 中明确保存 source origin 和 transformation kind。
若沿用现有 V2 checkpoint 布局，可将 predecessor 绑定父 checkpoint，
input 绑定使用新 domain 的完整 migration 描述；需要审查并记录这种起点的语义。
若该布局无法无歧义表达 origin，则引入新 checkpoint profile，不能改写旧字节解释。

迁移回执与 `CellDecisionReceiptV1` 分开。迁移没有运行模型、没有选择动作，
不能借用或合成父决策回执来满足 child commit 的 inference admission 检查。
下一次真实 child step 才产生 child 的模型输出、成本、策略和决策回执。
此后 `witnessed_checkpoint` / `witnessed_history` 应按原语义返回正常 child 决策状态。

## 7. journal 与崩溃恢复必须一起实现

新 genesis 用独立版本标识，不能把旧 tag=0 的 tick record 改成状态快照。
现行活动 magic 是 `HPTACJ03`；不能依据孤立注释假定另一个版本已经注册。
新头部必须绑定“必须有 genesis”这一模式及 exact genesis identity。
旧 `open` 不得把未完成的 migrated 文件当成普通空 journal 启动。

建议一个有界 record 原子包含整组 child seeds；先验证所有目标，再统一发布。
这样不会出现已经可运行的 child A 配尚未提交的 child B。
若某组超出单帧上限，应明确拒绝；首版不引入多帧两阶段发布协议。

append 与 cold replay 使用同一个验证函数。对源、分区、child 绑定、数值范围、
角色和资源的校验不能仅存在于调用前，恢复时也必须执行。
`CellPartitionOwnerV1` 只新增 crate 内部一次性安装入口，避免公共任意 state setter。

恢复至少区分以下情况：

- 未写完整 genesis 且无已确认 witness：仍为未完成迁移；不能返回可正常 step 的空 owner。
- 完整 frame、丢失确认：验证原 frame 后推进 witness，读回原迁移，不重做分裂或推理。
- witness 已确认而 frame 丢失/损坏：拒绝并保留原文件证据，不能以新文件自称恢复成功。
- exact operation 重试：返回同一 receipt；同 operation 不同材料：冲突。
- genesis 已提交后再次导入，或目标已有 pending/decision/reset：拒绝覆盖。

`witnessed_history` 从 `initial_owner` 重放全部 frame，必须识别 genesis 后继续正常重建。
对 genesis frame 的普通 decision 查询必须失败，不能伪造一个 action receipt。
如果生产 observer 使用独立 readback owner，其 typed 泛型化必须同步完成并验证共享锁语义。

## 8. 与父写入和生产切流的时序关系

现有 Agentd 顺序是 Artifact → Migration → Shadow → Selection → Final-use →
Supervisor fence → CNS cutover。父状态在取样后仍可能推进。
从冻结快照建立 shadow 是有效操作，但不能因此声称切流时已继承全部父工作。

生产连续交接必须选择并实际执行一种合同：

- 在迁移快照前由真实 owner drain/quiesce，并维持写入禁止直到失败恢复或切流；或
- 在最终 fence 后对明确保留的差量做精确 catch-up，再验证最终 state 和 route CAS。

每种方案都需要确认 in-flight 与 deletion/source-frontier 变化如何处理。
旧的非零 migration digest 不证明 drain、catch-up 或父 writer 已被禁止。
当前 `migrate_child`/`start_shadow`/`observe`/`verify` 没有生产实现，
本计划不使用 MockOwners 成功来替代这些事实。

## 9. 预计需要修改的文件与职责

|文件|必要变化|
|---|---|
|新 `cell_split_typed.rs`|trace-only 分区合同、真实源与 child 定义绑定、完整材料|
|`temporal_trace_v2.rs` 及新 codec 子模块|受控 exact-state 构造/编码、全字段验证，不走 Q24|
|`cell_kernel.rs`|sealed 的 migration 能力；不支持的内核明确拒绝，供泛型 replay 消费|
|`cell_owner.rs`|仅 fresh target 可执行的一次性、原子的内部 seed 安装|
|新 `cell_journal_genesis.rs`|genesis append/replay、独立 receipt、源材料及有界 codec|
|`cell_journal.rs` / `cell_journal_codec.rs`|bootstrap 模式、frame dispatch、恢复与 witness 接线|
|`cell_population.rs`|实际调用 journal bootstrap，并返回原可执行 population|
|`cell_journal_history.rs`|按新 bootstrap 规则重放；迁移帧与决策查询不混淆|
|`cell_journal_readback.rs`|若纳入 typed 生产观察，将 owner 与所有返回类型泛型化|
|`cell_mixed.rs` / `cell_role.rs`|后续 mixed、role-bound 委托；类型和 role seal 校验不得绕过|
|`lib.rs`|仅导出确有调用路径的稳定入口|
|专用 `*_tests.rs`|真实持久 owner、cold replay、故障点与下一步消费|

当前 `cell_role.rs` 属于已验证冻结补丁，本设计阶段不修改它。
旧 Q24 `cell_split.rs` 及其 digest domain 保持兼容。
如实现需要扩大到其它 schema、Agentd 配置或真实生产 port，另列独立交付和验证范围。

## 10. 回归验收条件

|验收场景|必须观察的结果|
|---|---|
|真实两步/多步父 V2 产生低位|至少两个非零低位 Q61 状态，Q24 投影可相同|
|正负值、非连续且有序分区|每个 child i128 精确等于所选父坐标；scatter 完整复原|
|新 child journal 初始化|snapshot 为真实 Some(checkpoint)，包含绑定后的新 config/scope/bundle|
|迁移后正常 child step|原执行链读取 seed；与独立整数递推逐位一致|
|迁移后冷重开再 step|与未重开的 child 产生相同数值状态及相应确定回执|
|状态投影前后源 owner|父 checkpoint、journal、witness、pending 均不被 projection 修改|
|V1/Sparse 重新标记、Q24 代替 Q61|在任何目标写入和 learner/model 调用前拒绝|
|错 source/gen/config/scope/role/indices|完整拒绝；目标字节和 witness 不变|
|不兼容宽度、预算、时钟|在持久发布前拒绝，不通过临时分配绕开上限|
|源 pending、目标已有状态|拒绝迁移，不清空 admission 或抹除历史|
|重复、丢确认、截断、witness 超前|按第 7 节规则恢复或拒绝；模型调用次数保持为零|
|历史与观察读取|原 genesis 被重放；普通 step 历史仍正确，genesis 不冒充 decision|
|旧 Q24 journal 与旧 split fixtures|完整兼容，原固定字节身份不漂移|
|mixed / role-bound 后续支持|实际封装运行与重开通过；未支持路径明确拒绝|

最关键的失败反例必须先在“经 Q24 投影再重建”的实现上失败，
再证明完整 Q61 路径通过；不能仅断言新字段等于测试中手填的常量。
next-step 对照使用原已验证的整数算法或独立高精度整数参考，不用浮点近似作为真值。

## 11. 实施决策

本轮只交付这份可定位的设计，不新增孤立的 typed split API。
后续首先完成 bare V2 的 source → durable genesis → 原 step → cold replay 全链，
再扩展 mixed/role-bound 和真实 Agentd migration/observation 消费。
每个阶段记录准确代码 SHA、原实现失败反例、修后结果和剩余边界。
只有生产 ports、源写入交接和实际后继消费均有证据时，才能把生产迁移 blocker 关闭。

源码依据：
[旧分裂载荷](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd43f49ba3afcc6813bb09ec4f8b967dfc488887/codex-rs/hepta-neuron/src/cell_split.rs)、
[V2 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd43f49ba3afcc6813bb09ec4f8b967dfc488887/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)、
[journal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd43f49ba3afcc6813bb09ec4f8b967dfc488887/codex-rs/hepta-neuron/src/cell_journal.rs)、
[codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd43f49ba3afcc6813bb09ec4f8b967dfc488887/codex-rs/hepta-neuron/src/cell_journal_codec.rs)、
[population](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd43f49ba3afcc6813bb09ec4f8b967dfc488887/codex-rs/hepta-neuron/src/cell_population.rs)、
[生产编排边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd43f49ba3afcc6813bb09ec4f8b967dfc488887/codex-rs/hepta-agentd/src/cell_split_owner.rs)。
