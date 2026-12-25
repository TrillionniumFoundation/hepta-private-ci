# 原 Native 生成循环的每步 Cell / NDU 绑定

## 状态

本包仅源码。没有 Cargo、模型、八项新测试或宿主执行。固定父为 research 39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232 的 Native 文件，以及 Cell 合流索引 dd55e2e52476314174573d410950a80e56a8f33b 的精确父文件。Root 负责正常分支父字节核对和执行；frozen worker v13 及其取消历史不动。

新增端口接进原 AppServerModelDriver::run_generation / run_generation_exact_candidate 的共同内核。旧入口以 None 调用，新增 with_provider 缺 provider 时先拒绝。CLI 的 output_generation 与 intelligence/context 组合拒绝门原字保留，真实 CLI producer 尚未实现。

## 调用闭包

原 GenerationExecutionSessionV1 在当前 snapshot 上 plan，原 profile 生成 prompt。新 query 绑定同一 decision.before、动作完整目录、task、真实 previous output、request_id、prompt 和 config。原 begin 继续记录模型预算。

显式 producer 必须取得原 Cell journal/readback，给原 evaluate_candidates_with_policy 完整 ContributionSet。原 DP selected 必须在 evaluated 且不在 rejected；NDU advisory 不被强制当作新动作。Cell.selected_candidate 不转换为 Native action。

准入 digest 加入原 NativeRequest payload 后，仍走原 reserve/dispatch。原 FinalUse claim 与 durable dispatch 后，provider 再以实际 binding/NativeRunRecord 求一次当前 NDU。原 health fence 后、VerifiedUseToken.enter 前同步再查 currentness、到期和同一 owner record。新增失败使用原 pre_effect_abort/shutdown；新 gate 不发 grant、不制造 observation。

只有原真实 observed output 经原 JSON-mask project_output 和 observe_refinement，才更新下一步 continuation state。下一步重新准入。V2 Emit 用原成功 candidate 做新 LocalSeal 绑定，仍由原 prepare/commit_native_candidate 与 observe_emission 完成，不再调模型。Cell receipt、reservation 或 Prepared receipt 都不算完成。

gate 在原 send 期间持有原 Cell shared journal/readback lease；步末释放，下一步才能推进原 writer。此 lease 不证明全机资源不变或未来模型消耗。

## 公开端口

NativeGenerationStepProviderV1::produce<'a>(&'a mut self, &'a NativeGenerationNduPolicyV1, &'a NativeGenerationStepQueryV1, &'a NativeGenerationUseV1) -> NativeGenerationBindingFutureV1<'a>。

Future 返回私有构造的 NativeGenerationStepInputsV1。唯一公开构造 evaluate_current 要求原 Arc<CellOwnerJournalReadbackV1<W>>、原 reader 派生 GenerationCellObservationV1 和 ContributionSet，内部执行原 NDU evaluator。W 保持原 AnchorWitnessStore + Send + Sync；不会把 copied receipt 反序列化成准入。

新增 run_generation_with_provider / run_generation_exact_candidate_with_provider 在原参数后接 policy、Option<&mut dyn NativeGenerationStepProviderV1>，返回原 V1/V2 输出型。query 的构造和 FinalUse 观察的构造均 crate-private；可读 FinalUseBinding 不是 VerifiedUseToken。

## 字段来源

