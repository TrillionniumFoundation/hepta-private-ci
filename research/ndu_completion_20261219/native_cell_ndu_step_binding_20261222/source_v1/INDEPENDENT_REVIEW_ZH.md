# Native 每步 Cell／NDU 绑定：独立限定源码审阅

## 结论

对 DELIVERY_INDEX `256c1e25788d14c596c6a5c438103c0b58466982` 与 SOURCE_MANIFEST `7ad860c6092ad44ad92b82112d3d54c226718847` 的本次限定审阅，未发现确定的新增源码阻断。新端口确实接入原 Native generation 两条循环和原物理发送前的 FinalUse 路径，不只是新增未调用的类型。

这是源码结论。没有 Rust 编译、AST、Cargo、八例测试、真实模型、H、宿主操作或 Git ref 修改；没有把旧 40 例、Cell 8 例、音频例或模型结果转作本包通过。实际生产 encoder／模型到 NDU 数值 producer 仍未实现，现 CLI 仍调用原无 provider 入口。

独立获取 59 个不同不可变对象，每遍 753,352 B，首末全文相等。包括 13 个候选源码 213,287 B、七份补丁、全部交付元数据，以及父源与直接接口依赖。六个新 Rust 文件全文语义阅读；既有文件重点覆盖全部改动、两条完整 generation 循环、完整新 Cell 适配器与相邻 owner 路径。native_app_server.rs 的未改其余观察/通信代码没有冒称重新全语义审计。逐文件范围在 READ_IDENTITIES.json。

七份旧目标补丁均独立正向、反向零模糊重构，完整结果等于对应原件：26 hunks，+273/−29。六个新文件共 1,162 行；BYTE_CHECKS 的总新增 1,435 是 273+1,162，不是另一份差分。SOURCE_MANIFEST 与 index 的 26 payload 完全对应。

## 精确调用关系与已核结果

下列路径均相对 codex-rs/hepta-infer-worker-host/src；行号指此次冻结候选。

| 边 | 代码定位 | 本次核实 |
|---|---|---|
| 原 plan → 当前完整输入 | native_generation.rs:166–176；native_generation_exact_candidate.rs:147–162；native_generation_binding_query.rs:42–94 | 原 decision.before、version/action/value bits/cost、全部当前动作目录、task、实际 previous、request、prompt、model/generation/socket/timeout/in-flight limit 进入同一序列化输入。构造器检查当前选中动作在目录且即时成本可行。 |
| 输入 → 原 Cell/readback | cell_sequence_generation_v1.rs:70–140、154–169；native_generation_binding.rs:95–114 | 原 reader/runtime/definition、完整 scope、已提交 receipt、checkpoint、source frontier、独立 witness/currentness 保留。新记录取 reader 的完整 source identity/expiry；除 input_digest 与 frontier 外，必须等于固定 template。principal、scope.agent_id、Native agent 的显式同名限制成立。 |
| 完整贡献 → 原 NDU evaluator | native_generation_binding.rs:145–199 | 候选集合必须正好是当前完整目录加 abstain；最多 4,096 条。即时不合格动作须有 HardConstraintViolation。原 evaluate_candidates_with_policy 负责 organ/axis、聚合、硬约束、风险/资源上限与 scalarization 检查；原 DP 选中的 ID 必须在 evaluated 且不在 rejected。 |
| Admission → 原 reserve | native_generation_binding_gate.rs:25–80；native_run_control.rs:113–145 | 只有私有构造的 inputs 可进 gate；完整准入摘要加入原 NativeRequest.payload_digest。request、principal、generation、model、prompt、in-flight 与该次 query 对齐；一次 gate 不能二次 bind。原 reserve/recovery 路径仍在。 |
| 原 claim/dispatch → 第二次 NDU | native_app_server.rs:699–755；native_generation_binding_gate.rs:83–104 | 先原 claim，再持久化 dispatch 和原 binding 比较，然后以实际 FinalUseBinding、NativeRunRecord、deadline/authority 字段重新 produce/evaluate。effect_attempted 在调用前置真；失败走原 pre-effect token 的 abort 和 shutdown。 |
| health fence → 原 enter/send | native_app_server.rs:795–917；native_generation_binding_gate.rs:107–121 | 原 health/ingress/cancel 检查后同步核同一 owner record、Cell lease/currentness 与 expiry，再原 VerifiedUseToken.enter 和原 send。新数据类型不能制造或代替该 token。中间没有新的 await；原 send_budget 与原 enter 仍各自执行。 |
| 实际输出 → 下一状态/完成 | native_generation.rs:223–276；native_generation_exact_candidate.rs:343–387 | 先原 NativeRunOutput.succeeded，再实际 output 经原 JSON-mask 投影与 observe_refinement。失败时虽然保留实际 output 文本，循环立即终止，不会把它作为下一次成功状态。 |
| V2 LocalSeal → 原 candidate commit | native_generation_exact_candidate.rs:175–302 | 原成功 source/current snapshot/output digest 与 durable record 对齐，重新 LocalSeal 准入后走原 prepare/commit_native_candidate，再 observe_emission。不会新调模型，也不把 Prepared receipt 当完成。 |

