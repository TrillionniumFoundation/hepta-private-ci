# 生产 NDU / Neuron / encoder / completion 语义审计

## 结论

这两个固定树尚不能被描述为“原始四模态输入经真实 encoder、递归 NDU 最优控制、动态输出选择到实际完成”的一条已验证生产链。已有大量可复用的真实实现：持久 Cell 推断、实际 Q24 head 计算、有限 generation 控制、Native 模型调用与终态关联，以及终末学习数据捕获/发布。主要缺口是这些实现之间的真实数值 producer 和调用适配，而非再创建一套 owner 或补更多回执文件。

本次最重要的版本纠正是：main 的 Agentd NDU/intuition 可行集接合缺口在 research 已修复。研究的私有 receipt 不能由 caller 注入或跨 prepare 重放；没有找到可达的“同 ID 旧 receipt 在新资源快照继续被消费”路径，因此不提交会破坏合法 deferred context 的重复修补。尚缺的是从真实当前输入、Cell、完整 action/profile 及资源测量生成阶段数值的生产 invocation / per-step provider。

研究 320 叶实验的 η=5 root moment、实际只读 context planner 的“验证记录数/编码字节”、通用 Q32 多轴 NDU evaluator 和有界 recursive / entropic 控制是四种不同接口与目标，不能互相代称。本次有限策略表、Q32 抽签、Q52 law 消费或局部 HIA 资格，不证明完整生产多模态系统已经实现。

## 1. 固定版本与阅读覆盖

- main：cc50d7e0cabefe53f9da8f02d29b139f72107122。
- research：39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232（research/ndu-completion-control-20261219-ec2b）。
- 原全 tracked tree 库存：main 18,464 blobs / 313,292,620 B，research 27,415 blobs / 876,253,679 B。这是身份/分类库存，不是语义审计计数。
- 本阶段新增/重新明确范围的阅读记录 120 条、对象字节总和 1,606,061 B：104 条全文语义、3 条全文测试源码、5 条完整保存记录、4 条全文父源加精确差分、4 条明确的部分范围。这里的记录数含不同版本，不代表 120 个互异功能。
- 复用前次 22 + 36 条记录，逐条保留旧范围；“只取过全文”或“只读模块名”没有升级成全文语义审阅。新 Cell 候选另审 7 条 / 57,118 B；不与已发布生产代码混算。
- 两份 MODULE_INVENTORY TSV 完整列出约定九个 crate 的 src 库存并集 541 个路径（main 508 / research 528）；每行直接连接实际读记录，无记录的文件明确 unread。这个并集有 437 个同字节、58 个双侧不同、33 个仅 research、13 个仅 main。
- 本阶段没有 H、Cargo、模型调用、训练、候选 import/AST、宿主写或 ref 变更。所有报告仅保存 immutable blobs 并完整读回。

排除规则：不扩读 vendor/generated、无关二进制、重复研究回执及不相关密码学方向。九个 crate 之外的直接依赖、文档和研究训练源码仅按 READ_COVERAGE 明确列出的文件计入。没有“全仓语义已读完”的结论；未读相邻模块和部分 inline tests 在库存/范围中保留。

## 2. 三条实际调用链与一条规范目标

### A. 已有生产只读 context 选择链

[codex-rs/hepta-agentd/src/cognitive_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-agentd/src/cognitive_context.rs) 的已读调用段取得真实经过验证的记录与编码 context，进入 [codex-rs/hepta-control-plane/src/planner_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-control-plane/src/planner_context.rs) 的 plan_observed_context，再经过 [codex-rs/hepta-control-plane/src/planner_ndu.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-control-plane/src/planner_ndu.rs) 的 evaluate_prepared_plan_with_ndu。

该 profile 的 utility 来自验证记录数量，resource 来自实际编码字节；候选是 read/abstain。原源码核 profile/objective/owner/candidate 覆盖与硬预算，最终仍是无执行权限的 plan。它确实调用 NDU evaluator，但不是神经生成质量、η=5 entropic CE 或学习得到的全局 continuation value。

### B. Agentd canonical 七 owner 链

