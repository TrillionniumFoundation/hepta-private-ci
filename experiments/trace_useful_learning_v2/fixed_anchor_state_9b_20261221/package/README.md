# §9B：固定原始 anchor 的累积 Ridge 输入状态与精确 checkpoint

日期：2026-12-21（America/New_York）。本轮交付为生产库中的有界输入状态、真实 owner 校验、checkpoint codec 与针对性测试；发布由 root 单独负责。本文件生成时尚未由 root 发布此 §9B 增量。

## 1. 已完成的结果

已实现 `FixedAnchorRidgeStateV1`：在同一个真实当前 published g2 父模型下，保留原 g1 正则 anchor，按唯一 Decision 累积精确整数 Gram/RHS、完整成员身份和来源闭包。追加时只合并新增唯一行，并要求结果与从原 g1 anchor、当前真实 owners 重新编译的全量行统计逐项完全相等。checkpoint 重新读取真实 owners 后精确重建，不能由反序列化的矩或布尔状态直接获得可用能力。[实现](source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_state.rs)

两项正常功能门槛已实际通过：

| 正常入口 | 实际结果 | 本轮新增覆盖 | 门槛 wall time |
|---|---:|---|---:|
| `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline` | 44 passed，2 existing skipped | 7 个真实 owner integration 全部通过；其余 37 项为既有目标内测试 | 373.078842 s |
| `just test -p codex-hepta-agentd --lib -E 'test(fixed_anchor::codec::tests::)' --locked --offline` | 2 passed，267 filtered/skipped | 2 个 codec 数值/文件测试 | 15.348844 s |

权威运行 job 为 `1a29bcefff1-d253-78c1`，exit 0；stdout 146,290 B，无 stderr、timeout 或 cancellation。实际门槛行见 [TEST_SUMMARY_V1.json](gates/TEST_SUMMARY_V1.json)，原日志和 RESULT 在 [normal](gates/normal/)。这不是全 agentd 单元测试通过的声明，267 项被 filter 排除。

随后 scoped `just fix -p codex-hepta-agentd --locked --offline` exit 0；仅产生另一模块的两条 PoisonError closure 样式建议，原始差分保存后恢复该模块的原字节。正常 `just fmt` exit 0，仅改变四个新文件的排版/import。遵守仓库流程，fix/fmt 后没有重跑功能门槛。测试绑定格式化前候选，最终字节通过明确的 rustfmt 映射关联。[fix](gates/fix/RESULT.json) · [恢复记录](provenance/FIX_SCOPE_RECONCILIATION.json) · [fmt 映射](gates/fmt/RESULT.json)

本增量没有开放 g3 生产 fit、发布、选择、安装或模型 generation 推进。真实当前 published g2 和实际 installed base 仍是不同资格。原 V1 首跳 guard、原 Memory Replay target 和原祖先资格保持。[协议与 g3 最小差异](protocol/PROTOCOL_AND_G3_CONTRACT_DIFF_20261221.md)

## 2. 源码与可复核身份

工作树是 §9A 的独立副本，未修改 §9A 原包或 root publisher。基线 codex 与已发布 §9A commit `0e66fad49de6423380344a491c9230027eaf9d93` 相同；root 后续报告 head `66c9ab16884ee4887a774aa61c5d40305de1f983` 的 codex 仍是同一基线。本地快照 commit 只表示内容快照，未伪造 upstream 祖先。

| 身份 | 值 |
|---|---|
| 本地基线 snapshot commit | `f27b8d6cb337b4ceee0a5c31e5a290534832c3bb` |
| 基线整树 | `5729c54b10935e7030c2d6b58b2fa47c6c72dc8b` |
| 基线 codex | `c08390009d692f44e1f194abfd721649198aba5d` |
| 已测试候选整树 / codex | `1d72727be2dc801a329d42dbf40cbec04561192f` / `60886b3a9e6c812ca1ff36c41c7055cb53b37a46` |
| 最终整树 / codex | `8a93482db2f40823ed85ddbdb7a16adedb122411` / `0c6ac7368da92e1b0d6964357a185526cdf1ad88` |
| 最终完整源清单 SHA256 | `11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94` |
| 最终单一 patch | 46,380 B；SHA256 `f82744d62bc2d2af1be09a6f2e6210801766714e8262739b8343170eb274c8a3` |

最终 proof 逐一读取 13,594 个实际路径，核对内容 SHA256、Git blob 与文件执行 mode；相对 13,590 路径基线恰有 7 路径变化，其中 4 个新增文件。单一 patch 在第二个独立 Git index 上从固定基线重新应用，生成完全相同整树。该 proof 没有编译或测试代码，job `1a29bdb5e28-d253-79b8` exit 0。[最终变更 manifest](source_identity/FINAL_CHANGE_MANIFEST.json) · [完整清单](source_identity/FINAL_SOURCE_MANIFEST.json) · [单一 patch](patches/fixed-anchor-state-9b.patch)

