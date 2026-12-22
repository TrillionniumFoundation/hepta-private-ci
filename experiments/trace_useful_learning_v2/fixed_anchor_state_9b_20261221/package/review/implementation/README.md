# §9B 固定原始 anchor 累积状态：独立静态审阅

日期：2026-12-21。审阅者：/root/research_evidence；实施者：/root/source_checkpoint。

## 结论和资格

**修复一项实质的旧状态来源域绑定缺口后，冻结候选未发现阻止进入正常 Rust 门槛的其余静态缺陷。** 已通知实施者继续其正常 just test。本审阅只核对源码、累积关系、真实 owner 调用与测试构造，没有运行编译、Rust 测试、训练、模型调用或数值数据重算。因此这不是功能 PASS、生产发布资格或 g3 训练资格。

本增量是同一真实已发布 g2 下的待处理输入集合。数值 anchor 始终是原 g1；当前 profile 构造的 g1 是真实零初始头。增加唯一 Decision 不表示模型代数增加、当前模型已安装或来源权限扩大。

## 1. 精确身份与审阅范围

实施者记录的本地基线 commit 为 f27b8d6cb337b4ceee0a5c31e5a290534832c3bb，整树为 5729c54b10935e7030c2d6b58b2fa47c6c72dc8b，codex 子树为 c08390009d692f44e1f194abfd721649198aba5d。该本地快照不冒称 upstream 祖先。

候选整树为 1d72727be2dc801a329d42dbf40cbec04561192f，codex 子树为 60886b3a9e6c812ca1ff36c41c7055cb53b37a46。**本审阅独立核对全部 7 个变更文件及完整补丁与冻结 manifest 的字节一致性；上述全树身份来自实施者 manifest，没有在本轮重新遍历资格整个仓库。**

- [IMPLEMENTER_MANIFEST.json](IMPLEMENTER_MANIFEST.json)：2,200 B；SHA256 a25bf96ee112dd39c8aab891213ddadb76820fc6c9c5d56632e4e51cdd795a67。
- [candidate.patch](candidate.patch)：40,350 B；SHA256 db61815fa4ff97ac59523994a57f13ce92d65b21d24652031901384bc866358c。
- [SOURCE_READ_MANIFEST.json](SOURCE_READ_MANIFEST.json)：所有实际所读文件的完整 SHA256、长度、原路径、读取范围、本包副本位置。
- 这些是测试前、格式化前身份。后续修订或格式化应记录另一份源身份。

| 变更路径（相对 codex-rs/hepta-agentd） | 字节数 | SHA256 |
|---|---:|---|
| src/lib.rs | 18,892 | ffb40a7f5e81a460c027e640eaf2edc2576917eeb8b030466617c1f7fe8cf8b5 |
| src/shared_ridge_continuation_sources.rs | 13,735 | 5d302e2a26b728c11bfc946e75f0d2fed574e379f21eccd9e207652838b8717c |
| src/shared_ridge_fixed_anchor_state.rs | 12,622 | 3e6b7c3425c3c130ac69a952e3b8804bea5b33cd370e0b3d8ba90b480979bcca |
| src/shared_ridge_fixed_anchor_codec.rs | 4,622 | f08d9c3d5a804c1dd39567065c351c09a22ceca226d7e83e5c3946c3eaa5eec8 |
| src/shared_ridge_fixed_anchor_codec_tests.rs | 3,449 | e4a833c77181f3880feb13ffd95da68fe3b5e6345001c45d0b61f3fb8bb194ce |
| tests/support/shared_ridge_parent.rs | 17,603 | 51fb5bf56aeffe51fd102c60a52504363465eb0e63b7004f3d54ec8e37510109 |
| tests/support/shared_ridge_fixed_anchor.rs | 14,951 | 9eeed0276df13d0d7cae3fb0bca29a877643de5662da2b307c98c55a3972df45 |

lib.rs 只审了新增的 4 个导出 hunk，保留其全文仅用于身份。其余新增实现及清单标明的相关上下文完整阅读。Ledger 生产读取、通用 fixture 则仅审阅保存的具体函数片段，并另取整文件身份；这不等于审计整个 Ledger。