[codex-rs/hepta-agentd/src/intelligence_ingress.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-agentd/src/intelligence_ingress.rs) 的 AgentdIntelligenceInvocationProviderV1::build 接受已认证 ObjectiveStart handoff，构造 request、stage inputs 和 intuition product。[codex-rs/hepta-agentd/src/intelligence_invocation_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-agentd/src/intelligence_invocation_worker.rs) 保留原绝对 deadline 与 worker 槽。

[codex-rs/hepta-agentd/src/intelligence_product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-agentd/src/intelligence_product_runner.rs) 核 durable run/snapshot、body generation、完整 utility/legal candidate 集与 canonical intuition 顺序；[codex-rs/hepta-agentd/src/intelligence_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-agentd/src/intelligence_product.rs) 的私有 AgentdOwnerPortsV1 实际依次调用 NDU evaluator、neural tick、intuition、context/evaluator 等原 owner。

这一链使用真实 evaluator 和当前性门，但 stage 数值来自 host provider。NDU 阶段并不自动调用 encoder 来预测全部候选 joint law；SparseTick 的 drive、预测/校准等也不因 snapshot digest 存在就成为已认证学得模型。已读 state/config 安装段中 provider 默认 None，需 host 显式配置；本范围未找到把真实全模态输入端到端填入这些数值的具体生产实现。这是限定范围的接入缺口，不是从全仓名称搜索推导的全局不存在证明。

### C. 已有真实 Native generation 链

研究 CLI 的 output-generation 分支调用 AppServerModelDriver::run_generation / run_generation_exact_candidate。原 [codex-rs/hepta-infer-worker-host/src/native_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-infer-worker-host/src/native_generation.rs) 与 [codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs) 构造 GenerationExecutionSessionV1，使用 host 提供的有限模型和原 Native owner 执行。

[codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232/codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs) 当前接受 text/JSON string-field profile：按实际输出解析字段 mask，状态/transition probability/utility/cost 由 host 给定。它的“完成”是该有限任务定义的结构完成；不认证图像、音频、视频 decoder 或语义质量。

V2 exact-candidate 的 Emit 封存最近一次真实 refinement 的字节与 durable Native record，不再为 Emit 重新调用 provider；原异常、取消、未知终态及 FinalUse 路径保留。CLI 没有通过库导出就自动切换为 GenerationWorkerSessionV1 / SharedFeatureBatch。新 Cell/library adapter 是另一条明确的 opt-in 接合，仍需实际 caller。

### D. 规范中尚未闭合的真正递归 NDU

[docs/learning/NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/docs/learning/NDU_FBSDE_SPEC.md) 定义扩展状态、belief / preference、forward drift/diffusion、conditional moments / Z、backward utility 与训练/冻结/验证要求。它是应实现的目标合同，不能以该文件完整或某个同名模块存在当作已经运行。

代码中的 [codex-rs/hepta-ndu/src/recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-ndu/src/recursive.rs) 实际只对已给定的有限单条路径计算 Q32 递推：
U[k] = project(instant[k] + discount[k] × U[k+1])。
terminal、instant、discount 和路径已经由外部给定；不拟合转移、过滤 belief、学习偏好或搜索策略。原 [codex-rs/hepta-ndu/RECURSIVE_UTILITY.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-ndu/RECURSIVE_UTILITY.md) 也明确这一边界。

## 3. 从输入到完成：逐边实现、证据与断点

