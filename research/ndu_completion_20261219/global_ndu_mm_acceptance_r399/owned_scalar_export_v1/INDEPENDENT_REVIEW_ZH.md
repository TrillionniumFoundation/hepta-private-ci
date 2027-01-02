# Owned scalar exporter：独立源码审阅

## 结论与身份

在下列明确审阅范围内，未发现必须先修改 exporter 的确定编译或语义阻断，可以进入独立的正常 Rust TEST → FIX → FMT 验证。此结论不是已编译、四例已运行或全仓消费者穷举通过。

唯一候选是 hepta-private-ci 的不可变包 331f41f637284f90ad153c450cf5094fe0898fba：1,158,869 B，SHA256 deb002d9de833cde65e9ec036109bf6ff18e9b92aed3caaf838883f5f56ae03e；固定基线 main 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。独立重算整个包及全部 70 个成员的 UTF-8 字节数/SHA，全部相等。这里只处理既存文本/JSON；没有导入候选，没有 Rust、模型、H、CI 或普通 Git ref 写入。

核心新增模块 shared_terminal_scalar_export.rs 为 11,315 B / 2cda627c184766fed8cdaa81cf455c1478a96c51ece30b132259339b97e01a79；四例模块为 14,588 B / e0ad9fe6f549de837642afd8b60ba5ec6587f79fb1c21e2c7dfcac06f47738da。原 5 个改动文件和这 2 个新文件均以完整前后像及完整差分审阅。

## 原 owner 与同锁读取

已完整阅读新 exporter、四个新测试、七个差分，并沿固定原源检查 SharedTerminalRuntimeOwnerV1 的 run/execute/finish_reply、IntuitionPolicyLearningSink::with_writer、LedgerWriter 的 freeze_dataset/read_dataset_records/revalidate_dataset_snapshot/derive_dataset 和 append_unlearning，以及实际 Fixture 的创建/启动与签名字段。

export_owned_scalars 没有接受一个外部拼装的 records Vec。请求先验证 1..=4096 个严格递增且唯一的 episode IDs 和非零单位 digest，然后在原 learning.with_writer 的同一个同步 FnOnce 闭包中：
1. 检查真实 owner admission，取得原 native 毫秒时钟。
2. 对当前 writer 的原 snapshot 和完整 request plan 验证 Evaluator 证据，调用 freeze_dataset。
3. 立即用同一个 writer、同一 now 调用 read_dataset_records，随后复制原记录并构造只读结果。
4. 在仍持有锁时取得原 agent、spawn generation、witness frontier 和 trust digest。

with_writer 使用原 Mutex<LedgerWriter>；闭包无 await、无重新打开 ledger 的独立文件句柄。freeze 还检查 backend frontier 与 witness frontier 相等；reader 验证 receipt、head prefix、eligible frontier 以及每个 source digest 当前仍 active。这里没有 append、参数 materialization、CURRENT 更新、模型拟合、HIA 或优化器入口。

原 run 将安装的 intuition host 与相同 learning sink 绑定，保留 ready/cancellation/agent-generation 门。新回复纳入 finish_reply 的只读分支：若回复前 admission 改变，返回原 AdmissionChanged 且不提供虚假的写入 recovery。整个 runtime 仍有既有模型缓存维护，不能把“本 exporter 不写 durable ledger”扩大成 runtime 没有任何内存变化。

## cohort、单位、撤回和不确定状态

derive_dataset 的对象是当前 writer trust objective 下的全部 active AuthenticatedDecisionV2 以及对应 active Outcome/CreditBatch。新 exporter 让完整 Decision key 集合严格等于请求 episode_ids；请求不能省掉一个 active decision 来获得选样后的成功导出。重复 ID 在进入队列前即被拒绝。异 objective、重复 decision、多 active outcome head、无 decision 的 outcome、计数不一致及其它事件类型都拒绝。

各 episode 保留原 decision/outcome 的原记录索引，而非只输出失去来源的浮点值。没有 Outcome 的 decision 明确是 Unknown；Pending、Censored 分别保留；只有合法 Terminal+Some(value) 才是 UnclassifiedObservedScalar。Unknown 与 Pending 的总数与原 receipt.pending_outcomes 接合，Censored 与原 receipt.censored_outcomes 接合。没有把 Unknown、撤回或未观察到的事件改成数值 0。

每个 Outcome 的 unit_digest 必须等于请求的非零单位 digest，并检查观察/终结/最新可观察时间不在本次捕获时间之后。其它 watermark 状态合法性由原 append/ledger replay 已验证。单位 digest 相等不证明汇率、量纲换算、价格、支付结算或跨 provider 计费同口径。

CreditBatchV2 只随 source_records 原样保留；新模块没有把 terminal_outcome、allocations 或 conservation_residual 当作费用。此补丁没有生成独立“净收益法则”，没有把不同 policy/run/action 的记录认证成同一个候选策略的完整 terminal cohort。下游必须另行完成这些权威身份、费用和终端含义的绑定。

