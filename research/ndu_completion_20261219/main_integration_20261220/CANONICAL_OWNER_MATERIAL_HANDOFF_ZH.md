# 普通 canonical：真实 owner 材料的两阶段交接

## 结论与固定源码

下一项不依赖新训练、可以实现的工程增量，是把真实 cognitive owner 的一次读取及原进程 lease，绑定到已认证、持久发布并回读的同一 objective，再交回宿主 provider。它提供真实内容、记录身份、实际字节数与读取决策；不提供候选任务效用、真实 encoder 输出、校准策略或未来评价 receipt。

固定源码：[02c7e2fe83a216ab91c56d611085fcaac5a30b32](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/02c7e2fe83a216ab91c56d611085fcaac5a30b32)。读取时 HEAD 为 3c08e67d8131a6d8f22d02c7c1f20efe3f52e1d0；相关 agentd/intelligence/control-plane/prompt-optimizer Rust 相对 02c 差异为空。本稿只补 PRODUCT_CALL_CHAIN_AUDIT_ZH.md 与 NATIVE_EXACT_CANDIDATE_INTEGRATION_ZH.md 后的新接口边界。没有修改 Rust、编译、测试、模型调用或远端操作；接口片段均为提议。

## 1. 七 owner 的真实输入与缺口

“已有”是源码接口与调用证据，不代表部署中所有 owner 均已安装。以下路径均在 codex-rs/。

| 阶段 | 当前输入及实际消费 | 可复用来源与仍缺事实 |
|---|---|---|
| Objective | objective_envelope/profile/context → admit_and_compile_objective_v1 | 02c handoff 在真实 AuthBus、compile/publication、durable readback/currentness 后产生；validate_handoff 完整 Eq。本阶段已接来源，不能推成后六阶段 Ready。 |
| Utility | ContributionSet、UtilityProfile、ScalarizationProfile、EvaluationPolicyV1 → evaluate_candidates_with_policy | cognitive 实际读可提供记录/字节/专用 plan；仍缺同一 legal candidate 的 organ、utility/risk/resource/uncertainty、support、注册单位/normalization 与聚合合同。条数或科研 accuracy 不自动等于全局 NDU。 |
| Neural | SparseConfig、SparseTick、previous → sparse_tick | after-NDU continuation 可给本次真实 predecessor；普通入口仍缺实际 encoder/head 的 drive/prediction、模型/normalization 身份、原 checkpoint/序号/时钟。纯 sparse kernel 不执行模型，requires_calibration 也不是已校准。 |
| Prompt | OptimizationRequest → optimize | Agentd 已打开 durable registry/runtime，AppServer 已装 runtime 消费口；未发现普通生产调用把 enumerate_candidates/compile_and_stage 接入 canonical。完整 model tuple、generation vector、grammar、独立 gain/cost evidence 仍须真实来源。 |
| Intuition | CalibratedDecisionRequestV1；另有 product profile/scoring/assignment/qualification/ledger predecessor | 验证流程与产品 policy host 已有。实际 calibration/OOD、完整候选与赋值承诺、qualification、runtime evidence、真实随机赋值和 ledger head 不能用常数/固定 seed/未来签名代替。 |
| Context | CompilationRequest → compile | cognitive 当前性与 prompt materialize/tokenize 路径可复用；现 V1 ContextItem.token_count/role 仍由输入给定。Cognitive DTO 无 exact tokenizer measurement，也不自动成为 TrustedInstruction。 |
| Evaluation | EvaluationRequest + AgentdSignedEvaluationV1 → 独立签名验证 | use-attestation 绑定本次实际 selected candidate 和 ContextCompiled predecessor；初始 build 时尚未产生。普通启动尚未证明安装真实 evaluator trust/producer。 |

公共前提也未因 objective handoff 自动填齐：CanonicalSnapshotRequestV1 要求七个当前 owner 的 generation、implementation、key/epoch，加 configuration、revocation frontier、authority epoch；合法菜单还有 generator、grammar、support、规范顺序。RunStart 的 digest 不能反推出这些真实值。

源码：hepta-agentd/src/intelligence_product.rs::AgentdIntelligenceOwnerInputsV1 / AgentdOwnerPortsV1；hepta-ndu/src/model.rs；hepta-neuron/src/sparse.rs；hepta-intelligence/src/canonical.rs；hepta-agentd/src/intelligence_evaluation.rs。

