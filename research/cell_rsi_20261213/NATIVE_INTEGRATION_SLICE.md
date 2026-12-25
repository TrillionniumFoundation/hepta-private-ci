# 原生 MEM/PRED/CTRL 联合学习的最小完整接入切片

> 静态审查基线：`TrillionniumFoundation/hepta-private-ci` 的固定提交 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`。本文没有修改仓库，没有运行测试、拟合、实验、daemon 或外部服务。以下“已实现”只描述读到的源码及其调用关系，不证明部署状态或实测效果。

## 1. 结论与审查边界

**现有主线值得保留；需要补的是一条真正消费 Cell 输出、训练不可变候选、联合评估并在正常运行入口采用完整回路的调用链。** 不能把接口存在、进程可选服务存在、测试中组合成功、正常产品默认启用，视为同一件事。

源码存在三组不同成熟度的能力：

1. 正常 `ObjectiveStart` 路由可以进入 canonical intelligence；但其中 `collect_neural_signal` 当前直接执行 `sparse_tick`，不是通用 Cell 的推理、状态提交和学习链。现有输入提供者接口和产品 runner 是可配置接入点；本次全 `codex-rs` 名称检索未发现仓库内的具体产品 `AgentdIntelligenceInvocationProviderV1` 实现。[入口] [产品端口] [配置]
2. shared-terminal 服务有真实的 `Freeze → Train/TrainBound → Publish → Load → Predict` 处理代码、源数据复核及 artifact owner 接入；daemon 在收到 bootstrap 后会启动这个服务。它是一条受限的表格式终端学习能力，不能被抹成“没有学习代码”；但本次检索没有找到普通生产调度器构造训练/冻结/预测请求的调用链，也没有发现默认 CLI 配置该 bootstrap。[终端运行] [终端拟合] [终端发布] [运行时]
3. 通用 Cell 推理、更新提案、路由、参数 bundle CAS 和 iteration ledger 都有实现。但本次查到的普通产品源代码没有把这些拼成七职责的原生在线循环。尤其 `CellUpdatePortV1` 需要真实 learner 实现，`IterationLedgerV1` 记录状态而不自动执行改进，`CellParameterBundleOwnerV1` 是内存容器而不是持久化的活动回路 owner。[Cell推理] [Cell更新] [bundle owner] [迭代记录]

本报告主要审查 `hepta-neuron`、`hepta-agentd`、`hepta-intelligence`、`hepta-learning-artifacts`；为追踪真实终端结果，额外读取 `hepta-infer-worker-host` 的两个 learning 文件。检索覆盖固定提交下的 `codex-rs`，不是对全部语言、宏展开、外部宿主或实际部署做不可达性证明。没有重复 roleV2 的词法审计。源码与有界查询清单见同目录 `NATIVE_INTEGRATION_SOURCE_SEARCH.json`；完整命中输出保存在 `native-integration-source/`。

## 2. 正常入口目前具体调用了什么

### 2.1 从用户任务到七 owner 的现有入口

`codex-rs/hepta-agentd/src/objective_runtime.rs` 中 `ObjectiveRuntimeHost::submit`先发布并读回 durable RunStart、复核认证状态，随后对 `Compiled` 分支调用 `AgentdState::start_canonical_intelligence`。若 canonical 未配置，代码存在兼容路径；启动恢复也明确阻止把已配置但未完成交接的 canonical 运行悄悄降级到兼容路径。[入口]

`state.rs::start_canonical_intelligence` 依次取出 host-owned runner/provider、调用 `provider.build(identity, record)`、验证 invocation、执行 `prepare_for_run_start`，再通过 `authenticate_canonical_intuition` 绑定现有 policy owner 的认证与学习回执，最后为 coordinator 和 context attachment 绑定同一 RunStart 身份、generation、fence、deadline。接口不允许请求正文自己携带一个任意模型或可信 owner 来替换这些边界。[状态入口] [调用材料] [策略服务]

`intelligence_product_runner.rs::prepare_with_run_fence` 建立 evaluation session，在有界工作线程中构造 `AgentdOwnerPortsV1`，调用 `prepare_intelligence_run`；`canonical_continuation.rs` 按 Objective、Utility、Neural、Prompt、Intuition、Context、Evaluation 的顺序调用端口，并在每个调用前后复核该 owner 的 current binding。[产品 runner] [canonical 顺序]

这里的七个 owner 是 `objective.compiler`、`utility.ndu`、`neuron.runtime`、`prompt.optimizer`、`intuition.policy`、`context.compiler`、`learning.eval`。它们是现有治理与产品边界，**不是** PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 七种细胞的现成一一实现。[canonical快照]

### 2.2 关键数据流断点：回执相接不等于神经输出影响动作

`AgentdIntelligenceOwnerInputsV1` 在运行前就包含 `neural_config`、`neural_tick`、`neural_previous`、`prompt_request` 和 `intuition_request`。`AgentdOwnerPortsV1::collect_neural_signal` 调用 `sparse_tick` 后只返回 checkpoint digest；`decide_intuition` 从原先装入的 `intuition_request` 调用 `decide_calibrated_v2`。这份实现没有把新得到的 MEM/PRED representation 编成 CTRL 的打分输入。各 stage 的 predecessor digest 构成审计链，但仅靠这条摘要链，不能证明上游新表征已经改变下游策略。[产品端口]

因此最小改动不是在 `collect_neural_signal` 中插入一次推理就宣称闭环完成。需要一个 host-owned 执行适配层，把实际、已提交的 Cell 输出及其源前沿，显式送到 CTRL 的评分材料；随后让现有 intuition policy owner 对完全相同的候选顺序、分数、校准、模型绑定和实际 propensity 进行认证、提交。当前 `authenticate_canonical_intuition` 会比较 canonical 决策和产品 owner 决策，这个一致性检查必须继续成立。[产品端口] [策略服务] [策略 owner]

### 2.3 默认二进制与可选组合必须分别表述

| 源码入口 | 真实现状 | 对第一条完整链的意义 |
|---|---|---|
| `main.rs`、`AgentdConfig::with_intelligence_product_runner` | CLI 可从 authority 参数构造 runner；`with_intelligence_invocation_provider` 是额外宿主注入接口，名称检索未发现具体产品实现 | 需要补受信 composition bootstrap/provider；不能只设置 runner 就报告默认可运行七 Cell |
| `config.rs::with_shared_terminal_runtime`；`runtime.rs::run` | bootstrap 验证 agent 身份和与 intuition host 共用的 learning sink；`run` 在配置存在时启动 owner | 能复用真实生命周期；默认值和 CLI 没有构成自动训练服务的完整配置链 |
| `AgentdNeuronOwner::new/tick` | 包装长寿命 `NeuronRuntime` 和 `NeuronInferenceControlPort`，`tick` 可调用 `tick_with_inference_control` | 是可用适配器；本次命中只有定义/导出/测试，没有正常启动方创建并驱动它 |
| `infer_cell`、`infer_cell_with_clock`、`propose_cell_update` | 具有执行与校验逻辑 | 本次没有发现非测试产品调用方把它们放入 ObjectiveStart 回路 |
| `AgentdState::submit_parameter_plasticity_v1` / topology 同类接口 | 能把请求送入附着的 plasticity owner；CLI 有相应 bootstrap 参数 | 接收治理提案，不等价于自动生成训练候选或选用新权重 |

上述结论来自实际函数体以及 manifest 中 `native-owner-wiring`、`bootstrap-callers`、`neuron-product-callers`、`plain-invocation-provider-name`、`cell-callers` 等查询；没有使用文档里“implemented=false”作为无代码的依据。[配置] [CLI] [运行时] [神经 owner] [plasticity运行]

## 3. 已有通用 Cell 和学习接口的真实能力

| 边界 | 已存在的函数与作用 | 尚缺的产品连接 |
|---|---|---|
| 推理准入与恢复 | `prepare_cell_step`；`infer_cell_with_clock` 先 `CellStateOwnerV1::admit_inference`，后 dispatch，并记录真实 host queue age；`recover_cell_inference` 按原 admission readback，不重新派发不确定操作 | 正常宿主到实际 inference.control backend 的 `NeuronInferenceControlPort` 实现、对应 readback、确定的 Cell encoder 与运行预算 |
| 决策与状态提交 | `decide_cell` 生成 advisory policy/state proposal；`commit_cell_step` 进入 owner；`CellOwnerJournalV1` 将单 scope 的 state、receipt、matching admission 收口到同一 durable commit | 七职责的宿主调用、跨 Cell 因果边与完整回路身份；单 Cell 提交不自动成为多 Cell 一次事务 |
| 更新提案 | `propose_cell_update` 验证基础 bundle、下一代 generation、dataset/mask/credit 摘要、源前沿、允许参数与报告的预算结果，调用 `learner.propose` | 实际 `CellUpdatePortV1` learner、摘要到已冻结数据的解析、实际预算执行与测量、候选 payload 持久化 |
| 迭代记录 | `IterationLedgerV1::append_candidate/transition/from_snapshot` 有有界记录、状态转换和证据绑定 | 真实的候选生成、评估、选择、执行调度器；记录本身不完成任何学习步骤 |
| 路由 | `CellCircuitRoutePolicyV1::build/evaluate_route/evaluate_selected` 真的计算 route 和所选 head，并绑定输入及 roster 摘要 | 正常 caller、route 的 durable 先行记录、回路快照闭包；现有 route 要求 branch 与 router 的 encoder/generation/input width 一致 |
| bundle | `CellParameterBundleOwnerV1::publish` 对内存 head CAS，支持精确重放和新 generation 回滚记录 | 持久化恢复、完整回路活动指针、与现有 artifact owner/selection/会话的真实接入 |

证据来自 [Cell准备决策] [Cell推理] [Cell更新] [Cell类型] [Cell日志] [迭代记录] [Cell路由] [bundle owner]。`NeuronInferenceControlPort` 全树查询发现的非测试具体实现 `ReceiptPort` 只是把已获回执重新包装给统一验证逻辑，并非连向 worker 的产品 backend。不能把它计作缺失 backend 已闭合。[推理端口] [Cell推理]

另一个必须明确的类型边界是：当前 `CellOwnerSnapshotV1`、`CellEncodingRequestV1` 和 `CellStateProposalV1` 使用 `SparseCheckpoint`。研究中的 GRU/diag-SSM 隐状态与优化器状态不是该类型的既有原生序列化格式。如果第一版要在跨调用间保存这些状态，必须新增带版本的 codec、兼容规则与恢复实现；若先使用现有 sparse 状态或无状态计算，就应把能力限制如实写入 manifest，不能将名字改成 MEM/PRED 当作完成移植。[Cell类型]

## 4. 可以保留的耐久性与治理边界

### 4.1 Cell 事务

`CellOwnerJournalV1::persist` 将 frame 写入文件并 `sync_all`，随后与独立 witness CAS；不确定写入使 owner 停止正常使用，恢复通过原日志重建。`commit` 对单个 partition 的 proposal 形成 durable frame，再更新内存 owner。`open` 的 header 冻结了 partition 的定义与准入信息；改变 bundle/definition 不是调用 `reset_at_frontier` 就完成的热升级，需要宿主进行明确交接、打开兼容的新 journal 或实现版本迁移。[Cell日志]

保留这些操作 ID、writer epoch、source/deletion frontier、admission、receipt 和 uncertain readback 语义。新回路 owner 应引用已完成的 Cell 回执，而不是自己重新执行同一推理补票。

### 4.2 同一个学习账本及已观察结果

`IntuitionPolicyLearningSink` 包装唯一 `Mutex<LedgerWriter>`；`with_writer` 不允许锁守卫跨 `await`。已有 `prepare_v3/commit_v3_with_clock` 将实际 policy 选择绑定到严格的 trust、模型/校准/qualification、generation 与运行快照，并保持已知 durable 回执的真实性。[策略 owner]

`native_terminal_capture.rs::commit_native_terminal` 在源数据和真实运行关联复核后验证 Observer 结果与关系签名，再 append outcome。worker-host 的 `run_intelligence_with_learning` 先执行真实推理，再捕获具有实际 thread/turn/run correlation 的终端材料；durable 版本为已有 capture 执行 reconcile，避免重复准备和观察。它们是已有可复用方法；本次全树命中没有证明默认 AppServer 主循环已调用这些 learning 包装方法。[终端捕获] [worker结果] [worker耐久结果]

这里保存的是已选动作的真实观察，物理完成本身不自动等于任务奖励。第一版数据适配必须额外绑定 circuit digest、component/state frontier、可用时间、候选集合、实际动作 propensity 和任务净收益；不允许补造未选动作的标签。当前 `decide_cell` 输出的是选择项概率 1、其余 0 的确定性策略，这不满足任意新 actor 的离线支持条件；如果实验需要有支持的日志策略，必须由实际 intuition owner 产生并记录该策略，而不是给历史记录填一个均匀概率。[Cell准备决策] [产品端口] [终端捕获]

### 4.3 已有真实终端训练与发布

`SharedTerminalRuntimeOwnerV1::execute` 已处理 `Freeze`、`Train`、`TrainBound`。`AgentdSharedReplayHostV1::fit_from_source` 调用 `freeze_terminal_cell_from_owner_v1`、读取精确 dataset records、检验 authenticated decision 的 support/source binding，然后调用实际的 `fit_terminal_cell_from_owner_v1`。发布时构造 `PreparedTerminalPublicationV1`，load 时读取精确 payload 并构造 `LoadedTabularOperatorV1`，predict 时复核 registry/source 后计算。[终端运行] [终端拟合] [终端发布]

这是第一条接入链应借用的来源、账本与发布模式。注意现有窄表格拟合在 `with_writer` 的同步闭包里完成；更重的 MEM/PRED 训练不能简单照搬成持锁长计算。新增适配应在锁内冻结与读回不可变数据、释放锁后执行有界训练，再在候选提交前复核账本与来源前沿。

### 4.4 artifact 发布是已实现的恢复协议，活动选择仍是另一个动作

`LearningArtifactOwnerService::publish_inner` 在副作用前预览兼容性及 expected head，再以 Prepared → PayloadDurable → RegistryDurable → WitnessDurable → Acknowledged 的阶段推进。host 对 payload/registry 文件及目录持久化；`acknowledge_inner` 会重开独立 witness 后才确认。服务恢复 pending transaction、保留 exact-operation ACK，未知状态不盲目重新发布。[artifact服务] [artifact宿主]

`ArtifactSelectionVerifierV1::verify` 则单独验证 selector、当前 registry/trust、产物和 producer/selector 分离；`record_verified_selection` 记录选用证据；`load_selected_candidate` pin 精确不可变文件并让缓存使用时复核 current。**artifact registry 的 CURRENT 指向已发布 registry 状态，不等同于当前在线回路选择。** 发布三个 component 也不意味着三者同时对新运行生效。[产物选择]

`propose_authenticated_parameter_plasticity_v1`验证已生成候选、coverage、Observer/Generator/Evaluator 证据和独立性，最后 `registry.append_v2` 加 anchor 持久化。代码真实做了签名验证与耐久记录；它没有执行 optimizer，也没有把记录中的候选装入 inference owner。[plasticity提案]

## 5. 最小 dependency-complete 切片

### 5.1 固定范围

首个切片保持七职责固定拓扑。PERC、VERIFY、ACT 和 LEARN 的规则/算法配置固定；MEM 和 PRED 先开放两个可塑实例，CTRL 用冻结但真正消费 MEM/PRED 输出的策略，联合评估整个行动回路。这里“CTRL 冻结”只表示首轮不更新它的参数，不能把 CTRL 从执行和收益验证里删除。后续若要求 MEM/PRED/CTRL 三者同轮学习，应在明确允许三个可塑实例的协议中重新冻结比较家族和预算；不能在已经冻结的两可塑实例预算中无声明地加入第三个。这个范围是实施建议，不是声称现有主线已经跑通。

第一版若只验证现有 stateless/sparse-compatible Cell 状态，可以先不引入 GRU 状态迁移；若目标明确要求 stateful temporal stem，则其 native kernel、state codec 和恢复必须成为同一切片的前置依赖。研究数值包可作为候选实现的证据，不能替代原生 owner 的类型、source、预算和 journal 接线。

| 七职责在首个切片中的工作 | 最小真实实现要求 |
|---|---|
| PERC | 从受信任务/观察材料生成确定的输入表示，绑定源前沿和 codec 版本；可复用冻结 encoder |
| MEM | 返回在当时已可用的记忆/状态表征及其 owner 回执；训练只使用已冻结合法数据 |
| PRED | 依据 MEM 与当前观察估计任务相关量；实际状态、成本和选用版本可回放 |
| CTRL | 从同一回路的实际输出构造合法候选分数，经过既有 intuition owner 认证和选择，记录实际 propensity |
| VERIFY | 复用正常约束、source、authority、evaluation 检查；联合验证回路输出与真实任务结果 |
| ACT | 继续走既有 coordinator、session、effect/worker 调用，绝不由 Cell advisory receipt 直接获得新执行权 |
| LEARN | 将冻结数据和候选预算交给实际 learner，返回不可变参数 payload；独立评估与选择后才可能在下一准入采用 |

这张表是实施分工，不是七种新 owner，也不是对七职责现有源码的完成度重命名。

### 5.2 六个缺失连接，必须一起完成

| 编号 | 新增或修改的具体 seam（提案） | 复用的现有事实 | 完成后应出现的审查证据 |
|---|---|---|---|
| N1 正常 composition | 提供实际的 host-owned invocation provider/bootstrap，并在正常 `AgentdConfig`/`run` 生命周期配置它和必要 owner | `with_intelligence_invocation_provider`、`start_canonical_intelligence`、现有 bootstrap 身份/学习 sink 检查 | 从实际 ObjectiveStart 到指定回路的配置与调用路径；启动缺失材料时报确定错误 |
| N2 执行与数据依赖 | 在 `AgentdOwnerPortsV1`/runner 边界接入长寿命 Cell owner、encoder、真实 inference-control/readback；以类型化内部材料把 MEM/PRED 输出送到 CTRL | `prepare/infer/decide/commit_cell_step`、现有 receipt/freshness/admission 语义 | 同一输入下切换 MEM/PRED 已选 bundle 会改变预定的 CTRL 评分输入；记录完整依赖，不只是摘要顺序 |
| N3 观察与训练数据 | 将实际选中动作/Observer outcome/cost 与完整 circuit/component/state 身份连接，解析冻结 dataset 为 learner 输入 | 同一 learning writer、native terminal capture、shared-terminal freeze/source revalidation | 训练行和 run/decision/outcome 可追溯；label 可用时间正确；未选反馈仍未知 |
| N4 真实候选生成 | 实现 `CellUpdatePortV1` 的有界 native/training adapter；绑定 mask、credit profile、数据、payload、计量；重训练在锁外 | `propose_cell_update` 的前后校验及 NoUpdate 语义 | 实际参数差分与训练成本、不可变 payload 摘要、NoUpdate；不以外部回传的声明代替预算计量 |
| N5 联合评价与选择 | 评估整个 MEM/PRED/CTRL 回路相对 no-change/同信息同预算对照的未来净收益；现有 evaluation/selection owner 验证证据 | `AgentdEvaluationSessionV1`、signed plasticity evaluation、artifact selection verifier | 独立持有评价材料的签名与精确完整 manifest 绑定；不是三个局部 loss 下降证书的拼接 |
| N6 完整快照采用 | 在新运行的 invocation/canonical snapshot 构建之前选定一个已发布、已评价、已选择的闭包 manifest，并完成会话/状态交接 | artifact owner 恢复协议、canonical freshness、RunStart/session fences、Cell journal | 新会话只看到一个完整版本；中断后 readback 可判定选用的是旧或新整条回路；每条回执能追溯同一 manifest |

这些连接具有依赖关系：只接 N2 可得到受管推理；N3+N4 可得到真实候选；N5 让候选获得联合收益资格；N6 才使候选成为下一轮普通 native caller 的实际实现。没有 N1，整条链仍停留在外部实验组合。没有 N2 的数据依赖，即使后面的选择协议成功，也未必改变求解行为。

### 5.3 完整快照的最小内容（新 schema 提案）

复用现有 artifact 存储和 digest 机制，新增一个**有版本、能被 native reader 验证闭包的回路 manifest**。当前 `ArtifactKind` 没有专用 Circuit 枚举；第一版可以设计有版本的 Workflow/Parameters 产物 profile，或在协议升级时增加类型，不能声称现有枚举已表达以下语义。[产物类型]

最少绑定：

- 七职责实例 roster、固定边/调用顺序、外部输入及候选集合 schema；每个实例的 definition、bundle、encoder/head/kernel 与 state codec 摘要。
- 回路 release generation 与各 component generation 的明确关系；`CellCircuitRoutePolicyV1::build` 当前有同 generation 等约束，不能默认为任意版本混合已获支持。
- 所有 frozen/trainable mask、credit/training profile、数据与 source/deletion frontier；状态起点、重置或交接证据、共享 stem 的确切 alias 关系。
- 实际模型/runtime 绑定、预算/计量 profile、evaluation baseline 与证据、selector 回执、完整 predecessor 和回退规则。

manifest 是不可变的完整依赖集合；它不是让同一 mutable roster 在执行中逐个换权重。共享 stem 的任何改变都要列出全部受影响 consumer，并按这个新完整闭包联合评估。

### 5.4 采用插入点与第一版恢复路径

**插入点：在 `AgentdState::start_canonical_intelligence` 调用 `provider.build`、构造本轮 `CanonicalIntelligenceSnapshotV1` 之前，由受信宿主解析并固定所选完整 manifest。** 运行期间 Cell 调用、CTRL 认证材料、canonical owner configuration、`AgentRunSnapshot` 及最终观察都引用同一 manifest 身份。现有 `configuration_digest` 能承载这种承诺的摘要，但还需新增 reader/验证规则；仅把一个 digest 写入该字段不构成闭包验证。[状态入口] [canonical快照] [产品 runner]

第一版采用停止新准入、完成/明确终结旧会话、交接或按协议重置状态、验证新 journal/owner pins、再为下一 generation 开放准入的方式。实际完成标志必须是持久化的选用/交接记录和可恢复的新宿主配置，不能只有内存指针。可以沿用 artifact publication 的 transaction/checkpoint/witness 机制，但**仍需实现**活动回路的治理记录与恢复组合；现有 `CellParameterBundleOwnerV1` 并不提供这个替代品。

理由有三项源码约束：

1. canonical `require_current` 对 owner generation、implementation、key、authority epoch、revocation frontier 做精确比较，阶段前后都会复核。直接更新“当前 owner”会使仍引用旧快照的运行变 stale；当前实现没有自动为旧运行保留多版本合法性的语义。[canonical快照] [canonical 顺序]
2. intuition host/provider 由配置与 `OnceLock` 等机制持有，产品模型/校准/generation pins 必须同完整回路更新；没有现成的“替换其中一个 head 即完成热切换”接口。[状态入口] [策略 owner]
3. Cell journal header 固定准入定义；运行服务 generation 的 `spawn_optional_service_generation` 又要求确切 predecessor 和已确认 retirement。这些约束适合第一版明确交接，不能被绕过以模拟原地可塑。[Cell日志] [服务世代]

以后如要并发热切换，需要明确设计多版本会话租约、活动 manifest durable CAS、状态迁移和崩溃恢复；那是后续能力，不能用原子交换一个内存 `Arc` 来宣称全链已具备。

```mermaid
flowchart TD
  E["ObjectiveStart / RunStart"] --> P["受信 provider：固定完整 manifest"]
  P --> C["Cell 执行：MEM → PRED → CTRL"]
  C --> A["既有 intuition owner / ACT session"]
  A --> O["实际结果 / 同一 learning ledger"]
  O --> L["冻结数据 / 有界 learner"]
  L --> V["整回路评价 / 独立选择"]
  V --> S["发布闭包 / 状态交接"]
  S --> P
  C -. "准入、状态、回执" .-> J["Cell journal / witness"]
