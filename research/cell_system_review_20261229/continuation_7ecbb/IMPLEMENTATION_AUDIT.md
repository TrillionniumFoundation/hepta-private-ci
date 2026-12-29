# 七族 Cell 当前实现审计与更新准入修复

日期：2026-12-29。固定基线：`a8119162d689c9b5ee950ff85bad29226a501c78`。
本文件记录当前源码的具体接口、调用断点和本轮修改，不代替全局开发计划。

## 1. 审计范围与证据

本轮直接阅读 `hepta-neuron` 的 Cell 契约、角色绑定、内核、混合分区、
推理、更新、持久 owner、历史读取、分裂投影，以及 Agentd 的配置、
Neuron 包装、运行安装和 Cell Split 编排；另核对 HCSN 研究实现。
路径清单扫描不等于全仓逐行语义审计；其他分支中的文件也不自动属于本基线。

当前源码已经包含 typed/mixed Cell 和 TemporalTrace V2。
此前报告中的旧 main 缺失状态不能继续用作本基线的结论。
同样，旧报告的 348、361、363、366 等测试数各有自己的固定源码；
这些数字不计为本轮执行，也不累加为当前 workspace 的通过数。

下文源码链接固定到上述 Git 对象；本轮补丁的最终提交由根任务交付记录标识。
执行结果必须绑定被测的三份文件；本报告中的源码检查不替代 Rust 编译和运行。

## 2. 七个功能族、十一种角色、十七个绑定

分类依据是 `cell_role.rs::CellFamilyV1::admits` 的实际 match。
每个族均可承载 Communication；它仍须绑定具体 family，不能作为重放通配符。

|族|专属角色|已有共同执行落点|独立能力仍需的材料|
|---|---|---|---|
|PERC|Representation|有界 `MultimodalStemProjectionV1`、`SharedEncoderOwnerV1` 和 role-bound kernel|有用的原始模态编码器、跨任务表征及真实消费|
|MEM|MemoryRead|Sparse/Temporal 状态；另有 `MemoryCellArtifactV1` 与整数 memory model adapter|事实来源、地址、撤回、检索收益和完整长期状态迁移|
|PRED|Predictor|typed kernel 的 prediction 通道、校准及普通 Cell 提交|条件预测质量、分布与误差到下游决策的有效联系|
|CTRL|Value、Decision、Planner、Router|合法候选掩码、校准、激活选择及成本后退|真实 NDU 估值、合法联合动作和任务语义的生产连接|
|VERIFY|Evaluator|role metric profile/evidence 绑定、输入及状态检验|独立评价数据、真实 outcome 和适应性选择的统计控制|
|ACT|ActionProposal|候选提议、推理准入、提交及精确重放|现有外部执行 owner 接线、独立结果和去重恢复|
|LEARN|Plasticity|`propose_cell_update<K>`、有界参数清单和 next-generation candidate|真实 learner、候选评价、采用及下一次普通请求消费|

十个专属角色加一个 Communication，形成十一种 role。
十个专属组合加七个 Communication 组合，形成十七个允许绑定。
这不是十七套算法，也不是七个不同的可学习动力学内核。

实际绑定检查覆盖 scope、cell、generation、parameter bundle、state schema、
objective、metric profile 和独立 evidence owner；对应定义进入 semantic identity。
新增角色字符串本身不会生成学习算法、状态格式或效果权限。

来源：[角色与绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/cell_role.rs)，
[角色契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-types/src/cell_role.rs)。

## 3. 已有的共同 Cell 执行链

`prepare_cell_step<K>` 检查固定定义、owner scope/frontier、时钟、完整候选集合，
再把 encoder 输出绑定到具体模型请求。
`infer_cell_with_clock` 经现有 inference.control 保留准入和实际队列测量。
`decide_cell<K>` 调用内核 transition，计算校准值、预算后退和完整合法策略。
`commit_cell_step<K>` 通过 owner 的原子提交保存状态与决策。

