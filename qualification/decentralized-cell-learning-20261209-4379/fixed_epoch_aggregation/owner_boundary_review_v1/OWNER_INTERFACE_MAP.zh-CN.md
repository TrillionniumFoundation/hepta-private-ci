# 统计来源、去重与撤销的真实 owner 边界

## 结论与审查范围

可复用的基础已经存在：真实 Ledger 的单事实持久化、独立 witness、来源失效检查，Memory 的按用途授权与撤销，以及 artifact owner 的分阶段发布和 withdrawal 检查。**这些接口尚未组成固定 epoch 的统计贡献 owner。** 当前源码没有把一个来源成员的接纳、`G/H/n` 的改变、去重集合和统计版本作为同一持久化事实提交，也没有把 Memory、Ledger、artifact 三个 owner 的当前状态变成一个共同事务。

本次是只读源码审查，没有新增训练、测试、远端进程、统计控制或授权实现。基线严格为 `3ffe1e370c2759322f6598b1221e11e7521f4c8e`，另读本任务已资格的 Episode、objective feature、Decision projection 增量。`SOURCE_PINS.json` 区分这些来源；`SOURCE_BUNDLE.tar.xz` 保存选定原文。文中 `B:` 指基线 `codex-rs/` 下的文件，`Q:` 指已资格增量原文，`P:` 指原 HCSN producer。它们均可由清单逐字节复核；本审查不宣称这些选定符号覆盖了整个仓库或最新其他分支。

## 1. 现有接口分别保证什么

| 真实落点 | 已有保证 | 仍需补的统计合同 |
|---|---|---|
| `B: hepta-learning-ledger/src/ledger.rs`，`LearningLedger::prepare/apply` | 规范事件身份；同 record ID、同 digest 返回原事实；不同内容冲突；按序重建索引 | `LedgerEvent` 当前十种事件没有统计 contribution/consume；现有 credit 去重不能代替统计成员去重 |
| `B: hepta-learning-ledger/src/durable.rs`，`DurableLedger::append` | 先验证与 predecessor CAS，再写一帧并 `sync_all`，随后发布内存事件；I/O 不确定时 poison | 只保证该日志事实；没有另一份任意 JSON/Gram 文件的联合事务 |
| `B: hepta-learning-ledger/src/production.rs`，`LedgerWriter::commit` | 真实 backend 独占在 writer 内；日志提交后推进独立 witness 才确认；落后一条时只允许精确原事件对账 | 不能把 witness 前进解释为一个尚不存在的统计消费确认 |
| `B: hepta-learning-ledger/src/production.rs`，`freeze_dataset/read_dataset_records` | 从实际活跃事实派生来源、correction/revocation cut；最终使用前拒绝失效来源；按原序返回记录 | reward dataset 需要 outcome watermark；不能用任意调用者来源数组替代，也不直接提供 feature vectors |
| `Q: hepta-learning-ledger/src/decision_supervision.rs` | 无 Outcome 时也可读取 authenticated active Decisions；私有绑定 ledger binding、trust distribution/generation、完整 witnessed cut | 是只读监督事实，非训练权限、消费记录或 teacher 全动作分布；继承原非零 selected propensity 准入 |
| `Q: hepta-agentd/src/objective_input_features.rs` 与 `objective_input_episode.rs` | 私有 feature witness；原 body、encoder profile、原 source 及 Generator relation 绑定；使用前重查真实 Replay 权限和 Ledger cut | join 不追加事实、不消费一次性票据、不阻止再次 join；已返回字节不受后续 Rust 对象撤销控制 |
| `B: hepta-memory/src/shared_experience.rs` | 真实 SQL transaction 中核 policy、consumer workspace、purpose、scope、expiry、Memory revision；撤销使用 `BEGIN IMMEDIATE` 追加 successor | 该事务结束后，后续 Ledger/统计操作不处于同一 SQL transaction；Replay receipt 本身不授模型采用权限 |
| `B: hepta-learning-artifacts/src/owner_service.rs` | 真正的 owner fence 与发布阶段；冻结 request、精确 predecessor、payload/registry/witness/ACK；历史 terminal retry 只读原 receipt | withdrawal frontier 的认证与持久分发仍由 host 负责；不能自动吸收 Memory 的最新撤销或 Ledger 的最新 cut |

`LedgerWriter::append_unlearning` 已有实质来源验证：核历史 `DatasetSnapshotReceiptV3`，从本 Ledger 找真实 source event，证明它属于 receipt 的来源集合，再验证当前 `UnlearningAuthority` 签名。`LearningLedger::validate_unlearning` 拒绝重复 lineage、错误 source digest、已撤销来源与重复 source/dataset/artifact 组合；索引使活跃投影排除来源及受其影响的 outcome/credit。这里保存的 `artifact_id` 明确只是跨 owner handoff，dataset→artifact 的实际成员关系和后代 withdrawal 仍由 artifacts owner 验证。参见 `B: production.rs::append_unlearning`、`ledger.rs::validate_unlearning/index_record/record_is_active`、`model.rs::UnlearningLineageEventV1`。

