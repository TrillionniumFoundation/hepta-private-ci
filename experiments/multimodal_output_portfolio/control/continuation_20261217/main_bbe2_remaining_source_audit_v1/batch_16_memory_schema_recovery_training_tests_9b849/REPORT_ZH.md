# Batch16：memory schema、恢复和训练合同的完整静态审阅

## 结论与覆盖

本批在固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、固定根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 上，完整阅读 50 个此前未计入覆盖的文件，共 696,936 字节、19,424 行：16 个 SQL migration、33 个 Rust 测试或测试支持文件，以及 `TERMINAL_RECONCILIATION.md`。采用 123 段完整可见阅读；一次被截断的显示记零信用，随后较小分段补齐。逐文件范围、原 Git blob、SHA-256、总行数与语义笔记分别记录于 SOURCE_IDENTITIES.json、READ_SEGMENTS.json、SOURCE_READ_NOTES.json 和 SOURCE_REVIEW_MATRIX_ZH.md。

先前 743 条路径已经 ROOT 独立接收，接收记录为 Git `6915fa6a6dde4d118dc0671a8e3eed7855465d2d`。本批候选累计覆盖为 **793 条路径**，仍待 ROOT 对本交付的独立复核；固定树共有 12,636 个文件，不能把当前覆盖称为“全仓审计完成”。沿用原分类，SQL 仍归入 other_data_or_unclassified，不通过改分类夸大 implementation 覆盖。

本批确认两项普通功能缺口：federation 可持久化最后一个允许的 active revision，却没有对应的撤销 revision 空间；三个 journal 的写入路径缺少与读取上限一致的容量准入。两项都来自完整静态调用链、全部相关 migration 和测试合同的比对，**未执行复现、项目代码、Rust 测试或构建**。本批没有修改固定快照、生产实现、依赖、数据库、权限、资源 profile 或 Git ref。

H7 和 Compact 的现有测试提供了元数据、回放、资格和上下文交接的证据。它们没有在本批已读文件中证明模型参数加载、真实训练、编码器前向执行或多模态质量改善。ROOT 其他独立实验的真实结果应按其实际产物保留，本报告不替它们改写结论。

## F16-01：最后一个 active federation revision 缺少撤销空间

### 已确认的调用链

先前 Batch15 全文阅读的 `codex-rs/hepta-memory/src/cognitive_federation.rs`，blob `d0206ac0170cb3a17fd769f5e734983d596c5788`，第 32 行将最大 capability revision 定为 1024。grant 路径第 319–418 行计算并接受不超过 1024 的下一 revision；第 345–351 行的重叠有效窗口检查并不为最后一次撤销保留一个 revision。revoke 路径第 421–440 行重新取下一 revision，并在超过 1024 时于事务前拒绝；按 capability ID 撤销的第 497–516 行沿用该路径。

本批完整阅读的 `migrations/0002_memory_federation.sql` 第 1–42 行也把事件和 head 的 revision 限为 1024。16 个 migration 全文均已阅读，后继 migration 没有为 federation 增加单独的终止槽。因此，对于通过正常准入获得的 active revision 1024，撤销所需的 revision 1025 同时超出 Rust 与数据库合同。这里判断的是有界生命周期的终止能力，不涉及绕过 owner、scope、有效期或 CAS。

`cognitive_federation_tests.rs` 全 536 行覆盖普通授权、撤销、时效和 scope，但没有覆盖最后一个 active revision 的撤销，也没有覆盖恢复后的 active database generation。普通低 revision 撤销测试通过与否，都不能代替边界合同。

### 已有可借鉴实现及兼容性边界

`migrations/0015_shared_experience_use.sql` 第 5–6、19 行显式允许 revision 1025，但仅供 revoked 状态。`shared_experience_tests.rs` 第 273–365 行有最后一个 active revision 到 reserved terminal revision 的回归合同，包括拒绝普通续订、撤销幂等性和重开后的撤销状态。这是**另一个接口**的完整设计线索，不表示 federation 已修复。

功能修复需要保留普通授权的现有界限、准确 owner/scope、head CAS 和撤销判定；为已有 active 1024 记录提供可解码、可回放、可重开的终止表示。不能只把未来 grant 限制改为 1023，因为已有 active 1024 状态仍需处理。不能编辑已经应用的 0002 migration，也不能把一次未完成的撤销记成成功。实现前应明确前向 migration、旧 reader 兼容性及迁移失败时的原子回滚。本批仅给出这一功能修复边界，未产出或应用对应代码补丁。

精确来源及原 blob 见 CROSS_CHAIN_FINDINGS.json 的 F16-01。

## F16-02：三个 journal 的写入上限与读取上限不一致

### 静态证据

