# 真实观察输入到 Intuition 数值评分：固定源码接口与最小后继

## 结论与快照

本件只读定位具体调用点与字段映射，没有实施新的轨迹/scorer候选，没有执行native、Bazel、模型或测试。生产依据固定2448f2b538120938a0441955357dc4666dc6ae40；next-run依据不可变candidate004包d7f2d8d4c350299ae7d3a8ecbc908ee300eaee25。另读PR8913固定e939fd249d8ecef67492aa97ed8513358523fc69作为MCP既有能力来源，不并入2448、不借其资格。本件不是最新main全仓不存在证明。

最薄真实接续需要同时关闭：原owner源材料关联、真实输出到合格数值评分合同、同一个实际评分请求贯穿canonical与production验证。只给neural摘要改名、只在ports里改utility，都不闭合。

## 1. 004的真实调用及限制

| 固定位置 | 当前实际行为 | 结论边界 |
| --- | --- | --- |
| memory_cell_run_binding.rs:82–98 | CellStepInputV1.observation必须逐字等于原objective_function_v1_bytes | 消费授权目标正文，不是MCP/Agent轨迹 |
| memory_cell_run.rs::collect | 原Cell enter/infer/decide/commit/readback；representation/policy/cost进入摘要 | 返回Digest32，未给直觉scorer数值向量 |
| intelligence_product.rs:417–447 | selected Memory摘要成为neuron.runtime的canonical receipt | 新权重数值计算不等于任务评分消费 |
| intelligence_product.rs:474–488 | 从self.intuition_request取预置请求，调用decide_calibrated_v2 | 不读取刚生成的Cell logits |
| state.rs:701、716–724 | runner前clone旧intuition_request，随后交production authentication | 只改ports请求会留下后置旧请求 |
| intuition_policy_serving.rs:128–179、336–387 | 原验证、选中ID/精确propensity一致性、sole-writer Decision提交、提交后错误保留receipt | 不得为了接权重省去这些门 |

calibrated.rs:74–82实际候选字段是candidate_id、legal、hard_veto、utility、calibrated_confidence、ood_score、assignment_probability、support_digest。407–425的确定性选择按utility、confidence、稳定ID；随机模式按原已验证完整分布。没有“摘要改变就隐式重算评分”的路径。

## 2. 直接复用真实Objective owner

objective_input.rs:24–31的AgentdObservedObjectiveInputV1私有保存Agent、spawn generation、完整RunStartRecord、实际publication_sequence/record_digest/chain_digest及observation_digest。objective_runtime.rs:336–354只在原AuthBus验证、durable publication/readback、当前trust复核后调用owner.observe。get/take(run_id)返回这个原对象，而不是任意JSON包装器。

新源关联应消费实际对象的record()和原bytes，不重造目标正文。旧MCP结果不能填回objective_function_v1_bytes，不能重释RunStart的model_tuple_digest/prompt_registry_digest/artifact_set_digest，不能自签另一份RunStart制造关联。当前目标和历史来源是两个字段、两个来源。

owner.generation()是进程spawn generation；record.snapshot.generation是supervisor lifecycle generation，必须分别保存。历史观察不因当前授权仍有效就自动得到训练、Replay、跨代使用或FinalUse权限。owner容量拒绝只拒绝可选观察，不改变普通任务；缺失不是零reward/NoTool。

## 3. 实际native turn已有原owner链，仍须保留历史run关联

native_turn_capture.rs:40–78的NativeObservedTurnV1为私有构造，保存真实Agent/generation、CodexOperationIntent、发送前冻结的TurnStartParams bytes、实际terminal DTO与durably settled NativeRunOutput bytes，authority固定DENY_ALL。

原实际链已存在：

1. native_run_control.rs:96–109先reserve_native；203–230在run_intelligence分支将prompt/context/socket/timeout及run_id、expected_revision、context_digest、envelope_digest纳入原native source payload。
2. native_app_server.rs:521–525、614–619核原Agentd ContextAttached/revision/generation/context/envelope；完整条件1365–1397。
3. 632–670冻结实际TurnStartParams；AppServerRequestBinding包含原native admission摘要。
4. 692–713先写原native dispatch并读回；715–750调用run_mark_dispatched，拒绝idempotent ACK作为第二次物理发送许可，核真实generation/context/envelope。
5. 原authority/final-use不变；1068–1077仅真实新鲜成功terminal生成PendingNativeTurn。
6. native_run_control.rs:179–184先完成原settle_native，再调用owner.publish。重开/调和不伪造此新鲜观察。