逻辑撤销仍保留审计日志字节。它不等于物理擦除、备份删除、回收已导出的 feature，或删除 HCSN 后续状态里的输入影响。原代码文档 `B: hepta-learning-ledger/DURABLE.md` 与实际 `record_is_active` 一致。

## 2. 私有见证与原子性须分别计量

有两个已经实现、应当保留的局部边界：

1. `IntuitionPolicyLearningSink::with_writer` 持有实际 `Mutex<LedgerWriter>`，只接受同步 closure，返回值不能把 writer borrow 带到异步 I/O。这个边界可用于同一个 Ledger 的重查和单事实提交。见 `B: hepta-agentd/src/intuition_policy.rs`。
2. `cross_owner_terminal.rs::with_owners` 已对两个实际 Ledger 按进程内稳定顺序获取锁，并在两锁均获得后采样时钟。Memory I/O 明确发生在此边界之前。这可提供两份局部只读 Ledger 的一致检查窗口；它没有跨 Memory 的事务，也没有把两个持久日志写入变成崩溃原子提交。

所以“已有私有见证”与“所有 owner 已经线性化”都不是准确结论。可复用这些局部机制，同时必须明确跨 owner freshness 的协议：哪个 owner 有权接受贡献，何时撤销使贡献无效，发生不确定结果时由谁保留并对账原操作。源码检查先后发生，并不足以证明不存在检查后变化。

新 Decision projection 的私有 `ledger_binding_digest`、trust generation 与完整 frontier 很适合用作后续 owner 内部构造的输入。较早 Episode projection 绑定 dataset、objective 与完整 frontier，字段并不完全相同；不能假设所有同名“projection”具有同一身份合同。此差异见 `Q: decision_supervision.rs::revalidate` 与 `Q: episode_projection.rs::revalidate`。

## 3. 先固定来源成员身份，再定义去重

`run_id` 不是跨 owner 的全局唯一来源。完整 feature witness 的 digest 还包含 encoder request ID；同一原 observation 在另一次合法编码请求下可以有不同 witness 身份。因此本次统计去重不能直接采用 `run_id` 或“整个 witness hash”，也不能把任意调用者提交的 hash 当作认证成员。

最小合同应从真实 owner 读取以下语义，而不是新增自由填写的 JSON 字段：

| 语义 | 当前可复用原件 | 必须决定的部分 |
|---|---|---|
| 逻辑 Ledger 与当前 trust/cut | 私有 Decision projection；实际 writer backend binding | 如何由 owner 把该身份携带到统计域；不能用请求者声明替代 |
| 原动作来源 | authenticated `decision_event_digest`、原 Generator relation | 多 owner 同一事件是否视作同一来源；不同来源副本如何归一 |
| 原输入来源 | observation digest、Memory owner/revision/content、source support digest | 若一条输入产生多个时序行，行编号、时间窗和 episode/reset 的规范身份 |
| feature 数值语义 | encoder/backend/profile/generation、原输入和 feature bits | 是否允许不同 batch shape/设备/kernel profile；当前批宽 1 与 2 不能合并成同位模式域 |
| target 与权重语义 | 当前 teacher Decision 或有效 Outcome/correction event | action namespace/目标映射/权重/目标版本；unknown propensity 不得补成伪概率 |
| 统计消费域 | 特定 Cell、参数 scope、固定 epoch | 同一成员在该域只计一次；多个合法 Cell 或显式新 epoch 的使用不能未经定义被全局去重 |

建议区分“来源成员身份”和“本次请求身份”：前者确定同一 epoch 的集合成员，后者用于持久化重试。编码请求 ID、传输批次 ID、临时分片 ID 只用于对账；它们不应隐式增加训练样本数。若设计允许重复采样，其 multiplicity/weight 必须属于明确目标，而不是由并发重试产生。

## 4. 四种版本不能共用一个 epoch 数字

**Authority epoch** 表示信任分发、owner key 和权限版本。**Feature epoch** 表示真正产生数值的冻结函数与状态。**Target version** 表示 teacher/Outcome/correction、目标映射和权重。**Aggregate version** 表示当前成员集合和统计结果。它们变化的原因不同，撤销或 encoder 升级也不一定发生在相同时间。

对于当前真实 HCSN profile，feature epoch 至少必须绑定：backend 与完整 producer 依赖、learning RULE、feature 名称顺序、FP64 数值执行域、初始完整 state、episode/reset 规则、输入顺序、dt/boundary 配置和实际 feature bits 或有资格的重放规则。原 feature 递归依赖 density/boundary；完整状态还包括 `time_micros`。源码 `P: hcsn_adaptive/batched_flow.py::step` 中 clock 用于容量检查和状态推进，并不直接进入这条 legacy feature 数值公式。

已有实测表明批宽 2 与两个独立 batch-1 episode 的 risk bits 不同，参数等价门仍失败。ordered rank-one 修复了 Gram 对称性这一局部失败，没有消除 feature-domain 差异。因此固定 epoch 不能只比较参数、feature 名称和 ridge 系数。这里的事实已有 `ordered_rankone_v2/results/` 和独立 `batch_feature_diagnosis_v1/` 原件；本轮不重复运行它们。