## 2. 同一次 cognitive read 必须保留什么

真实入口 state_control.rs::CognitiveContext await cognitive_context::read_with_retrieval_context_and_learning，传入 Agentd 自有 context_plans/store、owner、spawn_generation、query、limit、pinned ranker、current retrieval、learning sink 和 Some(control request_id)。返回后还 refresh generation 并重验 readiness。

wrapper 保留真实 read 的 owner cut；await retrieval/ranker 当前性后，再验原 cut。从实际 records 推导 authenticated records 和编码 bytes，再向同一个 ContextPlanningHostV1 注册 lease。容量 1024，现有 duration 为 1 秒；restart、驱逐、过期后的未知 lease 继续拒绝。

私有 ContextPlanLeaseV1 含 wire_receipt_digest、authenticated_receipt_digest、request_binding_digest、retrieval_context_digest、ranker_policy_digest、expires_at。request binding 覆盖 owner、进程 generation、query 原字节、limit、真实 request_id、snapshot/read/ranker/retrieval 身份。

关键增量：map key 不含 query/request_binding_digest，这些保存在 value。两个查询即使得到相同读集/兼容 plan，也不能据此认定用途相同。因此新接口应在同一次 read 注册 lease 的位置捕获该次精确 value；不能返回后仅凭公开 DTO lookup map，再把当时 value 重封为本次证明。使用时与同一 host 的现存 lease 精确比较；替换、过期、未知或用途不符都拒绝。新接口不再次 register、不把 expires_at 改成“现在加一秒”。这是新交接要保留的合同，不是在声称线上已经错用。

专用 plan_authenticated_observed_context 的目标是交付已验证 context，效用轴 verified-context-items，资源轴 context-bytes。可追加“供当前任务使用”的真实用途绑定；不能改写该专用 plan 的 objective 然后称其已计算任务全局效用。

## 3. 最窄可实现接口：材料取得不冒充 Ready

建议先做独立 M1 来源材料交接，保持 02c 的同步 V1 provider。流程是：provider 提出静态 query/limit → Agentd await 真正 owner → wrapper 产生同次 lease-bound 材料 → 原重验 → provider 接收只读 view。M1 的完成结果只表示“取得来源材料”，不转换 Ready、不打开 generation、不补虚构后六 owner。

新材料没有公开字段构造、Deserialize、wire 构造或任意 DTO 转换。保留四组事实：

| 组 | 真实来源与限制 |
|---|---|
| 用途 | objective handoff 的 run_id、semantic objective、durable publication/chain、admission/profile；本次真实 context.now 单独保留，不改历史 publication |
| 请求 | 原 control request_id、query 原字节、limit；owner/spawn_generation 与 RunStart Running generation 分开绑定，按现有关系验证 |
| 内容 | 同次 response、snapshot/read、omitted count、精确 id/revision/content digest、真实内容和编码 bytes |
| lease | 同次 private value 与同一 ContextPlanningHost；保留原 expires_at；authority 继续 DENY_ALL |

实现位置可为 cognitive_context.rs 的私有 child cognitive_context_material.rs，以及独立 objective_material_host.rs。child 复用父模块原 read/lease 定义与验证，旧 API 仍只投影 DTO；新 API 才保留同次私有材料。原注册只做一次。最后一次 await 重验返回后，再检查捕获的原 lease 仍存在、精确相同且未到期。不能只依赖 await 之前的一次有效性检查。

下列是接口形状提议，不是已编译源码：

~~~rust
pub trait AgentdMaterialPlanProviderV2: Send + Sync {
    fn prepare(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
    ) -> Result<Box<dyn PendingAgentdMaterialPlanV2>, AgentdError>;
}

pub trait PendingAgentdMaterialPlanV2: Send {
    fn cognitive_read(&self) -> &CognitiveReadIntentV2;

    fn finish(
        self: Box<Self>,
        identity: &AgentdIdentity,
        objective: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
        material: &AgentdObservedContextMaterialV2<'_>,
    ) -> Result<AgentdSourceMaterialProposalV2, AgentdError>;
}
~~~

