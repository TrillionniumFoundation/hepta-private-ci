# 完整尾恢复屏障：实际交付

生产修复已推送 [PR #8871](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8871)，commit 3e315d2428b5bee3f8df3dbd4b286ccdc8691511；2文件281 changed lines，未合并。

完整尾的校验通过后，对同一个registry文件执行sync_data，失败返回Indeterminate，成功才暴露恢复句柄。partial尾原set_len→sync_all及全部frame/anchor/codec规则保留。

正常TEST为89 passed、0 skipped、1 binary，三个新增真实文件回归均通过。编译4.22秒、测试0.109秒；完整stderr45225字节，3页双流EOF。随后FIX与FMT均exit0，未在FIX/FMT后重测。所有H原终态/完整输出与最终55734字节源码包已收取。

FIX自动移除generator_v3.rs既存测试的无用clone；原前后源码与diff完整保存后，以精确pin恢复该自动改动。最终变更不含该文件。生产源与测试前逐字相同，新测试仅格式/尾随逗号变化，字符串均未变。两次Root metadata装配/查找停止均保留；未重发已启动H。

发布前main 8de88fd39f823b7707b6906dbe7892b8855b20dd的四件相关registry/product/Agentd/anchor源仍与测试父提交427c2dfdb65f824871aa37e7b2edbda69e716b49逐字相同。提交两件源码全文读回、精确变更路径/行数与分支ref均通过。

本次验证文件身份、恢复顺序和错误传播，没有声称真实断电、Windows或整个workspace测试。原SOURCE_ONLY封包与后继实际结果分开保存。

## 完整 PR 说明

## Why

A complete registry frame can remain readable after append synchronization failed. Reopening with an earlier acknowledged anchor recovered that frame without synchronizing the registry file; an idempotent retry could then publish its receipt and newer anchor. Synchronizing the separate anchor journal does not establish registry durability.

## Change

After all existing frame, scope, fence and anchor validation, complete-tail recovery synchronizes the same registry file before returning a usable store. Synchronization failure returns Indeterminate. Partial-tail recovery retains its existing set_len followed by sync_all. The private per-open test seam receives File::sync_data from every public constructor; no public API or dependency changes.

Three real-file regressions cover same-descriptor ordering, injected synchronization failure followed by an explicit normal reopen, and wrong-anchor rejection before partial-tail repair.

## Validation

Fixed parent: 427c2dfdb65f824871aa37e7b2edbda69e716b49.
Normal isolated codex-hepta-plasticity gate: 89 passed, 0 skipped, 1 binary; all three new regressions passed.
Then just fix --locked --offline -p codex-hepta-plasticity and just fmt completed successfully. No tests after FIX/FMT, per repository instructions.
Clippy removed one unrelated clone in generator_v3.rs; its exact before/after/diff were retained and the file was restored to the original tested source before formatting. It is absent from this PR.
The production file is byte-identical to the tested source. The new test file has only formatting/trailing-comma differences, with all string literals unchanged.
Complete H terminal states, durable logs, final source readbacks and exact changed paths were verified.

Two files, 281 changed lines. Current main 8de88fd39f823b7707b6906dbe7892b8855b20dd still has the same four relevant registry/product/Agentd/anchor source blobs as the tested parent.
The tests validate synchronization ordering and error propagation, not physical power-cut behavior.
