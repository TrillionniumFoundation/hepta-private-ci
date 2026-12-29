# Ordinary request 学习链源码审计与准入候选

## 结论与范围

固定检查对象为完整 `9f1ae4287ce04762858634d5551618aa94c6cfb4` 检出后、精确 3bb prepare 所得源码，原目录 `/tmp/hepta-ci-prepare-subject-222d` 全程只读。此候选不包含 provider-budget-v4，也不是新的激活记录。只做本地源码、调用引用、身份和补丁适用性检查；Rust 编译、测试、Clippy、fmt、mutation、网络、H 和科学执行均为零。

ordinary request 的物理执行、可选学习观测、信用分配、参数 proposal、独立选择和下一任务使用是不同的 owner 边界。目前仓库有这些边界的多个真实实现和测试，但没有发现把它们串成普通请求自动学习闭环的非测试调用方。尤其是 **独立 evaluation 在现有参数 proposal 之前已经必须完成**；不能在任务结束后先拼一个有效 proposal，再把 evaluation 补在后面。

本次交付一个独立、可审查的小修复：**现有 plasticity owner 的运行准入复用 Agentd 已有的完整 readiness 谓词**。它修复 proposal writer 的准入一致性，不新增 ordinary trigger，不生产 outcome/credit/score，不自动 selection/adoption，不证明真实任务质量或七类细胞学习闭合。

## 1. 已存在的真实前景执行路径

| 边界 | 具体源码与函数 | 实际行为 | 尚不能由它推出的结论 |
| --- | --- | --- | --- |
| 真实 native worker 入口 | `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs:63–86` | 有 intelligence binding 时调用 `AppServerModelDriver::run_intelligence`，否则调用 `run` | 此二进制没有调用两个 learning wrapper |
| 原执行与恢复 | `native_run_control.rs:58–76,78–148`，`run_intelligence/run_bound` | 绑定已附加的 Agentd envelope，先 reserve，再进行真实执行；已 dispatch 的记录走观察/恢复，避免模型重放 | 物理终态不是独立任务质量分值 |
| Agentd 终态落点 | `hepta-agentd/src/state_control.rs:505–523`，`RunObserveTerminal`；`lane_b_runtime.rs:392–428`，`observe_terminal` | 更新真实 run coordinator 的终态、revision 和 terminal_observed；有 phase/revision/idempotency 约束 | 不写 AuthenticatedOutcomeV2 或 CreditBatchV2，也不调用参数提交 |
| 当前 retrieval 观测 | `cognitive_retrieval_learning.rs:55–110`，`append_with_delivery_policy` | 记录真实 delivery policy/propensity/context 暴露的 RetrievalAssignment | 不是 terminal outcome，也不是 credit 或参数采用 |

这里的“非测试调用未发现”来自该固定树 Rust 源码的直接引用与具体入口阅读，不是部署遥测或所有可能外部宿主的证明。已有文档也明确保留 upstream trigger：`docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md:271–283`。

## 2. Outcome 与 credit：存在严格 owner，普通请求连接仍缺失

### 实际 capture 能力

`native_terminal_learning.rs:125–155` 的 `run_intelligence_with_learning` 先调用原真实 driver，随后才做可选 capture。`native_terminal_durable_learning.rs:234–315` 的 durable wrapper 同样保持原执行，并以持久 capture request/response 和 reconciliation 处理未知结果。源码引用检查发现两个 wrapper、对应 observer/config 的仓库调用集中在 Agentd integration tests/support，普通 worker 二进制仍使用上节的原入口。

Agentd 的 `native_terminal_capture.rs` 已有真实 owner：

- `prepare`（36–60）读取当前 Memory source，在学习 writer 锁内检查真实 state/run、原 authenticated decision 的 historical witness，并返回 owner 绑定的 opaque prepared token。
- `commit`（62–163）重读 source，锁内检查同一 owner、run、原 decision、source 和 predecessor，独立 Observer 签名通过后才 append outcome；native milliseconds 在异步读取和锁等待之后采样。
- append 后若 source 改变，错误保留真实 ledger acknowledgement，不能把未知提交改写成“没有发生”。
- `require_original_decision`（166–188）要求真实原 decision 和历史 witness。调用者不能单靠自填 run receipt 获得该能力。

