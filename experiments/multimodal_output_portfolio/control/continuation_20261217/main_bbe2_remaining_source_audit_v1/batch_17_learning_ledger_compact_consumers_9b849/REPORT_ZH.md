# Batch17：learning ledger、Compact 恢复与联邦消费链的完整静态审阅

## 结果、范围与覆盖

本批完整阅读固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 上的 50 个未读文件：**937,346 字节、25,565 行，39 个实现文件与 11 个测试文件**。140 段完整可见阅读覆盖全部源行；b17r059 被截断而不计信用，其区间已在 b17r060 完整补读。逐文件 blob、SHA-256、行数、阅读段及语义笔记分别位于 SOURCE_IDENTITIES.json、READ_SEGMENTS.json、SOURCE_READ_NOTES.json 和 SOURCE_REVIEW_MATRIX_ZH.md。

ROOT 已独立接受 Batch16 后的 793 条路径，原接收记录 Git 为 `32085a107b1ae1eaccd89c9dfa57c3b2bc88033b`；本批正常全文读取并保持其原字节。加入 50 条新路径后，候选覆盖为 **843 条**，须经 ROOT 独立接受才能成为正式覆盖。固定树共有 12,636 个文件；本批不表示全仓审计完成。

最主要的新发现是：公开 Compact 恢复调用链会通过 `fetch_all` 一次材料化该 owner 的全部历史 payload 行。单个 artifact 的容量上限不能为这一阶段提供历史无关的工作集上限。本批也确认了实际数据消费者：production ledger 会读取并重验冻结数据集引用的事件，Compact 会读回语义 payload 并重新验证。这些功能提供数据与上下文恢复能力；模型权重加载、真实 encoder forward、梯度和参数更新仍须用各自的实际执行链和产物证明。

本批没有执行项目、Rust 测试、模型或科学实验，没有 H 操作、数据库写入、生产补丁或 Git ref 更新。元数据检查与普通 Git 不可变 blob 回读不属于项目测试。

## 与 Batch16 的关系

| 本批结论 | 新增证据 | 与既有发现的关系 |
|---|---|---|
| F17-01：Compact 全历史 payload 工作集 | 新读的 final → guarded → fenced → core → durable 调用链 | 与 F16-02 的 journal 条数准入是不同位置、不同机制；不重复计数原三个 journal 问题 |
| F17-02：实际数据消费与模型术语边界 | production 读取、Compact restore、enrollment 与外部 receipt 消费 | 补强 F16 的 H7/artifact/context 及 F15 feedback 边界，不把同一接线缺口再次算成新缺陷 |
| F17-03：exact top-K 时 Complete 的语义 | V2 文档、代码和完整 V2 测试 | 新的文档/代码待澄清点，尚不能定为生产缺陷；不等同 F16 本地检索饱和规则 |
| F17-04：retrieval assignment 不入当前训练来源 | dataset binding 的显式正反例 | 已澄清为有意合同；撤销该处缺陷猜测，不改写 F16 检索排序/图上限结论 |

已有 F16-01 federation terminal revision 与 F16-02 容量问题仍由其原证据、后继修复和真实验证回执管理；本批没有重跑、修复或再次计数。

## F17-01：恢复工作集随历史 payload 总量增长

### 公开路径与实际材料化

`hepta-compact-engine/src/durable_v2/mod.rs` 第 13–14、36–37 行导出 final façade。`fenced_coordinator_final.rs` 第 58–100、149–157 行经过 guarded façade；`fenced_coordinator_guarded.rs` 第 130–143 行在调用前后检查当前 manifest，再交给 fenced coordinator。后者第 174–182、375–390 行进入 core；`coordinator.rs` 第 353–368 行在恢复选定 checkpoint 前调用 durable integrity 验证。

`durable.rs` 第 367–382 行的 open 也执行 integrity 验证。第 724–763 行在数据库检查后进入 payload 验证；第 1267–1294 行按 owner 选择 payload digest、完整 payload bytes、bytes digest 与 encoded length，并在第 1276 行调用 `fetch_all(pool)`，随后逐行取出 payload Vec 并核对字节及摘要。这里验证的是该 owner 的历史 payload 集合，不能描述为只读取当前 checkpoint 的 payload。

单个 payload 的 64 MiB 约束与总体工作集是不同条件。`operational_contract.rs` 第 98–155 行定义单件约束、448 MiB transient 容量和 `CompactionCapacityUsageV2` 校验类型；本批固定 50 文件中，该类型只见于声明及内联自测，没有进入上述全历史查询链。这不能推出全仓不存在其他调用，却足以说明不能凭类型存在就宣称该恢复路径已受它约束。

