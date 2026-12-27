# 最终仓库格式入口的实际结果

依仓库 `AGENTS.md` 要求执行原 `just fmt` 入口。R4 使用真实官方 just 1.60.0，选中归档 Rust 来源后因本地缺少 rustfmt 返回 1。随后在任务隔离目录恢复仓库锁定的 Rust 1.96.0 / rustfmt 1.9.0-stable；官方 channel manifest 与两个下载 archive 的 SHA 均核对通过，没有修改全局用户环境。

R5 实际执行 `just fmt --base 9f1ae4287ce04762858634d5551618aa94c6cfb4 --check`，仍返回 1。原仓库 formatter 只选择 `worker_cost_data/reference_source/jobs.rs` 的 Rust 组，报告原文件的 tab / import 格式差异。该文件是 producer 来源证据，保留其原始内容与哈希，不将格式化后的副本冒充原始源码。

R5 的 90 份 Python 源和归档 Rust 原件在命令前后逐字节不变。原 formatter 的配置未覆盖这些研究 Python 路径，因此不声称它已格式化或检查 Python 样式。完整实际 stdout、stderr、工具来源、命令和不可变性摘要分别保存在 `FORMAT_ENTRY_R4.json`、`FORMAT_ENTRY_R5.json`。当前结果是已执行但失败；不写成格式门通过。没有修改生产 Rust 源码，也没有用这次命令代替全仓 Rust 测试。
