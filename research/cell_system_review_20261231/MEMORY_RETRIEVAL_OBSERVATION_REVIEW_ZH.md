# 首个记忆检索学习切片：真实观察来源、原请求终态与 decoder 接线复核

## 结论与审查范围

固定生产源码基点为 `d9510860b5238cfa7aab6b9f272104bfba8c4d4d`。本次只读审查，不运行模型、Observer、过滤器、native/HIA、Rust 编译或测试，不重新打开任何活 owner，不重放未知任务。37 个原文件的 Git blob 与完整内容摘要另列于 `MEMORY_RETRIEVAL_OBSERVATION_SOURCE_INDEX.json`；索引限定实际审读范围，不把取到完整文件称为覆盖了该文件全部职责。以前阶段未发布或缺页的实现保持原 UNKNOWN，不从摘要重造。

**最小真实观察入口已经存在，缺口主要在组合和观察语义。** 原 CognitiveStore 能给真实持久内容及 revision/scope/citation 支持；原 AppServerModelDriver 能把上下文绑定到真实 turn/start，并由原 DurableInferenceControl 保存请求、派发、实际输出与终态；durable native capture 又能保存独立 Observer 的完整请求、一次 attempt、签名响应意图和原 ledger 历史恢复身份。无需另造全局观察 writer。

**这些事实不等于有限观察头已有合法 ±1 输入。** 真实来源证明这些字节来自所述 owner/请求，不证明文本命题为真，更不证明不同读取满足已知、固定、对称、条件 IID 的 Bernoulli 观测律。Completed、Succeeded、模型置信度、nonce、配额 Settled、已付成本均不能直接译为正观察；超时、失败、缺失、censored 也不能自动译为负观察。

原 DEVELOPMENT 的首个切片 C1-PROMPTED-MEMORY-RETRIEVAL-RANK 明确是 request → objective → bounded retrieval → NDU/定价与择时 → context compilation → LLM retrieval-use action → read-only report → outcome/delayed correction → credit → artifact proposal → next-snapshot shadow/rollback。[原 DEVELOPMENT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/docs/DEVELOPMENT.md)

## 1. 现有入口分别证明什么

| 层 | 原入口 | 已有事实 | 不能据此声称 |
|---|---|---|---|
| 原内容 | CognitiveStore::read_citation / explain_memory_head / revalidate_memory_candidates | 原 source/content、digest、scope、revision、citation、KG generation、生命周期/有效期；batch 同事务重验 | 命题为真、已投放给模型、IID 或物理请求已终结 |
| bounded retrieval | observe_memory_retrieval | 私有构造 RetrievalObservation、实际候选/channel rank、局部 limit、top-four omission | 全 store/外部世界完备 |
| 上下文准备 | cognitive_context::read_with_retrieval_context_and_learning | query/limit/owner/generation/control request id、原 cut/read、候选 content hash、序列化 context 和短时 lease | provider 已接收、任务已成功 |
| 原物理终态 | NativeRunRecord + AppServerModelDriver | request、principal/model/generation、payload/context、thread/turn/correlation、实际 output、terminal/boundary/authority 观察 | task utility、真实收费、内容正确、当下新授权 |
| 评价持久化 | run_intelligence_with_durable_learning / begin_native_capture | 原 native record、request/attempt、Observer endpoint、完整请求和签名响应、ledger identity | JSON 本身有权限；具体评价算法已部署 |
| 延迟评价 | LedgerWriter::append_outcome | 独立 Observer、水位、Pending/Censored/Terminal、线性 correction head | 自动完成因果识别，或 correction 是第二个独立样本 |
| MemoryRead/feature | MemoryReadoutV1、NeuronFeatureReceiptV1、Cell readback | 受界的 typed/模型结果与原计算请求 | role 名或 feature 成功即外部观察 |

源入口：[内容/重验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/cognitive_retrieval.rs)、[observation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/cognitive_retrieval_observation.rs)、[context core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_core.rs)、[native record](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/native_control.rs)、[durable capture](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs)。

## 2. 原 Memory 内容与真实投放

