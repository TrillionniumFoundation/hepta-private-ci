# Windows 入口环境上下文修复：待一次新同步事件

原配置失败 run 53269770348 已保全于 first_configuration_failure_53269770348；其 jobs/artifacts 均为空，0 Windows / 0 原测试执行。
本阶段仅修托管入口，不修改已经冻结的诊断、计数器、测试与拒绝行为。
job.env 删除 runner.temp；首 pwsh step 用 RUNNER_TEMP 派生两个路径，当前事件回执写本地 eventReceipt，再通过 GITHUB_ENV 供后续步骤使用。
唯一允许 before 更新为 05774011abcc38c9444495b1a44ba82a682c03b1，仍仅 PR8950/synchronize/same-repository/run_attempt1。
SOURCE_SHA 仍取真实事件 PR head；其余 step 内容全部相同。
33 项输入中，32 项逐项相同；仅 workflow 长度/SHA 与 lock.trigger.before 更新。
原 HOSTED_PROTOCOL、HOSTED_READY 和 HOSTED_STATIC_PRECHECK 保留首个未执行候选的历史冻结语境，由本文件说明这次入口修正。
本地实际执行的只有 YAML/结构/摘要静态核对，记录在 HOSTED_ENV_FIX_PRECHECK.json；未运行 PowerShell、Windows、Bazel 或 Rust 用例。
官方上下文规则：https://docs.github.com/en/actions/reference/workflows-and-actions/contexts 。
根代理审阅后自行正常 CAS；此阶段没有 rerun、ref 变动或新 CI 触发。
