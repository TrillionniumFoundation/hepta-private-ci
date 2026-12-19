# Mac V2 的实际失败与残留进程观察

这补充 3202d148 的运行中快照。固定研究源码仍为 e8732f21ade84a250128a8cf9a8cb3cf168d1da7，base 为 b451a9adf7e1eebbb81626a421815dee7c0ad61d。

原 H job 1a28886724d-774e-4db2 最终 exit 1，stdout 与 exit 原件完整且 durable；gate receipt SHA256 a7c2fabe78036e8cf680e4086b90b3711214d7a100d8263904584cf5574605ba。八项工具预检、clone 和 sparse 成功；checkout 在 180 秒后进入清理时收到 PermissionError [Errno 1]。finally 中的 Git diff 同样在 30 秒后遇到该错误。没有运行 just test 或 just fmt。

因此 tests_passed=false / fmt_exit_zero=false / accepted=false 表示工程门未完成，不是 Rust 单元测试断言失败。receipt 中 0.375804 秒是已回收 CPU 的统计，不包含任何未观察到的子进程 CPU；251.8545666 秒为该父流程记录的时间。新 Actions 门会在不能确认本进程组清理时停止继续启动命令，并保存原因。

后续只读 job 1a288928494-774e-4e45 于 2026-12-18T09:53:53Z 观察 PID/PGID 93100 和 97896：ps 与两次 pgrep 均 exit 1，stdout/stderr 空，未发现当时的对应进程/进程组，signals_sent=0；外层 exit 0。此观察不改写原超时清理失败，也没有解除主机权限或再次运行 Mac 构建。

本目录保留 gate receipt、外层日志/退出原件、九个实际非空命令日志、PID 观察与原始 H 返回文本。空命令日志仅在原 receipt 的 size/hash 中记录，没有把它们补造成读取过的文件。下一验证使用正常 GitHub Actions，在完整原 workspace 上实际执行同一冻结源码的 just test，再执行 just fmt --base。
