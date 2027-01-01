# Rollout recovery parent-directory barrier：独立源码窄审

## 结论与身份

对候选包 a22a02c9669b47fd75a0822fe62ef17ad2322791 完成只读窄审，当前未发现需要阻断这项最小修复的确定源码缺陷。此结论不等于编译、测试或断电恢复通过。

原包 654340 字节，SHA256 01028f3846012fba7f99827390b840828cc0f86a50937f2d3163fa974f338315；36 个成员逐字节数与 SHA256 全部核对一致。另从 Git 独立完整读取两份 before blob（e39734c1c12af83855961d1fabb1a468ddafbf7d、29d0390750cf3103980144b66298b4001c692c5c），与包内 before 原字分别完全相同。固定基线为 f570b48a00c441b2c7f38abd0288865d5221d038，tree 858bcbe1fa3b02e4f7ccaad185b851dbeec12a83。独立按 unified patch 逐 hunk 重构三个 final 文件，全部与包内原字完全一致：rollout_migration.rs 加 3 行，publish.rs 加 6 行，新 recovery_sync_tests.rs 加 246 行，共 255 additions、0 deletions。

审阅没有执行 Rust、AST、H、provider、测试或迁移；没有修改生产源码、工作树或普通 Git ref。以下是源码可达性及测试辨识力结论。

## 1. 缺口和新增屏障确实处于同一真实调用链

public LocalThreadStore::migrate_rollouts 经 migrate_rollouts_with_progress_inner 扫描路径，Apply 时先取得既有 maintenance lock。每条 rollout 的调用链区分：

1. 首次迁移：migrate_rollout_path → migrate_one_rollout。原代码先完成 durable staged 文件、SQLite 投影及完整 checkpoint 核对，再 rename 到原 rollout_path；随后调用 sync_parent_directory(rollout_path)，最后 finish_published_migration。
2. 已发表且有 pending journal 的恢复：migrate_rollout_path 在 Paginated + Apply + journal exists 分支持有既有 live_writer guard，进入 recover_published_migration；后者取得既有 writer coordinator guard，恢复投影、清理 staging，再完成发布。

新增生产语句在 final rollout_migration.rs 第 991 行：
    sync_parent_directory(rollout_path).await?;
它位于 projection_path 重建及所有原临时清理之后、finish_published_migration 之前。finish_published_migration 先更新 metadata/name，然后删除 journal，最后同步 journal 的父目录。原恢复路径缺少的正是前一条 rollout 父目录屏障；同步另一个 journal 父目录不能由本代码视为已经完成同一个屏障。

初次 publish 的目录屏障失败时，cleanup_failed_unpublished_migration 读取到已可见的 Paginated header，会立即返回而保留 journal 和已完成投影，因此测试所构造的恢复入口不是凭手工 pending 文件假定出来的。恢复新增 await 返回错误时，原 caller 把它分类为 InterruptedMigrationRecoveryFailed，尚未进入删除 journal。新增代码没有替换这条错误分类，也没有重新选择其他文件。

取消边界同样只作有限说明：新增 await 尚未成功推进到 finish 时，代码没有执行后续 journal 删除。spawn_blocking 中的 OS 同步是否已经发生，不由取消本身推断；后继恢复仍可再次走相同屏障。finish 已经删除 journal 后的既有尾部失败语义没有被本修复扩大成事务、进程树停止或完整掉电证明。

## 2. 压缩和投影两支均接到原 rollout 路径

recover_published_migration 对 .jsonl.zst 先产生 decompressed temporary，使用其长度和内容重建 SQLite 投影。新增屏障调用的是原 rollout_path，而不是 projection_path / decompressed_path；清掉临时文件后依然同步实际已 rename 的 .jsonl.zst 所在目录。

projection_state 存在且 next_byte_offset 等于展开文件长度时，恢复不重建投影；不存在或长度不同则先 delete_thread，再 project_rollout_in_batches。测试一保留 checkpoint；测试二、三调用真实 thread_history::delete_thread，该函数在同一 SQLite transaction 中删除 items、turns、projection checkpoint 并 commit，因而确实要求后续恢复经过重建支。

新增测试最后核对实际 checkpoint 的 next_byte_offset 和 next_ordinal，与首次发布已保存的完整 checkpoint 相等；这两个字段就是 RolloutProjectionState 的全部字段。对同一 published file 的完整 bytes equality 也在第二、第三次调用后逐次比较。此测试不代替所有投影内容的语义回归。

## 3. 三个测试可区分本次生产改动

三个固定用例分别是：
- recovery_syncs_rollout_parent_with_complete_projection；
- recovery_syncs_rollout_parent_after_projection_rebuild；
- compressed_recovery_syncs_original_rollout_parent。

