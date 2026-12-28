# Ordinary learning 最小宿主切片设计

## 决策与可验收范围

**选择路线 A：在 `hepta-infer-worker-host` 上层新增显式组合宿主，把真实 native driver 与唯一 Agentd 放在同一进程；Agentd 内部增一个受监督的学习协调器，继续通过现有 state producer 和既有 owner 提交。** 不给 Agentd 增加对 worker-host 的生产反向依赖，不启动同一 workspace/generation 的第二个 Agentd，不增加第二个 ledger、artifact 或 proposal writer。

本次是只读设计交付，没有实现上述宿主，也没有运行 Rust、模型、RNG、native 或网络任务。旧 readiness 候选保持原字节。这里的类型名凡标“拟新增”，均为设计接口，不是已存在能力。

建议首个实际运行切片的正向出口是：**一个普通 intelligence request 的原始签名 Decision → 实际 native 终态 → 独立 Observer 的真实 outcome → 独立 CreditAllocator 的守恒 credit → 同一生产 owner 冻结的数据集。** 其完成标志是实际 owner 回执及冷启动恢复，不是训练质量、参数采用或 RSI。实现应拆成本文末尾和 FIRST_DELIVERY.md 所列小补丁，不把整个设计一次写入未验收系统。

原始完整目标仍要求后续走完 `submit_parameter_plasticity_v1`、独立选择和不同普通请求的 cold next-use。源码表明，不能把现有函数直接首尾相连完成这一目标：

1. terminal 与 plasticity bootstrap 各自试图持有学习 ledger，当前组合会争用唯一 writer 或分裂 frontier。
2. 原签名 Decision 没有由普通调用方持久保留；ledger 的 authentication digest 不能还原签名。
3. credit 没有进入 SharedTerminalRuntime 命令，也没有 historical-credit 对账入口。
4. 真实 credit 与 NDU projection/neuron eligibility 的任务级映射尚未接线。
5. parameter proposal 接受 Parameters/Model；terminal tabular publication 与普通 cognitive ranker 要求 Policy，且没有 proposal delta 到可加载 payload 的生产 codec。
6. 独立未来窗口评价、Selector、FinalUse、owner CURRENT 与冷加载必须分别真实存在。没有这些输入时，协调器应持久记录等待/拒绝原因，不能自己签出成功。

这些工程断点与外部评价输入是不同问题。宿主、journal、队列和只读 frontier 适配可以直接开发；真实签名、真实质量和未来时间窗口不能由开发者代填。

## 1. 固定检查对象

- 完整源码根：`/tmp/hepta-ci-prepare-subject-222d`。
- Git HEAD：`9f1ae4287ce04762858634d5551618aa94c6cfb4`；叠加精确 3bb 的 17 文件准备树。
- 上一份只读审计：`/workspace/scratch/222d543d0b06/ordinary-learning-admission-222d/research/AUDIT.md`。
- 上一份机器调用图：同目录 `CALL_GRAPH.json`。
- 已冻结 readiness patch：`plasticity-runtime-admission-from-3bb.patch`，SHA-256 `876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2`。本设计不改变它，源码候选仍需标准 Rust gate。
- `AGENTS.md` SHA-256：`c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480`。

以下定位以该固定树的 `codex-rs/` 为前缀。完整路径、字节数、SHA-256 和行数在 `SOURCE_INPUTS.json`；基线 dirty 状态与冻结候选身份也在其中。对引用的“无生产调用”结论，沿用既有调用图的固定树直接引用扫描，不将其描述成部署遥测。

## 2. 决定架构的具体源码事实

