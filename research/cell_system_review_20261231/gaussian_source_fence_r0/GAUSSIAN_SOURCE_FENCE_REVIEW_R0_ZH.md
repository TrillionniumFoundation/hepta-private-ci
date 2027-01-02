# Gaussian 专用持久 source fence：R0 源码交付

## 结论与边界

本片在原 `CellOwnerJournalV1` / `CellPartitionOwnerV1` 中增加一种 Gaussian source fence。它沿原独占 File、CJ03 帧链、独立 AnchorWitnessStore、容量预留和冷回放，不建立 sidecar owner、另一份 state map 或另一个 writer。

这是**源码与静态保管交付**：12 个完整候选、6 个完整父像、6 个新增路径；7 项测试已写但未执行。Rust fmt / Clippy / compile / test、模型与 native 调用、进程派发、ref 更新均为 0。V8 已实际把全部 18 个 diff hunk 独立应用到原父文本，逐字恢复 12 候选；12 源已创建 Git blob 并完整读回相同。这不是 Rust parser、类型检查或测试资格。

本片只持久冻结 source。它没有计算先验迁移、安装新模型、产生目标 Migration origin/genesis、派发 worker、改变 routing/selection 或授予 effect 权利。返回 receipt 的 authority 仍为 DENY_ALL。未来目标采用必须验证完整 proposal、当前原 owner、独立目标格式及它自己的授权边界。

## 固定来源

- 仓库：`TrillionniumFoundation/hepta-private-ci`。
- 唯一实现基底：`63760bf8ee7ed802cf9b81ad2df54ad2224025ac`。
- Neuron `src` 整树：`f06b4348307e2058af0d28b534f1386ec05716a8`。
- 后续只读观察 `704c96a9a3cb996efa8776b4dab13443f3debfc9` 的同一 `src` 树仍完全相同；BUILD/Cargo 两件也相同。此检查没有把候选重基到后来提交。
- 当前树的原 tags：普通 0/1/2/3/4、独立 genesis 路径、parent fence 6、Gaussian admission 7 / return 8 / failure 9；新片分配 tag 10，独立 8 字节域 `HPTAGS01`。已读实际 decoder 与 apply_frame，不用搜索无结果当证明。
- 原 source-pair 尚未进入此固定生产树。本片不依赖其未合并父，也不更改它的 RETURN-only、同模型、cursor+1 observation predecessor 语义。

主要实际源依据：

| 文件 | 原 Git blob | 本片所依赖的合同 |
|---|---|---|
| cell_fence.rs | 17d9b604f0306b4b4fdc1c9287300f634e4eabe4 | 现有 parent 观察是数据，不是持续能力 |
| cell_owner_fence.rs | ab70a142eaba8a42a5a2fa9d0ca86a33d515ddee | 普通 check_parent_fence 使用普通 lookup，不能用于 Gaussian |
| cell_journal_fence.rs | ae0984310402abf90ac3d10ac1e5ab8c218ade37 | 原 file/witness ACK、精确重试和恢复边界 |
| cell_journal_genesis.rs | accca6f6e2add8628b596ddaa3c2ae194e339c4f | 旧 genesis 硬要求 2..64 targets，保持原样 |
| cell_split.rs | 8bb63c98841c35f1c387c7a96cfca5c1280f87bc | 只做无权状态投影，不能冒充 migration writer |
| cell_owner_gaussian.rs | 85ccafc551047f56919eb193799d371124e8a485 | 独立 Gaussian receipt、pending 与实际 checkpoint |
| cell_gaussian_checkpoint.rs | c0b28161d80def0751bf00a544fa54c5437fe4e5 | 完整 19512 字节 checkpoint；sequence=cursor+1 仍只适用于原观察 |
| cell_journal.rs | 44a20166d97b5fca253a2911607b57e8a0aead20 | 同一 persist、recover、apply_frame、共享容量/poison |
| cell_owner_gaussian_failure.rs | b12d87f5858dc90e3f383d9a25d02492820f0f19 | 失败结算增加 revision、保留 checkpoint；原 fence gate |
| cell_gaussian_journal_codec.rs | ea9997931665cbc6cad338caa8bcc846f6678b88 | 原 7/8 canonical intent/return 不变 |
| cell_gaussian_failure_codec.rs | 57f5851bbdc5dd33d0e7b213335532e5ced50664 | 原 tag 9 不变 |

完整原文件可从固定 commit 的 `codex-rs/hepta-neuron/src/` 读取；所有修改父全文均嵌入 capsule。读过的根 AGENTS 为 `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`；固定 `codex-rs/AGENTS.md` 为 404，crate/src 目录没有更近 AGENTS。

