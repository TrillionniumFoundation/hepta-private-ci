# 49 个 Hepta Rust crate 的 Cell 生产装配面审计

## 固定来源与审计层次

冻结起点是 PR #8215 的 `3f3c9fa1280d7b4f85617678f495a3241a0a3ee1`，完整 `codex-rs` Git tree 为 `7aab15309ddf104761699cb55a4b9ffda6b285b8`。这里的 49 指 `codex-rs/hepta-*/Cargo.toml` 的直接子目录集合，不把另有路径的 extensions 或 Python 实验包漏算成“没有代码”。本次检查没有启动生产 daemon，也没有全仓编译或逐行阅读全部 Rust 实现。

覆盖分三层：49 个 manifest 的包名、依赖、Rust 源文件/二进制列表；49 个 crate 根的模块声明、导出和职责说明；Agentd 普通启动/ObjectiveStart、Automation timer/Circuit、Cell queue/worker、Neuron owner与模型端口、artifact loader 的关键实际调用链。`CRATE_INVENTORY.json` 与 `LIB_SURFACE_INVENTORY.json` 保存文件身份；关键逐项源清单见 `ASSEMBLY_SOURCE_MANIFEST.json`。默认未安装和检索未发现 caller 都限定于这棵冻结源码，不代表外部 host 永远不能配置它。

## 核心发现

1. **普通 timer scheduler 已经装配。** `hepta-agentd/src/runtime.rs` 调用 `spawn_automation_service`；`automation.rs` 建立原 `AutomationScheduler`，在当前 Agent generation/readiness 下先恢复历史 occurrence，再 `scheduler.tick`。这是真实的 timer/turn 队列路径。
2. **NeuralCircuit V2 已有持久执行机制，但普通入口尚未装配该机制。** `hepta-automation/src/circuit_v2.rs` 有 SQLite register/start/claim/complete，独立 recovery 保留未知状态。对这些方法的显式调用检索在排除 tests 后只剩定义；`hepta-taskflow-runtime` 明确以 64 退出并说明效果 dispatch 未配置。它与 timer scheduler 是两件事。
3. **共享 Cell 调度尚未接普通 backend。** `FairCellQueueV1` 有 scope round robin，`SharedWorkerPoolV1` 有 bounded drain、route/cache/index。当前非测试引用只在本 crate。`groups_committed/activations_committed` 在 drain 时累加，不能据此宣称模型执行或 durable group commit 已完成。
4. **Agentd 的 owner/caller 并非空白。** runtime 已检查/挂接 objective/predecision/learning observers；普通 `state.rs` 会实际调用 provider 的 `build_plan`、capture、staged prepare、policy/currentness、8215 Neuron commit 和 RunStart admission。断点是普通 `main.rs` 只按配置安装 runner，没有配置完整 provider/模型端口/输入 owners；默认 `None` 不能用虚构签名、calibration、currentness 或自授 FinalUse 填平。
5. **可优先闭合的数值装配点是 frozen reconstruction 后端。** 原 `CellReadoutModelPortV1` 确实执行 `drive=x`、`prediction=round(diag(w)x)`，不是一般 PRED/CTRL 模型。原 `NeuronMicrobatchWorkerV1::run_authorized` 已负责真实 FinalUse claim、撤销 effect fence、dispatch intent、terminal metric fsync 和冷重开防重放。C1 仅将这两个已有真实实现接起来，并返回同次执行的 typed feature receipt；普通端口注册、artifact CURRENT/selection 和真实 issuer 仍保持 open。

## 每 crate 覆盖表

下表“已具备”描述冻结源码中的职责/机制；除了上述逐链核验和另附 C1 scoped gate，不表示每行都经过本轮运行验收。