| 边 | 已有实际源码/符号 | 已实现的关系 | 仍需提供的事实 |
| --- | --- | --- | --- |
| 原始输入 → encoder feature | shared_encoder、multimodal_stem；Cell CLI 的 IdentityEncoder | 有界不可变 feature、encoder/input/normalization identity；CLI reference 直接复用 Q24 输入 | 真实四模态 encoder、统一状态语义和被当前运行消费的权重/预处理来源 |
| feature → 初始/持久 Cell 状态 | NeuronRuntime bootstrap/recover、runtime_binding、CellOwner | journal/witness、固定 runtime tuple、checkpoint、显式 reset 与 incarnation | 这些状态是否足以预测目标事件；不能用 digest 代替 belief 充分性 |
| 当前状态 → 前向转移 | sparse、population_v2、Cell prepare/infer/decide/commit | 真正的 Q24 抑制、top-k、阈值、eligibility、驱动更新；真实 inference-control 可调用模型 | 校准过的 drive/prediction；V2 population 不能自动视为 V1 runtime 同构 |
| 状态 → continuation Q / utility | joint_world_model、joint_entropic、有限 generation DP | 给定经验 joint atoms 的 CE，或给定有限 transition model 的有界最优动作 | 同真实信息集的完整 law、反事实覆盖、数值/统计误差、真实物理费用 |
| utility/risk/resource → feasible candidates | evaluate_candidates_with_policy、authenticated owner | 聚合、硬门、Pareto、可选 Q32 scalarization；研究已修全部 fast path 配置校验 | 数值由真实当前 producer 生成，而不是仅有非零来源 digest |
| feasible candidates → intuition choice | research 私有 utility_evaluation.take | 同次 evaluated/rejected 门，允许非 advisory winner 的另一个可行候选 | 真实 invocation provider；不能暴露跨 run receipt setter |
| 当前 Cell → generation observation | 新 GenerationCellObservationV1 / execute_with_cell_sequence | 真实 readback/witness、完整输入与当前状态绑定，再委托原 execute | Native CLI 的 per-step provider、Cell candidate/action catalog 的明确映射 |
| action → 模型实际返回 | Native AppServer driver 或 InferenceWorker<ModelDriver> | 原 request/worker/model/grant、实际终态、费用与错误保留 | 各真实 backend/权重/运行库、observational memory 与事前硬上界的准确口径 |
| 实际返回 → completed output | 原 task validator、GenerationExecutionSession、Native exact-candidate | 同次 output digest、原任务定义、一次 completion、未知不得升格 | 四模态 decoder/时序/媒体校验；text JSON mask 不能代替它们 |
| 已完成输出 → 学习记录 | native_terminal_learning / durable_learning | 独立 Observer、真实 durable 输出关联、先保存 intent/签名字节、原 owner append | 有效 reward/quality 标签、学习目标、下个冻结模型；completion 不等 usefulness |
| 学习记录 → 新冻结参数 | shared_terminal_cell / owner_terminal / learned | 已有终末 tabular 拟合、artifact 发布/加载/predict；CellUpdatePort 提案合同 | 神经 recursive NDU/encoder/Q learner 和独立验收；不在 live owner 中静默更新 |

逐文件完整身份、读取范围和候选/生产区别在 READ_COVERAGE.json。上表不是一条已经合并且实际执行的路径；它准确指出当前能够连接的边与缺失 producer。

## 4. 目标函数不能混用

| 模块或路径 | 实际目标/数学对象 | 有界范围与不能推论 |
| --- | --- | --- |
| context planner | 验证记录数效用；编码字节资源 | read/abstain；不代表神经生成 NDU |
| 通用 NDU evaluator | 多轴 Q32 contribution、风险/资源上界、Pareto/可选线性 scalarization | 不内置 root CE 或 η=5，不自动测量 MAC/内存 |
| recursive.rs | 已知路径的投影 affine backward recurrence | 不求解一般 stochastic FBSDE 或动态最优策略 |
| generation_control/completion | ExpectedValue 或 host 固定 risk_aversion 的有限动态规划 | state≤256、horizon≤32、budget≤4096；全部正概率后继需可完成，不等真实 decoder |
| joint_entropic | 经验联合 reward/next-state count/N 对固定 target continuation 的 entropic backup | 保留 reward-transition 相关性；numerical/population bounds 明确未提供 |
| 320 叶 digits 研究 | M=Σp·exp(−5r)，J=−log(M)/5；P1078 与 C512/Wε 分开 | 固定模型/数据/布局，F64 surrogate 和后验保存值认证分别报告；不是生产默认 |
| HCSN 训练工具 | 固定 166 参数 reference 的分类交叉熵与 AD/JVP/FD 对照 | 非 η=5 风险 CE，不等生产 CellUpdatePort 已采用 |

