# R8 执行资源、恢复和归档合同

本文件与 run_isolated.py 只准备唯一执行包装，尚未运行数值资格。科学源为 9927af0c2d28224a120741e2a7822b918aac02b0；唯一请求为 hcsn-stationary-rate-r8-20261230-v1。清单绑定 source 字节、原 FIELD 身份及包装，清单自身由外部已发布 SHA256 绑定。原未知 Colab 请求完全隔离。

## 两进程资源

只使用当前 runner parent 和它唯一创建的清洁 Python worker；runner 不再套第三个包装子进程。parent 与 worker 的所有线程在 gate 前固定到同一个可用逻辑 CPU，并逐线程回读。

parent 固定上限为 256 MiB，worker 为 768 MiB，都是实际 RLIMIT_AS 硬软上限。若现存 parent VmSize 超过 256 MiB，立即在科学前拒绝，不自动采用更大 B。仅在 parent 满足这个预先声明的固定条件时，两个科学进程地址空间上限之和为 1 GiB；这不是宣称预留或实际消耗了 1 GiB 物理内存。

为避免 parent 先锁死硬上限而阻止 worker 取得 768 MiB，先对 parent 设置 256 MiB 软上限并保留已准入旧硬上限；fork/exec worker 后，parent 将硬上限也锁为 256 MiB。worker 在 gate 前独立锁定 768 MiB。任何继承硬限不足都拒绝，不能绕过系统限额。

worker RLIMIT_CPU 固定为 soft 185 / hard 190 秒，作为额外 CPU 兜底。parent 在 worker 创建之后，以当前已用 CPU 的向上整秒值为基准，分别加 60 / 65 秒设置 soft/hard 上限；这是 parent 的附加 CPU 额度，不冒充整个云任务总 CPU。双方 RLIMIT_FSIZE 均为 64 MiB 单文件硬上限，最终 ZIP 仍须通过 32 MiB 额度。

源码不创建其它科学子进程。宿主服务与平台控制器不在这两进程声明中。实际 VmSize/VmRSS/VmPeak、ru_maxrss、CPU 秒数、线程 affinity 和所有 soft/hard 限制均保存。

## 先验握手与唯一启动

默认 inspect 只检查文件 SHA、已安装 CPython 环境、round-to-nearest、输入与资源快照，不修改资源，不导入科学模块，不分配云资源。

execute 要求全新 work 目录和全新归档路径。parent 将缓存的精确 FIELD 和全部固定源复制到自有记录目录；worker 读取该输入副本并再次校验。SOURCE_SNAPSHOT 各文件与清单逐一比较，原输入 FIELD 不重新生成。

worker 创建独立 session，PGID=PID。它记录 PID/PGID/Linux start_ticks、manifest SHA、实际资源和科学模块尚未导入的状态，随后等待唯一管道字节 G。parent 在核验两侧资源并落盘 RESOURCE_HANDSHAKE 后，只写一次 G。worker 复核 owner、握手和源身份后才进入 qualifier。

parent 先保存 gate 意图，再写字节和记录次数。若宿主在两次落盘之间消失，旧持久记录只是最后已保存观察，不能据 gate 次数 0 推断科学从未启动。应恢复同一请求的 SCIENCE_STARTED、终态和平台记录，不重派。

PR_SET_PDEATHSIG=SIGTERM 与 parent 身份检查用于 owner 消失时的清理。它不是云 lease 已释放的证明。

## 时限、失败和回收

核心科学 Budget 为 180 秒。qualifier 在正常完成时把关闭日志和最终源码复核也计入 180 秒接受门。worker 的外层 240 秒从创建前的 deadline 开始计，包含最多 30 秒 ready 阶段；不是 ready 结束后再加 240 秒。

到期仅向本请求保存 PID/PGID/start_ticks 全部匹配的进程组发 SIGTERM，等待 3 秒；仍存活才发 SIGKILL，再等 10 秒。额外清理宽限不允许增加科学查询或接受超时结果。进程组在发送前已退出时，记录该事实并回收；身份不匹配就停止发送，标记未确认回收。没有按名字 kill、扫描他人任务或清理共享 SSH。

正常成功必须同时满足 worker exit=0、RESULTS.accepted=true、源/执行身份一致、worker 终态资源限制和 affinity 一致、worker 已回收，以及归档完整且不超过 32 MiB。数值门、机械完成、资源与归档门分别保存。

SIGKILL、宿主失联、磁盘故障或超出文件额度可能使最终结果不完整。已有 stdout/stderr、gzip sync-flush 前缀、JSON/临时文件、源副本与输入全部保留。原始资格失败、清理失败和归档失败不自动重试、不删记录凑额度。

包装器始终记录 allocation_release_claimed=false。只有后续正式 HeptaRuntime collect/release 回执才能确认云资源释放。

## 完整原始归档

STATIONARY_RATE_R8_V1.zip 包含该自有 work 树的全部实际文件：原输入、源码副本、逐步日志、字段、RESULTS/SUMMARY、资源握手、worker 终态及 stdout/stderr。RAW_ARTIFACT_MANIFEST 绑定每个入包文件的字节数和 SHA256。

ZIP 自身的摘要和最终包装回执在压缩后另保存并输出，不把它们伪装成已包含于自身哈希的循环对象。超过 32 MiB 时保留原 ZIP 并明确拒绝；不截断结果。

builder 只生成可审阅明文 Python 源与原 FIELD 文本，不下载或安装依赖。manifest 全文与摘要、科学源和包装源均先发布再审。只有根代理准入后才构建 execute；当前工作仅包含源码/AST/SHA 核验。