两方法同步且可按该形状做 trait object，await 归 Agentd；不 block_on、不加 async_trait，也不假定含 native async 方法的 trait 可直接作为 dyn。Box<Self> finish 表达一次性阶段消费。owned plan 不借 handoff 或 MutexGuard；静态请求只是提议，不是 authority。

objective handoff 与借用同一 host 的材料 view 可保留在同一 async 栈帧。它们不能借入现有要求 Send + 'static 的 spawn_owner_work。worker 只能得到有界 owned 输入；这不取消实际使用时仍需验证 lease。Send/Sync 和 future Send 要由真实类型与编译门确认，不写 unsafe impl。所有 std::sync::MutexGuard 在 await 前释放。

AgentdSourceMaterialProposalV2 是材料阶段结果，不是 AgentdIntelligenceInvocationV1 别名；不含未来 receipt。后续 provider 即使提出输入，仍需通过原 owner 的目标、来源、单位与签名检查。V1 保持、V2 显式安装，不新增隐式兼容 fallback；partial configuration 仍拒绝。

## 4. request_id 与时钟的具体接线

state_control.rs 有 control request_id；ObjectiveRuntimeHost::submit 目前只收 agentd、AuthBusObjectiveIngress、current_generation；02c handoff 没有这个 request_id。learning sink 配置存在时，真实 core read 要求它，并用 owner/body_generation/request_id 构造实际 episode/record identity。

最小路径是把原 control request_id 作为 host-only 元数据传入同一 ObjectiveStart async 栈帧，不改变签名 body，也不将它谎称为 AuthBus 签名的一部分。AuthBus sequence、source request id 和 control request id 是不同命名域；不能因为其中一个也是整数就替换。合法 retry 保留本次实际 metadata；不能生成新随机 key 绕过同一尝试的冲突，也不能自动重做可能已 append 的读取。

runner::prepare_with_run_fence 在 provider.build 返回后，才建立 total_micros timeout 与 run deadline。新增 source read 若放在 build 前后而原样调用 runner，便不在这段计时里。V2 要从本次 host ingress/admission/prepare 的实际开始点计时，budget 已知后对原开始点计算绝对 cutoff，覆盖 read/queue/owner；finish/resume 不重新发满额 duration。

| 域 | 保留规则 |
|---|---|
| ObjectiveAdmissionContext.now_unix_micros | 当前尝试的真实时钟；合法 retry 可变化，不能等于历史 publication 时钟作为要求 |
| 原 RunStart admission / AuthBus expiry | 保留已有壁钟期限与每次 currentness 检查；retry 不延期 |
| overall Instant cutoff | 同一开始点计算并传到阶段；取剩余合法期限的更紧界 |
| stage budget | 保留各原阶段限额；不把 total 任意扣成小于阶段预算之和以绕过校验 |
| lease.expires_at | 原注册 Instant；callback/重验/resume 不修改 |
| generation | cognitive 用 spawn_generation，canonical 用 Running generation；分别验证现有关系，不能写成相等 |

壁钟期限与单调经过时间都需检查。lease 若在 neural/prompt 工作中到期，就拒绝使用；不扩大到整次模型运行，不偷偷重新读取让旧 receipt “复活”。

真实读取可能通过 CognitiveRetrievalLearningSink append。cancel、timeout 或后续准备失败不证明没有 append；外层 timeout 也不能停止已启动的 blocking 工作。保留请求身份、真实错误与未知结果，不宣称零工作/零成本或可无条件重试。

### 4.1 实际 control 外层窗口与客户端计数器

补读同一 02c 的 control.rs 和 client.rs 后，时钟与身份还有两个必须保留的现成合同：

- AgentdControlServer::run 对整个 serve_connection 使用 IO_TIMEOUT=2 秒；其中包含读 frame、调用 state.response、写 response。AgentdClient 默认 timeout 也是 2 秒。新增 source read 不能只看 runner 自己的 budget。最小计时接线应捕获原服务端 timeout 的同一个绝对起点/截止点，作为 host-only attempt 元数据传入 ObjectiveStart，再与 canonical 总预算及原 AuthBus/RunStart 壁钟期限取更紧界；不把原 2 秒窗口扩大，不从 provider 回调处重新计算 2 秒。控制连接超时不等于底层 blocking 工作已经停止。
- AgentdClient::new 初始化 next_request_id=AtomicU64::new(1)。因此 control request_id 是每个客户端实例的请求计数，不是跨客户端全局唯一的持久业务 ID；它也不在 AuthBus signed body 内。server 已做实际 peer/schema 检查，随后传递这个真实 metadata，但不能把它说成已签名的业务身份。

