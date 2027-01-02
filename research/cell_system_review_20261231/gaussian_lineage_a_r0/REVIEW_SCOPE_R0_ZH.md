# Gaussian lineage A：源码交付与限定静审

## 交付范围

这是完整 target-genesis 合同的 A 块：9 个候选文件、5 个完整父像、4 个新增模块/测试文件，6 个 authored 回归，未执行 Rust/fmt/Clippy/test/native/adopt/dispatch。B 单目标 genesis、C origin-aware source/fence、正向 prior worker/selection issuer 均仍开放。不能把 A 描述成 target cold-reopen 已经闭合。

合同 R0 af7a031c4197c6ab146598d79967bc6fad6a32b6 与 R1 时钟/私有状态补充 20ae4d0b0192f7463697e4d54d178b388b68802a 均已实际 Git 全文读回。原 fence12 / source-pair R1 / typed7 不被改写，A 对它们的五个最终父像作独立叠加。

## 原路径中的实际修改

1. cell_owner.rs 的原 Partition 增加私有 gaussian_lineage。初始为 None；原 invalidation reset 清空 checkpoint 时一并清空 lineage；已 fenced 的 reset 仍先拒绝。没有新 owner 或外部 Map。
2. cell_owner_gaussian.rs 在原 admission 检查中核现有 lineage；原 return 的 pre-append check 和 replay/install 共用 checked_return。全部 checked_add/prefix/身份检查均在 checkpoint、lineage、revision、receipt、pending 发生任何改变前完成。
3. private lineage 从真实 Seed Committed 建立 root/E=0，Observe 仅增加 cursor，E 不变；expired/cancelled 的完整返回保留原 lineage。failure 模块未改，原失败结算不替换 checkpoint/lineage。
4. cell_journal_gaussian_source.rs 的原完整 suffix replay 同时 Eq 比较完整 private lineage，而不是只比较公开 checkpoint。原 RETURN tag、同 model、前驱 cursor+1 与 final witness/cursor 恢复逻辑仍在；没有把 Migration 塞进旧 source-pair。
5. 新 HPTAGM01 的私有 shape helper 绑定原完整 source checkpoint、old/new model、request/reply、proposal、目标 body 和恰好下一 generation；保留原 scope/objective/cursor/history/clock。它不安装状态，不认证算术或时钟，不生成采用许可。
6. 原 HPTAGC01 decode_retained 的整个函数逐字不变；Migrate retained decoder 单列，并要求全件 canonical 重建相同。

private after_migration 只产生内存中的派生 lineage 值，未接任何 genesis writer；新 E 由原值 checked_add(1)，检查 5E<=12+3cursor。它不是多次 prior native 的许可。root/source/当前 checkpoint 与 Returned/Migrated origin 都属于完整 Eq。公开 DTO 没有转换成 owner permit 的入口。

## 时钟边界

固定原 HostClock trait 只有 now_micros()，原 host port 使用原 Arc，文档要求一致 epoch；没有可认证的 reboot/cross-host domain getter。原源码身份已列入 R1 补充。

A 只保管原 clock 字节。B/C 的实际正向 cold-adopt issuer 仍须验证同一已绑定时钟域；相同 u64、writer_epoch 或 caller 提供的 domain 字符串均不足。不能把结构性 File reopen 测试解释成 host reboot 后恢复权限。

## 6 个未执行的 authored 测试

- edits_are_derived_and_failed_next_prefix_keeps_original_lineage
- rollback_is_another_origin_and_same_checkpoint_does_not_reset_edits
- derived_migration_checks_overflow_without_mutating_retained_state
- original_seed_and_observe_replay_the_complete_private_lineage
- expired_return_changes_revision_without_replacing_lineage_or_cursor
- migration_shape_has_distinct_origin_and_legacy_decoder_stays_strict

前 3 项是私有状态机测试；后 3 项复用原 File/witness 和原 captured frames。最后一个是明确 shape-only reply，绝不声称真实 prior arithmetic 或 native provenance。全部使用 pretty_assertions::assert_eq；新 tests 没有 unwrap/expect/allow。

## 实际执行的轻量静态核对

仅运行一个标准库文本/hash/patch checker，未 import 候选、未运行 Rust 或任何模型：

- 9 候选和 5 父像逐项长度/SHA/Git preimage；
- 独立临时目录 git apply --check 0、git apply 0，两命令 stdout/stderr 空；
- patch 重建后的 9 文件逐字等于 capsule，没有额外文件；
- 原 HPTAGC01 decoder 全函数字节不变；
- 源中 pre-append/pre-publication 双 checked_return，以及 live-vs-replay 私有完整比较存在；
- 6 个测试注册/名称和 no unwrap/expect/allow 检查。

这是文本级审查，不是 Rust parser、借用检查、Clippy 或运行资格。未运行 fmt 是根给定 source-only 范围，不继承旧 19/49 或原 native 的成绩。

## 后继风险与小块接口

A 尚未连接 migrated lineage 的 durable installation，因此包含供 B 使用的私有函数。后续完整组合需要 scoped fmt/Clippy，包括可能的暂未使用项检查；本次不宣称零 warnings。

B 必须在原 single-target first genesis frame 中同时安装已验证 checkpoint 与 private lineage，并完整验证当前原 source fence、original issuer 和时钟域。C 必须新增独立 Migrated source origin 的回放/读者/fence，而非放宽旧 RETURN。任何尚未完成的 part 都不得被测试夹具冒充已上线。