| 约束 | 函数级证据 | 对实现的影响 |
| --- | --- | --- |
| 普通 worker 目前绕过 learning wrapper | `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs::main`，63–86 | 有 intelligence binding 时仍直接调用 run_intelligence；新宿主必须实际改变普通工作的调用入口，不能只新增未被调用的 facade。 |
| durable wrapper 已保留真实 driver | `native_terminal_durable_learning.rs::run_intelligence_with_durable_learning`，234–315；capture_prepared，319–430 | 复用原执行、journal 和 Observer Submit/Query。不得为 capture 再调用模型。 |
| 进程内 handle 不是 wire | `hepta-agentd/src/shared_terminal_runtime_protocol.rs`，35–108、193–215 | Prepared 含 owner Arc；模型 handle 是当前进程 slot；请求可含 File。不能序列化成可由远端构造的能力。 |
| daemon 终态通知信息不足 | `state_control.rs` 中 RunObserveTerminal，505–523；`lane_b_runtime.rs::observe_terminal`，392–428 | phase/revision/terminal bool 不含完整 dispatch/journal/request/source/correlation/output 绑定，不能恢复完整 native capture。 |
| 单 ledger owner 已被强制共享 | `intuition_policy.rs::IntuitionPolicyLearningSink`，82–118；`config.rs::with_shared_terminal_runtime`，474–494 | SharedTerminal 必须使用产品 intuition 的同一 Arc，不能新开 ledger 只为接下一阶段。 |
| plasticity bootstrap 另持一个 DurableLedger | `plasticity_runtime.rs::PlasticityRuntimeBootstrapV1`，122–178；PlasticityRuntimeOwnerV1，182–224；`plasticity_process_bootstrap.rs::load_ledger`，455–466 | 同目录第二次 open/recover 会争用 writer；另目录则不是刚发生 outcome/credit 的当前 ledger。需要共享 owner 读视图模式。 |
| 当前 resolver 固定部分输入 | `plasticity_owner_evidence.rs::ConcretePlasticityOwnerEvidenceResolverV1`，38–167 | dataset receipt 和 artifact registry 来自构造时快照；每一轮新学习须从实际 owner 更新，不能在 startup clone 上无限续用。 |
| worker-host 已生产依赖 Agentd | `hepta-infer-worker-host/Cargo.toml`，25–43；Agentd 对 worker-host 仅 dev dependency | 组合根应在依赖图上层。Agentd 反向依赖 driver 会成环。 |
| AppServer 内没有现成生产学习 callback | `hepta-agentd/src/app_runtime.rs::app_server_runtime_options_with_writer`，125–167 | local-turn lifecycle hook 明确为 false/qualification-only；不能打开它就当成真实学习 owner。 |
| 原 Decision 只存认证摘要 | `hepta-learning-ledger/src/model.rs::AuthenticatedDecisionRecordV2`，117–135；`historical_append.rs::historical_decision_receipt`，54–104 | capture 须保留原 ProductionDecisionV2、原 SignedLearningEvidenceV1 和原 predecessor；摘要不能替代。 |
| proposal 不是模型安装 | `hepta-intelligence/src/plasticity_product.rs::ParameterPlasticityProductReceiptV1`，122–133；`hepta-plasticity/src/types.rs::ParameterProposalV2`，191–211 | receipt 包含 governed proposal、registry/anchor，不含已安装 model 或 effect capability。 |
| 两条 payload 路径类型不同 | `plasticity_host.rs::resolve_agentd_plasticity_admission_v1`，661–668；`shared_terminal_publication.rs::PreparedTerminalPublicationV1::prepare`，89；`cognitive_ranker.rs::PinnedCognitiveRanker::load`，210–215 | Parameters/Model 不能直接充当 Policy，反之亦然。不能通过改 kind 标签接通。 |

## 3. 两条宿主路线比较

| 项目 | A：上层同进程组合，选定 | B：保持独立 worker，由 daemon 承接 |
| --- | --- | --- |
| 实际 native 事实来源 | 原 AppServerModelDriver 与同一个 DurableInferenceControl | 须从 worker 传到 daemon；现有 RunObserveTerminal 不够 |
| capture 复用 | 直接调用现有 durable wrapper；同进程传真实 SharedTerminalRuntimeHandleV1 | 需要新 worker→daemon capture 协议和 daemon 端 opaque Prepared 存储 |
| Observer | 复用现有受保护 Unix 客户端、Submit/Query 与 peer/identity 检查 | 可复用 wire 语义，但客户端须抽到无反向依赖环的层，或由 worker 保留 Observer 交互 |
| credit/plasticity | Agentd 内同一学习协调器通过 typed handle 调现有 owner | 同一个协调器可复用，但还需 wire 请求/状态恢复 |
| owner/writer | 每个原 owner 只有一份 | 也可做到一份；不能把远端 receipt/digest 当 owner 视图 |
| 原 Decision | 两条路线都须从实际准备/提交边界保留完整原件 | 同左，还需绑定原 Decision 查询的 transport 身份 |
| 生命周期 | 新上层宿主成为该 workspace 唯一宿主；driver 与 Agentd 一起 drain | 保持既有进程拓扑；管理 worker 丢失、Prepared 过期、重连和未知 commit |
| 新内部协议 | 有：有界学习队列/journal schema | 有，且增加一个审核面更大的跨进程协议 |
| 必须新增跨进程协议吗 | **driver→terminal/credit/plasticity 不需要**。独立 Observer/FinalUse 现有 Unix 协议保留；缺失的 CreditAllocator 服务仍须真实宿主接口 | **需要**，除非把实际 driver 迁入 daemon，这又回到 A 或较大 dependency 重构 |
| 第一交付范围 | 入口组合、原 Decision 保留、credit 命令/历史查询、协调器；后续共享 frontier | 上述公共改动，加新 wire、版本协商、身份/限额、未知状态查询 |
| 局限 | 需明确 supervisor 唯一宿主的启动选择，不是给旁路 CLI 加布尔开关 | 更接近现有部署，但首个真闭环协议面更大 |

选择 A 是为了复用已存在的真实 capture 执行与恢复语义。Generator、Observer、CreditAllocator、Evaluator、Selector、FinalUse authority 的信任和职责仍分别保留。进程共处不产生新的学习或采用权限。