| Crate | 已具备的源码职责 | Cell 装配解释 / 当前边界 |
|---|---|---|
| [`hepta-agent-protocol`](../../codex-rs/hepta-agent-protocol/src/lib.rs) | Agentd/监督进程的有界本地协议、RunStart和事件身份 | 实际control/session协议；它不选择或执行Cell模型。 |
| [`hepta-agentd`](../../codex-rs/hepta-agentd/src/lib.rs) | 普通Agent进程、ObjectiveStart、策略提交、持久Neuron owner、学习观察/训练入口 | 普通CLI只装可选intelligence runner；provider/输入owners/学习observer默认None。8215 Ready桥已有，真实模型端口/完整host装配仍需提供。 |
| [`hepta-authbus`](../../codex-rs/hepta-authbus/src/lib.rs) | 签名准入、防重放、SQLite权限/配额/结算状态 | 真实Agentd ingress依赖；鉴权成功不是模型选择或FinalUse。 |
| [`hepta-authbus-p1-3-qualification`](../../codex-rs/hepta-authbus-p1-3-qualification/src/lib.rs) | AuthBus闭世界负例资格验证 | 验证器资格程序，不是Cell生产host。 |
| [`hepta-automation`](../../codex-rs/hepta-automation/src/lib.rs) | timer scheduler、TaskFlow、NeuralCircuit V1编译/V2持久执行、HCSN effect adapter | 普通timer已在Agentd启动；Circuit V2及HCSN adapter有真实实现但本次未找到普通装配调用，独立taskflow二进制exit64。 |
| [`hepta-bao-adapter`](../../codex-rs/hepta-bao-adapter/src/lib.rs) | 不透明secret引用、租约与单独受FinalUse保护的HTTPS消费 | secret owner边界；不会自动给Cell授予网络或工具能力。 |
| [`hepta-bellman-operator`](../../codex-rs/hepta-bellman-operator/src/lib.rs) | 有界Bellman targets、表格学习/world model、原owner terminal绑定 | 实际候选算法；普通在线策略激活仍由外部owner决定。 |
| [`hepta-codex-adapter`](../../codex-rs/hepta-codex-adapter/src/lib.rs) | 精确绑定App Server请求、终态与prompt投递观察 | 有真实连接观察API；普通LLM turn路径不能自动等同Cell feature contract。 |
| [`hepta-cognitive-read`](../../codex-rs/hepta-cognitive-read/src/lib.rs) | snapshot-bound读取、重删校验与V2当前性接口 | 可被Memory/学习消费者复用；本身不训练语义MEM Cell。 |
| [`hepta-cognitive-store`](../../codex-rs/hepta-cognitive-store/src/lib.rs) | append/correction/tombstone账本及durable adapter | 已有存储机制；store写入不是神经记忆权重更新。 |
| [`hepta-cognitive-types`](../../codex-rs/hepta-cognitive-types/src/lib.rs) | 认知record、快照、HNMF/学习合同与wire类型 | 类型层；没有模型handle或环境权限。 |
| [`hepta-compact-engine`](../../codex-rs/hepta-compact-engine/src/lib.rs) | 有界认知压缩checkpoint与qualification | 压缩候选机制；生产落盘、lease和训练仍在外部owner。 |
| [`hepta-compiled-use`](../../codex-rs/hepta-compiled-use/src/lib.rs) | 固定ABI的五类UI动作提案、共享队列、校验 | SandboxActionPort有默认拒绝实现；没有OS/browser执行后端，不能当ACT已落地。 |
| [`hepta-context-compiler`](../../codex-rs/hepta-context-compiler/src/lib.rs) | 可信指令/不可信证据分离、candidate-bound上下文和provider request | 已有编译机制；不调用模型，也不创建Cell执行授权。 |
| [`hepta-contracts`](../../codex-rs/hepta-contracts/src/lib.rs) | 身份、AuthorityLease、可信时钟、FinalUse签名验证/claim/effect fence | 实际authority根；ResourceGrant或digest DTO不能代替这里的当前授权。 |
| [`hepta-control-plane`](../../codex-rs/hepta-control-plane/src/lib.rs) | 全局规划、organ/module生命周期、真实PlannerJournal和控制owner | 有start/dispatch/handoff接口；registry或状态投影不证明已安装七类数值backend。 |
| [`hepta-evidence`](../../codex-rs/hepta-evidence/src/lib.rs) | 授权/效果/outbox/governance证据的SQLite存储与recovery | 真实证据owner；记录成功不自动证明学习改进或生产采用。 |
| [`hepta-fleet`](../../codex-rs/hepta-fleet/src/lib.rs) | Supervisor拥有的Agent注册、allocation、lease/revocation/release状态 | 管理Agent进程资源；不是每Cell一个OS进程的调度器。 |
| [`hepta-infer-core`](../../codex-rs/hepta-infer-core/src/lib.rs) | 请求/预留/assignment/WAL、NeuronFeature合同、共享feature/cache/fair queue | 有真实durable control；FairCellQueue/SharedWorkerPool本次未找到普通hostcaller，drain的committed计数不是模型/落盘完成证据。 |
| [`hepta-infer-worker-host`](../../codex-rs/hepta-infer-worker-host/src/lib.rs) | 普通App Server worker、模型driver状态机、实际FinalUse microbatch/WAL | 已有授权执行骨架；冻结基底没有concrete learned microbatch backend。此次C1仅补真实diagonal reconstruction，不补默认注册。 |
| [`hepta-inferd`](../../codex-rs/hepta-inferd/src/lib.rs) | worker/request/reservation/lease精确绑定的dispatch plan | 纯规划API，无model dispatch；不能凭crate名称当已运行inference daemon。 |
| [`hepta-intelligence`](../../codex-rs/hepta-intelligence/src/lib.rs) | Objective/NDU/Neuron/intuition/context组合与abstention、shadow ledger适配 | 有真实组合函数；ordinary动态前驱由Agentd staged provider接，完整host仍需注入。 |
| [`hepta-intelligence-eval`](../../codex-rs/hepta-intelligence-eval/src/lib.rs) | OPE、sequential/temporal folds、signed evaluation、product runner与holdout owner | 独立EVAL不属于VERIFY Cell；本次不修改sealed/cohort/subject问题，不能凭V2签名声称来源统计闭合。 |
| [`hepta-intuition`](../../codex-rs/hepta-intuition/src/lib.rs) | 全候选集的确定性/校准策略、production profile及runtime commitment | 给选择建议并保留veto；不自行dispatch或赋予在线采用权限。 |
| [`hepta-kg`](../../codex-rs/hepta-kg/src/lib.rs) | 可重建知识图投影、generation与prompt-factor关系 | 知识索引机制；不等同新神经记忆backend。 |
| [`hepta-learning-artifacts`](../../codex-rs/hepta-learning-artifacts/src/lib.rs) | 不可变artifact/lineage、V2来源、CURRENT/withdrawal、selection验证与pinned bytes | 真实owner/loader已存在；C1尚未将其每次fresh检查接入数值后端。CURRENT不变时dataset withdrawal也必须另查。 |
| [`hepta-learning-ledger`](../../codex-rs/hepta-learning-ledger/src/lib.rs) | 因果学习facts、independent Outcome、RunStart、dataset receipt、durable witness | 真实日志/来源基础；记录本身不执行优化、发布或采用模型。 |
| [`hepta-matrix-protocol`](../../codex-rs/hepta-matrix-protocol/src/lib.rs) | Agent Matrix sidecar的本地typed control协议 | 通信合同；Matrix timeline不能变成工具批准或Cell authority。 |
| [`hepta-matrix-sdk`](../../codex-rs/hepta-matrix-sdk/src/lib.rs) | 真实Matrix SDK ingress/outbox与私有FinalUse发送封装 | 聊天transport实际实现；不是Cell消息路由/模型训练系统。 |
| [`hepta-matrix-store`](../../codex-rs/hepta-matrix-store/src/lib.rs) | 持久inbox/outbox与claims/dedupe | 重启安全队列；终态发送仍需SDK/owner观察。 |
| [`hepta-matrixd`](../../codex-rs/hepta-matrixd/src/lib.rs) | Matrix room到Agentd/App Server thread的实际桥接与独立发送路径 | 真实进程/连接入口；不会自动装七类Cell或提供学习Outcome。 |
| [`hepta-memory`](../../codex-rs/hepta-memory/src/lib.rs) | 真实认知SQLite、检索/联邦、compact、原Memory current-cut/lease、learning source桥 | 已有生产Memory消费者/写入/当前性机制；需与新Cell backend按原边界组合，不能重建一份平行“memory ledger”。 |
| [`hepta-memory-federation`](../../codex-rs/hepta-memory-federation/src/lib.rs) | scope/lease/currentness约束的联邦读取验证 | Memory实际使用的验证机制；remote数据不是默认可训练数据。 |
| [`hepta-memory-retrieval`](../../codex-rs/hepta-memory-retrieval/src/lib.rs) | 解释性检索、generation-bound read、engram/fast-memory机制 | 已有检索/模型候选层；不是所有MEM角色默认神经化的证明。 |
| [`hepta-native-gateway`](../../codex-rs/hepta-native-gateway/src/lib.rs) | loopback live shell和runtime状态/organ请求入口 | 真实UI网关；没有默认出网/model/Enforce执行通道。 |
| [`hepta-ndu`](../../codex-rs/hepta-ndu/src/lib.rs) | 目标可行性、受policy约束聚合、Pareto、协方差和shadow回归 | 实际有界数学；local receipt不等于独立收敛证书/Cell采用。projection存储仍activation-gated。 |
| [`hepta-neuron`](../../codex-rs/hepta-neuron/src/lib.rs) | 稀疏Q24、连续时间、Cell owner/journal/readout/head、stem、inference adapter | 真实数值和持久机制丰富，8215 opaque prepare/commit接Ready；普通外部NeuronInferenceControlPort仍需真实注册。PopulationV2不等于Python七谱系装配。 |
| [`hepta-objective`](../../codex-rs/hepta-objective/src/lib.rs) | typed目标/硬约束编译、source-envelope/admission与标量adapter | 已有真实输入校验；不会把任意自然语言文本当authority。 |
| [`hepta-operations`](../../codex-rs/hepta-operations/src/lib.rs) | 真实SQLite operation/outbox同事务、exact claim、unknown与终态reconcile | 可复用的效果owner；不能绕过它用Cell receipt直接执行外部动作。 |
| [`hepta-operator-acceptance`](../../codex-rs/hepta-operator-acceptance/src/lib.rs) | 目标host ceremony、preflight、证据封存、cell-split qualification | 有验证/封存工具；资格receipt不能代替普通daemon启用或独立签发权限。 |
| [`hepta-paths`](../../codex-rs/hepta-paths/src/lib.rs) | Agent/state root的类型化路径几何 | 只描述位置；不创建、迁移或授予数据库写权限。 |
| [`hepta-plasticity`](../../codex-rs/hepta-plasticity/src/lib.rs) | 参数V2/V3与topology/cell-split受治理候选、durable proposal registry | 实际候选生成已存在；不自选、自部署。普通迭代闭环仍需学习/独立评估/owner提交。 |
| [`hepta-prompt-optimizer`](../../codex-rs/hepta-prompt-optimizer/src/lib.rs) | 有限prompt组合优化、图与verified/local shadow路径 | 真实候选算法；当前profile保持shadow，非自动策略发布。 |
| [`hepta-prompt-registry`](../../codex-rs/hepta-prompt-registry/src/lib.rs) | prompt factor/realization的准入、撤回、durable lifecycle | 实际registry；纯digest/合格状态不构成模型执行权限。 |
| [`hepta-runtime`](../../codex-rs/hepta-runtime/src/lib.rs) | 现有schema-v5只读状态组合、organ host、受FinalUse保护的topology迁移 | 含真实运行/迁移入口，不只是注册表；默认网关adapter是只读状态，仍非完整七类Cell启动器。 |
| [`hepta-shadow-qualification`](../../codex-rs/hepta-shadow-qualification/src/lib.rs) | 真实child/transport/观察/语义校验/原件封存的资格运行器 | 可验证隔离链路；研究/资格成功不能当普通Agentd已激活。 |
| [`hepta-supervisor`](../../codex-rs/hepta-supervisor/src/lib.rs) | Agent进程spawn/restart/fence、lease、authority signer与module lifecycle | 真实进程生命周期；不能因有supervisor就推定有共享Cell worker或七角色driver。 |
| [`hepta-types`](../../codex-rs/hepta-types/src/lib.rs) | 有界ID、generation、digest、Q24/数值profile、topology基础值 | 稳定原语；不含runtime handle/credential。 |
| [`hepta-wire`](../../codex-rs/hepta-wire/src/lib.rs) | 有界帧、V1/V2 schema/版本协商及增量解码 | 数据传输层；接收端仍需独立authority和实际consumer。 |

