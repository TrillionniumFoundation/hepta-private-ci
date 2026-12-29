# 初始 G+ 载体的关闭语义

本独立载体机械继承 a99 已审控制路径。工作期 alarm 仍抛 TimeoutError，允许进入 finally 保全；关闭期切换到原字 hard_close_alarm，先 kill 本任务尚存的子进程组，再在 finally 中 os._exit(124)。handler、BOOTSTRAP 和 560/590/600 预算没有修改。

两个子阶段分别受 285/265 秒相对 wall 上限及同一个 start+560 绝对工作期限约束。关闭 alarm 为 min(30,start+590-now)，不能被异常捕获吞掉后继续无限写入。每子进程 CPU 270/280 秒、AS 512 MiB、one CPU/nice15 保持；父级 CPU 540/550 秒只限制父级，不冒称 cgroup 聚合配额。

hard close 可能来不及写完整 bundle 或 state，此时只保证已经 fsync 的前缀与平台原始日志。collect 及 runtime 释放由根代理按实际终态处理，不自动重试。新源码未执行；本地离线使新的 Python AST 检查尚未进行，根代理需要在派发前明确完成。