read_citation_tx 在原 source_ledger 查 exact id/revision，核 owner/scope，并对实际 content 重算 SHA256；explain_memory_head_tx 在一次事务内取当前 memory、citations、KG generation。revalidate_memory_candidates 明确要求 physical-send caller 使用 batch API，避免逐条跨事务混合 projection generation；检查 revision、scope、content hash、verification、lifecycle、有效期、citation/source hash、KG generation/digest 和 eligibility。[原实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/cognitive_retrieval.rs)

LedgerSourceKind 区分 UserMessage、AssistantConclusion、ExplicitMemoryDirective、PersistedToolResult、FileObservation、TurnSummary。来源标签和内容 hash 不等于 ground truth；一般 SourceCitationRecord 不带原 provider attempt/cost/终态。要证明工具观察发生，必须连接该原操作 owner，不能只看 PersistedToolResult 枚举。[原 source 类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/cognitive_model.rs)

RetrievalObservation 由原 store 私有构造，一次事务内观察最多 7 × 32 个 bounded generator 候选；摘要绑定 owner/workspace、query hash、时间、channel 与 observed 候选。候选说明为 digest-only，最终 raw 文本另从原 explanation 物化。execute_owner_observation 将其与原 DurableCognitiveSnapshot、显式 current generation/context、policy、engram/dynamics 绑定；每个候选须匹配 exact snapshot record，但不会产生独立 utility label。[observation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/cognitive_retrieval_observation.rs)、[owner adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/cognitive_retrieval_adapter.rs)

Agentd CognitiveContext 将真实 control request_id 传入 core，使用原 store 和 launched generation，I/O 后重新检查生命周期。排序只可排列已准入集合；内容来自批量 Current explanation，再遵守 JSON/result 界，并在 awaited ranker/current-provider 后重验原 cut。[State](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/state_control.rs)、[core](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context_core.rs)

cognitive_sensor_id 是 query bytes 的摘要；cognitive_action_id 绑定 memory id/revision/content hash。原 tabular ranker 不支持任一候选时整次 abstain；应用路径为确定排序，propensity 一。它证明行为与支持集，不自动提供探索或未支持策略的因果可识别性。[ranker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_ranker.rs)

外层 context request_binding_digest 绑定 owner/generation/query/limit/control request id、snapshot/read 和 retrieval/ranker policy，并保存短时 host lease。lease 是读取计划约束，不是长期物理 effect clock 或完整 durable native attempt。[wrapper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_context.rs)

## 3. 可直接复用的原物理请求、内容和恢复

真正 turn/start 前，driver 先连接并创建 ephemeral thread，再向原 Agentd 请求 context。它把精确序列化的整个 snapshot 放入 hepta-cognitive-owner additional context，明确标为 Untrusted；owner_context_digest 和完整 additional-context/payload digest 写入原 native dispatch。随后再次 revalidate_cognitive_context，核 snapshot/read/count，FinalUse entry 前检查取消和 deadline。[driver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_app_server.rs)

原 journal 的 apply_observation 核 thread/provider/model/turn、大小、correlation 与终态一致性。未知执行为 Indeterminate，真实 terminal 才释放本地 slot；取消后完成保留 physical truth，但 boundary 为 Cancelled。历史缺 claim-time frontier 会 Quarantined。重复终态不能改原 output/status/correlation；usage refinement 不能擦除 lost authority。[原状态机](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/native_control.rs)

因此最小真实读取起点是：**在已持有原 control 的宿主中，按 exact request id 读 native_record 的原 dispatch/observation；有 capture 时再用会重验且拒 poisoned 状态的 native_capture_record 读原 attempt。** 不能收 caller 裸 NativeRunOutput/NativeRunRecord 后就称认证；公开 struct/digest helper 自身只是数据和完整性工具。历史结果不继承新 current use 权限。

capture_observation 要求 terminal_observed、ObservedReady，逐项比对原 control record 的完整 observation、principal/generation/model/provider/thread/turn，生成 operation/native payload/Codex request/source admission/correlation/output/token 绑定。原 public observation 注释明确它是待签材料，不是独立可信 receipt。[capture helper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs)、[类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs)

durable 路线先取原 runtime preparation，然后把完整 Observer request 写入**同一 DurableInferenceControl 文件与独占 writer lock**，sync 后才 Submit；完整 response 再 sync 后才 Commit。attempt 绑定 native request、整个原 record digest、ledger、endpoint、predecessor、完整 request JSON；Begin/replay/read 重算这些关系，一条 physical request 最多一个 attempt。[journal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/native_capture_journal.rs)、[driver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs)

