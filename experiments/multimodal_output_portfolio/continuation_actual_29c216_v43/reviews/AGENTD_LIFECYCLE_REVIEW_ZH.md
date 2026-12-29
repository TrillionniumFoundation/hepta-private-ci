# Agentd 生命周期：独立源码审阅与 R3 abstain 修订

## 结论与交付边界

V1 + R1 的完整新增 owner/stage/tests、运行时公开接口变化、产品 runner 变化与 serving 错误保全链已经独立静读。发现两项确定的源码问题：九个新增测试共同 fixture 的 `modulator_dimension = 0` 被原生产校验拒绝；真实神经 preview 的 abstain 被作为 `NeuralSignalCollected` 的 terminal decision 返回，违反原 canonical stage 合同。前者已在独立 R2 只改一个字节，后者由本 R3 修复。

本包是可应用的源码候选及行为测试源码，**没有运行 Cargo、rustc、rustfmt、任何测试、模型、native、H 或远端 ref 写入**。没有把源码可读、静态身份核验或九条断言的存在写成编译/行为通过。原 V1、R1、R2 原件均不修改。

应用顺序为固定 a09 原仓 → 作者 V1 → 作者 R1 → 本方 R2 → 本方 `R2_TO_R3.patch`。本包的五份 `originals/` 是这一步的精确 preimage，`corrected/` 是精确 postimage。R3 的生产改动仅四个 Agentd 文件；原 hepta-intelligence、hepta-neuron 算法、journal 和公开 canonical 合同均未修改。

## 两项确定问题

### FIXTURE-01：原九项测试在行为断言前失败

R1 `intelligence_neuron_tests.rs::owner_with_capacity` 使用 `modulator_dimension: 0`。原 `runtime_types.rs::NeuronRuntimeConfigV1::validate_native` 要求 `1..=MAX_MODULATORS`，`NeuronRuntime::bootstrap` 首先执行该校验。因此这九项测试按原源码会在共同构造处返回 `InvalidConfig` 并由 `expect` panic。R2 只将该字段改成 1，保留原校验与九个测试函数体。这里是静态确定关系，未执行失败复现。

### ABSTAIN-02：preview abstain 与 canonical stage 合同不符

完整调用链是 `prepare_with_run_fence` → 实际 `prepare_intelligence_run` → `Prefix::stage(NeuralSignalCollected)` → `collect_neural_signal` → 配置 owner 的 `prepare_owned_neural_signal` → 原 runtime `prepare_with_inference_control`、journal preview、实际 calibration。

原 `canonical_continuation.rs::Prefix::stage` 要求：IntuitionDecided 必须是非 Continue，其余六阶段必须是 Continue。原 V1 神经阶段在实际 preview abstain 时返回 `CanonicalPortDecisionV1::Abstained`，因此会在该条件处得到 `UnexpectedDecision`，并不能变成产品层 Abstained。该路径此前没有新增行为测试覆盖；原九项测试也不能替代这条实际分支。

## R3 的最小生产语义

R3 采用既有产品层 `AgentdIntelligenceProductOutcomeV1::Abstained`，**不制造 intuition receipt，不声称完成七阶段**。

神经准备实际发生且 preview 的 tick/signal 至少一项 abstain 后，stage 通过原合法的 `CanonicalPortFailureV1 { class: Rejected, ... }` 终止本次 canonical composition。对应证据由该次原 input、snapshot、candidate set、NDU predecessor、真实 checkpoint/activation/model/state digest、预算和两个真实 abstain 位构造。`Prefix::stage` 仍按原实现将该失败传出；不会放行一个非法的非直觉 terminal receipt。

同时只在私有 `AbstainedAgentdNeuronV1` 中保留这次实际 opaque token、原 input、配置 owner 和 exact failure。该类型字段私有，无公共构造或反序列化入口，不接受 wire 中的声称，也不从错误字符串作判断。

runner 的特殊分支必须同时满足：

- 配置 owner 与准备 owner 的 `Arc::ptr_eq` 成立；
- run、snapshot、objective、body generation、NDU predecessor、实际 token input 与实际 preview 互相一致；
- preview 确实 abstain，且 authority 不授予权限；
- 原 canonical outcome 精确为 NeuralSignalCollected / Rejected / 同一 evidence digest；
- 没有同时存在可提交的 `neuron_prepared`；
- 三处绝对截止检查以及完整 `validate_current_snapshot` 通过。

超时与 snapshot 失效仍先返回相应错误，普通 port failure 不会由字符串或宽泛 Rejected 匹配改判。这个分支只检查并丢弃 opaque token，不调用 commit、reconcile、rollover、run admission、intuition 或 legacy sparse fallback。原非 abstain Ready 路径保持原 prepare、最终 currentness、同步 commit、post-commit currentness 和错误保全顺序。

本包保留的 canonical 错误是产品 abstain 的来源，而不是一份伪造的 `CanonicalRunOutcomeV1::Abstained`。既有产品 unit variant 本身不提供 canonical terminal receipt；本修订也不添加这种证明。源码中的私有证据用于精确分支绑定，未新增持久化行为。

## 类型、并发、状态与错误链静审