路线 B 若将来需要，最小 wire 至少有：固定 schema/capability 版本，agent/generation/run/revision，原 request/dispatch/native journal 内容身份，prepare attempt ID，有界 signed outcome/relation 原字节，expected predecessor，Submit 与 Query，未知提交状态、到期/取消、socket peer 绑定及重放约束。Prepared 只保存在 daemon；wire 携带索引和声明，不携带可由客户端伪造的 Arc/File/owner token。

## 4. 选定路线的组合位置

### 4.1 新文件与现有接入点

下列是修改清单，不是本次已经写入的源码：

| 拟新增/修改位置 | 具体职责 | 现有调用点 |
| --- | --- | --- |
| 拟新增 `hepta-infer-worker-host/src/ordinary_learning_host.rs` 与显式组合二进制入口 | 创建一次 Agentd config、实际 driver、唯一 native control；接收真实已附加 intelligence binding；调用 durable wrapper；持久绑定原 Decision 和本次 request | worker main 38–46、63–74；codex_hepta_agentd::run 已公开 re-export |
| 拟新增 `hepta-agentd/src/ordinary_learning_runtime.rs` 与独立 protocol/journal 模块 | 受 RuntimeTasks 监督的 bounded coordinator；不持 ledger/artifact/proposal writer，不持私钥 | runtime.rs::run 93–104 构造 state/producer；296–306 注册已有 owner |
| AgentdConfig 新显式 bootstrap，拟名 OrdinaryLearningRuntimeBootstrapV1 | 绑定确切 agent、generation、同一 shared handle、实际 owner input providers、journal 和容量；consume once | 与 with_shared_terminal_runtime 474–494 同类模式 |
| intuition_policy_serving.rs/原 Decision 宿主 journal | 原 prepare/commit 边界保存真实 ProductionDecision、原 evidence、原 predecessor；commit 后绑定真实 AppendReceipt | authenticate_canonical_intuition，112–150；intuition_policy_service.rs::commit_intuition_policy_v3，153–177 |
| shared_terminal_runtime_protocol.rs 与独立 credit 模块 | 增 Credit/HistoricalCredit typed 命令；沿 same-sink owner 执行 | 请求枚举35–108；owner dispatch shared_terminal_runtime.rs 287–363 |
| hepta-learning-ledger/src/historical_append.rs 邻接 credit 文件 | 只读核对确切历史 CreditBatchV2 及独立 witness，不刷新过期 authority、不补写 | 现有 historical Decision/Outcome 约束 |
| 后续 plasticity_runtime.rs、plasticity_host.rs | 增 shared-owner admission 模式，保留唯一 proposal/anchor writers | resolve_agentd_plasticity_admission_v1、propose_agentd_plasticity_v1、state submit |
| 后续独立 codec 与 adoption 组合模块 | 把明确参数 delta 映射到确切 payload；验证选择/采用后冷启动装载 | 当前没有 production delta→payload bridge，不塞进普通终态函数 |

新增主体独立小文件、私有接口为主；不向外公开 AgentdState 或 writer。测试放显式 path sibling 模块；不增加生产测试 helper/测试 signer。若新增二进制，维护 Cargo/Bazel 声明并走标准 gate。

### 4.2 启动顺序

1. 从真实受保护配置恢复 fleet identity、独立信任、learning ledger/witness、artifact owner、proposal registry/anchor、Memory Replay host 和独立 endpoint。缺 owner 拒绝启动该模式；不创建空白 authority fallback。
2. 唯一 LedgerWriter 放入一个 Arc<IntuitionPolicyLearningSink>。以同一 Arc 调 AgentdIntuitionPolicyHostV1::new_product 和 SharedTerminalRuntimeBootstrapV1::new，保留后者返回的真实 handle。
3. 先配置产品 intuition，再调用 with_shared_terminal_runtime，利用现有 pointer-identity 检查。若开启 retrieval learning，须专门做同一 owner 适配：CognitiveRetrievalLearningSink 当前另持 Mutex<LedgerWriter>，不能第二次 open 同一路径。
4. 配置 bounded coordinator bootstrap。Agentd 在 state/现有 plasticity producer 装配后，把 coordinator 与共享 owner 都注册为受监督任务；不能 spawn 后遗忘 lifetime。
5. 启动同一个 codex_hepta_agentd::run(config, arg0_paths)。上层 driver 仍经原 AgentdClient/control socket 使用真实 state；同进程不跳过 ready/fence/run-owner 检查。
6. 真实 prerequisite、critical stores、revocation、ports、admission、AppServer 都完成后才接普通请求。常驻 driver/control owner 不为每次请求重新 open journal。
7. 原 Decision 与 intelligence handoff ready 后，以 NativeDurableTerminalLearningV1::new(shared_handle, policy_id, original_decision, unix_observer, timeout)，调用 run_intelligence_with_durable_learning。
8. 关停先停 admission，再 drain 已接受 driver/coordinator 工作，保留未知结果和真实回执，最后退出原 owner。取消等待不等于取消已经进入的同步持久提交。