| 持久结构 | 读取合同 | 当前写入路径 | 本批测试证据 |
|---|---|---|---|
| Lease journal | `local_lease_outbox.rs` 第 3503–3527 行仅接受不超过 4096 条；使用上限加一的哨兵读取 | 第 591–615 行先检查旧历史，再 append、commit 并返回新 handle；第 3412–3484 行的 append 取上一序号加一，没有相同容量预检 | `local_lease_outbox_tests.rs` 第 2653–2700 行只验证 event/outbox 的 bounded_next_sequence；第 2879–2953 行通过内部 fixture 写入 4097/4098 后期待 reader 拒绝，并不证明生产 writer 事先阻止超限 |
| Compact journal | `local_compact_executor.rs` 第 485–507 行 fetch_all 后检查 4096 条上限 | 第 440–483 行在现有事务内加载旧 journal、生成并插入新 entries 后 commit；`compact_persistence.rs` 第 442–466 行只按 entries.len 加一生成序号，没有 projected-size 上限 | `local_compact_executor_tests.rs` 第 1024–1306 行的 ignored stress 明确保持不超过 4000 条；第 1514–1645 行的 1000 次流程约为 3000 条。均不是容量边界写入验证 |
| Logical-turn registry | `logical_turn_registry.rs` 第 1369–1393 行 fetch_all 后检查 16384 条上限 | 第 595–655 行一次 takeover 追加 superseded 与 active 两条，间有旧 lease 退役；第 1254–1367 行 append 没有总数预检 | `logical_turn_registry_tests.rs` 全 776 行没有 16384 条写入准入边界 |

上述生产实现均在 Batch15 完整阅读；本批补齐其迁移和测试。原实现 blob 分别为 `d03eba4c798aca46e143877ec2888d616b86f0d7`、`d1df7666558cd87e21bd7ad75adddb5f508671aa`、`fbd8d823566143effbf05979641a4fc1dba7fbc3`、`b57ffd9f857228656f0a196dae55800f63c7a3ce`。0005、0004、0010 migration 只要求正序号，没有相同的容量约束；全部后继 migration 亦未增加这些约束。

由旧历史尚可读取、写入端可追加超过 reader 上限、提交后 reader 拒绝，可确认正常 append 与后续 read/reopen 合同不闭合。这里没有推断远端实例已经发生超限，没有生成重现程序，也没有把存在读入拒绝本身当作错误：无效或超限历史的拒绝必须保留。

### 修复必须按整个状态转换预留容量

在现有事务内、任何 insert 或 head/lease 变更前，验证本次完整状态转换所需的记录数。registry takeover 是两条记录，不能只给第一条做检查；其 active head 序列会处于奇数位置，接近上限时一次完整 takeover 可能跨过接受边界。Compact 也须考虑后续 settle/rehydrate 等终止责任，不能允许新工作耗尽收尾空间。lease 需要同样明确可接受的新工作和已有责任的释放/终止空间。

对于正常新增请求，容量耗尽应返回明确容量结果且事务无持久改变。已有未决任务不能因此被标记终态；既有 UNKNOWN、fence、admission、lease 资格和撤销边界均应保留。所有 writer 入口，包括共享 helper 和可能的原子 witness 写入，需要统一核对；只改 mutate 的一个入口不足以宣称覆盖所有路径。

已经存在的超限历史应通过单独设计、可验证的恢复或迁移处理。不能截断历史、删除收据、静默放宽上限或默认旧工作已完成。若设计新的 journal generation，应显式完成 host admission 并保全旧 generation 的证据与未决责任。本批未实现这部分迁移。

`cognitive_intelligence_writer_tests.rs` 第 207–382 行提供了正常容量预检及事务回滚的独立正例：不能因为这三条路径缺失，就说所有存储均缺少边界。F16-02 的逐条来源与原字节身份见 CROSS_CHAIN_FINDINGS.json。

## H7 feedback、artifact reload 与实际训练之间的范围

### Artifact qualification 是元数据流程

`h7_artifact_qualification_tests.rs` 第 1–6 行明确这是 test-only、self-contained 的资格 harness；第 175–239 行创建独立的 `h7-qualification.sqlite3`。Artifact 结构第 50–61 行保存 ID、trajectory/evaluation/generation、phase、资格 flags 和 digest，没有张量、优化器状态或权重载入接口。

第 475–582 行的 artifact transition 通过 CAS 更新 runtime 身份、digest 和 generation。第 589–759 行测试 qualified、reload、rollback；其中手工构造的 reward 4000/8000 得到 mean 6000。这些动作证明的是该测试所定义的持久元数据状态变化，不是对 checkpoint 张量恢复后的模型输出验收。