`OwnerLifecycle: Send` 的方法没有泛型方法或关联类型，符合当前 trait-object 使用方式。配置的 witness、inference port 和 input closure 均有 Send 约束；构造器另要求 'static。`Arc<Mutex<Box<dyn OwnerLifecycle>>>` 使共享句柄不要求这些被保护对象本身 Sync，且现有 `try_lock` 保留 Busy/Poisoned 错误。R3 的 owner 等同性只比较 Arc，不新增锁等待。

原 prepared token 字段仍私有、不可 Clone/Deserialize，内部 owner-incarnation 与前序 checkpoint 仍由原 commit preflight 校验。新增的公开 prepare/commit/reconcile 接口仍走受限 inference-control adapter，没有把任意 caller model callback 放成生产入口。当前审阅没有发现另一项确定的 constructor、trait 方法名或类型继承错配；这不替代完整依赖下的 Rust 编译。

取消和超时不会让阻塞 worker 提交 journal。worker 的 semaphore permit 由实际 worker 持有到其结束；请求 timeout 后 abort 不等于中止一个已运行的 blocking task，但迟到返回只有 prepared token，丢弃它不推进 journal/witness。新 abstain token 也只可能被检查或丢弃，不能进入 Ready commit 分支。

Ready 的同步 publication 在 await 之外发生，进入前核 envelope/input/checkpoint、原绝对 cutoff 与准备耗时；commit 后核实际耗时、actual abstain、再次 currentness 和绝对 cutoff。发生已提交后拒绝时，`NeuronCommittedNotReady` 或 `NeuronCommittedCanonicalRejected` 保留真实 output。同步文件 I/O 不是可抢占的硬墙钟执行器；现有合同表达的是拒绝超限 Ready 并保留实际结果。本次未发现可确定会把已知 post-commit timeout 变成 Ready 的新路径，因此没有为假设另加生产补丁。

WitnessAfterCommit 保留原 input、actual anchor 及 pending 状态；重入 prepare 与 rollover 都继续由原 pending 门拒绝。显式 exact reconciliation 只补 witness，不重复 inference 或 journal append。R1 的 rollover/recover-next 仅转接原 owner/runtime 接口，不自动增加容量或清除 pending。恢复后一致性仍由原实现决定。

产品 `prepare_and_admit` 与 state/intuition serving 的下游失败继续通过 boxed typed errors 保留 actual committed output，递归 error 类型由 Box 隔断。state 只在真实已提交神经输出存在时把后续 policy 的 state digest 指向它，未重签任何 policy/authority。默认 runner 仍没有已配置 owner；这套 opt-in 接线不能被描述成默认 CLI 已自动安装真实模型或已部署生产学习能力。

## 行为测试源码

原 R1 九个测试函数体逐字保留（R2 修正的是共用配置）。它们分别覆盖真实前序/连续提交、坏 receipt/后续 stage、witness pending/exact reconcile、提交时 authority 变化、取消迟到、timeout 迟到、capacity rollover、同 frontier 两 token、提交后的 admission/serving 错误保全。所有这些执行结果仍 pending。

新增三项：

1. `actual_neuron_abstention_stops_before_intuition_and_never_publishes`：有效 inference receipt 返回全零 drive，原 sparse/calibration 得到零 active fraction，低于原 100000 ppm 下限；使用真实 runner 与真实 journal。caller 的 legacy drive 故意非法，后续 prompt objective 故意不匹配，coordinator admission 关闭。要求返回已有产品/已接纳层 Abstained，inference 恰一次，journal 长度、owner frontier、witness 均不变。这避免把假 intuition/七阶段完成或 legacy fallback 当测试成功。
2. `ordinary_port_rejection_is_not_neural_abstention`：正常有效模型准备之后，由真实 prompt owner 拒绝 objective mismatch。必须保留精确 PromptPortfolioBuilt / Rejected canonical error，不能映射 Abstained，也不能提交 prepared token。
3. `stale_snapshot_takes_priority_over_actual_neural_abstention`：通过真实 inference gate 在准备期间更换已签 authority revocation frontier；释放模型后实际零 drive 会 abstain，但 runner 必须返回 RevocationFrontierDrift。journal、owner、witness 仍不推进。

共用 Control 的新 `zero_drive: bool` 默认 false；原九项继续生成原相同非零 drive。没有降低 calibration、runtime 或 canonical 校验来触发新分支。

未把这些测试的存在扩大成 recover-next 的新行为资格、生产 AgentdState 全链资格、Busy/Poisoned 全组合资格或真实模型质量证明。原 runtime prepared tests 对外来 token、丢弃 token、陈旧 witness、pending 等的既有源码也已阅读，但没有在本轮运行。

## 来源和验证

`PARENT_PINS.json` 绑定作者 V1/R1、本方 R2、完整 canonical stage/types、runtime config/calibration 与 sparse 参考源。`READ_SCOPE.json` 分开记录全文新模块/完整差分与未改大文件的定向调用范围，不继承作者报告中未由本方阅读的全文声明。

`STATIC_IDENTITY_CHECKS.json` 只记录标准库文件身份、原字关系、测试函数体和补丁逐行重建检查；不计作 Rust AST、行为测试或科学实验。最终真实编译与行为测试应由根在完整 a09 依赖树上执行并保留原结果。本包不修改或启动该树。