这些实现可复用，但 durable wrapper 接收的是 in-process `SharedTerminalRuntimeHandleV1`。普通 native worker 是另一二进制；不能把进程内 handle 当配置文件字段传入，也不能为方便而重造 Prepared token、Decision 或 Observer 证据。真正接线需要明确的受信任宿主组合位置，或者另行审核的跨进程 owner 协议。

### Outcome→credit

`hepta-intelligence/src/outcome_credit_v2.rs:78–143` 的 `append_observed_outcome_v2/append_outcome_credit_v2` 已实现 typed closure。它先核验 terminality、episode/outcome/value 对齐和 finalized credit；然后以 outcome 的真实 chain digest 为 credit predecessor。credit 失败时返回已提交 outcome 的真实 receipt，供同意图 reconciliation。

`hepta-learning-ledger/src/production.rs:370–472` 的真实写门：

- outcome 必须有 host trust 验证通过的 Observer，时间合法，绑定原 decision/objective，而且 Observer 与 decision Generator 独立；
- credit 先做 finalized allocation/conservation 处理，再验证独立角色 CreditAllocator 的签名 payload 与 principal，最后提交 `CreditBatchV2`。

该 closure 的调用只在自身测试中出现；Agentd 的 SharedTerminalRuntime 请求枚举（`shared_terminal_runtime_protocol.rs:37–108`）目前有 Decision、Outcome、HistoricalOutcome、Freeze、Train、Publish、Load、Predict，**没有 Credit 命令**。未发现 Agentd 普通请求调用 `append_credit_batch`。NDU/neuron 的真实 projection/eligibility 不能据此宣称已由 ordinary outcome 的 conserved credit 自动驱动。

`objective_frozen_credit.rs` 是另一个明确无 authority 的 frozen-credit preview。其 body-fed 数据和局部数值回执不能替代上述生产 Observer/CreditAllocator/ledger 边界。

## 3. 参数 proposal：已经严格，但没有普通请求触发者

`AgentdState::submit_parameter_plasticity_v1`（`state.rs:245–258`）转到 `AgentdLearningPlasticityProducerV1::submit_parameter`（`plasticity_learning_producer.rs:32–37`），再经 bounded channel 交给 `PlasticityRuntimeOwnerV1::run`（`plasticity_runtime.rs:270–336`）。此固定树该 state API 的调用仅为 lifetime tests，未发现 ordinary completion/learning coordinator 调用。

owner 持有真正的 proposal writer、anchor、learning ledger、artifact registry、trust verifier 和 owner evidence resolver。`propose_agentd_plasticity_v1`（`plasticity_host.rs:725–762`）先重新解析 authoritative frontier，与请求的 signed admission 完整相等才继续。

`ParameterPlasticityProductRequestV1`（`hepta-intelligence/src/plasticity_product.rs:81–96`）要求 generated set、coverage、Generator/Observer attestations、独立 evaluations 等完整输入。`propose_authenticated_parameter_plasticity_v1`：

1. 377–469 验证候选再生、coverage、绑定、当前签名和角色独立性；
2. 475–569 验证每个 update 的独立 evaluation，拒绝缺失/重复/多余 evaluation；零 admissible update 的终态也必须由独立 Evaluator 签名；
3. 593–651 才进入 proposal append，要求持久 registry 和外部 anchor；anchor 失败会 poison writer；
4. 返回的是 governed proposal receipt，不是 model installation、selection、topology apply 或 promotion 权力。

动态信号的既有真实来源是 `plasticity_owner_evidence.rs`：NDU projection journal、anchored neuron eligibility checkpoint、immutable broadcast policy、逐参数数值重算和 dataset/artifact frontier。这些来源不是 ordinary request completion 的自动映射。新增 coordinator 必须消费它们实际产生的 owner evidence，而不是把“完成”写成正 reward。

## 4. Selection/adoption 与 cold-next-use

本段由 architecture_runtime 独立只读核对，并与本次直接引用扫描交叉核对：