## 2. 独立发现 F1：旧集合不能随 fresh parent 迁移 Ledger 域

修正前 [STATE_BEFORE_SCOPE_FIX.rs](history/STATE_BEFORE_SCOPE_FIX.rs)：12,251 B；SHA256 1fb89e93cee4ae0926ff7a69c9993ce313aa96b33d1ab2cb47c5a823b50993c2。

旧 extend 比较父 artifact/manifest/head、anchor、旧成员保留及累计矩，却未比较旧 state 保存的 member_index_digest 与新 parent 的来源坐标域。两个不同 durable Ledger binding 可以在同一实际测试 trust 下正常接收完全相同的已签事实，得到相同完整 records/chain，让原 dataset receipt 仍然可读。fresh parent B 通过当前 owner 检查，只能证明 B 有效，不能证明旧 state A 原来属于 B。

实际 Ledger 的 revalidate_dataset_snapshot 检查 receipt 身份和每个 source record digest 仍在 active projection；read_dataset_records 再解析记录。它们不比较 physical storage binding；receipt 的 wire 字段也不包含该 binding。依据见 [production_dataset_reader.txt](excerpts/production_dataset_reader.txt) 及完整文件身份清单。

修正后的 extend 在取走旧 state 后、任何 collect/await 前比较：

> previous.snapshot.member_index_digest == row_index_digest(parent, previous.rows)

必须重算**旧成员集合**。直接比较旧 index 和增加新行后的 index 会误拒绝正常追加。该 index 包含真实 Ledger binding/activated trust 身份、principal、consumer/workspace、Cell、特征/动作 schema，以及有序成员、样本身份和行值；完整数值 contract、anchor 和父 artifact 仍由后续检查约束。

失败时旧 state 保持消费关闭，提供的 parent.loaded 也被取走，然后返回 fixed-anchor original row scope。修正没有增加 owner 或权限。

第七个回归使用两个真实独立 DurableLedger、LedgerWitnessStore、LedgerWriter。第二个经正常 append_decision/append_outcome 重建同序 4 个事实，要求完整 records/chain 相等、原 dataset 可读、同一 g2 经实际 load 冷读；两套矩和成员相等，来源 index 不同。A 的旧 state 随后必须不能转移到 B 的 fresh parent。fixture 默认 candidate roster/completeness 与 Experiment 原构造一致，未放宽生产验证。这里明确重新生成确定性的 fixture 签名，不能称为 B 无签名恢复。

实施者原字补记见 [PRE_GATE_SCOPE_REVIEW_ADDENDUM_20261221.md](protocol/PRE_GATE_SCOPE_REVIEW_ADDENDUM_20261221.md)。本节判断是源码审查；该回归是否实际通过由实施者 gate 日志决定。

## 3. 累积矩、唯一成员与固定 anchor

主要实现见 [shared_ridge_fixed_anchor_state.rs](candidate_source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_state.rs) 的 prepare/extend/collect，以及 [shared_ridge_continuation_sources.rs](candidate_source/codex-rs/hepta-agentd/src/shared_ridge_continuation_sources.rs) 的 source 编译和 row_index。

| 不变量 | 实际实现 |
|---|---|
| 原始 g1 不随 g2 移动 | collect 显式丢弃 §9A moving-prior delta statistics，以原 profile.contract/prior_head 和完整唯一 rows 重建，再 require_head(anchor)。 |
| 同一 Decision 只计一次 | key 是 record_id + event_digest；sample_id 绑定该实际 Decision。重复 wrapper/重叠 snapshot 不增同一成员，不同 Decision 的等值行仍计为不同成员。 |
| 同成员改值不能覆盖 | source 编译比较完整 AuthenticatedRidgeRow；旧成员须在新集合逐项完全保留，不能仅靠总矩相等。 |
| 只合并新增唯一行 | 从新全量 rows 扣除旧 key，对 delta 构造同 contract 统计并 merge_exact；无新增行保留旧统计。 |
| 完整独立重建约束 | merged 与真实 owners 重建的整个 HeadStatistics 完全相等，包括 contract、样本身份、Gram/RHS；没有浮点近似放宽。 |
| 原依赖保留 | 原 g2 manifest 的 source_dataset_digests、全部有贡献来源依赖及新累计 snapshot 均入集合；重新检查 64 项上限。 |
| 失败关闭旧集合 | extend/write 先 state.inner.take()，只在完整成功后回填；中途失败不能再通过 state.snapshot() 取可用集合。 |