但现有NativeObservedTurnV1没有保存完整NativeIntelligenceRunBinding或实际dispatch ACK的私有观察字段。source_admission_digest属于native request，不能当RunStart publication摘要；公开TurnStart bytes也不足以恢复原prompt/context/socket/timeout admission的全部前像。

最薄新增应在原owner里完成：在原run_status和非幂等dispatch ACK已经通过的位置，构造仅内部可生成的“已观察intelligence handoff”侧车。保留原request_id/native admission、run_id、期望及实际dispatch revision、实际generation、context/envelope和parent turn digest；经原settle成功才发布。字段来自本次原reservation和实际owner返回值，不能从新调用者重算。原观察V1摘要可保持，独立侧车绑定它。

宿主组合器再把这份实际侧车与同Agent、同原run的AgentdObservedObjectiveInputV1对接，保留完整原记录和当前使用检查。只凭两个字符串run_id相同，不能构造这个因果来源证明。

## 4. 另一个分支已存在的MCP能力及时间边界

固定e939的native_mcp_capture.rs已有opaque NativeObservedMcpTurnV1，字段为parent_turn_digest、request_context_digest、call_count、payload、独立digest；发送前freeze_request、真实事件配对、原settled turn时finish。复用它，不另造trace服务。

同分支ordinary_mcp_trace.rs的OrdinaryObservedMcpTraceArtifactV1来自普通AppServer真实传输。ordinary_mcp_history.rs:255–273只允许InspectCallbacks；TrainCausalPolicy返回MissingModelInputBinding。回调顺序不是每次action前模型实际消费的完整输入，也不是同一cohort证明。这是该typed accessor边界，raw bytes仍存在，不能说它封住所有外部训练入口。

固定2448的native turn观察和e939侧车是不同代码身份；004没有已消费侧车。普通AppServer的MCP资格也不能嫁接成model-only路由允许工具调用。

时间顺序尤其不能颠倒：

原ObjectiveStart publication → canonical/production Decision → ContextAttached → run_intelligence → physical turn → settled observation。

完整当前turn结果在当前canonical决策之后出现。它可以作为下一次另有真实授权RunStart的明确历史来源，不能回填当前action的pre-action feature。若要同一turn逐工具动作模仿，仍需真正模型输入owner的pre-action/cohort接口；callback history不能代替。

## 5. 实际最薄修改位置与字段

以下“source capsule/effective scoring”是待实现内部类型称呼，不是声称已有API。

| 具体位置 | 最薄修改 | 原输入到字段 | 保留边界 |
| --- | --- | --- | --- |
| native_app_server原handoff/ACK点、native_turn_capture、native_run_control原publish | 私有历史run关联侧车 | 原NativeRequest+已核run_status/ACK → run/revision/generation/context/envelope/request/admission+parent | UNKNOWN/reconcile/重复ACK不造新鲜观察 |
| 既有下游宿主组合层 | 同时持实际objective/native/MCP观察对象并读取其bytes | 原published对象+实际parent侧车 → 有界正文和完整源谱系 | 不接受RPC自填观察；不授训练/分享/执行权限 |
| intelligence_ingress既有provider；config.rs:566–604/runtime.rs:116–125 | 实际配置组合器，提供明确新input profile，默认None保持 | 历史源run与当前授权run分别绑定，完整当前legal/table顺序与掩码 | host装配不等于上线；缺失不能造空trace |
| 独立后继memory binding/source profile | 接收真实历史bytes，保留004目标-only版本 | 原当前RunStart+历史capsule+encoder/profile/clock/legal/table → observation/frontier | 不重释原model字段；新support必须绑定实际输入合同 |
| memory_cell_run::collect与collect_neural_signal | 返回原receipt摘要及内部真实数值结果 | 原representation+candidate id/mask/frame/request/definition/source → 实际scorer输入 | 摘要仍进trace，数值不授权限；retry只读原frame |
| intelligence_product::decide_intuition | 消费合格scorer实际产物 | utility/confidence/OOD与原legal/veto/assignment → 同一effective request | Q24→Q32移位只是表示转换，不证明效用单位或校准 |
| runner.rs:166–179/state.rs:701–724 | 将同一个实际request和评分承诺/evidence随worker结果交回 | 实际request+ScoringCommitmentV2+assignment+原合法证据 → production验证 | opt-in不能再拿启动前旧clone；未执行stage不造空评分成功 |
| 原intuition_policy_serving/host/sole writer | 复用当前pin/签名/资格/parity/commit | 同一实际输出与原model/feature/schema/scorer/policy身份 → 原prepare_v3/commit | 不新增旁路账本、权限、签发器或假成功 |

