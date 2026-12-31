# 官方 nextest 单数计数的最小解析修复

## 冻结对象与执行前范围

原执行源 `19c13aa380ad337943be7a5924effd766420032a`，实际 run `52915063172`、job `163821457064`、attempt 1。原 workflow 已以 failure 结束。其 4 个 Rust 命令均退出 0，实际分别通过 4、18、4、1 项；最后一个真实日志使用 `Starting 1 test across 1 binary` 与 `1 test run: 1 passed, 0 skipped`。旧 helper `65518d2981d4ed267d1f068904eec2d21ebe8523` 将两处名词写死为 `tests`，故拒绝最后一份命名结果。原 `RESULT`、原 `.cases.json`、原终态和失败事实全部保留。原任务未进入 fix/fmt。

本后继仅让 `named_cases` 在精确预期数量为 1 时匹配 `test`，其余数量仍匹配 `tests`。完整命名集合、唯一 Run ID、local profile、单一 binary、原始日志字节与摘要、首尝试 SLOW 的顺序和阈值、失败/重试拒绝均不改变。没有将词法放宽成任意 `tests?`，也没有改默认 profile、旧 workflow、测试数量、权限、依赖或 Rust 源码。

控制直接从归档原日志取材。为避免载入 CI 模块的启动逻辑，测试仅从两份真实 helper 中提取同一个 `named_cases` 函数 AST，在其原 stdlib 依赖下执行；另逐 AST 比较所有其余顶层节点，并逐字节检查改动仅为预期三处。该控制不是完整 workflow 再执行。

14 个 Python 控制覆盖：旧版本三份复数成功和单数失败、新版本四份完整原件、最小源码差量、单/复数错误语法、数量变化、失败/重试/不稳定结果、缺失、重复、非完整名称、profile/binary 变化、字节绑定、伪造 SLOW 计数或重试以及精确期望集合。本 run 实际没有 SLOW，不能从整个 target 的累计耗时推导单项慢测试。负控制仅修改临时副本，不改归档原件。

`SOURCE_MANIFEST.json` 在执行前冻结源码、请求、原始 32 个成员及实际 workflow 终态。成功后另写 `POSTHOC_NAMED_CASES.json`，明确这只是对原执行证据的后验验收：27 项仍属于原 19c 源和原 run，没有重跑 Rust、CLI 或模型，没有启动 fix/fmt，也没有更改原 workflow 的 failure。后续后处理必须单独绑定原 clean source 与原资格回执；本补丁不自动派发后处理。

执行前状态：SOURCE_ONLY。实际控制终态以独立执行原件为准，不能从本范围文档推定通过。
