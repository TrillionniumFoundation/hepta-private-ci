# Recover the rollout directory barrier before retiring a migration journal

SOURCE_ONLY candidate, fixed research base f570b48a00c441b2c7f38abd0288865d5221d038, tree858bcbe1fa3b02e4f7ccaad185b851dbeec12a83. No Rust/AST/H/model/ref execution. 255 additions, 0 deletions, three files. Parent original/final complete bytes and the exact unified patch are retained.

Production change: recover_published_migration now awaits the existing sync_parent_directory(rollout_path) after original projection recovery/temp cleanup and before finish_published_migration. Normal publication already has this barrier. The recovered visible rename can otherwise originate from a failed/cancelled normal barrier, and syncing the distinct rollout-migrations journal directory does not repair that missing guarantee.

No lock, schema, accounting, permission, timeout, record selection or ordinary error taxonomy is changed. On an added barrier error the existing recovery caller records InterruptedMigrationRecoveryFailed and leaves the journal. The compressed case synchronizes the original .jsonl.zst path, not the temporary decompressed projection file. Existing non-Unix no-op behavior stays unchanged; the new fault fixtures are Unix-only.

The test-only observer lives in a separate module, with a tiny cfg(test) call at the existing filesystem barrier. It is keyed by the unique test rollout path; its std Mutex guards never cross an await. It records whether the journal still exists and fails exactly the first two matching calls. Real migrate_rollouts performs the first publish rename, the reopened owner performs recovery, and a third attempt reaches the real directory sync before journal removal. Three source fixtures cover complete checkpoint, rebuilt checkpoint and compressed rebuild. These are definitions, not executed tests or power-loss experiments. Removing just the added recovery call while retaining the fixtures makes the second attempt incorrectly succeed or miss the required observer.

AGENTS/justfile/crate manifest/lock identity and the ordinary crate gate remain bound to the fixed tree. Run only through Root's normal owner: just test -p codex-thread-store, then just fix -p codex-thread-store, then just fmt; no post-fix/fmt retest. All current results are UNRUN. No source from the separate SQLite metadata repair is applied or overwritten here.

## Root 接合状态

当前父提交 bf3742338d4ca4ba6f6c3f16ec89dd6d70667d33 的两个生产前像已完整回读并与固定候选相等。独立源码复核完整包 63cc14c10e5ff009f6f4b35cea064d1bf514de43 已逐成员核对，复核正文另存同目录。本提交保留候选原字，Rust 新增三项回归尚未运行。

上一独立 checkout 8875120 的 codex-thread-store 正常门为231 passed / 0 skipped，只包含此前元数据串行化修复，不能转作本次恢复屏障通过证据。HeptaRuntime 连接当前不可用；原构建请求的启动结果仍待按原身份取回，未新派替代请求。本修复后续须按正常 test → fix → fmt 顺序完成。
