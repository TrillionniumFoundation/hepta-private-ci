# 当前主线、七类职责与可执行分化

对象为 [main 7f467abb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7f467abbd6d64bf4c939010d2f0863499f3fd09c)。
R12 的修复、实验与统计结论分别使用自己的提交和回执；它们不自动成为 main 已部署功能。

## 一、主线已有 11 个语义角色

[`hepta-types/src/cell_role.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-types/src/cell_role.rs)
定义 `CellRoleV1` 的 11 个变体。角色 profile 已记录观测、输出、状态、端口、owner、
持久性、更新节律、目标、资源和评价摘要。`validate` 拒绝由描述记录暗含执行权限，
也拒绝同角色自回退。这是可以复用的契约基础。

既有七类是功能分工。下表给出继续研发时建议使用的映射；这是工程映射，
不是新枚举，也不是把神经组织的细胞分类数量移植到软件。

| 七类功能 | 当前语义角色 | 当前可定位实现 | 下一段必须贯通的路径 |
|---|---|---|---|
| 感知编码 | Representation | Neuron 的共享编码、Q24 多模态投影和缺失位；Infer 的固定投影与共享特征绑定 | 实际编码器权重、tokenizer、特征来源与批量复用；最终任务净效用及尾延迟 |
| 记忆联想 | MemoryRead | 检索模块、来源检查、持久状态和日志读取 | 事件/程序记忆的各自贡献，撤回后缓存与训练样本清理，实际动作干预 |
| 预测模拟 | Predictor | Neuron 时间状态及预测算子；研究分支上的时序模型和数值修复 | 对所执行动作的条件预测、可检验区间、延迟结算和错失反馈 |
| 决策协调 | Value、Decision、Planner、Router | 策略候选、NDU/终值接口、拓扑提案与既有准入 owner | 同一请求中按真实价值、代价、等待及未决额度选择；与同预算直接方法比较 |
| 动作生成 | ActionProposal | typed role 与指标契约；已有受 owner 管理的模型/工具执行基础 | 选中的候选与宿主实际执行范围严格绑定，输出真正执行回执，再给独立观察方评分 |
| 验证与元认知 | Evaluator | 指标 receipt、独立评价、Observer、账本和历史查询 | 校准、误改率、旧切片保持、未知与弃权成本；评估角色能否对新任务有效工作 |
| 学习发育 | Plasticity | 有界本地更新、候选与分裂契约、状态投影、发布前校验 | 可执行更新程序的继承、独立同父比较、真实后代收益及完整失败搜索费用 |

`Communication` 描述跨这些功能的通信职责；它可以由显式通信节点承担，
也可以编译到受计量的边。是否需要常驻第八种运行单元，取决于消息压缩、异步状态、
拥塞和恢复的实测收益，不由角色枚举数量决定。

对本固定主线做直接符号查找，`CellRoleV1`、`CellRoleTransitionV1` 和
`RoleSplitMetricAdmissionV1` 的命中都在 `hepta-types` 的定义、导出和测试中。
结合本次读到的 Agentd/worker 调用链，11 个角色的通用分化执行器仍缺一段集成。
该证据描述本次找到的调用点；外部消费者、宏生成与间接别名需由各自运行证据确认。

## 二、分裂已进入状态变换层，还需发布与行为检验

[`hepta-neuron/src/cell_split.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-neuron/src/cell_split.rs)
的 `CellStateSplitPlanV1` 可将已提交父检查点的时间、激活、活动、阈值和 eligibility
分配到子状态，最多 64 个子实例。每个维度要求完整、不重叠的分区。
从语义分裂契约接入时，recurrent 和 eligibility 必须明确为 Partition，
外部 optimizer 必须明确 Reset，映射摘要也要匹配。
Sparse 和 Population 两条内核路径已接入纯投影。

[`hepta-plasticity/src/cell_split_topology.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-plasticity/src/cell_split_topology.rs)
将 typed split 投影成已有 topology candidate，保留评价 subject。
实际 writer handoff、候选选择、发布、迁移、路由切换及 FinalUse 仍由既有 owner 承担。
后续工作应该把这段已存在的状态变换接到这些 owner，保留独立评价结果。
不能只通过增加一个角色标签或复制一份状态来验收“分化”。

跨角色转换的
[`cell_role_gates.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/codex-rs/hepta-types/src/cell_role_gates.rs)
已经区分 SameRole 与 CrossRoleExplicit，并绑定状态、端口、兼容性、谱系和评价 profile。
复制、分区、重新校验、重置与定制转换需要各自明确的语义。下一步验收应同时覆盖：
原状态是否守恒或按预算损失、旧写者是否停止、子代是否实际改变动作、旧任务能否保持、
回滚能否恢复同一个可验证父状态。