| 现有能力 | 源码定位 | 普通产品连接状态 |
| --- | --- | --- |
| 学习 iteration 状态机 | `hepta-learning-artifacts/src/learning_iteration.rs:238–268,287–333,423–465` | `next_task_bundle` 明确不是 adoption grant；推进的是 owner observation snapshot。未发现 crate 外非测试 coordinator 使用 |
| 参数 bundle owner | `cell_parameter_bundle_owner.rs:24–43,78–137` | 内存 Vec/Map、CAS/push、DENY_ALL；未发现 crate 外生产使用 |
| 独立选择 | `hepta-intelligence-eval/src/self_evolution_selection.rs:225–330,372–405` | 先 prepare 真实纵向评估，后 admit 独立 Selector 签名；未发现 crate 外生产调用 |
| artifact Selected | `hepta-learning-artifacts/src/selection.rs:352–396` | Selected lifecycle 与 load_selected_candidate 原语，不等于 activation；未发现生产自动采用调用 |
| 实际 durable publish 与重开 | `owner_service.rs:100–148,454–524`；`shared_terminal_runtime.rs:410–468` | Publish→Load→Predict 有真实实现；必须外部组合实际 owner、publication 与文件，handle 只在当前进程中有效 |
| 每次使用重验 | `shared_terminal_cell.rs:324–371,395–428` | 重开 payload/snapshot、检查 CURRENT，并在 Predict 重验，不能用 cached caller bytes 代替 |
| ordinary cognitive read 使用已配置 ranker | `cognitive_ranker.rs:243–274,327–369`；`config.rs:302–322`；`runtime.rs:105–109`；`state_control.rs:279,362` | 真正使用入口存在，但默认 config 为 None；load_evaluated/with_cognitive_ranker 无非测试调用，CurrentCognitiveRegistry 实现仅测试 |
| 独立 CURRENT reader | `owner_current_reader.rs:41–88` | 可读 authoritative registry view；未发现其桥接到普通 ranker/bootstrap 的生产实现 |

因此，“有 publish/load 函数”和“下一个普通任务已经冷加载并真实使用新参数”是不同验收项。当前没有后者的真实 receipt。本次没有将相同模型/NoChange 的下一请求当作参数 adoption 成功。

## 5. 本次可实现并已写出的第一步：完整 runtime readiness

### 缺陷证据

原 `state.rs:629–635` 的 plasticity readiness 仅要求：

`Running && app_server_ready && !fenced`。

相邻 `automation_admission_ready`（614–624）、普通 run 控制门和 objective reconciliation 则还要求：

`critical_stores_ready && revocation_ready && required_ports_ready && admission_open`。

`PlasticityRuntimeOwnerV1::run` 每次 dequeue 后只读取这个较弱 predicate。因此在 runtime 的前置条件缺失或全局 admission 已关闭而其他三个条件仍满足的状态下，参数与拓扑请求仍可进入真实 durable proposal owner。这是源码层面的准入不一致；未声称已观察到生产事故。通常 runtime 启动顺序已经在打开任务前准备这些条件（`runtime.rs:205–247`），但 owner 本身不应以较弱判断绕开它们。

原 lifetime fixture（250–255）只 refresh/mark AppServer ready，其他关键 ready 位仍为初始化 false，却期望 proposal 成功。这个测试会遮蔽上述不一致。

### 候选改动

生产函数现在直接调用现有的 `automation_admission_ready()`。该函数只是公共运行前置状态检查，不读取 automation store，因此复用不会引入一个新的 automation 授权要求。公共 API、签名/时钟单位、proposal/evaluation/anchor/selection 逻辑不变。

原正向 lifetime fixture 改为异步打开真实 `DurableCognitiveStore`，attach 到 state，再按 production 顺序调用 `mark_runtime_prerequisites_ready` 和 `mark_app_server_ready`。两个原 lifetime/restart 调用相应 await。原请求、签名、NoAdmissibleUpdate 结果和 idempotent restart 断言完全保留；没有为制造成功而新增 NoChange 或改分数。

新增回归通过真实 producer/channel/owner 进行检查。每例从真实 ready 的 state 开始，test-only 子模块只将一个实际私有 runtime 位由 true 设成 false：critical stores、revocation、required ports、admission open。每例依次提交原有完整签名 parameter fixture 和 topology fixture，必须返回 `Unavailable`。每次请求后与 owner 退出后，比较 learning ledger、两份 proposal registry、两份 anchor 的全字节快照。

测试不伪造 Ready/provider/outcome/score/receipt。用于验证“请求能到达 writer 前被拒绝”的既有 fixture 是合成测试凭证和资格数据；它既不证明真实质量，也不证明当前普通请求触发成立。四例只有一个字段被故障注入，正常 startup 的其他位保持真实状态。

新回归有 5 秒 async 等待界限；Drop guard 同时 cancel 与 abort，断言展开时也释放 owner。这个超时不被解释成能强杀同步磁盘操作的硬实时保证。