生产有限 generation 模型确实包含 entropic 选项，但“有 entropic API”不等于正在运行本轮 η=5、320 叶模型。要复用，必须逐项绑定状态、action、joint outcome、真实信息集、费用、终末定义与该数值 profile。经验 mean reward 与 next-state 频数的独立模型不能替代保留相关性的 joint model。

同样，canonical_continuation.rs 的 continuation 指暂停/恢复执行流程，不是一个学得 Q 值。weight_edit.rs 的 ContinuationQ/NduValue target 枚举只限定声明的 decoder/编辑语义；没有证明所给 target 是真实 continuation 或 NDU。

## 5. Belief、状态与训练：已有实现的准确位置

[codex-rs/hepta-neuron/src/sparse.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/src/sparse.rs) 有实际 Q24 状态演化；[codex-rs/hepta-neuron/src/memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/src/memory_model.rs) 有实际两层 int16 memory 模型，但 prediction 为零的 reference 路径不能称为已学会 belief。[codex-rs/hepta-neuron/src/task_head_native.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-neuron/src/task_head_native.rs) 有真实固定 head 计算，同时明确 zero-state、text/image presence 和 SHADOW_ONLY 范围。

[tools/hcsn/digital_read_before_20261031/native/policy.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/digital_read_before_20261031/native/policy.rs) 的 48→32→7 网络确实输出六个 action Q 与一个 belief sigmoid，并在该工具的 owner 中使用；这是实际存在的研究路径，不应写成“仓库完全没有 Q/belief”。它尚未成为上述普通 Agentd/Native 生产链的 calibrated provider。

[tools/hcsn/qvi_sensitivity_20261221/train_compare.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/qvi_sensitivity_20261221/train_compare.rs) 真正实现固定 HCSN 的 reverse/JVP/central finite-difference 训练对照；[tools/hcsn/qvi_sensitivity_20261221/training_preflight.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/tools/hcsn/qvi_sensitivity_20261221/training_preflight.rs) 有精确样本/坐标预检。源码存在且已全文读，不在本次静审中宣称运行通过。该训练目标是分类 CE，训练/development 数据和已曝光范围在原实现中明确，不能替换为未暴露 holdout。

生产已有 [codex-rs/hepta-agentd/src/shared_terminal_cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-agentd/src/shared_terminal_cell.rs) 的 train/train_bound → 原 owner 发布 → pinned load → predict，以及 [codex-rs/hepta-bellman-operator/src/owner_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-bellman-operator/src/owner_terminal.rs) 的当前真实 Ledger 数据绑定。最新补读的 [codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cc50d7e0cabefe53f9da8f02d29b139f72107122/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs) 已把真实 Native 输出接到独立 Observer 和原学习 ledger；冷恢复仅查询原 attempt，不重复 model/teacher/sign/append。应复用这些机制，不能另造一个会重采样或丢失未知 append 的学习框架。

尚缺的具体实现是：把真实可观察状态和完整 joint outcome 形成可训练目标、产出受既有 CellUpdatePort/下一 generation 合同约束的神经参数候选，并在独立评估后采用。塑性/eligibility、affine edit、target schema 或 artifact registry 本身都不完成这一步。

## 6. Main / research 差异与真实回归

1. main intelligence_product 只保留 NDU digest，intuition 没有消费那次 evaluated/rejected 集；research 已用私有 Option<NduEvaluationReceiptV2> 保存并 take，一次选择严格属于同次可行集。
2. research runner 另核 body generation、完整 utility/legal IDs 与 intuition canonical order。合法 deferred evaluator 在真实 context 形成后取得签名证据；不能加错误的“所有阶段必须共享此前虚构 context digest”门。
3. main scoring 在 score_frontier 内才校验 scalarization；research 已把校验移到所有 evaluator fast path 和 owner.open，同时拒绝不合法逐条数值。
4. main ordinary worker run 的总 resident accounting 与 research 已修版本有精确差分；不要重复新补丁。main 的 staged Cell 相关模块又有 research 固定树缺失的部分，不能把整个 main 或 research 当作对方超集。

本报告 EVIDENCE_BRANCH_DELTAS.json 保存这些实际旧/新 pin 和零模糊双向 delta；这是审阅证据，不是建议盲目应用整个差分。

