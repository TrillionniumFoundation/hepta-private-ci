# 42a425 同步事件：未调度，非测试失败

- PR 8950 的实际 head 为 `42a425cba0ee2d260dd8accafa4e9a8f15efdaf4`。
- 本目录保留查询时 GitHub 原 PR JSON；其 `mergeable=false`、`mergeable_state=dirty`，没有修改或合并分支。
- 对同一 head 的两次 `pull_request` workflow 查询和一次 `push` 查询均为空；原工具结果分别保留。没有实际 workflow run、Windows job、准备探针或原 Rust 用例执行可报告。
- 这是 PR 合并冲突导致的调度阻塞；不计为 Windows 用例失败，也不推断历史 descendant DACL 原因已闭合。
- 之后拟由根代理把已审源变化正常聚合到 PR 8951，并另冻一次 synchronize 入口；本目录不声称后续事件已发生。旧 PR 8950 的配置失败与准备失败原件保留。
- 没有手动触发、rerun、放宽权限验证或运行闭集扫描器。

`*.tool.json` 是工具返回对象的完整 JSON 序列化；`PR_METADATA.json` 保留 GitHub fetch 返回的原 JSON 文本，不冒称原 HTTP 报文。