变更限定于 agentd 的 state、codec、两个测试文件和模块接入/导出。Cargo.toml、Cargo.lock、Neuron 求解器、原生产 fit/load 和 Memory/Ledger 权限实现均未更改。七个文件的完整最终 SHA 与 blob 均在变更 manifest；保留测试前七源及原 patch 供复核。

## 3. 固定 anchor 与累积关系

设 Q = 2^24，带 bias 的固定 Q24 特征为整数向量 z_q24，目标是原认证 Decision 选择的 one-hot action。状态保存

- G_q48 = Σ z_q24 z_q24ᵀ；
- B_q48 = Σ y_q24 z_q24ᵀ；
- 每个成员的 record_id、event_digest、sample_id、行值绑定；
- 完整 g1 HeadLearningContract、原 anchor 和真实 g2 父身份；
- 当前 Ledger/consumer/principal 域绑定及保留来源集合。

这些矩均为精确 i128。以真实单位 G=G_q48/Q²、B=B_q48/Q² 表达，固定正则中心的正规方程是 W(G+λI)=B+λW_anchor。V1 profile 的实际原始 g1 是零头；g2 不会变成新的正则中心。[底层合同边界审阅](review/underlying/FIXED_ANCHOR_STATE_BOUNDARY_REVIEW_20261221.md)

本轮复用 §9A 编译器读取实际父 payload、原 Memory Replay use、冻结 Ledger receipt、原 signed relation 与 artifact 祖先。它生成的 moving-prior delta statistics 被明确丢弃。随后用原 g1 profile.contract 对完整唯一行重建固定 anchor 的统计。

extend 从新完整集合中取出此前不存在的 semantic member，只对这部分建立同合同 ΔG、ΔB，再调用已有 merge_exact。合并后的整个 HeadStatistics 必须等于新鲜全量重建，包括 contract、sample identities、Gram 和 RHS。仅比较最终权重或总矩不能替代成员检查；相同 member 换 wrapper 不增加行，同 member 改值拒绝，不同 Decision 即使数值相同也保留。

没有新行与将来数值 fit 不改变权重是两种不同状态。此 API 不根据权重变化丢弃新成员；模型 generation 始终不变。测试内部调用两次已有纯数值 g1-anchor fitter 比较分批/全量拟合头及 exact normal residual；这不是生产 g3 fit。

每次调用仍重新读取并重建有界历史，再验证增量合并。这里没有维护逆矩阵、rank-one downdate 或宣称摊销训练加速。G/B 也不支持一般绝对 SSE 的完整声明；没有据此报告新的质量或损失收益。

## 4. 独立审阅发现并修复的来源域问题

初稿 extend 比较父 artifact/head、anchor 和旧行子集，却未把旧集合的 Ledger 坐标域与本次 fresh parent 对齐。实际 Ledger 的 dataset reader 验证 receipt 自身份和 active record digests；同一套已签事实在另一个真实 durable binding 正常重放，可能具有相同 records、chain 和 receipt，同时能重新冷读同一个 g2 artifact。fresh parent B 有效不意味着旧 state A 属于 B。[独立报告 F1](review/implementation/README.md)

修正先消费旧 state，再用当前 parent 和旧 rows 重算 row_index_digest，与旧 snapshot.member_index_digest 精确比较。此 index 绑定实际 Ledger storage/activated trust、principal、consumer/workspace、Cell、schema、成员和行值；它不能被新集合重算后悄悄替换。域不匹配时旧 state 与提供的 parent 都关闭。[原版保留](history/STATE_BEFORE_SCOPE_FIX.rs) · [修正补记](protocol/PRE_GATE_SCOPE_REVIEW_ADDENDUM_20261221.md)

新增的第七个 integration 已实际通过：两个真实 DurableLedger / LedgerWitnessStore / LedgerWriter、不同 storage binding，第二个通过正常 append 调用重建同序四个已签 fixture 事实。测试要求完整 records/chain 相同、原 dataset 可读、fresh B parent 可冷读、矩和成员相同但 index 不同；随后旧 A state 迁域必须被拒绝，且 state 和 B parent 均关闭。该 fixture 明确重新生成确定性的测试签名，未伪造生产 parent 字段、布尔 binding 或无签名恢复。

原缺口是在静审中发现，未声称曾在修正前代码上运行其利用场景。独立 reviewer 全文核了新实现/测试及完整 patch；root 也独立读取了冻结 core、codec、continuation 和测试。二者的静态结论与实际 Rust gate 结果分开保存。