## 三、干细胞选择应固定什么

建议保留一份通用 stem 接口，先验证两个可学习实现族：

1. 共享编码加轻量读出、稀疏适配器和可累计统计量，适用于即时表征、寻址与终值读出。
2. 有时间、重置和 eligibility 的递推状态单元，适用于部分可观测、时滞与跨步任务。

独立账本、准入与确定性校验由宿主管理。它们不应计作必须训练的第三个神经模型。
角色、参数归属、状态槽、实例数量和物理进程数量分别登记；同一模型可以承担多个角色，
同一角色也可按负载部署多个副本。

仓内
[`SHARED_ENCODER_STEM_CELL_EXPERIMENT.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md)
和
[`shared-stem-multimodal-ndu-fastpath.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/design/shared-stem-multimodal-ndu-fastpath.md)
已要求比较现有 421M 编码路径、紧凑编码器与已经共享的强对照。
R12 的数值控制实验输入是 2 或 4 维状态，不能替代这个实际模型选择实验。
Laya 是仓内候选；是否保留它，要由真实模型、参数来源、tokenizer、精度、常驻内存、
端到端效用和 p95/p99 延迟共同决定。

分化的实质判据是额外专门化能否在未见任务上产生超过资源成本的因果增益。
应比较共享参数分槽、各职责独立参数和按任务动态分配，预算同时固定参数、状态字节、
通信、推理、失败搜索与最大并发。屏蔽一个现有节点后掉分，只能证明当前实现使用了该节点；
还需与同容量重训的合并实现比较，才能支持额外类型确有价值。

## 四、架构改造采取连续接入

R11 的实验分支包含显式 V4 宿主和旧 `terminal_host.rs`。
R11 报告当时的 main 本来就没有这些实验宿主。当前 main 也没有这套接口，
所以将 R11 的补丁直接套到当前 main 会误接 owner；不能把这种差异写成“main 删除了既有功能”。

R12 第一、二阶段使用当前 Agentd runtime actor、原 Observer、DurableInferenceControl
和学习 ledger：先保留同代已核验终态，再明确刷新 append 前驱，落盘 CommitIntent 后提交，
未知结果只查精确历史。这样把延迟信用接回当前执行链，保持现有恢复与写入边界。
后续有限只读动作 profile 继续复用 kernel operations 与 FinalUse，绑定已打开资源、
允许范围及真实选中候选，输出独立 action receipt。它与模型 terminal receipt 各有明确语义。

建议按三层组织后续工作：

| 层 | 负责的状态与操作 | 主要验收 |
|---|---|---|
| Cell 计算层 | 表征、记忆读出、预测、价值、局部更新与候选生成 | 算术、输入域、状态转移、模型质量、资源代价 |
| Circuit 编排层 | 信号时序、可见状态、边、预算、回返与实例生命周期 | 单拍因果顺序、并发一致、移除/替代干预、尾延迟 |
| Runtime owner 层 | 实际外部操作、准入、唯一写者、持久回执、发布与回滚 | 选择与执行一致、一次归属、未知恢复、旧状态与费用保持 |

已有责任边界可以承载高度灵活的 Cell system。当前最紧要的工作是接通这些层的证据链，
逐个替换没有质量证据的算子，再测分化与跨代改进。一次整体重写会丢掉已经得到验证的恢复机制，
也不会自动补出学习能力。

## 五、HIA 数值契约需显式版本化

本轮 HIA 三个学习内核使用 Q20、有界权重和最大 577 个内部特征，
外部控制观测宽度为 2 或 4。当前 Neuron 的相关状态与投影使用 Q24。
内部基函数宽度和外部共享编码宽度属于不同 ABI 字段，不能把 577 自动当成
一个合法的既有 512 维 encoder payload，也不能仅凭外部输入较短就宣称产物兼容。

接入时至少固定：观测与内部特征 schema、量化尺度、舍入方向、溢出域、权重及 trace 布局、
算子程序和编译器摘要、执行预算、父状态摘要、导出符号和恢复版本。
本轮已证明并实测具体数值内核；Gaussian 特征、数组传输、环境和随机性仍由明确的宿主操作实现。
真实 typed artifact 与模型 owner 的发布、加载和轮换需另行接入与验收。