`CellPopulationRunV1::open_with_kernel` 对一个 run 固定完整定义表。
`step` 使用上述同一链；`recover_step` 只读回原准入的推理结果。
完成的原请求可以返回原回执，不能借新参数重写过去的选择。
`CellHistoricalCheckpointV1<K>` 与 witnessed history 已保留 checkpoint 类型。

这些是可运行的接口和持久机制。
`CellPopulationRunV1` 自身不构造生产 inference port，不选择模型，不采用参数，
也不使普通 Agentd 自动使用该 population。

来源：[共同执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/cell.rs)，
[population owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/cell_population.rs)。

## 4. 当前内核与 HCSN 的准确边界

当前具体 `CellKernelV1` 状态实现为 Sparse、TemporalTrace V1 和 V2。
`CellMixedKernelV1` 组合这三类，`CellRoleKernelV1<K>` 添加角色绑定。
包装或分区调度不增加新的数值内核。

`HcsnPenPhaseV1` 已有固定 24-cell、8 点 PenDigits 序列的原生模型读取和预测；
每次 `predict` 从零状态开始，未实现上述 durable `CellKernelV1`。
`HcsnClockCheckpointV1` 提供显式时间与区间规划，文件说明其并非数值内核。
`HcsnShadowReadoutV1` 读取固定七特征 ridge head；特征生成和采用在接口之外。

研究 `tools/hcsn/direct_stem_20261227/upstream/model.py` 则实现另一具体动力学：
输入决定的冻结 Erlang rate、两状态仿射 map、顺序或并行 scan。
同层 rate 不依赖该层上一边界是仿射可组合性的前提。
这份 Torch 原型和 Rust durable Cell 不是同一个已经安装的执行实现。

优先工程出口是为选定 HCSN 数值 profile 提供版本化 checkpoint、参数身份、
时钟、状态布局和重放契约，再进入既有 owner；不应把所有 HCSN 变体混为一核。

来源：[sealed kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/cell_kernel.rs)，
[mixed kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/cell_mixed.rs)，
[PenDigits HCSN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)。

## 5. 本轮实际修复：InferenceOnly 仍进入 learner

基线的 role seal 已绑定 `CellCapabilityProfileV1.update_mode`。
但 `propose_cell_update` 的真实入口没有检查该字段：
InferenceOnly 配置仍会调用 learner，并可接收 NoUpdate 或 Candidate。
现有 typed update 测试默认使用 OutcomeProposal，未覆盖这一反例。

本轮修改仅涉及以下三份现有文件：

- `codex-rs/hepta-neuron/src/cell_role.rs`：在 crate 内共享既有不可变 role 描述。
- `codex-rs/hepta-neuron/src/cell_update.rs`：在调用 learner 之前拒绝 InferenceOnly。
- `codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs`：补实际持久 owner 回归。

使用现有 `CellExecutionError::InvalidInput`；没有新增 authority、kernel trait，
没有改变历史 journal 编码或角色摘要规则。
未绑定 role 的 kernel 保持原更新行为；三种允许更新模式继续走原准入链。

新增测试先通过真实 owner 提交两步状态，再请求更新。
typed V2 与 mixed V2 两条路径均要求：learner 零调用、完整 checkpoint 不变、
journal 和 witness 字节不变；冷重开之后仍拒绝。
NoUpdate 与 Candidate 两种假定 learner 回答都不能越过调用前的模式检查。
既有正向测试覆盖 OutcomeProposal、OnlineConstrained、BatchCandidate。

本地 `git diff --check` 已执行通过。
ROG 独立验证先把新增测试配原准入谓词，确认两条测试均失败；再恢复冻结补丁，
`just test -p codex-hepta-neuron --locked --retries 0` 实测 368 通过、0 跳过。
随后 `just fix -p codex-hepta-neuron --locked` 与 `just fmt` 均以 0 退出，
三份文件字节均未变化；没有在 fix/fmt 后重复运行测试。
执行命令、源码 SHA256 和日志见 [本轮验证回执](rust_validation/VALIDATION_RESULT.json)
与 [日志清单](rust_validation/LOG_MANIFEST.json)。这不是旧报告测试数的复用。

## 6. 尚未连接的普通宿主链

