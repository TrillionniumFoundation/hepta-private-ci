# Batch24 全文语义审计：控制面 NDU 已有实际调用，数值模型闭环仍需独立接入

## 结论与交付状态

完成固定 main `9b849ab60cb26677831b3fcac409317093e9585e` 下预先冻结的 **50 个未读文件、728,233 字节、20,931 行**，包含 35 个实现路径和 15 个测试/测试支持路径。156 个完整可见段覆盖全文；四个截断段零信用并已完整补读。SOURCE_REVIEW_MATRIX_ZH.md、原源身份与每段 ledger 可逐件核查，未执行项目、测试、模型或 H。

ROOT 已接受的固定前置是 **1,143**，本批候选精确并集 **1,193**。dd25 固定基线另有 ROOT 接受的 1,145，本批提供 50 个显式同 blob 的候选迁移至 1,195。未把本批候选或未审文件写成正式接受，也未声称全仓审计完成。

本批有两个具体普通功能设计：旧文件后端锁的冷恢复生命周期，及独立 execution-attempt 拒绝路径的状态原子性。另有跨日志 cold recovery 与模型训练接线的明确部署边界，但没有将所有接口限制都包装成漏洞或已修复 blocker。

## 1. 已经存在的真实 NDU 运算

`planner_ndu.rs` 86–141 行严格绑定 prepared candidate 与 owner contribution，142–148 行实际调用 `evaluate_candidates_with_policy`，149–200 行保留各 disposition 并生成 authority-free receipt。因此这条适配器是真实计算接线，不仅是命名摘要。但它只评价固定有限候选，不实现 encoder、共享参数优化、研究递归 R utility 或连续时间 HJB。

`planner_weight.rs` 的 plan_weight_comparison 140 行起读取已验证 WSP、registered utility context 和真实 owner cost observations，380–383 行进入该 NDU 调用。质量先按绝对值正规化/裁剪，再比较；成本单独扣且绑定 accounting identity。缺失必要观察保持 Unpriced，scenario 仍条件性，结果不声称全状态净非劣或全权重空间最优。把这条路径称作全模态模型已训练、已全局最优会越过源码实际能力。

`wsp_fixed.rs` 172–213 行直接分解 binary64 尾数和指数，做有符号向外 Q32 转换。subnormal、负零、最小 i64 与越界拒绝均有独立测试定义；affine/interval arithmetic 与 ties-even point multiplication 被明确区别。未发现本轮静态数学错误，测试未执行。

## 2. WSP 记录、效用注册与真实成本各自负责什么

`wsp_evidence.rs` 173–216 行用宿主选择的不可变 source 读取至多 4096B 完整记录，核 scope、资格、二十项 pins 与 exact content identity。272–318 行检查人口、非负 delta、structural 无原参数改动标志和会计。all-state gross noninferiority 字段由已经合格的上游源承担真实性；这里不重做科学证明。

`wsp_context.rs` 226–367 行把 metric、law、aggregation、unit definition、normalization、cost placement 与完整 profile/policy 内容一同解析。初版跨 owner 仅允许 Sum；质量使用 absolute affine/clip，relative、逐根先 normalize、成本先扣等不受支持的语义直接拒绝。不能把它们默认当成同一个 NDU。

`wsp_pricing.rs` 107–186 行要求 inference、dispatch、one-time amortized 三类显式 price，188–333 行要求所有 owner 的 baseline/candidate、完整风险/资源原量和 exact accounting coverage。declared edit cost=0 不替代观测成本；declared scenario 会影响结果状态。该接口能承接研究产物，但没有实际宿主实施就不能宣称已接入 Colab/Kaggle 真实资源测量。

`wsp_test_support.rs` 1、55–70、73–119、122–135、175–387 行给出明确 synthetic 实现与手填质量、价格、资源值。当前有限源码搜索只发现这些 source trait 的测试实现；这只是已落盘语料中的观察，不是全仓不存在生产实现的证明。

## 3. 真正的模型、encoder 与 checkpoint 边界

| 对象 | 本批确认的内容 | 不应替代的对象 |
|---|---|---|
| context 输入 | 已观察到的记录，至多 4 条/24KiB，记录数和 byte cost 构成 read/abstain 贡献 | 文字/声音/图片/视频的数值 encoder |
| WSP candidate | 完整身份、已资格化质量区间、对应成本与有限候选选择 | 梯度、参数应用和实际模型 forward |
| planner checkpoint | store_id、日志序号、head、retired 和当前 anchor | 数值 weights checkpoint |
| module snapshot | 当前可分派模块/候选身份 | 包含全部 generation fences 的恢复数据 |
| organ graph/driver | 已编译 read-only handler 的元数据与路由 | 动态神经网络载入或模型执行权限 |
| migration bytes | 由真实状态 owner 提供的有界 snapshot/migrate/rollback | 已验证数值权重格式与 cold loader |