原样传递 control request_id 可以保留现有 cognitive read/sink 合同，却不能独自解决跨客户端重试。原 sink 的 record identity 由 owner/body_generation/request_id 构造；不同客户端在同一 generation 使用相同数值时，若内容不同，可能触发现有 ledger identity 冲突并拒绝。这里是新增产品接线必须处理的确定命名域差别，未运行碰撞场景，也未证明线上已发生错误。

新材料必须另绑定已认证 RunStart 的业务用途。若要让启用 learning 的普通多客户端路径可持续使用，还需明确的、版本化的真实 observation-attempt 身份与精确 replay/readback 合同；它可以使用已有认证对象的实际 message/run/issuer/epoch/sequence 作为来源，但不能把这些字段偷偷改名塞进旧 u64 request_id。不能截断 hash、加随机 key、关闭已配置 learning sink，或遇到未知 append 就新读来绕开问题。

M1 可以先在保持既有拒绝语义的范围内闭合一次真实材料交接；在跨客户端 observation 身份与未决重试未实现前，不能宣布普通长期运行接通。该项是产品协议/持久身份工作，不需要新模型训练，但也不是一个 getter 就能解决的缺口。

## 5. 一次性 canonical 输入仍阻塞真实阶段继续

当前 AgentdIntelligenceOwnerInputsV1 要求一次性交齐七阶段输入，但至少两项依赖前序实际结果：

- SparseTick.ndu_digest 必须等于本次 UtilityEvaluated predecessor。现有 suspend_after_ndu 在真正 Objective/NDU receipt 后暂停，可复用；不能重复 prefix 或猜 digest。
- evaluation use-attestation 的签名载荷包含实际 selected_candidate_id、snapshot、candidate_set、ContextCompiled predecessor。必须在真正选择和编译后取得，不能在初始 prepare 预填未来签名。

CanonicalNduPrefixV1 借用同一组 &mut ports / &mut oracle，保留绝对 window，不可 Clone/序列化。它不能从拥有这些对象的 spawn_blocking 闭包中返回给 async 宿主；这会让借用逃逸局部对象。加 Send bound、包 future 或复制 receipt 不解决生命周期。

完整接线须有明确阶段协议：保持同一实际 owner/前缀状态支持 async 工作，或经审阅的 owned continuation；还需 ContextCompiled 后、EvaluationAdmitted 前的暂停点。现有 after-NDU continuation 没有第二暂停点。M1 不顺手改写 core trace、advisory 排序或评价信任合同。

cognitive 材料应靠近 Context 使用处读/重验；若它先参与 NDU，只能在同一原 lease 窗口内再次验证。新读是新的实际 owner 工作，不可无声替换旧读回或延长旧证明。

## 6. prompt 的真实实例与尚缺协议

AgentdState 已实际调用 AgentdPromptPipelineOwner::open_state_dirs，app_runtime.rs 把同一 runtime_owner().host() 装到 AppServer。这里已有 runtime 实例。

enumerate_candidates 可读取真正 durable registry，提供候选绑定与 snapshot；后续可与同一 objective 用途一起交接。但是 PromptEnumerationRequestV1 还需完整 PromptModelTupleV2、generation_vector_digest、selection_grammar_digest、required factors、真实 now。仅 RunStart 的 model_tuple_digest / prompt_registry_digest 不足以构造它们。

compile_and_stage 会编译真实 realization 并持久 stage，有实际状态副作用；不宜为补齐准备材料而提前调用。它应等真正 selected portfolio、exercise/compilation request、exact tokenizer 与合法交付语义齐备后，在原 owner 边界执行。现有非测试调用搜索未发现它或 enumerate_candidates 接入普通 canonical；AppServer runtime 消费已接通不等于候选生产已接通。

verified pricing 已检查独立 evidence、完整候选、scope、registry、generation、model 和时效，但校验不能替代缺失的实测 gain/cost。M1 不生成这些证据，也不把字段非零等同于来源真实。

