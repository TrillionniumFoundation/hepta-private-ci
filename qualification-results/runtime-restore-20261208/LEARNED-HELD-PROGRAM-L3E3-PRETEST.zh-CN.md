# L3e3：权限作用域前预建、唯一短 header 释放的实际 actor

PRETEST，尚未编译／测试／启动子进程。源只新增 Linux learned profile 接缝，旧 fixed/prospective/canonical spawn 语义不变。

先按原完整源码 pins／私有 workload／精确 request 做 create-only staging，再在 Memory live scope 外启动固定 `-I -B -S` bootstrap。它只建立实际 PID 的准备回执、计时器并等待 65B 原 request SHA header 和 EOF；此前不导入任何任务模块。收到完整输入后重新核对原 request、完整源码 manifest 和每个 Python 文件，再启用原环境的 site 并进入旧 `software_action execute` ABI。旧 software_readouts 顶层依赖 numpy，因此必须在许可后恢复 site；没有改原冻结 Python 源或新增 forward。

`release_from_entry` 只能接不可外构造的封闭 FinalUse entry。它在原期限内只做一次 nonblocking 65B pipe write 和 EOF，不在 FinalUse mutex 内做 fsync、重读重哈希、重试、spawn 或 wait。真实 write 返回和原 witness 先保留，再判断是否完整。此次 entry 尚无构造调用；下一竖切阶段将由同 live/ModelUse/FinalUse 原核验创建并实际消费。

实际 child 一旦 spawn 就保留在 owned 对象中；后续 nonblocking 设置或 STARTED 归档失败仍返回该对象，不遗失 PID。Drop 先 WNOWAIT 确认原未回收 child，保留其 PID 不被复用时才向原新进程组发 KILL，再等待原 child ACK；回收后只做 group absence 只读检查，绝不再信号可能复用的 PID。组未消失／失去原 wait custody 均保持 UNKNOWN。它是固定可信 registered fixture 的进程组清理，不是阻止任意代码逃逸的 OS sandbox。

新增一个 opt-in 三个 dummy Python worker 的合同测试，验证无 header 和部分 header 不导入 dummy 模块，完整 header+EOF 才执行一次 marker；没有实际软件任务、模型或 native source/FinalUse 正例。环境变量为 `HEPTA_RESEARCH_HELD_PROGRAM_PYTHON` 的绝对路径。测试未运行。

现有 rustix 1.1.4 只增显式 `process` feature；父线冻结后需按 AGENTS 运行 `just bazel-lock-update`，本阶段未运行。所用 API 的原文文档：[waitid](https://docs.rs/rustix/latest/rustix/process/fn.waitid.html)、[Pid](https://docs.rs/rustix/latest/rustix/process/struct.Pid.html)、[kill_process_group](https://docs.rs/rustix/latest/rustix/process/fn.kill_process_group.html)。