共同执行顺序是：写真正 legacy source → public migrate_rollouts 完成真实 rename → 测试 hook 在原 rollout 的第一次父目录同步前抛错 → 保留 journal 和已发表字节 → drop 旧 LocalThreadStore → 用原 DB handle 构造新的 LocalThreadStore → public recovery 再次到达同一原路径，第二次 hook 抛错 → journal 仍在、bytes 不变 → 第三次 public recovery 放行实际 open(parent).sync_all() → 只有其成功返回后才清 journal。

第一轮要求 RolloutPublishFailed 且 header 已是 Paginated；第二轮要求 InterruptedMigrationRecoveryFailed、journal 存在及观测 [true,true]；第三轮要求 Migrated、journal 不在、原 bytes 不变、最终 checkpoint 相等以及观测 [true,true,true]。如果只移除本次生产恢复屏障、保留测试 observer，第二轮会跳过该原 rollout path 的 hook，无法满足第二轮失败和观测断言。因此不是只验证常量或无法触发旧问题的成功路径。

测试里的“新 owner”准确含义是新 LocalThreadStore 及其新的 in-memory coordination / thread_history_db OnceCell；它仍复用 StateDbHandle。这不是新 OS 进程、机器重启或真实 power-loss。两次注入均在真正目录同步之前，第三轮才走原 OS sync；[true,true,true] 是调用时 journal 可见性的观察，不能单独当作持久化顺序的硬件测量。

## 4. hook 生命周期、并发及模块可见性

observer 放在单独 246 行测试文件，由 publish.rs 的 #[cfg(all(test, unix))]、显式 sibling path 加载。调用点本身位于 #[cfg(unix)] 区域内，并且另有 #[cfg(test)]。非测试构建无 hook 调用；非 Unix 构建也不引用不存在的测试模块，原 non-Unix helper no-op 保持。

注册键是本测试 TempDir 下的精确 rollout 路径。全局表的 std Mutex 只用于查找/clone Arc，语句结束即释放，再拿该 path 的状态锁；没有该 MutexGuard 跨 await。状态锁内只读 journal.exists、记录 Vec 和扣 failure counter。第三轮末尾的状态 guard 没有后继 await。registration 的 Drop 只清自己 path，使用 poison recovery；没有新增与生产 async writer/maintenance 锁的反向等待链。

三个测试使用独立 TempDir 和 ThreadId，路径不会共享同一个注入计数。第一、第二次失败后的真实 public migration future 已返回，局部 production guards 随函数返回释放；重建 store 并不是绕过仍存活的旧 migration future。

新增 imports 对应原 crate 的既有依赖/dev-dependencies；tokio test 宏及多线程 runtime、zstd、serde_json、tempfile、pretty_assertions 都在原 manifest 中。super/super::super 导入分别通往 publish 与 rollout_migration 的现有符号；test_support 是 cfg(test) local 子模块，可供当前 descendant 使用。未发现静态可见性上的确定阻断；这仍不是 rustc 验证。

## 5. 审阅范围及正常门

全文语义阅读：三个 final 源（rollout_migration.rs 1302 行、publish.rs 274 行、new tests 246 行）、完整补丁、README/SCOPE/REGRESSION/normal gate/source identity、root AGENTS、crate Cargo.toml、test_support、BUILD.bazel 和工具链声明。两份 before 源经精确 patch 重构与 final 接合，没有把未读支持文件算入全仓审计覆盖。

相关真实入口另读 local/mod.rs 1–270；thread_history.rs 1–248；既有 rollout_migration_tests.rs 201–363、1688–1743、2001–2054、2118–2178（末尾选段不代表整件审计）。其他包成员只核身份，不声称全文语义审查。没有独立审整个 canonicalizer、SQLite 层、Bazel 宏或全文件系统恢复模型。

正常资格仍应在匹配当前候选原字的独立 checkout 上，由 Root 原门执行：
    just test -p codex-thread-store
    just fix -p codex-thread-store
    just fmt
以实际命令和原收据为准；不得以这份审阅继承任何别的 checkout 测试结果。后两步若改字节，保存变更和前后身份。没有新增 dependency、flags、deadline、重试或权限流程；不要求为本窄审重跑已经完成的科学任务。

## 6. 边界

本修复是恢复路径补回原 publication 已有的 rollout-parent 同步顺序。它不证明非 Unix 持久化，不模拟真实掉电，不改变对不遵守既有 maintenance/writer 锁的外部进程的假设，不修复已有任意文件同长度篡改/投影内容验证问题，也不包含另一项 SQLite metadata per-thread gate 修复。以上属于范围界限，不是这三处最小增量中新发现的确定阻断。