| 字段 | 真正来源及门 |
|---|---|
| principal / worker generation / model | 原 config、原 NativeRequest、FinalUse subject |
| session/version/state/remaining refinements/units/observation | 原 decision.before 全 snapshot |
| action/value bits/cost | 原 plan 同一 decision，须在当前目录且 cost 相同 |
| 全 action 目录 | 原 profile 当前 state 的 emission/refinements；ineligible 明确 hard rejection |
| task/previous/request/prompt | 原循环实际内容，进入完整 canonical encoder bytes |
| socket/timeout/maximum_in_flight | 原 config/admission，同入 canonical bytes 与 reservation 门 |
| Cell scope/definition/snapshot | 原 journal/readback/witness 与独立 currentness |
| source identity/expiry | 原 CellSequenceReader；全 template，明确只允许 input/frontier 改变 |
| utility/risk/resource/uncertainty | 显式数值 producer，原 evaluator 验型/聚合；真实性仍需 producer 证明 |
| dispatch/deadline/authority witness | 原 owner 实际 FinalUse 与 NativeRunRecord |
| output/completion | 原 observed turn、原 candidate commit 与原 generation evidence |

canonical 输入绑定完整内容，不能用 ID 或 Cell 选择编号代替。序列化后 128 KiB 帽不认证任意 encoder；真实 producer 必须实际消费这些完整字节，并将其摘要写入原 sequence identity。仅填入正确摘要的虚假 producer 不在保证范围。

policy 固定 Native profile、完整 CellScope/definition、source template、UtilityProfile、ScalarizationProfile 和 EvaluationPolicy。最小 profile 要求 source principal、Cell scope.agent_id 与 Native agent 一致；跨主体没有隐式映射。source template 仅 input_digest/source_frontier_digest 两字段可变，source generation 与 Native worker generation 分别保留。

Contributions 的候选集合必须等于完整目录加 abstain，最多 4096 条；不能省略被拒项。原 organ/axis/feasibility/aggregation 门原样执行。目录 eligibility 只表示即时 cost/horizon；完整后续可行性仍属于原 DP 和输出验证。

## 资源与失败

modeled_cost_units 不等于真实 MAC/token/RAM/账单。begin 后 producer 拒绝可能扣模型预算但没有 Native turn；不能把它写成物理消耗。真实 Cell encoder/reader 的部分工作保留在原 owner journals，producer 自己其它计算也须留证。

新增等待取原 config timeout 与 RPC_TIMEOUT 的较小值；FinalUse 等待还受原真实 deadline 剩余值约束。这是异步等待界，不是对不让出执行权 producer 的 CPU 抢占证明。

原 Native durable schema 不扩展。准入摘要进入实际 payload，FinalUse 新完整 NDU receipt 由 gate 暂持至 send；没有声称离线最终数值审计已经闭合。部署若需复算，应由 producer 在已有证据通道保留完整数值及来源。

原恢复门仍禁止重发可能已 dispatch 的 turn。provider 模式恢复要求重建原请求同一 Cell/policy/input 身份；换为新 revision 会冲突而失败，不保证任意 fresh producer 透明恢复。

## 有限测试与剩余接线

五项输入/准入测试和三项原 Agentd/AppServer 本地 SSE 测试， exact 名在 TEST_PLAN.json。使用真实原 Cell writer、Q24 Reader、witness、NDU evaluator、Native owner、FinalUse issuer；常量 Q24 test encoder 不代表真实神经模型。预期 9 Cell commits、9 Cell feature FinalUse、5 Native FinalUse、4 SSE 输出、3 CognitiveTestHost，全部只是未来预期，失败实际次数和费用必须据原记录收取。

异步三例依赖原 HEPTA_COGNITIVE_TEST_CODEX_EXE/runfiles/cargo_bin 解析出的真实 codex artifact。须固定完整源码、Cargo.lock、默认 features、binary 身份和本次 worker --lib test artifact；旧 generation_execution integration artifact 不能替代。Root 接现有 owned command 执行精确八名，本包不新建 Owner/H。

HCSQ0001、SharedFeatureBatch、PEN/HCSNPD01、QVI/HCSNQ001、joint-policy-v1 JSON 仍各自独立。没有自动解释 joint public43/mass33/bank9、没有复用 Agentd 私有 receipt 作 Native 许可，没有真实权重或生产数值映射的通过声明。新增端口让真实来源有可实现的接入与拒绝点，具体模型 producer 仍待实现/验证。