证据分别见 authenticated_context.rs 49–137、planner_context.rs 62–224、planner_checkpoint.rs 全文、module_runtime.rs 194–203/515–591、organ_runtime.rs 18–66/738–813。最后一个 trait 明确禁止 I/O、spawn、model invocation 或外部效果；后续真实 encoder 应通过有相应 compute 合同的 owner 接入，不能把这个限制悄悄删掉来制造“闭环”。

已验收 Batch23 的 tabular fitting/pinned loader 是另一条真实数值接口；其 echo encoder、手填评价概率、Decision-only training stage 也仍是原事实。本批没有新训练或 cold-loader 执行记录，亦不改 ROOT 既有模型实验结论。

## 4. 当前 owner、UNKNOWN 与恢复

ControlRuntimeOwnerV1 持有的是旧 DurablePlannerJournalV1<S,A>（control_runtime_owner.rs 365–392），不是新版 PlannerStoreV1。它通过已有标准签名库与 trusted clock 取得 owner summary，最终请求 grant 前再次读时钟；grant request、authorization、dispatch、terminal observation 分开记录，不能把其中一个阶段写成后续阶段已发生。

`execution_attempt.rs` 336–438 行把授权/分派后的超时与撤销保留为 Indeterminate，并禁止盲目重试；晚到终态必须属于原 dispatch。这个正常恢复合同应沿用到研究任务，而不是因进程目录缺失或连接恢复就清空 UNKNOWN。

同进程 pending publication 可重试，但 journal 写入早于 publication（owner 481–488、534–550、624–632），pending 对象仅在内存（358–375）。冷 open 在 415–421 行拒绝未发布 journal 尾部。这种拒绝保留了不确定性，源码没有完整 durable outbox 恢复。新 PlannerStore 的 OS 锁、当前 checkpoint 验证、poison 与 orphan-tail 合同不能自动转移到该旧 owner。

## 5. 两项最小功能修复设计

### F24-01：旧 FileLockGuard 的持久标记不能随普通进程故障结束自动释放

planner_journal_store.rs 546–577 和 control_runtime_publication.rs 691–716 均以 create_new 建标记、仅 Drop 删除；已有标记返回 Busy。若执行在 Drop 前结束，下一正常实例无法依据 OS 锁状态判断所有者已结束。此判断限于这两个文件适配器，未观察生产事故或执行重现。

最小方向是复用仓内现有 OS-held file lock 模式，保留稳定 lock inode 而不在 Drop 删除，并单独列明旧版本迁移与多平台兼容前提。不能用删旧标记、降低当前 owner 门槛或忽略未决写入来修复可用性。详见 FUNCTIONAL_FIX_DESIGNS_ZH.md。

### F24-02：直接调用 attempt 的拒绝路径可留下部分字段变更

execution_attempt.rs 300–398/401–416 先写 digest 或 late 字段，493–508 的 transition 才校验时钟单调。若该校验拒绝，原 state_digest 与变动后的字段不一致。owner 674–697 的 clone-before-transition 已保护其保存实例，故不应泛化为 owner 必然损坏。

最小设计是在局部候选上完成验证和变更后提交 self，或将全部可失败预检前移；原 deadline、phase、撤销和 UNKNOWN 语义不变。窄回归要求错误后完整 bytes 不变及原合法转换保持。没有生成或应用 patch，未报告测试通过。

## 6. 运行时与模拟证据的实际价值

module_runtime 的 generation fences、selected/pending 独立配额、rollback 专用事务余量、drain/quarantine writer reservation 有具体实现和普通回归定义。organ_graph 把初始化、运行时反馈、fallback 与故障域分开；feedback stability digest 只是结构性要求，并非稳定性证明。

organ_registry 与 registry_lifecycle 的健康切换在完整预检之后构造/start，清理失败保留旧身份与可见故障；panic containment 有明确局部范围。organ_runtime 的一般 migration/recovery 路径另有合同，不把三者混为同一证明。organ_runtime_tests 的模型替身返回固定 bytes；其 Unix durable-operation fixture 是正常局部文件效果的状态机测试源，不是已执行的模型部署。

embodiment/cart.rs 是明确命名的 Q24 显式 Euler 合成小车，IO 是真实本地模拟调用，timing.rs 是单核固定优先级 WCET 输入的纯响应时间算法。三者均不提供硬件校准、真实多模态质量或 Colab/Kaggle 当前资源状态。

## 7. 覆盖余量与下一批

本批候选完成后，固定树仍有 **11,443 件未获完整语义信用的文件**。其中按继承分类，仓库实现候选 3,539、测试/测试支持 1,704；Hepta 范围实现候选 278、测试/测试支持 275、example 10。它们是路径分类余量，不是尚未实现功能的数量。

下一固定 50 路径 **492,474B** 已按完整固定树选定且与此前并集不重复：cell role/split/numeric contract 与对应回归、agent protocol、agentd 的 policy/current owner 消费链。NEXT_SCOPE_PLAN 只给身份与零信用，不预填源码阅读或测试成功。

本批 normal immutable Git blobs 与 metadata validation 只保全这些原件、阅读和集合证据。ROOT 接收后才能把候选覆盖升级为正式；模型效果、生产修复和云端资源可用性各自需要独立正常回执。