真实历史回归固定在 59395d7289d05f54dd4830a0a5c2d1843af79cd3：三个指定测试实际 3/3 PASS，其中包括 intuition_cannot_select_an_ndu_rejected_candidate，另两个是原四 journal 资源/终态用例；453 项被过滤而未运行。REPORT、RESULT、TEST_COUNTS 全文已核。当前 signed tests 的完整 blob c068b1e7a21215c6e62771ed132c7c6bd4187fe7 与该历史版本相同；当前 product/runner 则有后续 deferred/deadline 等差分。因此既不能抹掉真实 PASS，也不能把它扩大成当前整个 HEAD 或全部 9 项 signed tests 通过。原早期 fixture 失败仍保留，不重分类。

## 7. 最少必要接入次序

### 第一项：在原 Native loop 实现真实 per-step provider

复用原 AppServerModelDriver、GenerationExecutionSession、NDU evaluator 与 FinalUse owner。每次真实输出形成当前 JSON-mask 后，provider 从当前 Cell readback、完整 session snapshot、冻结 action/profile 与当前资源事实形成这次候选输入；NDU 结果只用于本次可行选择，缺事实或陈旧则拒绝。保留原 deferred context 与评估职责，不暴露私有 receipt，不扩大 grant。

最有意义的新增验证是：同 candidate ID 但实际输入/资源发生变化时重新生成这次输入；资源拒绝候选不能被重新注入；合法非 advisory 可行候选仍能通过；真实 output/Cell/decoder 不匹配、取消/未知或 pending 时不得 completed。旧私有 receipt 重放已被原阶段结构排除，不为字段名字再造反例。

### 第二项：实现一个真实 encoder/backend/profile 接点，再扩模态

新 Cell/library adapter 负责已提交 Cell 状态到原 worker session 的类型化关联，详见 CELL_JOIN_NARROW_REVIEW_ZH.md。它保留 currentness 和 completion，却不自动提供 raw-media encoder，也不把 Cell advisory candidate 映射成 NDU action。

应先接一个现有真实 backend 的完整输入与 task validator，计入 encoder、模型装载/驻留、路由、decoder 与未知失败成本，验证同一个 CLI/owner 路径完成。当前 audio callable 和 Python 文件案例只能支持各自已声明范围；不能用它们代替 Rust crate、真实模型或全部四模态的实际成功。

### 第三项：在明确目标 profile 下连接学习和状态估计

复用已有 terminal capture/ledger/source-policy/artifact owner 与 CellUpdatePort；明确选择有限 expected/entropic target 还是规范递归 NDU，绑定真实 rollout law、独立 outcome 与状态表示。先检验目标/状态是否充分、输出是否可完成、费用是否真实，再谈训练优化。不能把固定表上的 LP 最优或损失下降当作通用动态控制改善。

## 8. HIA 与本轮有限实验的证据边界

已读 HIA Root 记录支持的是固定机器字/局部指令窗口/已声明前置条件与有限模型参数搬运等范围。它们不补上真实 encoder 的 provenance、完整 caller/frame/nonalias 前置证明、全模型执行、四模态 decoder 或硬件/原子发布证明。

本审使用的七列重评分、root dispatcher 与条件 Q32 Root review 也只支持其固定 P/C、完整策略表和明确数值/费用边界。不能把本次保存表消费者程序终态为 0 等同新的科学门通过；应等 Root 对完整实际结果逐项核收。没有从已曝光外部数据推导新的调参或 holdout 结论。

## 9. 本轮没有提交重复生产补丁

确定的旧 main 缺口在 research 已有实现，私有 receipt 的当前重放路径又被实际阶段约束排除。因此本轮交付是可直接用于接入的证据和最小工作次序，未复制 owner/validator，也未修改 main、FinalNativeV3 或任何科学基线。runtime_hia 正在处理的 Native per-step provider 与 Cell 合流保持单一实现方向。

附带窄审 audio fixture 的 json! 分段修复：固定父/候选的 4 hunks +10/−2 可以双向精确重构，原 44 字段及后续 12 测试字节保留；这一源码结论不冒称 Cargo 已通过，独立记录在 AUDIO_FIXTURE_SPLIT_REVIEW.json。