撤回回归沿真实 append_unlearning：先验证原 dataset 和 source membership，再由当前 UnlearningAuthority 签署并在同一个原 writer commit。旧 request 对新 snapshot 的签名失配而拒绝；旧 receipt 的 reader 因 source 不再 active 而拒绝。fresh freeze 仍要求全部 Decision cohort，并把撤回 Outcome 的 episode 保留成 Unknown。旧导出值是历史不可变观察，不会被原地改写，也不构成未来 CURRENT/接受授权。

全 Unknown 且原 derive_dataset 的 watermark 不可成立时，仍由原 freeze 拒绝；新实现没有放宽它或伪造空 law。4096 是选取记录/请求条数约束，并非整个 snapshot 扫描的严格 CPU/内存上界；本次审阅不作这种保证。

## Rust 与真实设施回归

新请求的 Eq/PartialEq 由原 DatasetFreezePlanV2 和 SignedLearningEvidenceV1 支持；输出中的 LedgerWitnessFrontier 是 Copy，原 LedgerRecord 是 Clone。原 Request/Reply enum 不额外要求新 output Eq；四类公共导出与 child module 可见性接线一致。execute 中 check_ledger 借用的是克隆后的 learning Arc，新的 self.export_owned_scalars 分支未发现与它冲突的 self 可变借用。with_writer 内移动 request 到最终不可变结果符合 FnOnce 接口。

四例使用原 FleetRegistry、AgentdState、IntuitionPolicyLearningSink、DurableLedger、LedgerWitnessStore 和真实 SharedTerminalRuntimeHandle 队列，没有用 mock exporter 绕开 product owner：
- mixed four-state：真实签名写入 observed/pending/censored/missing，并核原索引、身份、receipt 计数和 durable bytes 不变。
- cohort completeness：遗漏、重复均拒绝，不把子集当完整集合。
- unit mismatch：真实不同单位 Outcome 拒绝，durable bytes 不变。
- withdrawal：真实 root 签名 trust successor，仅测试显式授予 UnlearningAuthority；实际撤回、旧签名/旧 receipt 拒绝、fresh Unknown 和旧历史不变均有断言。

authorize_unlearning_for_qualification 只位于 cfg(test) 原 fixture 支持模块；默认 fixture roles、生产 trust 和守卫未扩大。它更新 writer trust、fixture verifier、activated distribution；append/export 的真实证据验证仍由该原 writer 执行。Fixture 的 intuition host 保留相同 sink 绑定，不能据此声称 host 的所有其它操作都已经验证新 trust。新增测试使用的这条 append/export 路径没有绕过 host 来伪造 writer。

原 signer principal.authenticated_at 是 fixture.now−1000；freeze 返回该签名 principal，不把本次 capture 的 now 填入它。因此第四例在 fixture.now 读取旧 receipt 的时间检查不会仅因稍后的 capture time 而失败。观察时间采用原已验证的合理顺序。

公开新文件由 Rust module 声明到达，既有 Bazel src/**/*.rs glob 不需捏造额外 target。单 crate 正常 compile/test 仍是借用、derive、enum 下游和实际时间条件的最终功能门，不以纯文本审阅代替它。

## 消费者审阅的准确范围

原 ENUM_CONSUMER_SCOPE 明确以 default-branch 搜索只作定位，然后取回 main554 的 16 个固定消费者；它不是完整固定仓树的全文搜索。本轮复核改动处所有 exhaustive Request/Reply match 及包内相关 let-else/fallback 接线。repository_audit_v3 正在独立检查额外固定消费者，正式结论应与它的具体范围一并保存。本报告不把目录索引、默认分支搜索或若干 fallback 视为全仓语义证明。

## 实际验证准备中的确定控制器缺口

原 V2 validation controller 对每个目标 BASE exact_read、用 replace_exact 替换、status 只允许 M，因此不适用于本补丁的两个基线不存在文件。这不是 exporter 科学或 owner 逻辑缺陷，却是 V3 必须先修的真实验证入口问题。

V3 将明确记录每个新目标 before_absent：由固定 main554 Git tree 缺席和真实文件路径缺席同时证明；不提供空文件前像。随后以 create-only 后像写入，读取核全部原字，并让真实 index 记录 A。既有 8 个目标保留精确 before/after 和 M 语义。最终十目标差分才是 TEST/FIX/FMT 的验证对象，不能 checkout 已提交后像后拿 clean diff 冒充格式覆盖。

V3 尚未准备完、未派发。既定正常命令是一次 TEST：just test --locked -p codex-hepta-agentd -p codex-hepta-infer-worker-host；之后只限 agentd 的正常 FIX，再原 just fmt。保留原 nextest retries=1，不用关闭重试或只挑新例来伪造全套成功。当前 V2 原运行由 Root 单独收取，与本 exporter SOURCE_ONLY 状态区分。