这是唯一宿主的显式部署模式。原单次 CLI 可兼容保留；如果 supervisor 仍启动它，不能说 ordinary learning 已接通。集成验收须从新真实宿主入口发起普通请求。

## 5. 第一切片：Decision → native → outcome → credit → dataset

### 5.1 原 Decision 的保留发生在原边界

AgentdIntuitionProductInvocationV1 已持原 evidence 和 expected predecessor；prepare_v3 的 prepared 可读取 production_decision()。在现有 commit 前持久保存原件及 episode/run/intelligence binding，commit 后保存原回执。不得从 authentication_digest 拼回签名，不得用新签名重新 append 原 Decision。

journal attempt 绑定 workspace/agent/generation/run、原 decision record、request/candidate/scoring/assignment/profile/support 内容、predecessor、raw evidence digest。journal 是协调状态，不是 authoritative learning ledger，不能自行授权 append。

commit 出错但含真实 acknowledgement 时保留它。超时/通道断开不等于“没有提交”。恢复调用 historical_decision_receipt，比较原完整对象、predecessor、record/event/chain digest 和 witness state；只有 WitnessAcknowledged 推进已确认路径。

### 5.2 native capture 复用原 durable 实现

native_terminal_learning.rs::capture_observation 285–362 从同一 DurableInferenceControl 核对 native record、dispatch、输出、owner authority。Succeeded 不能直接转换成正 reward。

已有顺序须保持：原模型执行/恢复 → 原 observation 与 owner PrepareNativeTerminal → begin_native_capture 保存原 request、binding/predecessor、ledger/native/endpoint 身份 → 独立 Observer Submit/同 attempt Query → 确切 signed response 原字节先落盘 → decode/CommitNativeTerminal → 保存真实 append 或包含它的 admission-change 错误。

native_terminal_capture.rs::commit_native_terminal 先重读 Memory source，在 writer 锁内检查 run、原 Decision、ledger owner、source 和双 Observer 证据，再 append；事后 source 改变仍返回已提交 receipt。不能移除后验检查或将错误改成新成功。

协调器触发放在实际 owner commit 结果边界，例如 SharedTerminalRuntime 的 CommitNativeTerminal 分支，把原 attempt/binding 与真实 receipt 持久关联；worker 的普通可构造 DTO 只能作查询提示。推进前由 owner 重核，不信任客户端字段。

触发记录区分 CaptureAccepted、OutcomeCommittedAdmissionChanged、CapturePending。仅当前仍合格的 accepted outcome 可继续学习。先 intent 后 append、保存 ack 再通知可以恢复丢通知，不代表两文件天然原子。仅恢复到 HistoricalOutcomeReceipt 时，原库只证明 outcome/witness，不证明未记录的原 relation admission；不能提升成完整 capture 成功。

### 5.3 Credit：新增命令，保留原写门

拟新增 typed 命令：

- Credit { predecessor, batch: CreditAllocationBatchV1, evidence: SignedLearningEvidenceV1 }。
- HistoricalCredit { original_predecessor, original_batch, original_evidence }。

Credit 分支检查真实 readiness，再进入同一 sink 的 with_writer；锁后按 owner 合同取当前时间，调用既有 LedgerWriter::append_credit_batch。reply 丢失不取消提交；事后关闭准入仍保留真实 receipt。

CreditAllocator 必须依据原 outcome 与实际使用/贡献记录产生输入，匹配 episode/outcome/value、真实 target、support、finalized batch，满足精确守恒和独立角色门。validate_credit_batch 要当前有效 terminal outcome、同 episode Decision，且 allocator 与 Generator/Observer 在 controller/credential/key 上独立。

native capture 已 append outcome，因此这里只 append_credit_batch；不能再次调用 outcome+credit closure 产生第二个 outcome。append_outcome_credit_v2 的 partial-receipt 原则可复用，但不重复其 outcome 写入。

Credit 前 journal 保存原 batch/evidence/predecessor；ack 后保存真实 event/chain/witness。拟新增 historical_credit_receipt 只读重建 CreditBatchV2，核对 payload commitment、排序/守恒后的原事件和 witness；不新写、不刷新过期 grant。缺该方法时 reply 丢失只能待对账，不能换新 batch ID 绕过重复约束。

predecessor 漂移时先查原意图。确认未提交、原条件仍成立后才可走另经审核的重提流程；变更 attempt/predecessor/签名输入单独留痕，禁止无限自动重签。

### 5.4 Dataset 与训练入口

通过现有 Freeze 命令把真实 dataset producer 证据交同一 LedgerWriter::freeze_dataset，返回 DatasetSnapshotReceiptV3；绑定 exact record 集、objective、ledger head、source rights/withdrawal 和时间。记录 ID 列表/文件 hash 不是已认证 dataset。