数值目标仍是 **SUM** loss、实际 ridge bits 及 `diag(I_features, 0_bias)`；归一化、bias 惩罚、特征重标度或 batch 定义变化必须有独立版本。把原 Q24 SharedEncoder feature witness 与这里的 FP64 HCSN profile 混成同一统计 schema，也会失去这些含义。

## 5. 最小可测试落点

### 先完成只读成员投影

最小源改动应落在现有 owner 旁的私有模块，而非新增一个接受任意 feature/target JSON 的“统计 owner”。在已经真实 seal 的 Decision/Episode 与 feature source 之间构造**有界成员清单**，并继续保持 `DENY_ALL`。它只声明“这个来源与这个冻结数值域如何对应”，不先声明已消费、已训练或已采用。

在上述身份与 epoch 规则对齐以后，第一组新增软件合同可用原 owner 测试夹具覆盖：同源不同请求 ID 的成员身份稳定；不同 feature epoch 拒绝进入同一清单；Ledger 撤销或 Memory Replay 失效拒绝当前材料化；相同请求身份搭配不同内容冲突。应复用实际 `LedgerWriter`、真实 Memory 授权检查和现有 projection，不伪造 owner 信任根或把研究 fixture 称作用户轨迹。这是建议的测试范围，**本次尚未实现或运行**。

### 再确定持久化提交语义

真实单 owner 持久化落点是 `LedgerWriter` 的 prepare/commit/witness 链。若统计成员接纳需要成为持久事实，必须增加明确且经过权限审查的事件语义和 replay-built 成员索引；不能借现有 `CreditBatchV2`、`PromptDelivery` 或 source hash 字段搭载另一种消费事实。

优先把 `G/H/n` 当作指定 canonical member set 上的**可重建数值投影**：权威事件决定活跃成员，数值缓存绑定完整成员 cut、算法/舍入规则与版本，缓存失配便丢弃重建。这样可避免把多个互相独立的可变文件误称为一个原子更新。若另建独立统计 owner，则必须另定义它与来源 owner 的承诺、撤销传播和 indeterminate/recovery 协议；已有 Ledger 锁不会自动覆盖新存储。

不能把高维 Gram 直接塞进现有帧而忽略原资源界。若使用独立不可变数值 artifact，内容先按原 owner 合同持久化，再由一个明确事件绑定确切 digest、成员集合和统计版本；未被最终事实引用的孤立内容不应获得消费或采用身份。这里仅列出需要审查的实现选择，没有改变现有格式、容量或 allowlist。

### 最后接入撤销与采用

同一撤销操作可返回原结果，已移除成员不能重复扣减。撤销后的新数值候选必须对真实保留行独立验证。对于原始输入影响的删除，还需要 HCSN state 依赖闭包和合法重放；仅删固定 feature 训练资格是更窄的合同。数学条件见 root 的 `RETRACTION_AND_STATE_DEPENDENCE.zh-CN.md`，本目录 `RETRACTION_MATH_REVIEW.json` 保留独立审阅与一个 clock 措辞更正。

artifact owner 已能把发布绑定到确切 withdrawal head，最终采用仍需 revalidate 当前来源、模型父版本、feature/target epoch 和统计版本。跨 owner 的采用线性化、撤销分发及已发出副本生命周期目前保持开放；不能因本地数值重求解正确就宣称它们关闭。

## 6. 当前开放项与下一步门

| 项目 | 状态 | 下一项可审证据 |
|---|---|---|
| 原 native V2 recorded-shadow 消费 | 已有限资格 | 复用 `consumer_v2/` 的 13 tests、10 cold/32 forwards 与源身份；不重跑 |
| 真正的 HCSN source→owner Episode 关系 | OPEN | 实际输入 owner、target owner、授权与固定 profile 的类型化连接；历史四行 fixture 不替代它 |
| 规范成员身份与 epoch | OPEN，已定位字段与冲突 | 由现有 owner 导出的只读成员合同和当前权限检查 |
| 统计接纳／撤销一次性持久化 | OPEN | 新语义的单 owner event、成员索引、原 witness recovery 与重复/冲突/不确定结果测试 |
| `G/H/n` 数值视图 | 条件数学与原 backend 实验已有 | 指定 canonical ordering/feature domain 后，对 owner 来源集合重建并核 exact residual；不混称 FP64 精确可加 |
| 跨 Memory/Ledger/artifact 采用与撤销 | OPEN | 实际 owner 间 freshness/linearization 协议与恢复证据 |
| 删除原始输入影响 | OPEN | 状态恢复点、受影响后续行/模型/Cell 的依赖闭包及重放；固定行 downdate 只解决较窄目标 |

本轮已把可复用实现、缺失语义和最小测试位置分开，并保留所有旧失败结论。没有给研究 source 自行签发授权，也没有把本次只读审查增计为模型、native 或部署测试通过。