## 5. checkpoint：确切保存什么，恢复依赖什么

[codec](source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_codec.rs) 使用独立版本 header。它保存 canonical retained batch claims、父身份、anchor/contract、全部成员、来源 union 与整数矩。每个 Gram/RHS i128 是固定 16 字节 big-endian two’s-complement；没有经过 f64、JSON number 或 JavaScript Number。

读取必须先匹配由 caller 独立保存的 expected digest/byte_count，再解出有界 source requests；decoder 不把尾部数值或成员声明直接构造成可信 HeadStatistics。调用者先获得 fresh 实际 published parent，模块重读真实 owners、完整重建并 canonical re-encode，最终要求整文件字节一致。修改数值尾部后重新计算 expected digest，也不能代替真实重建。

必须保留的边界：

- expected identity 必须在不可信文件之外独立保留。若 caller 主动接受另一 identity，可能是在声明另一合法输入集合；本模块没有单调历史 owner 或抗 rollback 服务。
- write 只接受空 regular staging file，并 sync 文件字节；原子 rename、父目录 durability 和 expected identity 的可信提交由 caller 的未来 owner 合同承担。
- write 前后两次真实 owner 复验仍是 fixed-now direct-owner 语义，不是跨存储原子 fence。
- 失败关闭已有 state；早期坏文件并不声称关闭一个本来独立有效的 fresh parent。F1 域不匹配另有明确 parent 关闭。
- 64 项 source_dataset_digests union 上限不是可无限扩大的历史。沿用的 batch/row/source-byte 上限与 32 MiB checkpoint 上限同时成立，不能保证每个达到行数上限的输入都可编码。
- 撤回/纠正后选择拒绝，不自动 unlearn，不清洗祖先闭包；已经复制出的数值仅是历史值，不成为继续使用来源的授权。

冷恢复 integration 是同一个测试进程内关闭重开真实 Memory、Ledger/witness、artifact owners，并保留文件和必要 fixture 元数据。recover_writer 会重新建立 activated fixture trust；没有声称跨进程恢复或完全没有测试签名。

## 6. 真实验证覆盖和未扩大结论

七项新增 integration 分别覆盖：固定 g1 分批/全量/重复追加等价；真实 owner 冷重开 checkpoint；错误 expected identity 与重哈希伪造数值；仅新来源 Ledger correction 使 pending state 失效而原 g2 仍 current；原 Memory 撤回阻断 write/append/restore；成员冲突失败关闭；两个实际 Ledger 域之间不可迁移旧集合。七项均见本轮原日志的 PASS 行。

两项 codec 单元覆盖：2,048 行实际产生超过 u64 的 Gram 和负 RHS，固定 16-byte 文件往返保持每个整数；短恶意超大 count 拒绝、非空 staging 不覆盖。这些是 numeric-only 构造，不冒称真实 owner admission fixture。代表性边界测试不等于对所有输入的形式证明。

原 §9A 的实际 artifact/Memory/Ledger 资格路径仍在 integration 目标内，但本轮没有专门新增“checkpoint 后全部 artifact 撤回种类”场景，也没有新增独立 registry Revoke/Quarantine 提交接口。g2 当前性和 retained source 当前性仍由既有真实接口决定。

没有新世界、Actor、teacher 调用、独立 learned law、质量评价或长期训练实验。来源合规、精确矩和 checkpoint 正确性不能替代 usefulness 评价，也不证明 cell 数量增长会产生 foundation model。当前变化关闭了固定 anchor 累计状态这一工程缺口，没有改变此前科学负结果。

## 7. 环境、成本和保留的失败

门槛在 main 的独立 macOS target 上执行，Rust 1.96.0，CARGO_BUILD_JOBS=2，locked/offline。RUST_MIN_STACK 与 NEXTEST_PROFILE 由原 justfile 设置。允许列表中的 build 环境在 START.json 原样记录；没有将未记录的继承环境值冒称为已验证空值。

| 工作 | job / 实际状态 | wall seconds | 进程树 user / system seconds |
|---|---|---:|---:|
| normal integration | 1a29bcefff1-d253-78c1 / exit 0 | 373.078842 | 555.247325 / 73.605074 |
| codec unit filter | 同一串行 runner / exit 0 | 15.348844 | 18.786093 / 1.689219 |
| scoped just fix | 1a29bd6ec6f-d253-7960 / exit 0 | 184.252860 | 263.878646 / 49.812469 |
| just fmt | 1a29bdb151d-d253-79b0 / exit 0 | 0.184068 | 未单独采样 |

