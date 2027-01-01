# 原 scoped lint 的范围失败与格式化收尾

日期：2026-12-31（America/New_York）。

原 fresh R1 在 285.561519 秒内完成 `just fix`（exit 0），但它在原允许12候选之外改了 `compaction_checkpoint_host.rs`，所以原 wrapper 以1退出，未启动后续fmt；原整体记录为292.052783秒。完整stderr及旧终态保留，不回写为成功。

根逐读该文件并核对原件，改动恰为两处 `unwrap_or_else(|error| error.into_inner())` 到 `unwrap_or_else(std::sync::PoisonError::into_inner)`。它保留原poison恢复行为，before Git对象为 `5a21330ff6b4058c8dc4699bed2a173d7339996f`，与当前完整main吻合。单独接受这项语义保持修复后，追加一次冻结的format-only continuation：fmt exit0、原HeptaRuntime outer0，fmt3.305691秒、wrapper12.409894秒；实际没有再更改任何源码。没有重跑fix或测试。

根完整回读全部13份最终源码：原12个受测候选字节不变，额外文件只有上述两处替换；原10807文件库存及旧失败receipt不变。主线本次仅采用该额外文件的小修复，组合测试源清单作为原证据保留。

整合门仍需实际执行：旧23 PASS的Ledger父文件含当时Stage1的 `current_read` 导出，而本次审查的main尚无对应模块。不能直接整块覆盖这些父文件。本次选择按完整main、PR8921的已格式化源、PR8922的干净父源及新的typed retrieval候选重新守护整合；与这个独立格式化收尾分别记录。历史 `changes_not_adopted=true` 指原范围失败时的状态，不修改其旧记录。