现成 Unix Observer transport 检查绝对路径、受保护祖先、socket owner/mode/inode、前后 peer uid，绑定 endpoint/principal；schema、attempt/request digest 与帧长均受界。它运送原独立身份的签名材料，不创建 signer/trust，不定义如何评价任务。[transport](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs)、[wire](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_wire.rs)

原 Agentd runtime 在 writer guard 内取 Decision 历史完整签名意图，要求 WitnessAcknowledged 和 active binding，再核真实 State run、Memory source、两份 Observer 签名及其同 principal/controller，然后 append_outcome。post-source 改变会返回已知 ledger ACK。[原 admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/native_terminal_capture.rs)

reconcile_capture 仅 Query 原 attempt 和 HistoricalOutcome，不再生成模型/teacher/签名或重试 learning append。SignedIntentStored、KnownCommit、HistoricalOutcomeReceipt、NoReceiptObserved 保留不同事实；NoReceiptObserved 不证明 in-flight append 永不会完成。历史 Outcome/witness ACK 不自动证明另外的 relation evidence 或当前 capture admission。[原恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs)

大小不能放宽：native output 原界 1 MiB，capture request JSON 原界 64 KiB、response 256 KiB。捕获放不下时仍有原物理输出/终态，不能把 capture 不成功写成原任务未发生。

## 4. 四个确定的组合缺口

### 4.1 driver 支持 retrieval，现 colocated CLI 没打开

NativeIntelligenceLearningRunV1 和 durable driver 有 context_query，run_once 已实际实现 retrieval/final revalidation。但 native_cli_shared_learning::Prepared::run 当前构造请求时明确 context_query: None。该 CLI 的 durable learning 存在不能证明普通任务已执行 retrieval。[原 CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/native_cli_shared_learning.rs)

### 4.2 两个 writer profile 目前互斥

CognitiveRetrievalLearningSink 自持 Mutex<LedgerWriter>；SharedTerminalRuntimeOwnerV1 使用 Arc<IntuitionPolicyLearningSink>。config::with_shared_terminal_process_bootstrap 与独立 cognitive_retrieval_learning 明确互斥，反向配置也拒绝。不能删除一个 if 或重开文件宣称同 owner 已组合。[retrieval sink](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)、[shared runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)、[config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/config.rs)

原 IntuitionPolicyLearningSink::with_writer 已提供同步短借用，guard 不穿越 async。后续可以新增共享模式，让 retrieval **借用现存同一个 Arc**，保持 standalone profile；按原 append_retrieval_assignment_current 提交，核相同 owner identity/ledger pin，不建立另一 writer、mutex owner 或 trust root。[借用入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/intuition_policy.rs)、[append](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-learning-ledger/src/production.rs)

### 4.3 摘要能 join，身份仍不同

assignment 的 episode 当前是 retrieval-episode:{agent}:{body_generation}:{control_request_id}；native request、Agentd run/Decision episode、Observer attempt 各有身份，不能用字符串等值替代关系。published_context_digest 与 dispatch.owner_context_digest 已是精确序列化 context 的交接点，须由原 owners 取事实后显式 join，并纳入新签名支持/获准 lineage，不能改写旧 Decision/support。[assignment](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/cognitive_retrieval_learning.rs)、[ledger fields](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-learning-ledger/src/model.rs)、[dispatch](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/native_control.rs)

assignment 后还有外层 context/currentness 检查、socket、FinalUse 与 provider 接收；仅存在 assignment 不证明这些阶段成功。真实 context 暴露、实际模型执行、task outcome 分别保留。目前摘要使追踪可行，不是已有一个普通完整 causal-episode consumer。

### 4.4 correction ledger 已有，一次 capture 的自动修正循环没有

AuthenticatedOutcomeV1 中 Pending 无 value/observed_at，Censored 不当负样本，Terminal 有实际值与时间。writer 验独立 Observer；ledger 要求 correction 指向同 episode 的未撤回当前 lineage head，拒分叉。[watermark](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-learning-ledger/src/causal_v2.rs)、[writer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-learning-ledger/src/production.rs)、[纠正检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-learning-ledger/src/ledger.rs)

