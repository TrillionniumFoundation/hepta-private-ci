# Realtime 并发终态范围勘误

本包只修正文档中的并发线性化范围，保留原 a251c21de666bf62636515024b80be160645423f 完整包，不改六份 Rust 后像、七项回归源码或正常门命令。

watch 检查与 message receive 之间没有跨 clone 的原子事务。已经在途的 recv 若尚未观察到 failure 发布，仍可能在发布后选取排队消息。因此候选证明的是 pending 队列的1600帧/64MiB逻辑字节界及单一 owned terminal slot；不证明所有并发 next_event 的绝对终态线性顺序。观察到 failed=true 的调用进入终态路径；其余并发调用保留原消费语义。

这是文档更正，不是新增 Rust 执行；编译、测试、FIX、FMT 均为 UNRUN。原文与完整差分一并保存。