`model_receipt_tests.rs` 第 18–35、57–104 行的模型标签和标记亦由测试构造，显式保留 L0 shadow、NOT_MEASURED、NO_EFFICACY_CLAIM、NOT_APPROVED。报告中应保留这些限制，不能用 receipt 的存在替代训练或效果测量。

### Feedback 的可记录性与训练可用性不同

`h7_feedback_tests.rs` 第 227–252 行允许先记录 `in_support=false` 的反馈，但 evaluation 会拒绝把它当成有效支持样本。另一些测试中 coverage 10000 来自已构造、已全部接纳的记录集合，不能外推为未知动作或未观测分布的覆盖。手工设置的 propensity 与 reward 构成确定性代数样例，没有验证随机采样源、实际 action selection probability 或真实媒体输出质量。

0008 的历史 SQL 结构较宽；0009 对 observation event 增加 kind、reward、parent 等约束。不能把 typed Rust 的 propensity/support 判定全部归功于 SQL trigger：相关界限仍由 Rust admission 和 reopen 检查承担。只有来源、实际采样概率、版本和资格的消费链全部衔接，反馈才可作为后续估计或训练的可靠输入。

### Compact checkpoint 与模型参数 checkpoint 应分别验收

`h7_trajectory_tests.rs` 第 33–57 行的 compact checkpoint 保存 parent、protected refs、summary、model/policy digest 等上下文身份。Compact rehydrate plan 与 witness 可以成功终结，但对应的是上下文/持久状态交接，不是权重装载。

`cognitive_compact_tests.rs` 第 162–332 行明确 H5 proposal 为 shadow，H6 为 SuggestOnly；host_accepted=false、HandlerOutcome::Aborted 在第 263–266 行直接固定。该测试声明没有模型、调度器或外部副作用，post_compact 仍为 NotStarted，memory 数量不变。因此它不能支持“H5 输出已经接入 H6 生产执行”的结论。

`lane_c_snapshot_tests.rs` 第 28–48 行把 encoder、model、tokenizer、retrieval profile 都绑定到同一个人为构造的冻结 profile digest，验证的是快照与身份合同。没有看到它调用 encoder 或加载模型。

shared-experience 对 Replay 与 Recall 分别设定资格，并约束 parameter scope 与 artifact consumer。这能为未来训练消费建立接口边界，当前测试不执行参数训练。撤销能阻止后续授权使用，不等于撤销已经学习进模型的参数影响。

### 对用户所提 encoder → NDU forward / adjoint 的含义

这些元数据合同可以承载 encoder 版本、状态来源、utility 配置、预算、轨迹与可撤销数据使用的证据，但要接入实际全模态训练还须验证实际 producer/consumer：真实媒体 encoder 调用及充分状态约束、参数 checkpoint 的保存/加载及相等性、forward utility 与风险/停止代价的消费、adjoint/梯度到参数更新的路径、反馈的实际分布与资格，以及更新后独立质量评估。

本批不能把 metadata reload、fixture propensity、context rehydrate 或资格 receipt 算成这些链路已经实现。反过来，也不能用本批的静态范围否定 ROOT 在其他独立实验目录已经取得的有限实际数学或 F32 结果；每项结果应保留它自己的输入、资源、产物和解释边界。

## 对 Batch15 恢复与 lease 结论的补充

`cognitive_store_recovery_tests.rs` 第 143–204 行证明测试预期：正常 reopen 应跟随新的 active database generation。Batch15 已完整阅读的 federation 实现仍有固定旧路径和保留 pool 的调用链，本批普通 federation tests 未覆盖 generation 切换。这补强了“恢复后的消费者必须按当前 generation 重新绑定”的接口要求；默认 recovery feature 是否启用及生产 façade 是否接线，仍按 Batch14 的实际 feature 状态判断，不能直接断言当前部署受影响。

`production_terminal_journal_tests.rs` 第 9–34 行使用 authored observation-only target，不分派真实 destination effect。`TERMINAL_RECONCILIATION.md` 第 36–46 行明确终态的证明由 observer 提供，journal 持久化不独立证明外部效果是否发生。不存在可见 positive witness 与已经证明 NotApplied 是两个不同事实，UNKNOWN 不能因此漂白。

另收到同伴对 Batch15 冻结 lease patch 的有限独立静态意见：完整 patch、REVIEW 以及 guard/replay/transition/reconcile/finalize 和两处测试上下文未见逻辑或借用范围问题。该意见没有执行测试，也不增加新全文件覆盖。其精确边界是：H 集合代表当前 fence 下实际持久写入的事件，不能称为所有 reconcile 调用；已存在 StillIndeterminate 可幂等返回旧 receipt。finalize_replayed_occurrence 的 excluded occurrence 例外只要求非 Queued，可能包括 Indeterminate，不能概括为所有记录已终态。原 Batch15 文件保持冻结，意见单列于 PRIOR_PATCH_PEER_SUPPLEMENT.json。

