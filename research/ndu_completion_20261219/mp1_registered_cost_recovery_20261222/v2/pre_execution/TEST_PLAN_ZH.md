# SOURCE ONLY 测试计划

固定研究源c889e6e589ab25d141fd4c576f531226dda140ab；两个patch按A→B应用后对应candidate最终文件。新增11个Rust #[test]，既有MP1 owner 3个、protocol 3个保留；无运行结果声明。

## Owner：8个新增测试

1. unknown_is_idempotent_and_only_matching_acknowledgement_settles：unknown重复不收费；错误版本ack/重复choose不改state；确认后仅注册费用分类改变；重复ack拒绝。
2. paid_stop_recovery_keeps_unknown_then_seals_without_refund：Clean Emit全额pending/unknown；新owner精确恢复；零输出拒绝；真实API ack后Sealed恢复与禁止继续choose；余额不退款。
3. pin_binds_same_version_phase_and_configuration：同version但pending/Ready不同的旧pin拒绝；有效但不同q Config拒绝。
4. invalid_checkpoint_fields_fail_even_with_matching_checksum：7个独立字段损坏，重新计算内部checksum仍被结构门拒绝；完整owner相等。
5. unacknowledged_and_unselected_latents_cannot_change_on_recovery：4模态分别改动；首个pending的选中模态也尚无ack，不能在checkpoint先改。
6. committed_recovery_requires_exact_prefix_and_last_pending_modality：提前Emit拒绝；错最后pending模态拒绝；正确恢复后按原计划到Emit，余额恰0。
7. restore_cannot_replace_live_owner_or_refund_by_repetition：旧checkpoint不能覆盖已choose owner；恢复后的pending不可再次restore退款。
8. unknown_requires_pending_and_cannot_be_restored_into_ready：Ready上UNKNOWN拒绝；伪造Ready+uncertain即使自洽checksum也拒绝。

## 原TSV入口：3个新增测试

1. COSTS/UNKNOWN重复、24字段checkpoint到23字段RESTORE、恢复全owner相同、pending重复choose拒绝、后续REFINED结算。
2. 实际Cursor/run在unknown EOF返回UnexpectedEof；新run恢复同一个paid STOP，原EMITTED后成功结束；pending与最终成本均核。
3. 非法certainty、EMIT作为pending modality、坏digest、错外部pin version、stale查询、缺字段全部失败且owner不变。

这些是状态机和wire集成测试，没有假provider实现、没有mock物理概率，也没有模型forward。摘要fixture沿用MP1原职责；测试通过不能推为真实输出/四模态/生产权限通过。

## 根后续验证

V2已经实际rustfmt及--check，不把格式通过称编译或测试通过。仍必须先由根发布精确格式化源码，再在完整隔离工作树运行仓库规定的just test -p codex-hepta-ndu；禁止改成cargo test或只编译一个带替代Digest32的孤立文件。

根justfile实际将cwd设为codex-rs，继承NEXTEST_PROFILE=local、RUST_MIN_STACK=8388608，并经scripts/just-shell.py→scripts/run-nextest.py运行cargo nextest run --no-fail-fast。无图过滤且包名匹配时使用cargo metadata --no-deps结果；完整源码、原依赖与全部所选targets/features仍由Cargo编译。该crate含lib、五个bin与三个integration target，新增MP1用例在ndu-modality-portfolio binary；不得将只跑17个MP1用例说成已跑完整crate。
local继承default的retries=1及30s×2 slow-timeout；一次just命令允许该原配置内部重试，所有尝试均应保留。不改配置、不以人工重跑冲淡失败。doctest=false，nextest也不是doc-test运行器。

ROG当前已确认Rust/Cargo 1.96.0、rustfmt 1.9.0和just 1.58.0；在已检查PATH与三处常用路径未找到cargo-nextest。尚未创建完整测试checkout，完整依赖缓存可用性没有经Cargo解析/编译验证。执行请求因此是明确待前置满足的draft，不能现在提交。缺项详见EXECUTION_PREPARATION_ZH.md。

测试应记录真实工具退出和完整失败；不放宽旧profile、费用、完成mask、zero placeholder、未知状态或来源检查。无需模型/云/HIA operation。不要把本测试耗时解释为推理性能。