native capture 每个 physical request 只有一个不可替换 response；存过 Signed 后冷恢复仅查原意图 ACK。改 response 会 Conflict，不是新 correction。SharedTerminalRuntimeRequestV1::Outcome 和 append_observed_outcome_v2 可消费另一个合法签名 correction，但本切片尚缺具体 delayed-observer producer/版本化持久意图交接；不能再交 teacher 或覆写 response 补齐。[immutable response](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/native_capture_journal.rs)、[runtime Outcome](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)、[outcome/credit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs)

## 5. MemoryRead、feature 与 H7 的边界

MemoryRequestV1/MemoryReadoutV1 区分 SourceEvidence、ModelPrediction、Mixed；成功须有来源支撑与 bounded value，失败不能携部分值。revalidate_memory_readout_v1 检查 query/generation/snapshot/hops/cells，再向原 source owner verifier 核每个来源。**模型 value 即使依赖来源已重验仍是预测。** 审到的是接口，不能把所有 source/principal/scope 映射当作普通产品已安装。[typed memory](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-cognitive-types/src/memory_cell.rs)、[verifier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory-retrieval/src/memory_cell.rs)

NeuronFeatureReceiptV1 和 Cell readback 解决原 feature request、encoder/head/model/runtime、Q24 drive/prediction、cost/status 的完整性和已执行/未知恢复。公开 builder 明确不认证远端，真实来源仍经原 worker/control。Cell role metric 也只核结构与 measurement identity，independent measurement/acceptance 由外部原 owner 决定。[feature](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-core/src/neuron_feature.rs)、[Cell recovery](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell_inference.rs)、[role](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-neuron/src/cell_role.rs)

SequenceReaderHostV2 已有 acquisition fence、原 plan 冻结/重建、原 control readback、ReconcileOnly 和防第二次 dispatch；返回 Succeeded 不能自动产生 retrieval utility 或 ±1。[原 host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs)

H7FeedbackOracle 不能计入本切片的 production feedback owner。原文件明确 pure qualification-only/in-memory，production_caller/external_effects 等全 false，强制 replay_only；其 scope/credit 守恒不使它成为独立 Outcome 生产者。[原 H7](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/codex-rs/hepta-memory/src/h7_feedback.rs)

## 6. 可实现 decoder 的必要合同

第一输出应是“原内容观察”，不能先造正负标签。以下是待实现合同，不是已新增的认证 carrier：

1. 原 control 借用、exact native request、principal/body/model、原 record revision/digest；有 capture 时核原 attempt/endpoint/request JSON。缺失或 poisoned 不猜完成。
2. 内容只取原 observation.output，或由原 CognitiveStore 按 exact source/memory revision 读取；digest 与原 dispatch/capture/assignment 支持一致。caller clone/同值摘要不替代来源。
3. 显式绑定 objective/proposition、query、完整候选及实际投放 subset、run/原 Decision、context/payload、decoder schema/version/digest。不同目标不能因字节相同合并。
4. 区分 ActualTerminalContent、Failed、Interrupted、Pending/Indeterminate、Unavailable/Revoked/DecodeRejected。失败不是负观测；新 currentness 失败保留已知历史事实并拒新用途。
5. 原 physical request/attempt、source revision、decoder profile 锁定唯一观测。exact retry 返回原消费关系；同 citation/输出换名不能多次 h−1。
6. task utility 仍由已登记独立 Observer 以原 signature/trust/watermark 评价，policy 不能把自己输出的 reward 封为 source。
7. 只有已登记 decoder 将内容按指定命题/格式映射到 {-1,+1}，且 source/任务族确有匹配观测模型与校准证据，才可使用该 head 的 p、先验、成本和 h。正 reward 不等于关于同一隐藏状态的正证据。

可先实现的窄 decoder 是**引用/内容一致性检查**：解析受界结构化 read-only report，检查 exact id/revision/content hash 是否在实际 delivered subset，并用原 store 重读相同内容。结果只给 malformed、unsupported citation、exact supported citation 等机械事实；这不证明答案正确或引用在语义上支撑了结论。转为任务收益需要 preregistered criterion/独立 Observer，转为 Bernoulli stopping 仍需其条件分布证据。

