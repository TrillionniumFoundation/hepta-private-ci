# R12 独立执行资源与原件合同

本合同包装已冻结的唯一构造目标编辑，不改变小域、目标规则、误差门或 18+2 次 solve 上限。科学资格源固定为 0db0566a3bc844420d91b080091f115829db0f46，editor 为 fdabb8a5 的 3c6843f1… 字节。请求为 hcsn-joint-rate-fano-edit-r12-20261231-v1。源包冻结和 AST 通过均不等于科学执行准入；完整包装由根节点审阅后释放。

## 固定对象

输入只有原 FIELD（6858811 B）与原小域有限逆结果（87413 B）。完整 SHA 在 EXECUTION_MANIFEST.json；进入 worker 前后重验。原 R11 点结果通过已核字节的有限域结果绑定，不重新求解原点，也不消费后续扩大域。

核心为未修改的 R11 variance_core.py；新的 editor 与 qualifier 使用独立 Budget。成功时实际二分点数 b 决定 solve=query=b+2、steps=157(b+2)；wrapper 重新核对 14 门、全部精确成本恒等式与实际保存字段，不重新运行科学或求根。

所有 Python 源均为明文。只允许两个固定 JSON 数据对象 zlib 压缩，零二进制输入；输出的 F64/F32 字段是本次新产物。数据压缩身份、精确展开长度、EOF 和无尾随内容均检查。完整 payload 本地上限 4 MiB，不覆盖 provider 的更小源码上限；正式 plan 的拒绝原样保留，不伪装为执行。

## 对源稿资源表达的明确补充

早期 PROTOCOL 的 256+768 MiB 是最小父预算情形。最终隔离器沿用已审 R11 的动态父预算 B，实际总地址空间限制为 B+768 MiB；只有 B=256 MiB 时才是 1 GiB。这如实处理已有 Python 宿主的基线地址空间，不把更大的上限隐藏为 1 GiB。本补充只改变包装表达，不增加科学工作或放宽 180/240 秒门。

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

## 创建未知、清理与原件

保留已审 6cfe32e 的创建竞态修正：记录 worker_creation_attempted/returned/unknown；Popen 已尝试但未取得可证明的返回身份时 owned_worker_reaped=false，不把 child=None 推断为从未创建。可恢复身份时须验证直接父进程、PID/PGID/start_ticks。实际 PR_GET_PDEATHSIG 读回值写入 ready/握手，而非只写预设字符串。

清理失败、身份不符、已退出竞争和未知返回均不能跳过 postflight 与归档尝试。只清理本请求的精确拥有进程组，不清理其它任务。

科学原件包括外层 RESULTS/SUMMARY/LAST_PROGRESS/逐步 gzip，以及 edit/ 子目录中的原 EDIT_RESULTS、两种 PROPOSED 字段和两种 QUALIFIED 副本。成功时完整文件集合必须匹配；内层记录与外层保存副本必须相等，提案/合格字段逐字节相等。所有输出仍为文件产物，runtime_adopted=false。任何外层或 wrapper 终态失败都不准入参数使用。

终态核对允许唯一 edit/ 子目录，拒绝重定向、其它目录和非普通文件。归档继续覆盖整个拥有目录，保留失败/部分文件和源输入快照。每件最多 64 MiB、最多 2000 件、总原始文件最多 512 MiB，ZIP 最多 32 MiB；超限失败保留原件而不重跑科学。ZIP 在工作目录之外独占创建，原目标存在则拒绝覆盖。外部 FINAL_TRANSPORT_RECEIPT 和 ARCHIVE_RECEIPT 因自引用单独收集。

未知执行只恢复原请求。正常 HeptaRuntime collect/release 才能证明云资源释放；ROG worker 回收不是云 release。旧 AST UNKNOWN 与新源独立本地 AST 分开记载，不用语法检查未知阻断源稿推进，也不把 AST 当科学成功。

## 当前状态

新科学为 0。最终 source/manifest/payload、完整资源边界和正式云路由均须保留。此次包装不得改变固定目标、原小域、两种存储格式的门，失败不得寻找第二候选或另开同一实验。
