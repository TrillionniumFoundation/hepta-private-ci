# Guarded recovery：源码与证据边界

审阅基线 `f9badfbb39878ba16c9364b96363da2fe2774092`；本分支冻结于 `01d04b0a2e17b63d02768991135b8566b8dc85ad`，tree `5961cc7b5a42685487ced9d17838183e2610e91a`。12 个相关文件的 SHA-256、行数和符号位置见 `GUARD_BOUNDARY_SOURCE_EVIDENCE.json`。本作者没有运行 Rust 编译或测试；主线 v5 的实际源与原生收据须另附。

## 实现及原子性范围

Memory 新增 `open_with_recovery_guarded`。候选 generation 的实际文件名确定后，外部 provider 才收到确切 `FinalUseBinding`。subject/destination 标识 owner 与恢复操作；三个域分离、长度分帧的 digest 绑定 lease grant/epochs/expiry/fence、canonical root/owner/schema，以及 profile/state digest/真实 candidate 路径。代码不猜测 candidate nonce，也不生成产品签名密钥。[源码：`cognitive_store_publication.rs`]

`claim_final_use` 先持久消耗 nonce，随后真实 `FinalUseAuthority::with_verified_effect` 覆盖最后一次 verifier/lease expiry 检查、实际 pointer rename 和目录 fsync。临时 pointer 的写入/fsync 在 effect guard 外完成。拒绝直接返回，不重试旧入口。Agentd 的新增强入口通过既有 `AgentdFinalUseGrantProvider` 薄适配，实际调用该 Memory 强入口。[源码：`cognitive_store_publication.rs`、`production_writer_recovery.rs`]

同一 authority owner 的 effect 入场与 revoke 提交共用状态锁：入场重新检查 grant 并增加 active counter；`update_revocations` 发现 active effect 返回 `DispatchInProgress`。撤销若先提交则入场拒绝，effect 若先入场则 revoke 不能中途提交。claim 和入场之间还有一次 live check。callback 返回错误会释放 guard，但不退 nonce。[源码：`hepta-contracts/src/final_use.rs`]

这不锁住独立 verifier 的其他数据库、AtomicBool 或远程状态，也不冻结时钟。保证是入场时检查与同 owner 撤销的排序；不是 fsync 必在 expiry 前完成，也不是即时全网撤销。

## 同目录与跨目录

`Store::open_inner` 打开私有 `authority.lock`，执行真实 `File::try_lock()`，锁文件保存在 `Store::_lock` 并随 Inner/token/guard 存活。私有文件检查拒绝 symlink、非 regular file、多个 hard links、错误 owner 或组/其他用户权限。因此，同目录另一个实例或进程被 `StateLocked` 拒绝；不是只依赖同 Arc mutex。[源码：`final_use_store.rs`]

已有 `replay_state_survives_owner_restart_and_prevents_concurrent_owners` 与 `killed_owner_releases_lock_but_keeps_claim` 覆盖同目录并发 owner、跨进程持锁和进程死亡后的 nonce 保留；此次只读其源码，未重新运行。[源码：`final_use_tests.rs`]

**不同目录副本有不同 lock inode 和 active counter。** 外部 frontier CAS 是反回滚/持久化一致性边界，不是跨目录 effect mutex。host 必须把一个逻辑 owner 固定到唯一受保护 state 根，并统一 revoke 入口。绕过 API 替换 lock 文件或复制整个 authority 根，不在此文件锁保证内。

## 发布失败与 cleanup

`PreparedActiveDatabase::Drop` 只删临时 pointer 名，不删 candidate。实际 rename 成功后 fsync 报错，恢复错误路径先关 pool，再读取 active pointer：读到该 candidate，或无法确定 pointer，均返回 `Indeterminate` 并保留 candidate；只有明确读到另一 active generation 才清理 inactive candidate。[源码：`cognitive_store_publication.rs`、`cognitive_store_recovery.rs::reconcile_failed_recovery_candidate`]

继续审阅发现并修复：旧代码把唯一 recovery-root guard 按值捕获进 candidate async block，Err 提前返回会在外层 reconciliation 前 drop guard。现在 async 前建立外层 Arc，成功结果只 clone；外层引用跨整个 reconciliation 保留。没有据此声称旧合作式 fresh-candidate API 已复现删除 active 数据库；原有 active/readback 保留分支仍有效。此次关闭的是 cleanup 期间第二 recovery owner 可进入的生命周期缺口。