第一数据切片不需要自动 Train。若后续采用 terminal baseline，须真实 Replay grant 与 SignedDecisionReplayBindingV1，优先 TrainBound；freeze_terminal_cell_from_owner_v1 只支持同质 state/objective/action set，且有每 action 最少样本门。一个普通请求不保证支持完整；不足须保留负结果，不能造样本、改 action set 或降低门。

## 6. 接入 submit_parameter_plasticity_v1 的准确方式

### 6.1 先修共享 frontier，保留唯一 proposal writer

AgentdState::submit_parameter_plasticity_v1 → AgentdLearningPlasticityProducerV1::submit_parameter → PlasticityRuntimeHandleV1::propose_parameter → owner dequeue → propose_agentd_plasticity_v1 已存在。新 coordinator 在 Agentd 内使用它，不公开 State，不在 worker 中另建 proposal writer。

当前 resolve_agentd_plasticity_admission_v1 对 DurableLedger 只使用 snapshot，但参数迫使 bootstrap 独占整个 ledger。最小可审 refactor 是提取私有 authoritative-frontier 核心：

- 旧 standalone public wrapper 仍从自己的 DurableLedger 取 snapshot，保留旧接口/错误语义。
- 新 shared-owner 模式只能从 IntuitionPolicyLearningSink 的真实 writer 锁取 LedgerSnapshot、当前 verifier/trust generation；不是增加“传入裸 digest 即可信”的 public 函数。
- artifact 从实际 LearningArtifactOwnerService 或 ArtifactOwnerCurrentReaderV1 的 opaque VerifiedCurrentRegistryViewV1 读，不接受 caller-authored registry clone 为最新事实。
- proposal/anchor writers 留在原 PlasticityRuntimeOwnerV1；用模式 enum 保证 standalone-owned 与 live-shared 二选一，不同时打开两个 backend。
- dataset/artifact resolver 按该轮真实 receipt/current view 重建；NDU、eligibility、broadcast 和 parameter signal 仍由实际 resolver 核验。
- submission 前重解析 frontier，完整比较请求中 Observer 签名的 admission；不相等即拒绝，不暗中覆盖签名绑定数据。

Memory/外部 endpoint I/O 在锁外。重取 writer 后再取时钟、验证 generation、trust、head 和 source。artifact CURRENT 双读保证那次读取一致，不保证之后永不变；新适配保留提交前重验和使用重验，不把两个点时视图说成分布式原子事务。需要更强原子撤销语义时须另审统一调度/租约合同，不能靠 mutex 名字作保证。

已冻结 readiness 修复同样只是 dequeue 时完整 predicate，不是整个 proposal 事务对并发关闭的原子性保证。

### 6.2 Credit 不自动等于可用的 plasticity signal

PlasticityDynamicOwnerEvidenceResolverV1 的真实来源是 NDU journal 当前 selected projection、neuron SparseJournal checkpoint 与 acknowledged anchor、已发布 Policy 类型 immutable broadcast mapping，以及对具体 layer/parameter 的 eligibility/modulator/learning rate/bounds/evidence digest 重算。

current_modulator、current_eligibility、resolve_parameter_signal 在 plasticity_owner_evidence.rs 323–375、409–475。coordinator 不能把 outcome.value 直接塞为 modulator。

NDU 生产 mutation 是 hepta-ndu/src/owner.rs::NduAuthenticatedOwnerV1::apply_mutation（249–297）：先构造 exact FinalUseBinding，再 claim/with_verified_use，最后修改原 store。coordinator 只能向真实 NDU owner 提交按贡献/投影合同生成的请求与真实 FinalUse grant，不能直接调用内存 NduProjectionJournal::append_projection 假装 owner 接受。

当前缺失的是：这次 ordinary request 的 conserved credit、真实使用的参数/trace 与 NDU subject/eligibility checkpoint 间的因果/内容绑定。实现前要固定映射 schema、数值单位、源记录和撤销规则。journal 能证明投影被选用，不能证明它就是本任务贡献的正确计算。缺映射时保持 AwaitingOwnerSignals，不能用全一 eligibility、零信号或 NoChange 做“闭环通过”。

### 6.3 两层评价顺序

参数 request 不是先提交再补 evaluation。propose_authenticated_parameter_plasticity_v1 对每个 Update 已有独立评价门；Generator-complete 无 update 终态也须独立 Evaluator 证明。顺序应为：

1. 冻结真实 baseline、dataset、owner signals、mutation policy、bounded generation profile 和完整候选；
2. 每个候选实际 materialize 成内容，固定其与 candidate ID 的绑定；
3. 独立执行/评价所有应评估候选，保留负结果与成本；
4. 以真实 evaluations、Generator/Observer/coverage 证据形成 ParameterPlasticityProductRequestV1；
5. coordinator 调原 state submit；owner 重验、append、anchor；
6. 满足独立纵向质量、未来窗口、Selector 门后才进入 adoption。

proposal 前 decide_with_signed_evidence_v2 与 selection 的 decide_with_signed_longitudinal_evidence_v3 不是可互换的同一 receipt。后者要求 future-window Observer 证据和宿主 Unix 微秒时钟。