## 七类分化与 Rust 装配的关系

七谱系的明确集合位于 `scripts/hepta_cells/population.py`，其文档直接说明 lineage 是工程职责，不能自动证明学会了相应能力。当前硬路由为：`shared_semantic` 的 `shared_head` 可承载 PERC/MEM/VERIFY，训练范围为 frozen 或 heads；`stateful_temporal` 的 GRU/diag_ssm 可承载 PRED/CTRL/ACT，训练范围为 frozen 或 kernel_and_heads；deterministic retrieval/rule_verifier/numerical/tool_wrapper 可用于任一 lineage，但保持 frozen。LEARN 没有额外可训练 family。PopulationPlan 强制七类都存在是配置约束，不是七种模型在能力上不可替代的实验结果。

因此必须分别计数：职责数、数值执行模板数、独立参数函数数、实例数、state partition 数和 OS worker 数。当前 Rust 的 sparse PopulationV2、Automation Circuit 节点角色、Python 七谱系不应只因同名“population/circuit/cell”而直接互换。普通共享参数 bank 可以精确实现同参数化的分头；布局等价研究不否定不同目标、状态时间尺度或归纳偏置的价值，也不提供七角色必要性的证明。

## 可证伪的后续装配验收

| 缺口 | 必需输入与验收 | 本次处理 |
|---|---|---|
| A. 普通 host composition | 真实进程配置安装完整 provider、输入/学习 owners、policy/currentness 与实际模型端口；一次真实 ObjectiveStart 产生成功 receipt 并跨冷启动继续。 | 保留 open；不改默认 None。 |
| B. Cell queue/Circuit 到真实执行 | dequeue/claim 后确实进入合适 backend；effect 只走原 FinalUse/Operation owner；crash 后按原身份恢复，不能把 drain 计数当 commit。 | 静态分层完成，尚未普通装配。 |
| C1. reconstruction backend | 精确 frozen artifact/definition，真实 Q24 数值和 runtime tuple，只有原授权 worker 完成 terminal fsync 才返回 receipt；错误绑定、撤回、观察失败、冷重开拒绝正确。 | 独立补丁与 6 新例 + 9 原 microbatch 例；执行结果以 VALIDATION 为准。 |
| C2. 当前 artifact loader | 原 Artifact owner 的 fresh CURRENT、独立 selector、exact payload、V2 lineage/撤回检查；不能把 support_digest 当 dataset_digest，也不能因 CURRENT 不变忽略 dataset withdrawal。 | 保留 open，复用现有 owner，不创建另一个 registry。 |
| C3. 外部 issuer 与注册 | 为 `neuron.microbatch.worker.v1` 签发正确绑定的独立 grant；不能复用仅接受 `runtime.codex.turn_start` 的 Unix 路由；真实资源/模型身份可观察。 | 保留 open。测试 issuer/observer 是受控 fixture，不能称部署成功。 |
| D. 普通持续学习 | 真实工具 Observation→有合法用途/撤回来源的 Dataset→训练→候选 artifact→独立 EVAL→下一任务选择/读取；保留每代与实际作用对象身份。 | 既有接口已映射；本次不把 C1 receipt 当 EVAL、adoption 或 RSI 证据。 |

