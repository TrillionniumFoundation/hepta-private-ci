# CellSplit PR 的 CI 后续：保留失败并修复 procfs 观察竞态

2026-12-13—2026-12-14，America/New_York。原 CellSplit 修复提交为 `a8a8bb48dc720a55f4417d852a89b0d94545e88e`。以下是其后续 CI 观察和一项测试代码修复，不重复计算原 37 个 Rust runtime 测试。

## 实际失败

23:57:31 查询到：v8-canary 已成功，architecture convergence 失败，blocking-ci 仍在运行。架构 workflow 的 source-head lane 成功；base-merge lane 在执行命令记录回归时失败，其后 native 步骤被跳过。不能把 source-head 成功替代另一 lane。

[失败 job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49202518990/job/151363141828) 的 45 个 Python 测试中，44 项成功，`test_exited_parent_cannot_leave_a_running_pipe_holder` 在读取 `/proc/<child_pid>/stat` 时抛出 `ProcessLookupError: [Errno 3] No such process`。该测试只捕获 `FileNotFoundError`，未处理进程在 procfs 读操作期间被回收的 ESRCH。原失败、源/合并身份和日志片段保存在 [ci_procfs_failure.json](ci_procfs_failure.json)，没有改成成功记录。

## 实际修复

[后续提交 1c261dc8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1c261dc8d3ba2443b46115b8028230f1875a9a64) 已推入原修复分支，包含两份 Python 测试文件，72 行新增、3 行删除：

- 把原 procfs 状态断言提取为真实生命周期测试和确定性观察回归共享的方法。
- 仅对 `FileNotFoundError` 和 `ProcessLookupError` 接受进程已消失；Zombie 仍按原语义处理。
- 保留活子进程的有界等待、清理及失败断言；权限错误和一般 I/O 错误继续传播。
- 按仓库 Python 3 约定移除该文件不需要的旧 `__future__` 导入。

命令执行器和其真实进程组取消逻辑没有改变。新观察回归对 procfs 返回值使用受控 fixture；它们不声称重新执行了三个真实云任务。原真实子进程生命周期测试仍在完整选定 suite 中实际运行。

## 验证

| 阶段 | 实际结果 |
|---|---|
| 先提取原检查逻辑、尚未加入 ESRCH 处理 | 新增 3 个测试方法中的 2 个 ESRCH 子例报错；exit 1 |
| 加入精确异常处理后运行整个 `test_hepta_ci_exec*.py` 组 | 48 项通过，exit 0；unittest 内部 10.508 秒，外部墙钟 10.684 秒 |
| 最后执行仓库 `just fmt` | exit 0；两份源码的前后 SHA-256 完全相同；之后未重跑测试 |

[红测试观察](ci_procfs_red.json)明确标记为本地工具已观察摘要，未冒称保存了该次完整 stdout；[完整绿测试输出](ci_procfs_green.json)与[格式回执](ci_procfs_fmt.json)单独保留。新增回归还验证：持续存活的进程仍导致断言失败；EACCES/EIO 不会被当作正常退出。

PR #8565 现在含原两份 Rust 文件和这两份 Python 测试文件。原提交的 source-head 成功、base-merge 失败仍是原提交的历史结果；新提交需要自己的 GitHub CI 结论。本文不登记全部 CI 已通过、main 已合并或已部署。