静态代码确认材料化工作量随 owner 历史 payload 总字节数增长，单件上限无法推出固定的总内存上限。本批没有 RSS、OOM、超时或吞吐率实测，也没有构造大输入或执行复现。

### 修复与计量边界

正常功能方向是在一致数据库快照下，有界流式读取或分页验证所有必须验证的历史字节，保留 owner、当前资格、trust、历史完整性及精确 byte/digest 判定。不能跳过旧 payload、丢弃历史、放宽 lease 或提高预算来声称闭合。尚未读的 `compaction_schema.sql` 与 durable/fenced/product_e2e/capacity 测试进入下一固定范围；确认稳定分页键和快照语义之前，不提交实施补丁。

`coordinator.rs` 第 53–88、335–348、401–405 行的 copy/hash 统计有自己的计数范围，publish/reopen 计时不自动涵盖全部准备、durable selection 和验证成本。`operational_contract.rs` 第 158–185 行提供阶段度量字段，并不是这些阶段已经实际测量的回执。`learning-ledger/recovery_work.rs` 第 18–55 行统计 replay 记录/字节工作，不是 latency 或 RSS。

该问题与单文件 ledger journal 的有界记录/字节合同不同；分段 ledger 的 recover_with 控制打开文件的方式，但仍保留重建后的完整 core history。每条数据路径需要分别说明容量，不能用一个有界组件概括整个恢复过程。

## F17-02：实际消费者与模型计算边界

### Ledger 确实读取数据集事件

`learning-ledger/production.rs` 第 261–287 行绑定当前 run/episode；第 585–605 行重验 dataset 当前活动资格，第 608–635 行读取最多 4096 个源事件并按序号组织；第 638–657 行冻结数据集，第 964–1072 行按 objective 和活动、认证的 Decision/Outcome/Credit 导出来源集合，缺 outcome 的 decision 保持 pending。

这是实际的有限记录消费者接口。但本批这条路径没有调用神经 encoder、张量 loader、优化器、梯度或训练器。账本保存候选、propensity、reward 和 utility，不等于它们已经成为共享模型的 NDU loss。

`protocol.rs` 第 79–105 行将 utility 投影成单项 FixedQ32 向量。第 432–435 行的 Q32→ppm 是整数向下投影，低于一 ppm 的正值可能在兼容表示中丢失；不能作为无损 importance weighting 合同。第 307–334 行先收普通事件 digest，再收撤销/unlearning digest，不应仅按函数名认定它保持所有事件的全局序号顺序。本批没有要求全局排序的下游合同，故不将其判为 bug。

### 三类 checkpoint 的不同含义

| 对象 | 已读实现 | 可支持结论 |
|---|---|---|
| Ledger index checkpoint | `checkpoint.rs` 第 57–155 行完整 replay 建索引；第 157–165 行重建比较 | 事件索引、活动集合、outcome heads 与撤销视图恢复 |
| Compact semantic checkpoint | core 第 353–418 行读取 archive/payload；publication 第 422–459 行解码、注入独立 payload 并复验 | 语义 payload 真实字节恢复与 archive/payload 一致性 |
| Run-start/model tuple/artifact set | `run_start.rs` 全文绑定 digest、objective/protocol bytes、snapshot 和 activation | 输入及资格身份绑定；本文件不是神经权重 loader |

Publication 第 462–477 行及 trust registry 第 354–375 行还按当前 registry 重新准入；历史签名有效不等于当前可用。`archive_codec.rs` 的 Encoder/Decoder 是二进制序列化工具，不能据其名称声称多模态神经 encoder 已执行。

### Generator 与测试的范围

durable_v2/trust.rs 第 242–250 行的 TrustedSemanticGeneratorV1 保存 enrollment；第 736–769 行验证外部生成 receipt 后调用纯 kernel，第 790–816 行检查外部 evaluation receipt。它们不是模型推理提供者。durable_v2/qualified.rs 第 281–299 行接收外部 semantic payload，第 848–889 行使用 protected-first、priority/stable-ID 和预算适配选择，第 996–1074 行消费给定 proof booleans 及签名绑定。不能据此声称求得全局 NDU 最优组合或执行了本地 holdout evaluation。

crate 顶层 qualified.rs 与 durable_v2 同名 API 也不同：顶层第 330–335 行从 retained records 生成 payload digest，第 386–434 行消费给定 booleans；durable_v2 的封闭 trust 类型不能自动归给所有顶层结构。

11 个测试文件均已完整阅读，未执行。Pure core fixtures、production 测试签名者/时钟及 run-start 固定签名字节，只支持各自结构和外部认证边界，不是实际 provider、随机源或权重载入实测。ledger_tests.rs 第 638–664 行使用构造的 prompt-delivery observation；production_growth_tests.rs 第 47 行将增长测量标为 ignored，64/256/1024/4096 窗口只是代码菜单，且单条 append 与整个窗口对签名构造的计时范围不同。Credit 的单标量 FixedQ32 守恒不是递归 NDU forward/adjoint 证明。

