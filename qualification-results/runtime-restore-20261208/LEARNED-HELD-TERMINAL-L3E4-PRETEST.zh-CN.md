# L3e4：锁外同步终态、原状态与全部错误的分别保留

PRETEST。未编译、未执行三 dummy worker 或任何实际任务。`finish(self)` 在短 FinalUse fence 返回后同步等待同一原 child；不重开源码、不生成新任务、nonce、随机行为字或进程。

监督期间保留原 actor deadline 和 stdout／stderr 限额。无实际 header、部分写入、准备失败、超时、输出异常、wait custody 失去或进程组未确认消失都保持 UNKNOWN。WNOWAIT 后对未回收原 PID 的唯一 group signal 和实际 child.wait ACK 在锁外完成；cleanup 可能超过名义 actor deadline，完整耗时计入返回，不宣称硬墙钟清理上界。父线 durable supervisor 仍持有同 job。

实际 exit code／signal、group signal／wait、原 stdout／stderr FD 的完整有界字节、原 witness、terminal 字节及 observation 解码各自保存。fsync、witness／terminal／completion 归档错误不会通过 `?` 吞掉已返回进程结果。`checked_original` 仍拒绝任一归档或终态不完整；只读原始捕获独立可见。旧 `observe_terminal` 从新独立 execution basis 解码实际 receipt；后续 Observer 原件接收将另增加严格 learned domain 分支。

三 dummy worker 回归补充：故意没有 product dispatch witness 的机制路径即使实际子进程 exit0，也必须 UNKNOWN，且原 exit0 和字节仍在完整捕获中。该测试未运行，不是 source／FinalUse 正闭环证据。
