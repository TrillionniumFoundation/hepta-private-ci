# 采集器复核与失败保留

独立静态复核在首次真实 dispatch 前指出三项缺陷：创建 attempt 目录后缺少 parent fsync；poll 与 killpg 间的退出竞态可能阻断 finally 保存；最后一条 agent_message 未限定在实际 turn.started/turn.completed 之间。另外 stdout/stderr 原先只在内存，突发进程死亡会丢失已接收前缀。

最终采集器补齐父目录同步、best-effort 子进程清理、严格回合内消息范围，以及 dispatch 前创建私有日志并逐 chunk fsync。原 pre-review-v1 两文件保留。此机制只承诺 fsync 已确认的前缀，SIGKILL/断电后缺少 STATUS 仍为未知；不承诺不可恢复的内核或存储故障后记录完整。

Mac native_attempt_01：8项中的2项报错，0.1秒夹具时限在 Python 子进程完成启动前到期，provider-calls 尚不存在。native_attempt_02：两处超时夹具时限改为2秒，普通成功夹具仍用2秒，1项在主机调度/同步开销下超时。native_attempt_03：普通成功夹具改10秒，强制中止测试仍有3秒轮询窗口，1项没有及时观察到前缀。三次均没有启动真实模型，产品采集器源码完全相同，日志与实际测试源码分别保留。

最后把故障注入绑定到真实 checkpoint：子进程已经启动后再进入超时用例；强制死亡在原 append_durable 实际完成 fsync 后立即发送 SIGKILL。开发这个夹具时有一次 cloud 用例把 startup checkpoint 放在读取 stdin 之后，导致夹具互等；这次失败输出也保留，随后把 fixture startup 记录移到读取 stdin 之前。该错误未进入真实模型调用。

native_attempt_04：相同8项全部通过，8.617秒测试、8.66590875秒外层。云端最终相同8项通过，4.377秒。最终产品 SHA256 为 8410ae443b7e2a12fd0404ce42c7572dc402e4b64a7172a0dc3461f3b35c25a2；最终测试 SHA256 为 4561ea17991c4b23e41ddea8393a778f4f3063738305f13493af1dae14cf29d2。

这不是 power-loss 硬件认证，也没有跨不同输出根的全局 at-most-once 声明。源父目录与操作者 OS 为信任边界；一次未知工作不能通过另建目录得到“重试许可”。