正常 gate 总 wall 388.431360 s；其 children peak RSS 为 3,767,271,424 B（Darwin cumulative maxrss）；fix 的 peak RSS 为 1,894,973,440 B。这些是构建/测试成本，不是训练速度测量。未把 gate 的并发 CPU 时间当成 wall time。

初次隔离 job `1a29ba623a0-d253-761e` exit 1：源文件已按全部 13,590 路径核对，但 `git add --all` 遗漏原已跟踪且匹配 ignore 的路径，导致本地 tree 不同。随后仅按完整固定清单 force-add，未改源内容，纠正 job `1a29ba771a1-d253-7632` exit 0。原失败和校正 receipt 保留。

曾花 34.087220 s 将已释放 cache 作 APFS clone；后续本目录出现既有 cleanup receipt，记录在 gate 之前移除了闭合 target/debug。因此本次门槛实际从依赖冷编译，不能以旧 cache receipt 代替当前热缓存资格。cleanup 原记录完整保留；这里只报告所见记录与实际冷编译，不归因任何未知 SIGTERM。

scoped fix 的 1,095 B 原始差分仅含 compaction_checkpoint_host.rs 两条无关 closure 样式改写；已保存后精确恢复基线 SHA `1df528acb7dc1cae1c7dec872ab641df907691f6433aba0f9e59aa0e60e48576`。四个最终新文件仅经过标准 rustfmt，其他三接入文件字节未变。完整 before/after、命令、工具二进制 SHA、配置和 delta 均保留。

## 8. 通向真实 g2→g3 的最小合法下一片

| 边界 | 现有精确绑定 | 下一片需要什么 |
|---|---|---|
| 原 Replay target | shared_ridge_profile.rs::parameter_scope 绑定原 prior.head_digest、feature schema、action schema、normalization、λ；prior_head 是 generation=1 的实际零头 | 明确新版本 descendant/fixed-anchor objective target；所有继承/新增 Memory 来源由真实 owner 授予对应权利，cold read 精确检查 |
| 原事件关系 | signed relation 绑定原 Decision、dataset 和真实 SharedExperienceUse | 新 target 若要求新关系，按原 Generator/owner 合同证明新 grant 与原事件关系；不改写原 Decision，不删除旧 g2 祖先 |
| 数值合同 | contract / snapshot 绑定 g1 prior_digest 与 generation；merge_exact 要求完整同合同 | 保持原 g1 objective 和累计成员状态，另设 current-base 身份，不能把 g2 prior 代入或只改 generation |
| Learner V1 | definition.runtime、prior、contract 和 request.from_generation 耦合到同一 prior | 新版本适配器分别接收原 anchor 与真实当前 base；候选相对当前 base 比较，保留当前 base 非 action 行/阈值，immediate predecessor=g2 |
| 安装/采用 | CurrentPublishedRidgeParent 只证明实际当前发布 payload；CellPopulationRun 的 table/version_vector 不证明 adoption | 实际 runtime owner 提供 current installed slot/head/epoch 及重读、CAS/fence；现有 ACK、Selection、manifest 或 checkpoint 不产生该能力 |
| 持久历史 | 当前保存的是 pending collection，expected identity 由 caller 独立保留 | 若要保证历史单调和采用一致性，需真实 checkpoint/adoption owner 的 durable commit 合同 |

Memory Replay 的 parameter_scope 本身是 opaque 字符串，可能承载新版本 target，因此未必需要新增 Memory wire enum；**实际 owner 的新授权与明确语义不可省略**。哪些字段是数值分离、哪些是权限/安装资格，已在原协议逐项列出。此交付没有自行发出这些授权，也没有把缺少的 installed owner 伪装成已闭合。

## 9. 复核入口

- 最终源码与单一 patch：[source](source/) · [patch](patches/fixed-anchor-state-9b.patch)。
- 完整源身份：[source_identity](source_identity/)，含基线、测试前候选及最终整树清单。
- 原始门槛与格式映射：[gates](gates/)，含原 log、START、RESULT、before/after 和未压掉的 unrelated fix delta。
- 独立静态审阅：[implementation review](review/implementation/README.md)，原 tar SHA256 `6c1d4341aca80950ac5eae9a004adc2193b33372b1a37150fe210a1151536335`；report SHA256 `4c5595b06116aaa105b8d64d037122368fb4bc948cbf60e2fd5ec46963c8d4d1`。
- 原边界/spec：[protocol](protocol/) · [underlying review](review/underlying/)。
- 实际脚本、源隔离失败、环境和 durable job 记录：[drivers](drivers/) · [provenance](provenance/)。

包内 manifest 对每个文件记录完整 SHA256 和长度；外部 seal receipt 对 manifest、归档及成员读回作独立校验。没有把静审、字节资格、正常功能测试、发布或科学有效性混写成同一种通过。