C1 不安装 `NeuronInferenceControlPort`，不接受任意调用者提交 raw drive/prediction 来写入 Neuron journal，也不把研究 GoalError 标量塞成两路相等的 drive/prediction。已有长期 owner 与 8215 opaque prepare/commit/reconciliation 生命周期继续保留；默认进程装配仍需真实注册条件。

## 可重复检查的关键位置

- Agentd 启动与配置：`hepta-agentd/src/main.rs`、`config.rs`、`runtime.rs`、`state.rs`；普通 CLI 安装 runner 的语句和完整组合的使用点要同时看。
- 已装配 timer：`hepta-agentd/src/automation.rs`；未普通装配的 Circuit：`hepta-automation/src/circuit_v2.rs`、`circuit_v2_recovery.rs`、`bin/hepta-taskflow-runtime.rs`。
- 共享队列和真实 worker：`hepta-infer-core/src/cell_batch.rs`、`cell_worker.rs`；`hepta-infer-worker-host/src/model_worker.rs`、`neuron_microbatch.rs`、`final_use_authorizer.rs`。`model_worker_gated.rs` 是 cfg(test) 资格后端，不应直接改成默认 production driver。
- 数值与 owner：`hepta-neuron/src/cell_readout_model.rs`、`inference_control.rs`、`runtime_prepared.rs`；Agentd `neuron_canonical_bridge.rs`、`intelligence_neuron_commit.rs` 保留已有授权/当前性栅栏。
- Artifact：`hepta-learning-artifacts/src/owner_service.rs`、`selection.rs`、`pinned.rs`、`closure_v2.rs`。`RevalidatingCandidate::with_current` 是读取保护，不是独立 FinalUse effect fence。

`BASE_ASSEMBLY_CALLERS.txt` 保存精确的调用检索输出。此检索排除了 tests 目录/常规 test 文件，并结合以上启动源码人工核验；Rust 宏、外部 embedding 与运行时部署状态没有因静态未找到就被宣称不存在。没有进行新的长训练、没有改变生产配置、没有合并或部署。