## 共享接口与原 owner 再核

新导出仅三种 DTO：

1. `CellGaussianSourceFenceBindingV1`：journal header、原 observed shared anchor、definition、source frontier、writer epoch、owner revision、完整 checkpoint digest。
2. `CellGaussianSourceFenceRequestV1`：scope、原 source operation / semantic digest、稳定 migration operation、完整 expected source binding、proposal digest。
3. `CellGaussianSourceFenceReceiptV1`：原 request 与原 fence frame anchor，DENY_ALL。

同一原 journal 上新增三个方法：

| 方法 | 行为 |
|---|---|
| gaussian_source_fence_binding | 只读未冻结 source。经原 Gaussian receipt 域查原 operation；要求 Committed、其 checkpoint_after 等于当前完整 checkpoint、无任何 pending、实际 definition 相等；最后再核原 witness |
| fence_gaussian_source | 对所有 claim 做当前再核；首次使用当前完整 head，按原 persist 写一条记录；成功必须经过 file sync_all、witness CAS、安装 fence、最终 witness/readback |
| gaussian_source_fence_receipt | 只读原 retained fence，并再次检查原 Gaussian source/current witness；它不自动恢复或写入 |

source operation 和 semantic digest 只是查询键。调用者提供的 receipt / snapshot / hash 不会直接安装成 owner 事实；实际 receipt 从同一原 Partition 的私有 `gaussian_receipts` 获取。普通 `lookup` 从未调用。

source binding 中 checkpoint digest 覆盖旧完整模型、帧、numeric sequence、clock、输入与前驱血缘；definition digest 覆盖原定义和 worker 绑定。本片没有另造 model/generation setter。revision 单独匹配当前 owner event revision：Expired、Cancelled、failure 后它可增加而 checkpoint/cursor 不变；没有把 revision 当 cursor+1。

proposal digest 在这里是原 host 提供的不可变计划承诺，**不是已证明有效的目标状态或签名**。持有原 `&mut CellOwnerJournalV1` 的既有 host 仍须履行原目录、scope、权限与选择信任合同。这个 public DTO 不授予跨一次调用的持续授权。未来 target/genesis 必须完整检查该计划和实际迁移材料，不能凭本 receipt 自动恢复或激活。

## 一个互斥 fence 状态，原写入口保持防线

原 `Partition.fence` 从单一 RetainedParentFence 改为私有 `RetainedSourceFenceV1::{Parent, Gaussian}`，仍只有一个 Option。没有两套可同时成立的标志，也没有额外 owner。

- 原 normal/failed Gaussian install 中的 `p.fence.is_some()` 完全保留。
- 原 install_genesis 的 `partition.fence.is_some()` 完全保留。
- `require_writable` 现在直接拒绝任何 variant；所有普通 admission/commit/queue-age/reset 与 Gaussian admission/return/failure 的原检查继续汇合于它。
- 原 parent accessor 精确匹配 Parent，Gaussian accessor 精确匹配 Gaussian。
- 原 parent API 返回 None 只表示没有该 parent-domain receipt；它不能用作通用“可写”的证明。通用 gate 仍是 require_writable。
- tag 6 的编码、普通 lookup、旧 genesis/split、原 tags 7/8/9 都没有改字节。
- source fence 安装只赋原 partition 的 fence 字段，不改 checkpoint、model、generation、clock、numeric cursor、revision、任何原 receipt 或 pending reservation。

各 mutation/replay 的实际读源及精确父像保存在 capsule 与来源索引。新 Tag 10 由原 `apply_frame` 路由到 journal 私有兄弟 codec；其 Reader 明确来自 `crate::cell_journal_codec`。没有使用不存在的 crate 根 `cell_gaussian_journal_codec` 模块路径。

## 持久格式与线性化

payload = tag(1) + partition index(8) + domain(8) + 两个 length-prefixed ID + 八个 Digest32 + 三个 u64；固定 313 字节，每个 ID ≤1024 字节，合计最多 2361 字节。所有整数沿原 codec big-endian，不修改 CJ03 header 或普通记录。

encode 前检查有界 ID、必要非零身份、正 writer epoch/revision/observed sequence。decode 必须 consume 完全部字段，并检查：

- scope digest 对原 spec；
- header digest 对正在回放的真实 header；
- 原 observed anchor 恰等于完整共享链的 previous；
- encode(decode(payload)) 逐字相等；
- 同一个原 owner checker 校验真实当前 source 和原 Gaussian Committed receipt；
- observed sequence+1 恰为本 frame sequence。

原 `persist` 顺序仍是 file 完整写入 → sync_all → 独立 witness compare_and_swap → 更新 head/length；任何不确定返回 CommitUncertain 并保留原失败事实。追加后安装若意外失败，同样 poison 原 journal。成功最终读回仍必须 witness==真实 head。

