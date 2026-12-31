# R11 独立执行资源与归档合同

本合同只包装已冻结的科学面板，不改变方程、输入、门或调用预算。科学源码固定为 e3dbd647dd360f94e43e20546a8a891bdef00724；请求为 hcsn-rate-variability-r11-20261231-v1。本次源码冻结不等于已经启动或通过科学运行。执行须在主审读完包装后单独放行。

## 固定对象

包装消费原 FIELD（6,858,811 字节）、原 R8 RESULTS（98,314 字节）、原 R10 F64 [c,s]（16 字节）。完整 SHA256 写入 EXECUTION_MANIFEST.json，并在包装、子进程准入和结束时重验。金融场、原均值资格、物理时钟编辑均不重跑。科学源码仍只做三常场控制与一次真实场四状态解；不加入新目标、求根、采样、有限差分或参数写入。

源包所有可执行 Python 都是明文。只允许两个已知 JSON 数据文件 zlib 压缩，16 字节存储参数用公开十六进制运输。每件数据固定压缩及展开字节身份，展开限额为声明长度加一，必须 EOF 且无尾随内容。代码不压缩或藏入数据。完整 payload 的本地构建上限是 4 MiB；这不覆盖云 provider 的更小源码上限，正式 plan 拒绝必须保留，不得伪装为已执行。

## 从运输开始施加的父进程限制

运输前缀在导入基本标准库、读取自身 /proc 状态后，立即选择

B = max(256 MiB, ceil(VmSize / 64 MiB) × 64 MiB + 64 MiB),

且 B ≤ 4096 MiB。随后实际设置父进程 RLIMIT_AS 的 soft=B、RLIMIT_FSIZE=64 MiB，并把父进程全部可见线程固定到同一个允许的逻辑 CPU。数值数据展开与源文件落盘在这些限制之后。Python 解释器必须先解析最多 4 MiB 的 payload 文本及字面量；前缀如实记录这一先于 Python 级资源设置的有界入口，不声称解释器启动本身已受此 soft 限制。

父进程 CPU soft 上限设置为运输开始时已用 CPU 整数上取整再加 60 秒。包装继承这一绝对上限，不重新赠予 60 秒。尚未 fork 时，父进程保留继承的 hard AS/CPU 上限，使唯一子进程能够设置自己的较大限额；父进程自己的有效 soft AS 一直是 B。fork 后立即把父 AS hard 降到 B、CPU hard 降到 soft+5 秒。若继承的 hard 不足以支持这些值，直接拒绝，科学零调用。直接运行包装时也先实际施加同一父进程规则，然后才检查源与输入。

inspect 模式会改变本任务父进程的 soft 限额与 affinity，明确报告 resources_mutated=true；不创建科学 worker，不导入科学模块。它不是资源只读观测。资源发现、正式 provider plan 与此本地包装 inspect 是不同操作。

## 唯一 worker 与放行

仅创建一个 fresh /usr/bin/python3 或当前明确 Python executable 的子进程，start_new_session=true，拥有独立 PID/PGID；不启动子线程池。它设置并回报：

- RLIMIT_AS soft=hard=768 MiB。
- RLIMIT_CPU soft=200、hard=210 秒。
- RLIMIT_FSIZE soft=hard=64 MiB。
- 所有线程 affinity 与父进程同一单 CPU。
- Linux PDEATHSIG=SIGTERM；设置后、等待门后、导入科学模块前再次检查父 PID、PGID 和 /proc start_ticks。
- 数学计算前数值舍入模式为 FE_TONEAREST，fresh worker 没有预先导入 numpy/scipy/mpmath 或 HCSN 科学模块。

父进程验证所有源/输入、记录 B，并检查 WORKER_READY 与身份和限额。只有完全吻合才持久化 RESOURCE_HANDSHAKE 和 gate_write_intent，然后向继承管道写唯一字节 G；确认写入后记录 science_gate_writes=1。禁止自动重试。若写入响应或执行身份未知，只恢复这一个请求；intent 不能被误读成科学零调用的证明。

worker 在握手后才 runpy 执行固定 qualify.py。科学预算 180 秒；worker 从 Popen 启动时起共 240 秒，包含最多 30 秒 readiness，不能在放行后再新增 240 秒。外层平台/ROG 监督合同为 360 秒，留出原件归档时间。父进程与 worker 分享一个 CPU，因此这不是两个并行 CPU 配额。

## 内存含义与终止

实际两进程地址空间上限是 B + 768 MiB：只有 B=256 MiB 时才可称 1 GiB；最大准入为 4864 MiB，即 4.75 GiB。它不是实际 RSS 使用量；输出分别记录 VmSize、RSS、各自峰值和 CPU 时间。正常 HeptaRuntime 路由若另设 unit MemoryMax，必须明确记其真实值及与进程限制的区别，不能将大 unit 上限报成实际消耗。

超时仅对本请求、仍与记录的 PID/PGID/start_ticks 完全相同的 worker 组先发 SIGTERM，等 3 秒，再必要时 SIGKILL，等 10 秒。ProcessLookupError 记为已经退出并 wait 回收；身份不符不发送信号，只有限等待，不能清理别人的进程。无论清理异常、提前退出、科学拒绝或源改变，都继续尝试 postflight、状态记录和原件归档，并把 science_accepted 置 false。最终同时要求 owned_worker_reaped。操作系统硬杀父进程、存储耗尽或外部设施故障可能阻断 Python 归档；不能将未知终态补写成成功。

## 原始记录与验收

每次完整运行保存全部输入/源码快照、清单、运输/资源收据、命令、stdout/stderr、逐步 gzip 日志、RESULTS、SUMMARY、LAST_PROGRESS、完整失败与 worker 终态。包装只读取保存数据核 UUID、固定源、12 门、精确预算计数和 journal 字节身份；不调用模型或重新计算数值参考。科学原字段不修改。

归档前后逐文件流式 SHA256，拒绝符号链接、单件超过 64 MiB、超过 2000 件或总原始数据超过 512 MiB；新 ZIP 目标必须在请求目录之外，原路径存在则拒绝覆盖。归档上限 32 MiB，失败也保留未压缩原文件。FINAL_TRANSPORT_RECEIPT 记录含归档总时长；它和 ARCHIVE_RECEIPT 因自引用原因在 ZIP 之外另收集。包装不自行声称云资源释放；只有正式 collect/release 终态回执可以支持这一结论。

此前 core-only AST 请求的返回未知，与本次源包 AST 观察分开记录。AST 检查只做语法分析，不能替代资源 gate 或科学门。本轮运行的真实 provider、请求 ID、job 身份、所有 pre-submit 拒绝及实际资源必须随原件归档。