## 7. 完整 cold-next-use 为什么仍需明确 artifact 合同

最接近普通请求的已有消费点是 cognitive ranker：PinnedCognitiveRanker::load_evaluated 校验 opaque selection 与 exact artifact/generation/objective/dataset，AgentdConfig::with_cognitive_ranker 配置，runtime 装入 state，普通 CognitiveRead/Revalidate 路径实际调用。可直接开发 CurrentCognitiveRegistry 的 production adapter，内部用 ArtifactOwnerCurrentReaderV1，保留每次 CURRENT 重验。

但不能把参数 proposal 接成“现成闭环”：

- parameter admission 只认 Parameters/Model baseline；ranker/shared terminal publication 只认 Policy。
- ParameterProposalV2 保存 FixedQ32 layer/parameter delta，不保存 tabular byte offsets、编码/缩放/舍入、受保护字段和序列化规则。
- SharedTerminalCandidateV1 是 terminal fit 的 tabular artifact，不是 parameter proposal 的应用结果，不能无证据声称同一候选。
- ranker load 要 manifest.content_digest 等于 model_pin.payload_digest，manifest.support_digest 等于 dataset digest；SharedTerminal V2 compatibility manifest 的 support_digest 却是 validated manifest digest（cross_owner_terminal_validation.rs::compatibility_manifest，337–354）。即使都为 Policy，两种 pin 也不可默认互换。
- ranker sensor 是 query hash，action 是 exact memory revision/content；terminal trainer 要同质 state/action 支持。任意 completion 不自然提供完整支持。
- 当前 worker CLI 明确把 intelligence binding 与 context-query 设为互斥，等待 owner 的 combined FinalUse port；不能悄悄绕过以演示认知 next-use。
- load_evaluated 检查 selection receipt 身份，不自行调用 selection.revalidate_current。实际 composition 要在当前 evaluation trust/clock 下重验 selection；长时间持有模型还要明确 selection 有效期/撤销的 use admission，不能让 opaque token 代替当前权限。

本设计不扩展 ArtifactKind allowlist，不选择无 owner 支持的通用权重 apply。若下一 PR 必须实现参数→ranker，要独立冻结 typed parameter-to-policy codec 合同：Parameters/Model 基线与 Policy 包装的不同身份、exact delta 应用、payload/hash/lineage 绑定、Evaluator 实际测量内容、新 cold loader 验证规则。另一方案是新受限 Policy 参数 API，但它改变既有 gate 类型范围，须独立评审，不能混入 readiness/outcome-credit 补丁。

第一选择仍是完成明确的真实数据切片。完整终点未完成前，“有 Publish/Load”“下一次还能用旧模型”都不算 changed adoption。

独立选择既有次序可复用：

prepare_self_evolution_selection_v1(policy, request, evaluation_bundle, metric_roles, signed_evaluation, longitudinal_time, dataset_receipt, ledger_snapshot, verifier, now)
→ 独立 Selector 签 payload
→ admit_self_evolution_selection_v1
→ 当前 trust/time 复核
→ 原 artifact owner publication/CURRENT
→ 真实 supervisor/host generation handoff
→ 新进程从 exact files 冷加载
→ 不同 run 实际使用。

模块路线的 RuntimeModuleSupervisorV1::register_selected_shadow 也只进入 Shadow，promotion/canary/handoff 仍走原门。此调用不是普通参数激活，不应为通过验收自行替换模型。

## 8. 必须来自真实外部来源的输入

| 输入 | 真实来源与作用 | 缺失状态 |
| --- | --- | --- |
| 产品 intuition 资格与原 Decision | 已激活 Generator/资格主体；原 profile/scoring/assignment/evidence 和真实 commit | 不执行该 capture；不补签旧 Decision |
| native FinalUse | 原独立 UnixFinalUseAuthorizer，绑定 exact turn/start | 不 dispatch |
| Memory Replay/source | 原 Memory owner 当前 grant/revision/workspace/parameter scope/support | 拒绝或等待，文件 hash 不能代替 grant |
| terminal usefulness | 独立 Observer 的实际任务结果、terminality/delay/censoring/unit profile/native relation | Pending/Refused；Completed 不是 reward |
| conserved credit | 真 CreditAllocator 与贡献证据、独立 principal/controller/key、exact conservation | AwaitingCredit；负值/残差/拒绝保留 |
| dataset producer | 同一实际 ledger 当前 producer 与真实 freeze plan | AwaitingDataset；不拼任意 digest |
| NDU/eligibility/broadcast | 当前 NDU owner、neuron anchor、artifact policy 及本任务绑定 | AwaitingOwnerSignals |
| candidate quality | 独立 Evaluator，冻结任务/指标、完整候选、原 baseline 和资源成本 | EvaluationRejected/AwaitingEvaluation |
| 纵向窗口 | 独立 Observer 实际 future windows/source cuts、Unix 微秒域 | AwaitingFutureWindow，模拟时戳不通过 |
| selection/adoption | 独立 Selector、原 publication/CURRENT、必要 supervisor/FinalUse 门 | Proposed/Selected 不等于 Adopted |
| cold next-use | 新 owner generation 真 reopen、decoder、当前来源/撤销检查、不同 run 实际消费 | ColdUseUnproven，不补写成功 receipt |

