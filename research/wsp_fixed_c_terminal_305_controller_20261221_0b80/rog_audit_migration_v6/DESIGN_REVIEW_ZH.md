# 剩余 289 世界审计的 ROG 资源迁移草案

状态：仅源码/封套准备，尚未执行实际审计。构造 305 个候选及完整 GLOBAL_SEAL 不变；a00 的 16 个已审计结果完整复用。新的科学工作只覆盖原 a01..a19，289 个已曝光世界，不重新构造候选，不新增 Actor、world 或 Bellman max DP。

## 为什么需要独立资源事件

原 `wsp0b80-fixedc-305-v2-a01` 只做过一次 Colab allocation，runtime submit=1、kernel submit=0，无 adapter job。正式同身份 inspect 的两次作用域绑定观察在 2026-12-22 04:20:17 / 04:21:03 UTC 确认当前 allocation 缺席；最终 router 为 REJECTED / allocation_absent，并禁止重放。历史 allocation 结果仍 unknown，不能改写为过去确定未发生。最终记录 7491 字节、SHA-256 `832faa3743eede5fe8c5e4b4723e56de154c687ff73e2c339b896bfe8ba4f2ca`。

新 ROG 事件不调用旧 router execute，不改任何 registry 或已安装 adapter，不使用旧 Tomas UNKNOWN 的资源预算。原 a02..a19 没有派发。每个旧科学 batch 标签到新的 local-execution 标签必须枚举绑定；旧标签仅保留为输入轴，不冒称它在新 provider 上被原 router 执行。

## 科学边界保持原字

原 Entry SHA `ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714`、CODE.zip SHA `730c288b5d987aedac336ad52348e78652f134c9ddc3816cd68ba6153c2288cd`、全部五输入文件每批原字、原 305 seal SHA `86940341af9542823878b35fbce80941e3dbd4ad83f6e67ea8de79c7ebe969a7` 均保持不变。原 Entry 在打开评价 PAYLOAD 前核全局封存和全部本批候选完整字节，这一顺序不能绕过。

Entry 要求历史私有 CPU 工件布局和输入/资源 receipt 格式。新封套将明确写为本地进程格式兼容记录：实际 ROG host、UID、源/输入 pin、实际本地 job/session 标签、实际 child PID、实际限制与 before/after 字节观察。不得填造 Colab endpoint/kernel/account 或原 adapter job 身份，不得把这些记录作为原九类 Colab 回执。复用官方 helper 的纯函数 `attestation` / `child_bootstrap` 仅提供字节格式与实际 rlimit 设置；不调用其 `/content/` staging、allocation、认证或旧 router 路径。

如果当前 Entry 的绑定条件无法用这种真实本地身份满足，必须明确报告资源接口不兼容；不能复制旧回执或关闭检查。新的资源验收器须独立核本地记录，并保留 a00 原 Colab 九类回执的分支，不能将两种来源混称全 Colab。

## 执行与成本合同（待完整源码冻结）

每个科学子进程仍为单核 nice15，CPU soft/hard=45/46 秒、外部 GNU timeout KILL 60 秒、AS1 GiB、单文件4 MiB、NOFILE64、CORE0；科学 source 在限额设置后导入。每批输入<=8 MiB/16文件，输出沿原科学 cap。19 批严格串行，独立 O_EXCL 运行锁和预声明执行标签；任一失败/未知立即停止后续，禁止新 key 自动重跑。

原 a00 与构造科学费用完整保留。新本地 wrapper/输入复制/校验、子进程实际 CPU/elapsed、归档与聚合费用分别记录；45/46秒是限制，不是实际消耗。父进程 H durable receipt 与每个 child wait/exit 状态绑定。外部 timeout 或 child 非零不构成通过；剩余批不启动。

## 聚合与来源迁移

原每根精确 Fraction 输出、比较方向、零额外价格、IID/OOD 严格门及 bounded aggregate 的符号门算法均不变。最终聚合需要明确的资源分支：a00 原 Colab 完整回执；a01..a19 本地实际进程回执。不能伪造原 `verify_job` 所需的 Colab observation/manifest，也不能仅把本地结果路径塞入旧九类 schema。新聚合入口必须完整核 305 轴、全部原输入/输出 pins、唯一实际执行身份和原全局 seal，再调用未修改的有界统计与质量门函数。

此草案不含已运行的 ROG 科学结果，不声称原研究门、生产 NDU 或 196 权重等价通过。完整 controller/source/资源/防重 manifest 会在实际运行前提交审阅。
