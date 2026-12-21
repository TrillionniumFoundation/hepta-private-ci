# HIA wrapper v2 保存结果的独立审核

## 原始运行的结论

v2 保存的整体终态为 **outer exit 0／driver exit 0／未超时／输出完整**。最后收尾为 `ECHILD`，`observed=[]`，`live_polls=0`。本审核只读固定原件，没有查询新进程、重新运行 wrapper、编译、执行原生核或模型。

原清单 `1f43acb8beb1f01629b8c1f5496183184464225ac4ce15e6ed1811cefb6989f7` 的 65 个成员集合、大小、SHA256 全部匹配，末尾再次确认已读取原件身份不变。独立审核程序真实 exit 0、0.133849329 秒，完成 433 项有界检查；`RAW_AUDIT.json` SHA256 为 `dc4e3bf1de83e6756a0a87b58d124c8398f002db56c1d9546731b516b65cefc0`。

## 所有权与收尾的实际事件

9 条保存事件单调有序，依次为 owner 准备、leader 创建、观察终态且未回收、group signal 前提、一次 signal 尝试、syscall 成功、leader 实际回收、adopted 最终状态、outer 最终状态。

准备事件记录初始 ECHILD、SIGCHLD flags 0、subreaper true，当前 PID namespace 与 children namespace 相同。leader PID 来自 Popen；group 前提事件再次记录相同 namespace，PGID/SID 均等于该未回收 leader。

在发出 SIGKILL 之前，保存 siginfo 已为 `CLD_EXITED / status 0`，且 leader 尚未回收。之后只出现一次 group signal，返回 syscall success；实际 reap 仍为 exit 0，随后直接得到 ECHILD，未出现任何意外 adopted 回收条目。此处成功收尾针对这次已正常结束的执行；没有验证超时情况下任意脱组后代的统一终止。

外层保存耗时 2.187490830 秒，内部 driver 2.055145831 秒，二者为包含关系。它们不是模型速度指标，也不用于与 v1 的运行时间作性能比较。

## 来源、worker 与数学检查的继承

v2 freeze 固定为 `7ec495cde184ad780081a952d6acb239c0a89ea68770824868ab71c805631f41`。四份 v2 保存输入与 outer before/after 一致；三份源码与已封存的独立静态审阅逐字节相同。实际 driver 身份等于冻结的 `run_qualification.py`，原科学 freeze 仍为 `9b905ea69c4f8e9b6f3af5898c613259bda1670cb3b2a69b37b8770c3a925174`。发布字段记录 `3c89a7732d48ff3cddaa5acc22326671c682b5bd`；本审核校验保存字段和实际字节，没有再次查询远端发布对象。

13 个新 worker 的独立回执与 driver 内嵌回执一致，分别为 matrix 和 8 个正常标量 worker exit 0，以及 4 个预期溢出 worker exit −6；没有超时。所有 worker 绑定本次共享库的路径和 SHA，probe/case 选择正确，26 份 stdout/stderr 的实际字节身份与回执一致，并且与已审 v1 的观察字节完全相同。

原科学五源、Core JSON、425 条 cases、对象文件与共享库共九个文件，v2 与 v1 逐字节相同。两个构建回执除输出路径外的所有字段也相同，编译器／Python／linker 身份及前后状态一致。因此，本次继承已封存 v1 的 425 条完整分配区与整数运算检查，不重复执行其 122,953 项断言。合成调用计数仍是 437：425 字节调用（399 成功、26 预期拒绝）加 12 标量调用（8 正常、4 预期溢出）。

继承的 v1 审核清单为 `b26536632d88cb5baea83e563eb4bc07c526f67aeb9b1db851acd26b1ae2309f`，机器审核为 `8ba0ff9a8e47a67a4c608f5b448e78f4a5de851905bd31b336962ca9a0bf80d6`。v1 的整体失败 1／内部成功 0 原件仍保留，本次成功不改写该历史。

## 结论适用范围

这里闭合的是同一合成科学资格在修正版 wrapper 下的保存结果及正常完成收尾。没有新增真实 actor 权重范围、整数近似动作等价、完整生成路径费用或性能结论，也没有把有限合成案例扩展成整个编译器的正确性证明。

## 公开投影核对

公开清单固定为 `83a9f2eb36650582ac5ce3f005ea6cc95274fe07fc65e1d98df05a9a2cebdb5c`，四个成员的集合、大小及 SHA256 一致。PUBLIC_RESULT 的终态、源码／编译器／linker 身份、两层耗时、13 个实际 worker 退出码、功能计数与全部原件绑定均与已审原始记录相符。公开案例 gzip 解压后逐字节等于原 cases；没有重新求值案例。

九条公开事件与原始事件逐项映射相符，只去掉 PID、namespace 标识和 UID，并把原 group/session/leader 的相等关系投影为布尔值。其顺序、时间、终态和 syscall 结果没有改变。公开说明正确保留 v1 失败历史，不把对已终止 leader 的 signal syscall 成功表述为杀死了存活进程，也没有提升为任意超时 cleanup 保证。两轮已保存运行的原生调用合计为 874。

投影专用审核真实 exit 0、0.084804531 秒，完成 50 项检查；与原件阶段合计 483 项。完整 `AUDIT.json` SHA256 为 `fbc45d5612280a400f7a3306e7545b02a0e9492723927eb5842d1ffd646f4225`，其中同时绑定 RAW_AUDIT 与 PUBLIC_AUDIT。两阶段独立程序、stdout/stderr、实际退出状态和本说明均由本目录 MANIFEST 覆盖。原件及公开目录未修改。