### 因果覆盖与限制

这只是 dequeue 后的一次完整 readiness 检查。它不保证整个 proposal 事务与并发撤销、关闭 admission 或 lifecycle 变化之间的原子性，也不声称能取消已经进入的同步 durable commit。proposal 内现有签名、owner evidence、registry/anchor 和后续 adoption 门仍分别生效。

旧弱 predicate 在四例中均仍为 true：lifecycle、AppServer 和 fence 没变。原完整签名 fixtures 因而可到达旧真实 proposal path，不能满足新增的 `Unavailable` 与文件无变化断言。候选 delegation 逐一拒绝缺失前置条件。此处是源码因果审查，**尚未运行原实现/候选/mutation 对照**。

新增测试属于现有 Agentd lifetime suite 内跨 Fleet、真实 CognitiveStore、durable learning/proposal/anchor owners 和 producer queue 的集成回归；没有新 public 测试 API。为访问私有 readiness fault state，新增模块仅在 `cfg(test)` 编译。没有改 Cargo/Bazel/dependencies。该 crate 没有 pretty_assertions 依赖，沿用其既有全对象 assert_eq，避免为断言输出新增依赖和 lock 变更。

原 state/lifetime 文件都已超过推荐行数；生产改动替换原函数，新增回归主体在两个新文件中。旧大文件只增加必要的模块声明与原 fixture 初始化修正。

## 6. 实际验证与激活门

`validation/STATIC_CHECK.json` 保存已执行命令与输出：

- 对只读 3bb 准备树 `git apply --check --whitespace=error-all` 通过；
- 在独立最小副本中 apply 后，四个文件逐字节等于候选；
- 反向 apply check 通过；
- 原基线选定输入 SHA 与完整 Git dirty 状态保持一致；
- patch 为 4 文件、+209/-11；生产 API/依赖未变。

这不是 Rust 编译或测试通过。未运行 just fmt、just test、just fix、Clippy、mutation；root 明确本阶段无 Rust 工具，按该范围保留门。必须在 root 独立源审后，通过标准 Rust gate，至少实际执行新增拒绝回归及原 lifetime restart regression，才能考虑合入。不得将源审、diff check 或测试名称改写成 pass receipt。

补丁基于精确 3bb source，不是 v4 组合补丁。应在候选集明确组合后重新冻结最终 source；本次未修改或合并其他 Agentd 预算候选。

## 7. 下一步仍开放的工作及退出条件

1. **真实 terminal observer 接线**：先明确 driver 与 SharedTerminalRuntime/Observer 的实际宿主边界、原 Decision 取得方式、持久 request/response/reconciliation 路径；保留真实 run/source/witness checks。验收为 ordinary terminal 经实际独立 Observer 形成带回执的 outcome，不以 terminal status 自填 score。
2. **信用分配 owner**：从已 acknowledged terminal outcome 构造由实际 CreditAllocator 签名的 conserved credit batch；如果通过 SharedTerminalRuntime 扩展命令，仍需真实调用方、同一 writer/ledger owner、partial-commit receipt 和丢回复 reconciliation。只有一个未使用 façade 不算闭合。
3. **评估后 producer 调用**：冻结 objective/dataset/baseline/evaluation profile；由真实 generator/owner evidence 和独立 evaluation 形成现有 request，再调用已存在 state producer。不能用临时 NoChange 省略候选/evaluation。
4. **独立 selection/adoption**：保留 Selector、FinalUse、artifact publication/CURRENT、migration/rollback/canary 等各自权限与证据；proposal acknowledgement 不是 adoption。
5. **cold next-use**：把真实 owner CURRENT reader 接到 host ranker/bootstrap 是可拆出的桥接工作，但必须实际重开文件、匹配 lineage 和 selection，再由不同普通 run 的 committed use receipt 验收。单元测试中拼出的 digest 不够。

调用方提供的 `now: u64` 被 runtime 原样带过队列，native capture 则拥有毫秒时钟。此处记录为**待明确的 clock contract 风险**：现有 plasticity timestamp API 未在该边界写出同一单位/clock 约定。本次不猜测秒/毫秒、不悄悄改变库 API，不把简单一次取墙钟声称为 final-use 期限闭合。

ordinary learning trigger、真实 credit 驱动的参数更新、独立 adopted 模型和 cold-next-use 真实任务证据仍全部保持开放。