依赖方向必须保持：固定infer-worker-host/Cargo.toml已经普通依赖agentd；不能让agentd反向普通依赖worker形成循环。组合器可以放原下游宿主并实现现有host-owned provider。实际owner对象由其实现持有并消费；公开输出字段不能单凭可构造性被宣称不可伪造来源。

真实startup缝隙也存在：固定config默认provider和observation owner均None；runtime确实安装已提供资源；此固定main.rs:128只显示可选runner安装。这里不是“任何仓外宿主永远没有实现”，而是不能把library hook当默认daemon已使用该新源/scorer。

## 6. 为什么数值请求必须完整贯穿

production.rs:158–166的ScoringCommitmentV2绑定model_artifact、feature_snapshot、feature_schema、scorer_contract、candidate_identity、scored_outputs、policy及generation。485–526重算实际candidate identity/scored outputs并核profile。

calibrated.rs:511–527的candidate_set_digest还包括utility/confidence/OOD/assignment/support。数值变了，旧completeness/runtime证据可能失效。必须从同次真实完整输出生成承诺，并交原资格/签发owner验证；若兼容生产材料缺失就保留缺口，不能自签“资格”。

State提前clone造成两个具体反例：

- ports按新utility选B、production按旧request选A，原parity必须拒绝；
- 即使都碰巧选A，旧scored_outputs摘要也不能证明production消费新数值。

因此后继要让原canonical decision和production验证拿同一个真实effective request及对应合法证据。原Memory模型明确不拥有confidence校准权；logits不自动等于效用、概率或OOD。可限定首个明确action映射/单位profile，但仍要原scorer/calibration/OOD/assignment合同。本件没有这些兼容生产材料，不能说changed-model adoption完成。

## 7. 锁、失败与下一验收

观察get克隆不可变对象后释放Mutex，再编码；不持观察锁等网络、Cell或Ledger。004仍run state→原Cell journal，返回receipt后释放，再进scorer/production。IntuitionPolicyLearningSink::with_writer:99–118只同步借用；提交保持writer guard后的原owner时钟取样。

source/current/qualification撤销、预算拒绝、未知提交、缺少原run关联必须显式失败，不能退回Sparse/NoUpdate/0cost/空结果。普通任务的可选捕获容量拒绝与训练样本缺失继续分开。

后继实际验收应覆盖：实际opaque owner产物贯穿；Agent/generation/run/request/parent错配；历史/current时间方向错误；原bytes变化；两模型完整frame→真实数值评分；canonical/production同一有效请求；旧签名/模型pin/ledger head拒绝；UNKNOWN和提交后失败保留；默认关闭路径不变。这些是待实现、待实际完整项目门验证的条件，当前没有计为通过。

## 8. 来源和执行身份

SOURCE_MANIFEST.json保存每份原Git blob、SHA256、固定ref与完整源正文；004调用修改从独立原包获取。已读2448的objective owner/runtime、native app/run/capture、calibrated/production、intuition policy/serving、config/runtime/main、worker Cargo，及固定e939三个MCP原件。只读查找结果不替代固定源码。

测试0、编译0、Bazel0、模型/科学0、真实用户观察0、新生产采用0。原004、positive002/gate003、UNKNOWN preparation、任何已有运行证据均未修改。
