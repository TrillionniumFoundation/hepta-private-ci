# Capacity 并发回归 V4.1 根审

状态：SOURCE_ONLY；正在运行的TEST2工作树未改变。根已核V4全部54成员及V4.1全部9成员pins，全文读三个变更源、所有修订差分、peer评审和原AGENTS。14运行源中11件与V3原字一致，两个fixture作必要修正，residency.rs新增仅cfg(test)的gate。

旧fixture在poll(B)后让B排入active_turn FIFO，释放锁却先await(A)，B未继续poll，造成测试自身死锁。新gate在实际pop后、该锁等待前暂停B；C预留、A启动和B恢复后的真实决策保留。gate由residency和ThreadId定位，一次take，Notify保留先到通知；同步MutexGuard在await前已析构。容量、峰值及完成后复用断言不变。

第二处只把非法task_name capacity-worker改为capacity_worker；prompt、fork_turns和协议检查不变。按AGENTS的一次引用小helper规则，V4.1已将gate方法内联成cfg(test)块。根完整阅读最终290行residency.rs，未发现改变非测试执行路径的新增代码；仍须实际Rust编译和完整门确认。

原TEST2身份desktop/1a2cb1ea166-13a23-2761及3831完整菜单、原失败全部保留。不增加timeout、不修改过滤或测试名、不绕依赖。待原作业终态和完整双流回收后，新准入核原工作树前像再应用该后继。

缺少codex及codex-code-mode-host的二进制与两个fixture失败分别处理；其它网络/图像/时序失败继续逐项定位。正常构建只在同固定checkout和target补齐所需真实二进制，不复制未知版本，不改锁/features，不以cargo test替代just test。core成功后仍按既有授权执行workspace test、fix、fmt。

本次发布新增编译、测试、模型调用均为零，源级审查不等于实际通过。
