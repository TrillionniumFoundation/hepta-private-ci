# Runtime WSP 完整 CI 与映射修正

## 原运行的真实终态

原提交 `e8ca503341bbd4224ba6e02b748084c570d1fad9` 对应 [run 52659508174](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52659508174)、job `162964007935`。完整 job **失败**；已执行的 all-features nextest 为 **3,019 运行、3,019 通过、46 跳过**。其中 5 项 First-Passage helper、13 项 weight guard 和 11 项 journal 均通过。

随后原 `check-mapping` 检测到两个已修改源码文件仍对应旧 ledger 摘要，返回 2。no-default nextest 和后续 Python、control-plane、release 等门因此跳过。不能用前面已通过的阶段宣称整个 CI 通过。

`github_ci_terminal_report.md`、`github_ci_terminal_status.json` 和 `github_ci_terminal_summary.json` 保留终态、步骤与实际日志摘要。报告中提到的完整原日志/解码原始 JSON 在单独的执行工件附件保留；本目录不重复嵌入其全部字节。原日志 780,399 B，SHA-256 为 `c0a5431fceaca94a89f3e8793fe17b3fb3a62dc2df34a747fdaff4f6abdb308f`。

## 五行源码映射修正

新提交 `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3` 使用仓库原 `snapshot_rows → assemble_ledger → write_json` 流程，只更新 `src/mcp/mod.rs`、`src/mcp/server.rs` 的大小/摘要和总源码清单摘要。实际补丁保存在 `runtime_ledger_refresh.patch`。

原环境、原探针记录、校验脚本、公开工具目录及资格字段保持不变。**229 open / 0 qualified** 没有被改成通过；`--require-parity` 仍返回 3。

轻量复核实际结果：修正前 mapping 返回 2；原 ledger 29 项测试通过；原 capture 9 项测试通过；原 capture 身份检查通过；修正后 mapping 返回 0。完整命令、摘要和 stdout/stderr 在 `ledger_refresh/` 中。第一次轻量夹具因缺少两个原有导入文件失败，原输出单独保存在 `first_lightweight_attempt/`，后一次完整夹具没有覆盖它。

## 新源的独立验证

新源已触发 [run 52666158966](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52666158966)、job `162986148912`。新运行的结果须由它自身的终态、步骤和日志绑定；原运行的测试计数不会移作新运行结果。此页生成时新运行仍在执行队列，尚无新源完整通过记录。

本目录描述的是本次 WSP 增量的完整 CI，不把 REA 兼容性、公共 HIA 工具路由、Laya 768 维图或真实 NDU 收益一并标记为完成。