签名角色分离仍由原库执行。外部 authority 返回签名证据或实际 owner 结果，不要求将其私钥交给 agent。

## 9. 时钟、并发与恢复合同

1. SharedTerminal 原合同是 native Unix 毫秒，Memory grants 保留秒域。Memory 时间不是 learning ledger 时间。
2. longitudinal_time 是 Unix 微秒；其 evidence、dataset principal 有效期和 verifier 须同域。现有 cross-owner terminal 用不同 evaluation owner 并分别采 ms/us，不能乘 1000 重写已签证书。
3. plasticity 当前 now:u64 随队列传递，边界未显式单位。激活 shared mode 前须明确签名/owner 数据单位和锁后采样；不能把 terminal ms 直接代入所有评价 API。
4. 本地超时/排队预算用 monotonic 时间，UTC 用于已定义凭证窗口。endpoint/队列/锁等待计入原 invocation 生命周期。
5. 一个 ledger 只有一个 writer。真实独立 evaluation owner 可有自己的 ledger，但不能用复制生产 ledger 逃避 frontier 检查；跨 owner 只能通过明确 provenance/binding。
6. journal 先 intent、再真实 owner 操作、再 receipt/notification；每个 crash 切点允许待对账。receipt 不因 cancellation、post-check 或掉线消失。
7. 输入过期/变更、证据不足时保存等待/拒绝，不新开 attempt 无限重试，不把 unknown 当 absent。容量、pending TTL、每阶段预算启用前固定。

## 10. 端到端验收事件与内容身份

以下事件名是拟新增协调 journal schema，不是声称现存 ledger 已有的 event。原 authoritative event 类型仍用现有库。

| 顺序/拟事件 | 绑定原事实 | 推进条件 |
| --- | --- | --- |
| E0 SourceFrozen | source commit/build、host/config/trust/clock profile、agent/generation、预算 | 明确实际可执行版本 |
| E1 OriginalDecisionIntent | 完整 ProductionDecisionV2、原 evidence/predecessor、run/episode、scoring/assignment/profile/support | 原件 fsync，无自行签名 |
| E2 OriginalDecisionAcknowledged | AuthenticatedDecisionV2 真 AppendReceipt、ledger binding/witness | 同原意图，WitnessAcknowledged |
| E3 NativeDispatched | 原 control operation/reservation/dispatch、FinalUse、request/source/correlation、thread/turn/model/provider | 真 dispatcher；次数单列 |
| E4 NativeTerminalObserved | exact native record/output/tokens、physical status、owner observed-ready | 同 driver/control 推导；无 reward |
| E5 CaptureIntent/ObserverResponse | canonical binding、endpoint、attempt/request digest、原 response bytes/outcome/relation evidence | response 先落盘，原身份/签名门 |
| E6 OutcomeAcknowledged | AuthenticatedOutcomeV2 event/chain、ledger/witness、accepted 或 admission-changed | acknowledged 且当前可学才继续 |
| E7 CreditIntent/CreditAcknowledged | exact batch/evidence、outcome/targets、values/residual、前驱、CreditBatchV2 receipt | 守恒/独立门；无第二 outcome |
| E8 DatasetFrozen | DatasetSnapshotReceiptV3、exact records/objective/source/train cut/head/producer | 不混 holdout，不用撤销数据 |
| E9 OwnerSignalsBound | NDU selected projection、neuron checkpoint/anchor、broadcast、parameter mapping、各 evidence | 真实任务级关系，非手写 signals |
| E10 CandidatesMaterialized | baseline bytes、codec/generation、完整候选/coverage、各 payload/delta identity | byte-level 更新，完整候选冻结 |
| E11 PreProposalEvaluation | 原候选/baseline/frozen plan、全部真 evaluation、原角色 evidence 和成本 | 应评估候选齐备，负结果保留 |
| E12 ProposalAnchored | submit_parameter 真返回、registry predecessor/head、anchor/composition digest | 仍无 adoption 权力 |
| E13 LongitudinalSelection | future windows/source cuts、evaluation trust、Selector 原签名、opaque token | 当前 trust/time，不倒填时间 |
| E14 ArtifactPublishedAndAdopted | payload/manifest/publication/CURRENT、selection→payload 内容绑定、host/supervisor handoff | 真新候选采用，不能只写 Selected |
| E15 ColdNextUse | 新进程/generation、reopen、CURRENT/source、different run ID、decoder/runtime、真预测/使用 | 新内容被普通请求消费；旧模型/cache不算 |