重复检索相同存储记录不是新的独立样本；同一模型/材料反复改写也不因换 request_id 自动独立。结果驱动的候选选择可能改变观测分布。本次不执行校准、seed 或科学实验。

## 7. 最短开发路径与退出条件

### A. 原任务的 exact observation join

最小范围：native_terminal_durable_learning.rs 的原 record/capture 消费 helper 与 sibling tests，必要内部引用。借原 control 读取真实 terminal + 已存 capture，不增加 provider/writer；按现有 schema/大小界核原状态与内容 binding；不接受 caller 裸 clone 为认证入口。缺 capture 只给物理事实层，不造独立签名 outcome。

退出条件：真实原 journal 终态可被同 owner 读取；错 request/record/endpoint/context/output 拒；Indeterminate、缺 correlation、poison、缺响应不能变成功；读取不改原 record/response；cold query 无重复 dispatch。这闭合来源与终态，不闭合 decoder/有限头。

### B. retrieval assignment 复用原 shared writer，再贯通显式 caller

最小生产 diff 范围：cognitive_retrieval_learning.rs 的 backend adapter、config.rs 的显式共享构造接线、shared_terminal_process_bootstrap.rs 的既有 owner 交接（须先读其完整字段/生命周期再定最终 diff），以及真实同-owner tests。直接复用 Arc<IntuitionPolicyLearningSink>，不新增 ledger、trust 或 owner；保留 standalone profile。所有 async Memory/provider I/O 在短 with_writer guard 外；不靠删除互斥掩盖两个 writer。

然后才让 native_cli_shared_learning.rs 从明确、受界且与原请求绑定的材料取得 context_query，不能从摘要重建、不能擅自加读取。完整关系必须是 retrieval assignment → 实际序列化 context → physical request → run/原 signed Decision → 独立 Outcome。仅把 None 改 Some 不算完成。

### C. 独立评价与 correction producer

复用原 Outcome/历史查询，不把原 response 变成可变盒子。新 correction 携原独立 Observer 完整签名、当前 predecessor、原 observation 支持和持久 append intent；所有失败保留原 receipt。若是同一观察的解释/收益修正，只改变有效 lineage，不作为第二次成功观察扣 h。

A 的原 source 已存在，B 的同步原 writer 入口已存在；C 的具体 decoder/评价协议/部署配置仍缺。共享 writer 补丁设计另交，不在本次静审删除互斥或宣称默认入口完成。

## 8. 预算、时钟及自适应 stopping 的条件

h（成功观察剩余额度）、尝试次数、paid cost、unknown reserved 和绝对 deadline 是不同状态。保留前一预算报告的 AuthBus/原 control 守恒，不把 context lease、native local slot 或 capture timeout 当支付/总观察余额。

同一有限策略流最多一个未决观察：在原 row 决策，原 owner 预留/派发，得到可接受真实内容才一次符号转移，然后从新 row 再决策。同 row 并行派多个观察，即使 slots 守恒，也可能在第一个符号后策略已应 stop 时继续付费。跨流总额度仍由原 owner 串行预留。

provider timeout、context lease、Observer capture timeout 与有限决策的原绝对截止不同；适配时每步使用原剩余预算与最早适用截止，不能在 decoder/签名/reconcile/rebase 重开窗口。历史查询可读已发生事实，不能授过期后的新 observation/学习用途。数学 rebase 不返还 consumed、不清 unknown reserved。

## 9. 未闭合项与本次资格

- 当前 colocated shared-learning CLI 未执行 cognitive retrieval；显式 driver 能执行不等于默认配置已安装。
- standalone retrieval sink 与 shared process owner 仍需同 writer adapter 和真实测试。
- request/候选/context/native terminal/Decision/Outcome 的完整 join 尚未成为普通默认产品消费入口。
- 未取得本任务族注册 decoder、独立评价部署、IID/校准律和 task utility 结果。
- delayed correction producer 不能由一次 capture 冷恢复替代。
- 本次模型/native/HIA/Rust/fmt/test/provider 执行均为 0；不转移旧资格、不重造未发布阶段源码。
- 不据此声称全局 NDU、持续 RSI 或任意 cell family 独立能力已完成。