## 7. 实现次序与必要资格范围

第一步可直接实现：host-only request identity / attempt clock，以及同次真实 cognitive read 捕获的 opaque lease-bound 材料。保持旧 API、原一秒 lease、原 learning sink、各 currentness 拒绝。这一步证明材料来源，不证明 Ready，不等待新模型训练。

第二步是运行协议：共同绝对 deadline、同实例阶段 continuation、ContextCompiled 后取得实际 evaluation use-attestation。需要独立固定源码门，不能改正在验证的 02c/930 源。

第三步按 owner 填真实材料：registry 枚举/tokenizer、同目标同候选 NDU 实测贡献及单位合同、encoder/head/checkpoint/校准、独立 evaluator/trust。缺任一项继续明确 unavailable/rejected。新 affine 小模型实验可以支持其冻结研究问题，不能充当这些产品身份与评价的替代输入。

M1 必要回归应复用真实 signed ingress、durable publication 和既有 cognitive store fixture，覆盖：同一目标取得真实记录与同次 lease；query/request/owner/generation 替换拒绝；未知/被替换/过期 lease 拒绝；合法 retry 的真实本次 context 时钟；读取失败或后六 owner 不足时没有 Ready、run admission、新 dispatch。deadline 回归必须覆盖 prepare/read 耗时，不能只计 blocking worker 内的一段。

这些是待实现/执行范围，本稿没有运行。若 M1 只改 agentd，以该包完整既有测试与新增有界回归为主；第二步若改 core continuation，再按实际源码依赖扩门。不把材料测试说成模型、独立评价或全链路资格。

## 固定源码导航

以下路径均固定在 02c7e2fe83a216ab91c56d611085fcaac5a30b32；函数名与字段是本次实际读取依据：

| 文件（codex-rs/ 下） | 具体锚点 |
|---|---|
| hepta-agentd/src/objective_handoff.rs | 私有构造、完整 Eq、只读 getters |
| hepta-agentd/src/objective_runtime.rs | submit；认证/发布/回读/currentness；Compiled 分支 handoff |
| hepta-agentd/src/control.rs / client.rs | 现有2秒请求窗口、peer/schema边界、每client从1开始的request_id |
| hepta-agentd/src/state_control.rs | ObjectiveStart 持有 request_id；CognitiveContext 真读与返回后 readiness |
| hepta-agentd/src/cognitive_context.rs | ContextPlanLeaseV1；request_binding_digest；plan_lease_key；register/validate_plan_lease |
| hepta-agentd/src/cognitive_context_core.rs | 真实 store read、owner cut、revalidate、learning append |
| hepta-agentd/src/cognitive_retrieval_learning.rs | append_with_delivery_policy；episode/record 的 owner/generation/request 身份 |
| hepta-agentd/src/intelligence_ingress.rs | 同步 build；validate_handoff → validate |
| hepta-agentd/src/state.rs | start_canonical_intelligence；prompt owner 实际装配 |
| hepta-agentd/src/intelligence_product_runner.rs | prepare_with_run_fence 的计时位置；spawn_owner_work 的 Send + 'static |
| hepta-intelligence/src/canonical_continuation.rs | suspend_after_ndu / CanonicalNduPrefixV1 / finish |
| hepta-agentd/src/intelligence_evaluation.rs | AgentdEvaluationBindingV1 / evaluate 的实际 predecessor/candidate |
| hepta-agentd/src/prompt_runtime.rs | enumerate_candidates / compile_and_stage / open_state_dirs |
| hepta-agentd/src/app_runtime.rs | PromptRuntimeHost 安装到 AppServer |
| hepta-control-plane/src/planner_context.rs | 专用 verified-context 目标和轴 |
| hepta-control-plane/src/authenticated_context.rs | exact records 推导计数/support |
| hepta-prompt-optimizer/src/canonical.rs | 枚举请求完整 model/generation/grammar |
| hepta-prompt-optimizer/src/verified_pipeline.rs | 有签名来源的定价/组合校验 |

例如原 lease 源码可直接从[固定 cognitive_context.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02c7e2fe83a216ab91c56d611085fcaac5a30b32/codex-rs/hepta-agentd/src/cognitive_context.rs)核对；其余文件用同一固定提交导航，不能混用后继实现推断当前资格。