## 其他已读测试的有效结论与限制

- schema oracle 检查所需对象，不能将 required-only 合同改写为“不允许任何额外对象”。恢复的 logical inventory 与普通 schema 检查分开。
- lease crash probe、Compact stress、process soak 与基准代码是静态源，含 ignored 用例；本批没有运行它们，更没有断言 power-loss 或 fsync 实测完成。
- retrieval 是词法、entity、one-hop、recency 等确定性整数权重 RRF 合同。图提取的 32 项上限及 seed 顺序会影响纳入集合，不能宣称完整图遍历或全局最优检索。
- observation 每 channel 的饱和在去重前发生；33 个 entity 命中可能仍只产出一个 candidate，却报告 LimitReached。omitted_count 针对有界候选 union，不是数据库所有未返回记录的总数。
- causal/procedural/contradiction 测试标签由样例给定，不表示运行了因果识别。retained-cut 能识别某些有效旧备份，但内部 hash/结构一致性本身不等于状态新鲜性。
- KG benchmark 反复写入同一组 entity 和 relation 定义；报告中的 logical node/edge 数按写入次数累计，不等于同规模多样拓扑。单条 cloned edge 与 full graph validation/scan 的工作量不同，不能直接混为吞吐率结论。无效环境配置会回退默认值，实际 benchmark receipt 应记录生效菜单。
- `logical_turn_registry_tests.rs` 中名字包含 bad_digests 的样例第 735–763 行实际使用有效 fallback digest，真正负例是 authority_epoch=0；不能按测试名称推断 malformed digest 已被拒绝。
- Memory 记录的 Verified 枚举和 tombstone 在这些测试里是结构/状态样例，不等于外部事实已验证，也不等于模型参数已经遗忘。
- fact-digest batch 与 canonical identity memo 的审阅限于功能一致性、回滚和缓存身份；没有从事密码保护弱点研究。

各文件的正向行为、负向例子、原行范围均保存在 SOURCE_READ_NOTES.json，可与 50 份原文和完整阅读账本一一核对。

## 修复与验证队列

| 项目 | 当前状态 | 必要下一步 | 完成证据 |
|---|---|---|---|
| Federation terminal revision | 已确认静态缺口，未写补丁 | 设计 forward migration、终止槽及旧 active 1024 兼容读取；保持原 grant/owner/scope/CAS | 真实迁移与 reopen、终止幂等性和边界回归 |
| Lease/Compact/registry 容量准入 | 已确认静态缺口，未写补丁 | 对完整事务 projected rows 预检、保留终止责任，覆盖全部 writer 入口；已有超限历史另行处理 | 正常达到可接纳边界、拒绝新工作不变更持久状态、未决责任仍可正确收尾 |
| Batch15 lease patch | 冻结静态提案加有限 peer review | ROOT 独立整合并执行仓库规定验证 | 实际 test/build 回执；本批不预填成功 |
| 恢复后 consumer generation | 静态调用链与新测试证据已补齐 | 重新绑定实际 active generation，保持 admission 与持久历史 | 在启用相应 feature 的正常恢复流程上验证正确 database 来源 |
| H7 → 参数训练/模型加载 | 本批仅元数据/资格/上下文证据 | 跟踪真实 producer/consumer 并分别验证参数和模型行为 | 真实 model/encoder/gradient/checkpoint 产物，不能用 fixture receipt 替代 |

仓库 AGENTS 的约束保持：Rust 测试用 `just test`，本 crate 原文入口为 `just test -p codex-hepta-memory`；格式化用 `just fmt`。若未来修改 Cargo 依赖，必须在仓库根运行 `just bazel-lock-update` 并包含 `MODULE.bazel.lock`。本批没有执行这些命令，也没有新增依赖或声称已通过构建。

## 交付与后续固定范围

本批交付包含 50 份原始 blob 的全文 fetch/本地字节核验证据、123 段完整阅读账本、1 段拒绝记录、逐文件语义笔记、两项跨文件结论、先前 ROOT 743 覆盖的精确继承、新的候选 coverage，以及只操作字节/JSON 的元数据验证器。元数据检查通过不等于 Rust 测试、模型实验、生产部署或 Git ref 更新成功。

NEXT_SCOPE_PLAN.json 冻结下一组未读源码的身份，重点是 learning-ledger 的 checkpoint、production、dataset/run-start 消费链，memory federation、Compact engine 与 Lane-C 的实际接口。它仅是待阅读范围，阅读信用为零；既有已读路径不重复计数。ROOT 独立接收本交付后，才可把总覆盖从 743 更新为 793。