原 evaluator 本次核对的固定源码为 `33d8035d417713e9df685ce228a28b66ccc093b0`：evaluate_candidates_with_policy 第 84–203 行，以及 envelope/accumulate/required-organ/ceiling 检查。任何 organ 的 HardConstraintViolation 会置累积硬拒绝；selected 可行集检查因此没有被 advisory 或 Cell 候选编号绕过。

原 GenerationExecutionSessionV1 `0317e270189f838bb8fc942becbc9a78c4b65cca` 的 begin/observe/stop 继续使用同一解与单次 modeled debit。新 provider 没有重求另一套控制器，也没有把 NDU advisory 改成当前有限 DP 的动作。

## 生命周期、错误与费用

1. 原 begin 在 prepare 之前，因此某次 provider 拒绝会保留该次模型预算扣减。这不等于真实模型调用费；源码和测试明确区分。缺 provider 的 Option::None 则在进入原循环前拒绝。
2. Admission gate 和 fresh FinalUse inputs 持有原 Arc<CellOwnerJournalReadbackV1>。原 readback 使用 shared journal lock，并在 snapshot/lookup 时核独立 witness。gate 生命周期覆盖发送与返回，下一步之前释放；测试 producer 先清理旧 shared view，再推进同一个原 Cell journal。
3. claimed/durable dispatch 后新拒绝路径调用原 abort_native_before_effect。它要求原不可复制的 local token、同 dispatch revision、未开始/未观察/未取消，不能用恢复后记录伪造“未发送”。abort 本身若失败，错误仍返回，不能宣称释放成功。
4. 原 native_run_control.rs 的 Reserved/Dispatching/terminal/reconcile 分支保持：可能已发送的请求不重发。provider 模式恢复还须重建同一 Cell/policy/input 身份；新 Cell revision 或不同数值摘要会冲突，源码没有承诺任意 fresh producer 都能透明恢复。
5. FinalUse 的 fresh NDU receipt 目前仅在 gate 中保留至发送；durable schema 没有增加完整数值记录。准入 binding digest 写入实际 payload，但这不等于离线可重放的最终数值证明。原文档已准确列明，不能扩大成完整审计持久化。
6. timeout 是 cooperative async 等待界。它没有抢占一个不让出执行权的 producer，也没有证明全机资源在读取与进入之间不变。原 authority、deadline、reservation 和未知用量语义没有被新 gate 放宽。

原 NativeControl `7023aaba89542519b4b827bccd7bacdb16f18186` 的 succeeded 条件与 323–369 行 pre-effect token/abort 已核；Cell readback `19b1a46ddd506833227eaa7ba29de728ab7893f2` 全文已核。

## 八项用例的真实覆盖与未执行状态