```

图中 provider 的完整 manifest 绑定、Cell 到 CTRL 的数据传递、通用 learner 和联合采用都是本报告提出的接入工作；现有 owner、session、ledger、journal 和 artifact 服务提供可复用的边界。

## 6. 第一条链怎样才算闭合

本次没有新增测试。实施验收应集中在仍存在的风险，不把单元测试数量当作学习能力：

| 验收点 | 必须可以给出的证据 | 不能替代它的结果 |
|---|---|---|
| 普通 caller 可达 | 正常启动配置、真实 ObjectiveStart、具体 Cell backend/learner 的调用与因果材料 | examples 调用成功、API 被导出 |
| 状态与版本一致 | 一次运行所有 cell/component/decision/outcome 引用同一已选择 manifest；pending inference 只 readback | 一组分散的参数 digest 或逐个 publish ACK |
| 真实学习 | 准入数据 → 实际参数差分 → payload → 联合选择 → 下一次普通运行消费该 payload | `Candidate` enum、成功写入 iteration ledger |
| 行动收益 | 在冻结未来分布及总成本预算下，真实任务净收益达到预设阈值；有 no-change 与同质/共享基线，报告所有比较 | selected-only MSE、单细胞 loss、手工特征先验的正向例子 |
| 恢复与撤销 | 准入、训练后复核、发布阶段、选用交接中断后能读回确切状态；来源撤销使缓存失效且不伪造历史失败 | 重新启动后重新跑一遍、撤销检查只放在训练前 |

第一版真实完成 N1–N6，可以支持“固定七职责回路内，有限参数候选经独立评价后，进入下一轮正常运行”的声明。它仍不能支持自动细胞分化、结构自生、改进器自身变强或无限 RSI 的声明。上述新增接口、schema、调度与采用路径目前均是实施计划，不能在交付说明中写成已经完成。

## 7. 固定提交源码索引

下列链接全部固定到同一个提交；正文使用的函数名是定位线索。manifest 另外记录逐文件 git blob、SHA-256、实际阅读范围、未阅读全文的文件和每次搜索的完整输出摘要。

[入口]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/objective_runtime.rs
[状态入口]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/state.rs
[调用材料]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_ingress.rs
[产品端口]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_product.rs
[产品 runner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_product_runner.rs
[CLI]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/main.rs
[配置]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/config.rs
[运行时]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/runtime.rs
[神经 owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/neuron_runtime.rs
[策略服务]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intuition_policy_serving.rs
[策略 owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intuition_policy.rs
[终端运行]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[终端拟合]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/shared_terminal_cell.rs
[终端发布]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/shared_terminal_publication.rs
[终端捕获]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/native_terminal_capture.rs
[worker结果]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs
[worker耐久结果]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs
[Cell准备决策]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell.rs
[Cell推理]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_inference.rs
[Cell更新]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_update.rs
[Cell类型]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_types.rs
[Cell日志]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_journal.rs
[推理端口]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/inference_control.rs
[Cell路由]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-intelligence/src/cell_circuit_route.rs
[canonical快照]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-intelligence/src/canonical.rs
[canonical 顺序]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-intelligence/src/canonical_continuation.rs
[迭代记录]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/iteration_ledger.rs
[bundle owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs
[artifact服务]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/owner_service.rs
[artifact宿主]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/owner_host.rs
[产物选择]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/selection.rs
[产物类型]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-learning-artifacts/src/model.rs
[plasticity运行]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/plasticity_runtime.rs
[plasticity提案]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-intelligence/src/plasticity_product.rs
[服务世代]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/runtime_service_generations.rs
