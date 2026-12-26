# b862 native shard 2 原始失败

固定产品 head 为 `b86253c338c667d1af2eb07abaa58a70be4b9da7`，GitHub job `158995609727`、run `51451863731`。该 job 的完整原日志分为十段，按 `LOG_PARTS.json` 顺序直接拼接即可恢复 3,810,016 个 UTF-8 字节；分段不增删换行。Git blob 身份随清单保留。

## 实际结果

原 Nextest 汇总是 **5,280 项：5,279 通过，1 失败，15,901 skipped**。其中原记录含一个自动重试后通过的 flaky 测试；这里没有重跑或删除它。skipped 是该分片原生输出，不改称通过或永久 ignored。

唯一最终失败为 `codex-v8-poc tests::sandbox_feature_matches_linked_v8`。原断言实际观察 `linked_v8_has_sandbox() == true`，而该包装 crate 的 `cfg!(feature = "sandbox") == false`。同一日志列出的 v8 依赖特性及链接产物均启用 sandbox。`codex-rs/v8-poc/Cargo.toml` 定义了 sandbox feature，却未将它列为默认；既有 Bazel wrapper 已启用 sandbox。这是 Cargo wrapper/native 特性不一致，应保留严格相等断言并修正配置。

该失败与 [此前八项 V8 构建下载错误](../ci_head_b862_v1/) 是不同事件。不能用 BuildBuddy 的下载故障解释这里已经执行到测试的失败，也不能把它归咎于 Windows 锁修订。

`CHECK_RUNS_SNAPSHOT.json` 含该次观察的全部 62 项：25 success、4 skipped、9 failure、11 cancelled、1 neutral、12 in_progress。`WORKFLOW_JOBS_SNAPSHOT.json` 含阻塞 run 的全部 39 项。当时四个 Windows Bazel 测试分片仍运行。此快照不是最终 CI 状态。

此目录保存修复前的历史证据。修复的本地限定测试及后续 CI 必须分别列出实际 head、环境、原命令和结果。