真实 text/audio/image/video encoder、充分状态初值、输出过程及跳跃/停止成本、NDU forward/adjoint、参数更新、checkpoint 保存后真实加载和 forward 验收，需要各自实际回执。该范围判断不否定 ROOT 在其他冻结实验包中取得的有限数学或 F32 结果。

## F17-03：exact top-K 的 Complete 含义待澄清

memory-federation/v2.rs 第 177–184 行将 Complete 描述为 peer 证明的终态、非空且无已知省略，并在 Partial 说明中列出 exact top-K ceiling。第 719–747 行先 truncate(maximum)，按原 count 与保留 count 差记 truncation；stale、revoked、remote Partial 或实际截断导致 Partial，否则保留 peer completeness。因此，无其他省略标记时，peer Complete 且 count 恰为 maximum 仍可保持 Complete。

完整 1109 行 V2 tests 覆盖三条结果裁成两条的实际截断（253–275）、Partial+empty（398–429）及非终态 Indeterminate（716–733），但没有 exact-maximum Complete 样例。若 peer 能证明恰好耗尽，“满额”未必表示省略；若合同要求触顶一律 Partial，代码应遵守该规则。先确定合同，再加一个普通确定性回归。本批列为歧义，没有声称实际观察到错误响应。

## F17-04：retrieval 的 dataset 排除是显式设计

dataset_ledger_binding_tests.rs 第 166–183 行要求含 retrieval 的三事件账本 frontier 为 3，但来源只含两个 D/O 事件；第 214–241 行明确拒绝加入 retrieval digest，也拒绝漏掉 authenticated source。此前对导出链遗漏的猜测由完整测试合同排除：当前接口有意区分完整账本和训练来源。

retrieval_assignment_tests.rs 第 181–223 行分别保存 assignment/delivery propensity，第 225–289 行约束 canonical remap。未来若把 retrieval policy 纳入 NDU 训练，须定义新的 join、身份、当前资格及精度合同。durable_tests.rs 的旧 tag_four 名字也不代表 codec 缺陷；retrieval_assignment_tests.rs 第 315–336 行明确核验 tag 9。

## 恢复、资格与 UNKNOWN

final/guarded façades 对恢复前后当前 manifest 作检查，历史有效性和当前 registry 准入分别处理。operational_error.rs 将无法确定提交结果的存储错误归为 CommitOutcomeUnknown，并建议查询原操作；它不授权创建新操作或重复执行。

historical_append.rs 第 47–160 行围绕原 request/evidence 查询，第 163–209 行只接受纯准备阶段识别为幂等的请求，区分 WitnessAcknowledged 与 LedgerCommittedUnacknowledged，不 append 新事件、重新签名或补发 ACK。历史 committed 亦不等于当前训练资格。

Ack-only nonce/recovery 属 qualification 范围，要求唯一匹配的已持久原事件、host pin、当前 cut、可信时间及独立 escrow，先保存 local target/nonce 的永久 HOLD 才推进 witness。它不能被称为已部署的全局 RecoveryAuthority，也不能清除其他 H 作业的 UNKNOWN。

Federation V2 单次尝试，依赖 host transport/authority/control；非终态为 Indeterminate 且无结果。observe_cancellation 记录 host 布尔观察，不执行真实取消。v2_tests.rs 第 835–852、1083–1109 行验证取消竞态与 pending Future 恰好 drop 一次；fixture 不证明远端进程已停止。Legacy V1 默认不导出，仅根据调用者提供的终态造 receipt，不是独立网络观察。Logical unlearning、revocation 或来源排除亦不等同于物理 artifact 删除或参数遗忘。

## 交付与后续

本批交付完整原来源身份、可见阅读账本、逐文件语义笔记、跨链发现、固定 793 条同 blob 继承与候选 843 覆盖。标准库元数据验证只核字节、身份、完整行段及集合，不导入或运行项目代码；Git 交付只有不可变 blob，ROOT 是唯一执行者与 ref writer。

REGRESSION_PLAN_ZH.md 给出资源读取、checkpoint 分类、exact top-K 和 dataset 的窄方案。未来实施遵守 just test、just fmt；若改 Cargo 依赖，运行 just bazel-lock-update 并同步 MODULE.bazel.lock。本批不填写构建/测试成功回执。

NEXT_SCOPE_PLAN.json 仅冻结下一组 50 个未读身份，优先 Compact schema/真实恢复测试、worker/model/sequence consumer 回归与 supervisor 正常进程/期限/重启资源链。全部零阅读信用，不等待下一批阅读才交付本批。