Agentd `config.rs` 允许显式注入 intelligence invocation provider；
默认配置为 None，`runtime.rs` 只安装实际提供的对象。
对当前审阅的 Agentd 源码调用搜索没有发现 `propose_cell_update` 的普通调用。
其中的 `AgentdNeuronOwner` 包装旧 `NeuronRuntime` 与 inference.control，
不能据其存在推断 `CellPopulationRunV1` 或真实 Cell learner 已进入启动路径。

完整出口仍应包含原始 objective 材料、实际选中内容、native Driver、
独立 Outcome、Credit、候选、未来评价、采用或保持及下一次真实消费。
没有这些原始材料时，以固定字段填满 provider 不能关闭该缺口。

来源：[Agentd Neuron 包装](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-agentd/src/neuron_runtime.rs)，
[配置入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-agentd/src/config.rs)。

## 7. typed split 仍有独立的精度与迁移缺口

`CellStateSplitChildV1` 固定保存 temporal、activation、activity、threshold、
eligibility 五组 Q24 向量；实际投影来自 Sparse 和 population_v2 checkpoint。
此载荷不含 TemporalTrace V2 的权威 `trace_q61: Vec<i128>`。
typed 执行、typed 历史和 typed 更新已完成，不代表 split/迁移也已泛型化。

V2 读出使用 `trunc(trace_q61 / 2^37)`，它不是可逆状态编码。
例如存储值 1 和 2 投影后都为 0；下一步 transition 仍使用原低位。
因此把 `trace_q24()` 送入旧 split 载荷会损失状态，不能宣称精确恢复或迁移。

下一阶段需要版本化的每内核迁移合同，明确 parent checkpoint、子状态、
参数和新 generation 的绑定，以及重放、拒绝与回滚。
V2 的分裂必须保留所选坐标的完整 i128 状态；其他内核另行定义映射。
现有 Q24 split 合同仍按其原有数值意义保留。

Agentd `CellSplitExecutionOwnerV1` 已编排 artifact、migration、shadow、
独立选择、final-use、fence 和 route cutover 七步。
其外部 ports 没有在 Agentd 启动时安装；阶段编排不能替代真实迁移实现。

来源：[split 载荷](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/cell_split.rs)，
[V2 精度状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)，
[split 编排](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs/hepta-agentd/src/cell_split_owner.rs)。

## 8. 预算与并发检查的适用范围

普通 Cell 的数值预算由 frozen definition/runtime 和 prepare/decide 检查：
input bytes、deadline、queue age、resident、transient 和 checkpoint bytes。
role profile 的 resource-budget、端口、schema 等 digest 是身份，
其原始语义仍须由 host 解析并连接；摘要本身不含可执行的预算数值。

更新请求携带 immutable dataset、trainable mask、base bundle 和 quota。
同步 `learner.propose` 返回后核验所报告的步骤、时间与内存，
这不等于该函数本身可以中断超时训练；实际资源约束由学习 job owner 执行。

本轮也核查了更新前后的 revision/checkpoint 未逐字段比较这一情况。
内置 owner 的提交需要 `&mut self`，更新入口只借用 `&owner`；
没有发现内置调用允许 learner 同时修改该 owner 的真实反例。
更新输入又不以当前推理 checkpoint 为训练数据，因此合法并发推理推进状态
不必使固定 dataset/base bundle 的候选失效。本轮未增加全快照相等限制。

## 9. 下一阶段最小交付次序

1. 用准确源码完成本轮更新准入反例和修后验证，再发布补丁。
2. 选定一个 HCSN profile，接入 typed checkpoint、真实 owner 与冷重放。
3. 以相同 owner 接真实 dataset/learner 和后继消费，保留独立评价。
4. 为 V2/HCSN 补精确迁移合同；验证 split、拒绝和回滚的实际状态。
5. HIA 实现上述稳定数值与状态 ABI，并分别验证机器执行和 host 消费。

七族角色绑定、数值恢复、模型训练、真实任务收益和改进器自身增益是不同验收项。
本轮修复关闭一个更新调用前的合同缺口，完整生产学习和一般 RSI 仍待实证。