令 z 是带 bias 的固定 Q24 特征，G = Σ z zᵀ，B = Σ y zᵀ。集合互斥时矩可相加，但仍必须有同一特征/动作语义、anchor/λ、来源坐标域及不相交样本身份。当前实现保留这些条件。原 g1 是正则中心，g2 只是当前已发布父身份。

实际协议每次重读、重建全部有界历史，再对照 merge_exact。这提供当前正确性约束，**不证明训练速度、RLS 摊销优势或端到端低成本**；不能仅根据矩可加性，声称每轮只做一次 rank-one 更新。没有增加质量或绝对损失测量。

## 4. 真实 owner、错误关闭与 checkpoint

prepare/extend/write/load 都走现有 source 编译器，复验父和全部保留来源的 Memory Replay、冻结 Ledger 记录/原 signed relation、artifact owner。原 parameter_scope 继续与固定 profile 精确相等，原祖先依赖的撤回、过期资格保持。没有从“同 Cell”或“同数值”推导 descendant grant。

[shared_ridge_fixed_anchor_codec.rs](candidate_source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_codec.rs) 的有效约束：

- 独立版本 header，文件上限 32 MiB；source batch、relation、字符串、向量使用既有有界 Reader/Wire。
- Gram/RHS 的每个 i128 是 16 字节 big-endian two’s-complement，无 f64/JavaScript Number/JSON 数字中转。
- Decoder 只读取待验证的 source requests；不把数值或成员尾部提升为可信 HeadStatistics。
- 先核调用者**独立保留**的 expected digest/byte_count，再经 fresh 实际 parent/owners 重建；完整 canonical re-encoding 必须与文件逐字相等。篡改尾部后重新计算 digest 也不能代替重建。
- Writer 仅写调用者提供的空 regular staging file 并 sync_all，前后均重读 owners；不解码任意路径或自产权限。

保留边界：

1. expected identity 须独立持久保留；由同一个不可信文件现取 hash 不能证明恢复指定原 checkpoint。此模块没有 monotonic checkpoint owner 或 rollback 防护服务。
2. 原子 rename、父目录 sync、身份的独立 durable commit 由 caller 约定承担；当前函数未实现这些步骤。失败可以留下不具授权的 staged bytes。
3. 双次 owner 读取仍是原 fixed-now direct-owner 语义，不是跨存储原子 fence，也不是 installed slot 证明。
4. 行/来源限制和 32 MiB 编码限制同时成立；不能断言所有 65,536 行的合法输入都一定可编码进该字节上限。
5. extend/write 失败关闭已有 state。load 在坏文件身份等早期错误时没有创建新 state；没有声称这类早期错误必然关闭原本无关的 fresh parent。F1 域不匹配另有明确 parent 关闭。
6. 保留的 snapshot 是历史数值；它不授权继续用已撤回来源或发布/采用模型。

## 5. 新测试的静态覆盖

[shared_ridge_fixed_anchor.rs](candidate_source/codex-rs/hepta-agentd/tests/support/shared_ridge_fixed_anchor.rs) 新增 7 个真实 owner integration。下表是**已审源码的覆盖意图**，不是 PASS 表。