第一数据切片要 E0–E8 真正向和故障轨迹，不声称 E9–E15 已发生。原完整任务闭合要求 E0–E15 全部。Proposed/Waiting/NoChange 都按原状态报告。验收附原 artifact、journal 段身份，不仅手写汇总 JSON。

## 11. 必要回归与实际验收

| 回归 | 需要证实的行为 |
| --- | --- |
| 真启动组合 | 一个 Agentd、learning writer、artifact owner、proposal/anchor owner；同 Arc 检查生效；未 ready 拒绝 |
| 原 Decision 完整性/冷恢复 | 改 raw evidence/predecessor/run 必拒绝；丢 ack 只读复核；不追加第二 Decision |
| native 事实漂移 | dispatch/output/correlation/thread/turn/model/provider 任一不匹配拒绝 capture |
| Observer/未知状态 | 未授权、不独立、过期、relation 错绑拒绝；Submit 超时只 Query 原 attempt，不再次执行模型 |
| 已提交后 source/准入变化 | 错误保留真 ack；不提升成可训练成功 |
| credit 正负向 | 真 terminal outcome 上独立 batch 可写；错误 episode、非 terminal/已修正、重复 outcome、未知 target、角色重合、守恒失败拒绝 |
| credit 丢回复/冷启动 | 历史查询不写 ledger/witness，不刷新权限，不换新 ID 重 credit |
| shared frontier | outcome/credit 后 proposal 读实际新 head；旧 resolver/admission 拒绝；无第二 writer |
| plasticity readiness | 保留已冻结每个缺失前置/closed-admission 回归；拒绝时 registry/anchor 不变 |
| payload 身份 | 参数/保护字段/舍入/编码漂移拒绝；Policy/Model 混标拒绝 |
| selection/采用当前性 | trust旋转、selector到期、CURRENT变化、source withdrawal 阻断使用；旧receipt不当新权力 |
| 真 cold next-use | 丢弃内存handle/cache，新进程reopen，以不同run消费新内容；来自正式普通入口 |

单元/集成测试可用明确合成 fixture，但测试 signer/mock provider 通过不是生产闭合。真实质量验收需要真实 authority、任务数据、原 owner 回执。NoChange 是合法持平/负结果之一，不能替代 changed-adoption 正向样例。

## 12. 成本口径

同时保留：

- **请求响应成本**：真实 ingress 到原 native terminal/response；含排队、FinalUse、context/provider、network/model 时间和失败。
- **学习可采用延迟**：outcome 到 signals、完整评价、proposal、真实未来窗口、selection/publication/adoption；未来观察等待单列，不算 CPU。
- **完整闭环成本**：启动/导入、dispatch、Observer/CreditAllocator、ledger/witness/intent fsync、freeze、signals、所有候选 materialization/evaluation、publication、冷启动/冷加载与下一次使用；含失败/未知。

按进程保留 user/system 与 children CPU 的包含关系。父进程已包含 children 的总数不能再加 child 明细；同进程阶段 CPU 仅作归因，不能与外层再相加。并发墙钟保存区间与端到端 span，不机械相加重叠区间。

native/model调用单列 attempt、实际 dispatch、reconciliation query、成功/失败/未知和实际 token 账单；Query 不是新 native。写入字节、fsync、journal/source/artifact/hash 与 packaging/publishing 窗口单列；record-prefix 未含最后写入的覆盖边界要注明。

有界预算是宿主显式输入，不能把“20 小时研究要求”做成无人推进的长实验。本设计没有使用 Colab/Kaggle，没有科学执行或性能收益。

## 13. 实现顺序与退出条件

| 小块 | 可直接写代码 | 硬退出条件 |
| --- | --- | --- |
| P1 原 Decision intent/真实组合入口 | exact原件 journal、显式上层host、原driver durable wrapper、受监督coordinator bootstrap | 普通请求从新入口执行；冷恢复不重放模型/Decision；缺真authority仍阻塞 |
| P2 credit/历史查询 | 同sink Credit/HistoricalCredit、原签名/守恒/witness门、只读恢复、Freeze接线 | 至少一个真 outcome→credit→dataset 正向及拒绝轨迹；第一数据切片终点 |
| P3 shared-owner plasticity | 私有frontier核心、live owner/view、每轮resolver、原submit；保留旧standalone API | 真signals/evaluation齐时走原owner；旧frontier必拒；writer唯一 |
| P4 单一payload家族 | 冻结受限codec、baseline/delta/candidate/manifest/consumer映射 | 不改kind骗gate；确切新内容被评价；缺合同不进入下一步 |
| P5 独立采用/冷使用 | 真纵向Evaluator/Observer/Selector、publication/CURRENT、冷启动adapter和普通消费 | E0–E15、真下一任务质量和完整成本；拒绝/无收益也保留 |

本设计推荐可实现的宿主与数据路径，不声称七类细胞学习完成。实际采用、质量结论须在相应 owner 回执、标准 Rust gate 与真实任务证据出现后更新。

