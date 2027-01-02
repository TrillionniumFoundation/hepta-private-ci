# 703718 的既有 CI：只读补查与原始失败保全

本包读取已有 run，没有触发、重跑或模拟 CI；状态是本次 API 快照，不代表仍在运行的任务已结束。三个 run 的 head 均为 `703718b8808df99c9e36f888d806ea12d1e6aa20`，attempt 均为 1。

## 完整任务列表与真实状态

- blocking `53268590948`：使用 `per_page=100&page=1` 取得 `total_count=39` 的全部 39 项，超过默认工具的前 30 项范围；此快照为 17 success、2 failure、14 in_progress、3 cancelled、3 skipped。两个 failure 仍为已知 Codespell 与 privileged caller 闭集。
- native owner `53268590867`：3 项均 completed/failure；两个 consumer 的实际 checkout 是 `64750e79652f310ac1511a7db04e8a90f96bc269`，不是仅依据 run head 推定源码。
- convergence `53268590843`：两项仍 in_progress；当前正在 `Compiled service lifecycle and actual process restart`。此前步骤的 success 不代表整个 run 成功。
- 三项 xcode-27 cancelled 元数据已保存；日志下载均返回 BlobNotFound，原错误对象在归档中。没有据此猜测取消原因。

## 新的确定阻塞

`consumer-native` job `164963680795` 与 `consumer-default` job `164963681007` 在 `Test validation orchestration` 的 AgentdProfileTests 报告 `Ran 16 tests`、`FAILED (failures=76, errors=8)`。这里包含 subtest 失败，不能称 84 个独立 Rust 测试失败。8 个错误的首因均为 `hia/agentd_fixture_policy.py:183` 的 `observed == SOURCES` 拒绝；后续断言失败同样首先遇到该来源拒绝。

7 项闭集里，`native_same_domain_rank_loop.rs` 与 `terminal_cell_owner.rs` 的实际 SHA256 和固定值不同；另外 5 项相符。完整精确值在 `AGENTD_FIXTURE_PIN_COMPARISON.json`。实际 merge 与候选 `e5180bb4c3d3c4b4c91e3b9d14820c8b090ca4ab` 的 policy、测试及全部 7 个 fixture 均逐字相同，因此该候选尚未解决这一来源阻塞。必须先审被锁前像及变更语义，不能仅因摘要不同就接纳新值。

两个 consumer 后续的 `Test Linux sandbox library` 与 `Build B1-B3 and validate current owners` 均为 skipped；汇总 job `164967597605` 以 `one or more matrix jobs did not succeed` 拒绝。不会把准备阶段已编译或其他脚本成功记作当前 owner qualification 通过。

## 保全方式

`CI_703_FOLLOWUP_ORIGINALS.tar.xz` 是确定性 USTAR/XZ 归档，含 14 个完整原件/身份记录；没有截断日志。3 份 job log 由工具完整解码字符串按 UTF-8 保存，保留原换行，不声称取得原 HTTP 压缩流。归档含三 run 原 JSON、完整 jobs JSON、三 job 完整日志、三份日志不可得错误和来源身份对照。`MANIFEST.json` 给出全部成员及归档 SHA256。

本包未修改源、来源闭集、拒绝条件或测试选择，也没有新模型/validator/测试执行。