容量沿原 `check_reserved_capacity`：source fence 占一条帧，且保留所有其他 partition pending 的原 terminal 预留。相同 source 上普通或 Gaussian pending 都拒绝；别的 partition 可以继续工作。

## 精确重试与恢复

首次 request 必须绑定当时当前 shared head。成功后保留该原 request 和 fence frame anchor。精确重试不重编码追加、不改 proposal、不重新派发；完整 request 必须逐字段相同，原 checkpoint/frontier/epoch/revision 仍必须匹配，实际独立 witness 必须等于当前 shared head。

其他 partition 后续写入可推进 shared head；重试仍使用**已持久原 request 的历史 source anchor**。它不会用当前 head 替换旧 anchor。scope 相同但任一 request 字段不同都会冲突。

恢复继续使用原 File 和 witness：

- 完整帧已写而 ACK 丢失：原 recover 完整验证并保留/确认该帧，随后仅回原 receipt。
- 未被 witness 确认的半帧：原 recover 在确认全部已见证历史存在后才截断未完成 tail；可能恢复为尚未 fenced。这里没有把“不存在”当自动 retry 或自动 migration 许可。
- 已被 witness 确认的帧缺失/截断：拒绝，保留原件。
- 重算链摘要但伪造 header/previous/revision/checkpoint：新 codec 与同 owner checker 仍拒绝。

## 新写的七项测试，实际执行数 0

使用原 `Fixture` 的真实 regular File 与 FileAnchorWitnessStore；数值材料只是原 model/seed/t1 fixture。t1 继续用原 helper 显式重绑 nonce，数值字节不变；不声称调用了 worker。

1. `gaussian_fence_cold_retry_preserves_full_source_and_blocks_mutation`：完整 snapshot 不变；热/冷精确重试；变更计划拒绝；普通 receipt 域不混用；新 admission/reset 拒绝；真实独立 witness 推进后拒绝旧观察。
2. `gaussian_fence_rechecks_every_expected_source_claim_before_append`：十种 header/anchor/definition/frontier/epoch/revision/checkpoint/semantic/proposal 变化逐项拒绝，原 file/snapshot 不变；普通 Sparse domain 不可进入。
3. `gaussian_fence_pending_and_noncommitted_receipts_cannot_replace_current_source`：pending 拒绝；Expired/Cancelled ACK 不能充当 committed source；原 committed checkpoint 与较新 owner revision 可分别正确绑定，冷开保持。
4. `gaussian_fence_shared_reservation_and_other_partition_progress_remain_original`：别的 partition pending 预留不能被 fence 吞掉；原共享容量满则拒绝；其他 partition 完成后原 fence 精确重试不追加。
5. `gaussian_fence_complete_lost_ack_recovers_without_another_record`：witness 更新前或更新后故障都保留同完整帧，recover/cold reopen 不重写。
6. `gaussian_fence_torn_tail_recovery_distinguishes_acknowledged_history`：未 ACK 半帧可以由原 owner 恢复；已 ACK 缺失拒绝并保留 file/witness。
7. `gaussian_fence_replay_validates_original_source_even_with_a_recomputed_chain`：独立文件中重新计算正确链摘要的四种 source 伪造仍拒绝，冷开不改 file/witness。

这些是已写回归，尚无 PASS。下一资格必须先对最终格式化源码单独冻结，按仓库 just fmt、scoped just fix 与 just test 执行；从实际 test listing 核七项及原 Gaussian/parent fence 相关回归，保留完整结果。此交付没有创建或批准一个执行 envelope。

## 构建与后继组合边界

不改 Cargo.toml/Cargo.lock、BUILD.bazel 或任何 HIA/native artifact。原 BUILD 的 Gaussian fixtures compile_data 已包含所用三个输入；`defs.bzl` `6481052eb6805739b016b70b5ec22064ed86f5a0` 的 lib_srcs 默认 glob 为 `src/**/*.rs`，包含新源，不需要新增依赖或扩大可见性。

四新生产模块各 78–126 行。新增测试分成两件。超过 500 行的现有 owner/journal/lib/父 tests 只增加局部注册/分派/公共 gate，未复制或扩展其主体机制。源片仍需真正 Rust 类型检查和 lint。

与未合并 source-pair 共享的 journal/lib/测试父文件，后继必须做逐字三方合并；不能以同一个 baseline 分别测试就声称组合通过。本片当前没有目标 Migration origin。其同 cursor/换 model 的前驱关系不得塞进 observation-only RETURN predecessor，旧序列/clock 约束也未放宽。