全部八个名称与 TEST_PLAN.json 及实际 #[path] 模块附着相符；Linux 父模块链确为 sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::native_binding。新增子测试显式 import pretty_assertions::assert_eq，未重新引入先前 glob/prelude 宏歧义。

| 项 | 源码预期覆盖 | 当前状态 |
|---|---|---|
| 1 | 完整 query 的 task/request/prompt/previous/state/budget/version/config 改变会改变输入摘要 | 未执行 |
| 2 | 原真实 Cell journal/readback + 原 evaluator 返回逐对象相等，准入不增加 Cell journal 写入 | 未执行 |
| 3 | 另一输入、完整 scope、normalizer profile、到期拒绝 | 未执行 |
| 4 | 少/多 candidate、遗漏即时硬拒绝、被拒 selected 动作均拒绝；完整目录正例 | 未执行 |
| 5 | None 与显式无 mapping producer 拒绝，无 Native effect；原 modeled debit 如实保留 | 未执行 |
| 6 | 原 Agentd/AppServer 两次本地 SSE turn，真实 output→state/previous，再次 Admission/FinalUse | 未执行 |
| 7 | 一次 SSE refinement 后新 Cell 与 LocalSeal，由原 owner 完成、不发第二 turn | 未执行 |
| 8 | 后续旧 Cell 拒绝；另一组 claim 后 current-resource refusal 经原 abort，保留 dispatch/未知 observation | 未执行 |

9 次 Cell commit / 9 次 Cell feature FinalUse / 5 次 Native claim / 4 次 SSE 返回 / 3 个 CognitiveTestHost 是纸面预期，不是实际计量。三异步例必须使用原解析出的真实 codex artifact 和本次 worker --lib test artifact。这里采用本地确定性 SSE 与常量 Q24 test encoder，不能算真实模型、真实跨模态 encoder 或训练质量认证。

新八例没有专门覆盖每一种 timeout、cancellation 或 recovery 组合；本次只逐句核它们在新接点保留原路径，没有把这些分支称作已实测。

## 部署边界与最小后续验收

没有要求修改本次冻结源。Root 正常集成时仍需按 SOURCE_MAP 核七个真实父目标及六个新路径 absent，先满足既有 Cell 合流 prerequisite；不把固定父 blob 相等当成当前 ref 已合并。

CLI 原拒绝门：native_cli.rs `e4ea893709ba80a5f389fb31b67090a252c4dffa` 第 129–137 行，拒绝 output-generation 与 intelligence/context 混用。bin/hepta-infer-worker.rs `0427a78d5b1bd7f2f6506b386084eaf0e599d40b` 第 93–112 行仍用原 run_generation/exact_candidate，不调用新 with_provider。因此“新显式库端口已接原 loop”成立，“CLI 已有当前神经 producer”不成立。

真实 producer 后续必须实际消费 query.encoder_input_bytes，形成原受准入的 sequence/Cell；正确 input_digest 本身不能认证编码确已发生。数值贡献虽绑定该 query/use/policy，其质量、风险、资源观测的真实性与单位仍由显式 producer 负责。完整 Cell currentness 不等于全机资源 epoch 的原子快照。

HCSQ0001、SharedFeatureBatch、HCSNPD01/HCSNQ001、joint JSON 不互相冒充；本包不消费 Agentd 私有 utility receipt，不提供 joint public43/mass33/bank9 到 Native 动作/全局 NDU 的数值映射。此剩余缺口已在作者文档中明确，不能以八例 fixture 补足。

可进入的下一个验证是 Root 固定当前父后，对真实 codex-hepta-infer-worker-host --lib 进行一次实际编译和八 exact 名运行，保留实际 partial/receipt/streams。当前报告不预填该结果。

## 独立性

作者自审只用于发现固定原件；本报告独立全字节回读、零模糊补丁重构和上述语义推导。没有修改作者源、旧结果、owner、Cargo/BUILD、CLI 或预算，也没有新增执行框架。