## 仍需真实生产接入的门槛

- `ProductionAuthorityVerifier` 的产品源码只有 trait、closure blanket impl 与注入点；具名实现是 tests/资格示例。尚未证明连接真实签名 lease/token 来源及撤销源的产品 verifier。[源码：`production_writer.rs`；完整 Git tree 检索]
- lease 材料虽已签入 recovery binding，但 lease 没有 final-use owner identity/revocation-key 字段；provider 的 grant_id 仍由 host 决定。必须定义 parent lease 撤销对应哪些 FinalUse grant ids/epoch，并让 issuer、owner 与外部 verifier 遵守同一撤销协议。把两个对象放进 bundle 不能证明撤销一致。
- host 必须经同 owner 阻止相关新 effect，保留并重试 `DispatchInProgress`，不能先改独立 verifier 状态再丢弃 busy。现 signed-feed refresh API 会传播 busy；没有自动重试任务。[源码：`final_use_control.rs::refresh_authority_from_feed`]
- 需要实际保护时钟、external frontier、认证且有新鲜度约束的 feed、唯一 state 根。`revocation_head` 只读本地 head。

旧 Memory `open_with_recovery`、Agentd `open`/`open_with_recovery` 明确保留 verifier-only 兼容语义。`ProductionDurableWriter::open_with_live_verifier` 仍接受普通 CognitiveStore，没有品牌类型强制 guarded recovery。`FinalUseAuthority::open_state_dir`/`with_clock` 仍提供没有 external frontier 的兼容构造器。此次没有自动升级所有产品入口；强入口无 fallback 与实际 host 已启用强入口，是两个不同结论。

## 验证记录

6 个新增 Memory 测试均为资格 fixture，固定测试 key 不代表生产信任：

| 测试 | 区分的行为 |
|---|---|
| verifier_only_recovery_does_not_claim_a_publication_fence | 实际 rename 前暂停；旧入口允许 revoke 先提交的负控。 |
| guarded_recovery_fences_revocation_through_actual_pointer_rename | 同一暂停点，revoke 必须 busy；发布后重试成功。 |
| revoked_or_mismatched_publication_grant_never_changes_pointer | 已 revoke/错 binding 拒绝且不改变旧 pointer。 |
| recovery_publication_nonce_is_not_reused_for_another_candidate | 新 candidate 不能重用已消耗 nonce。 |
| guarded_post_rename_sync_failure_retains_active_candidate_and_claim | 实际 rename 后、fsync 返回点注入 I/O 错误；完整 Err 路径保留 active SQLite/anchor/nonce，清理 inactive retry，释放 effect guard。不是物理断电实验。 |
| recovery_error_keeps_exclusive_store_owner_through_reconciliation | 在真实 reconciliation 入口暂停；另一线程实际 try_lock 必须被拒绝，旧 move capture 会使此控制失败。 |

Agentd 既有集成用例迁到强入口，增加 issuer 拒绝且不可 fallback 的检查。其运行资格独立于 Memory 包。

本作者已执行全部提交范围 `git diff --check`、49 条 inventory 一致性，以及 8 条变更 boundary 的 caller source proof：完整 Git tree 的完备标识符预筛与工作区修改覆盖 25 个候选文件，再调用仓库原词法 scanner。见 `GUARDED_RECOVERY_CALLERS.json`；不是全 49-boundary gate 或原生运行收据。未运行 Rust build/tests/rustfmt。

`NEGATIVE_CONTROL_RESTORE_EARLY_DROP.patch` 只还原 guard 的 move capture，保留测试与 hook；已 `git apply --check`，未应用、未运行。它应使 reconciliation owner 测试失败；这是预期，不是已观测结果。

提交顺序：`f550f9b51919c87ce5cd193fecf02a28c12ef562` → `aada6893f8d919ff76568ef40abbd7a946a6c73c` → `f415539c1a95f3d6f2f6a0b0e4dd414bebb5047a` → `ec5cb0c4f10bfbe21dda13cae4a5214a02761345` → `01d04b0a2e17b63d02768991135b8566b8dc85ad`。第三提交只给既有资格 helper 的两个函数加显式 cfg(test)，没有扩宽 caller 许可。