| 用例 | 实际路径及边界 |
|---|---|
| cumulative_unique_rows_match_whole_batch_under_original_anchor | 分批/全量/重复追加完全相等；g1/g2 分开；纯数值拟合头及 exact normal residual 相等；artifact registry 不变。 |
| checkpoint_reopens_real_owners_and_restores_exact_members_and_moments | 丢弃 state/parent，关闭重开实际 Memory、Ledger/witness、artifact owners，从原文件恢复同样矩和成员。 |
| changed_checkpoint_identity_or_rehashed_numeric_claim_is_rejected | 身份错误拒绝；修改尾部并改 expected digest 后仍被实际重建拒绝。 |
| correction_of_only_new_source_closes_state_while_g2_parent_remains_current | 第三条新来源的真实 Ledger correction 令 pending state 失效，原两行 g2 仍可 current。 |
| original_parent_withdrawal_blocks_checkpoint_append_and_restore | 原 Memory grant 撤回后拒绝写/追加/恢复，保留历史 ACK；不是所有 owner 的独立新增撤回测试。 |
| conflicting_existing_member_cannot_replace_cumulative_state | 同成员改 feature 拒绝，旧 state 关闭。 |
| fresh_equal_parent_in_other_real_ledger_cannot_migrate_pending_state | 两个真实 Ledger、相同完整事实/数值、不同来源域；拒绝迁域并关闭被消费 state/parent。 |

第一项显式调用两次已有 fit_cell_head_ridge_v1，比较原 g1 固定 anchor 的纯数值结果。这不经过生产拟合/发布入口，不产生 g3；不能把该测试描述成完全没有 fitter 调用。

checkpoint 用例是**同一测试进程内**关闭重开真实 owners，并保留原文件与必要 fixture 元数据，不是新增 A/B 两子进程恢复。Fixture::recover_writer 内部重建 activated test trust，不能称其完全没有 fixture 签名。F1 的第二 Ledger 同样明确重建测试签名事实。

[shared_ridge_fixed_anchor_codec_tests.rs](candidate_source/codex-rs/hepta-agentd/src/shared_ridge_fixed_anchor_codec_tests.rs) 另有 2 个纯格式/数值单元用例：2,048 行产生 >u64 的真实 Gram 和负 RHS，检验 16 字节文件往返；短恶意超大 count 与非空 staging 拒绝。numeric-only state 不经过实际 owner admission，源码已明确标示。代表性测试不等于全输入形式验证。

实际发现数、执行数、失败/重试、ignored helper、编译与平台资格须用后续原始 gate logs。本审阅没有生成这些运行结果。

## 6. 未开放的能力与交付边界

完整补丁只有 state/codec/tests 和既有模块接入/导出；没有更改原 fit_ridge、validate_initial_parent、load_ridge、Cell update owner、Selection、FinalUse 或 Memory grant 语义。

- FixedAnchorRidgeStateV1 与原 PreparedSharedRidgeInputV1 是不同类型，没有新生产 g3 fitter adapter。
- 未实现安装 owner、current slot CAS、采用、generation 推进、自动 unlearning 或多代回滚。
- 撤回后拒绝不是消除已训练 g2 中的来源影响，也不能使旧 grant 复活。
- 数值累积和持久恢复不证明能力提升、并发收益、训练时间优势或 foundation model。
- 合法 g2→g3 仍需明确的新来源权限、实际 installed base、固定 objective 与部署父分离，不能借 pending checkpoint 代替。

实施者原协议见 [PROTOCOL_AND_G3_CONTRACT_DIFF_20261221.md](protocol/PROTOCOL_AND_G3_CONTRACT_DIFF_20261221.md)。它最初写 6 项 integration，后附 scope addendum 因 F1 新增到 7 项；二者原字与时间顺序均保留。

SOURCE_READ_MANIFEST.json 区分完整文件、export hunk 和部分函数。PREFREEZE_READS.json、FROZEN_TOOL_READS.json 保留实际工具结果、非原子跨文件读取声明及文件版本。candidate_source/、context_source/ 为所读字节副本，history/ 保留修正前版本。

materialize_review.py 只恢复已读文本并比较 SHA256/长度与冻结 manifest；不调用 Rust、模型或 fitter。PASS_BYTE_MATERIALIZATION 只表示工件字节一致，不能当作 9B 功能 PASS。

