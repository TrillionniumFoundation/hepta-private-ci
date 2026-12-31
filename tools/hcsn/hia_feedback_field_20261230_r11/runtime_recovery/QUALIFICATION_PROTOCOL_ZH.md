# Observer 隔离功能验证：冻结入口

## 本轮目标与来源

入口 qualify_observer.py 只在已经准备的 ee6104c5008e589a57405c9857360b9ac10e8391 隔离 runtime 快照上验证原 process_record_observe 提案。完整七文件的实际 rustfmt 字节已发布 cc54160cc26b078e40b036b5f15f0f4360ed388f；输入清单列出全部 922 个实际文件（919 个原文件中四个替换，另加三个）。

原 RAW6 准备仍是失败：其源码应用与 fmt/fmt-check 实际通过，只有 nextest 下载超时。入口要求那份完整失败收据的固定 SHA，重新枚举实际源集合，要求恰为清单的 922 个常规文件；拒绝额外/缺失文件、symlink 和非普通条目，然后核对全部实际源，并单独消费已完成正式上传、哈希匹配的官方 nextest 0.9.137 归档。不会将失败准备改写为成功，也不会执行或重提仍为 UNKNOWN 的工具下载请求。

冻结时只对 qualifier 作了 AST 解析，未运行该程序、编译器或自有夹具。已发生的源码下载、格式化、身份复核与失败成本另有原记录。

## 固定执行资源与适用宿主

本入口对应 ROG 的 systemd transient scope：CPUQuota=100%，MemoryMax=4,294,967,296 B，外监督 timeout=1,860 秒，nice=10。它主动读回 cgroup v2 的 memory.max 和 cpu.max，必须精确观察 4 GiB 与一核；不满足即在编译前拒绝。进程继承的可用 CPU 中只选最小一个，并读回单 CPU affinity。

这是 **cgroup 总内存硬限**，不是进程地址空间之和。Python 父进程的 RLIMIT_AS 软限为 256 MiB、硬限为 3.75 GiB，以便其子进程合法设置 3.75 GiB 的独立软硬限；每个命令后代继承此独立 AS 限。独立 AS 限不宣称等于总内存，也不能替代 cgroup 限。整个编译树只允许 CARGO_BUILD_JOBS=1。

工作前至少需 6 GiB 实际空余磁盘；source 与安装服务目录不作写入，target、测试临时目录、工具二进制和日志均在本次独占输出目录。保留 RLIMIT_FSIZE >= 1 TiB（或无限）是因为一个固定测试创建 1 TiB 逻辑长度的稀疏文件；这不意味着写入 1 TiB。该夹具和 target 不加入产物 ZIP。

验证总门为 1,800 秒，含最终日志归档；单命令至多 900 秒，所有命令共用同一个绝对截止时间。1800 秒超时后只作限定收尾并拒绝成功，外层 1860 秒监督继续有效。此入口没有运行在本地的 2.5 GiB 配置；若未来需要本地执行，应先固定相应真实资源实现，不能把这里的 4 GiB 合同悄悄换掉。

## 固定命令与通过范围

Rust 固定 1.95.0，cargo-nextest 固定 0.9.137。清除全部继承的 CARGO_PROFILE_* 后，只设置冻结的 DEV_DEBUG/TEST_DEBUG 两项；同时清除外部 Rust wrapper 和 RUSTFLAGS；设 umask 022。DEV/TEST 的 debug information 明确设为 0，以限制构建产物；仓库 opt-level、debug assertions、overflow checks 不改。因此这是有限功能资格，不是完整 release 资格。

顺序固定为：两个工具版本检查；no-default-features 下的 locked all-target cargo check、clippy -D warnings、nextest --lib list 与 run；随后 all-features 下重复同四阶段。每阶段必须通过才进入下一阶段。nextest 列表必须与清单的 18 个完整函数名精确一致，拒绝 ignored 测试；每次 run 使用单测试进程并发、retries=0、no-fail-fast。计划总计 36 次函数执行，不能把未启动、未完成或 UNKNOWN 的阶段记成已通过。

测试只接自有临时文件/配置，不读取活的控制器 JobRecord，不发 SSH、远端进程或科学请求，不安装服务。完整全仓回归、release bins/examples 和其他发布门仍不在这 18 函数范围内。即使通过，observer 也只给 status_authoritative=false 的保留记录视图，不能制造远端终态或证明原任务没有执行。

## 启动、进程身份与回收

每个命令记录 Popen attempted/returned 和实际 PID；未返回对象时 execution_count 保留 null，不能推断零启动。pre-exec 设置 PDEATHSIG=SIGKILL 并 GET 读回，复核父 PID；握手同时传回子进程 PID/PGID、AS/CPU 限和 affinity，与父方预期逐项比较。

等待使用 waitid(WNOWAIT) 观察 leader 退出但暂不回收，保持原 PID 未释放。所有 PGID 信号均在这个锚仍未 reap 时发出；先对自有组 TERM，再 KILL，最后 wait。reap 后只观察组是否消失，不再向可能被复用的 PGID 发信号。回收段屏蔽 ALRM/TERM/INT 以完成日志和 wait，然后恢复原掩码；最终仍受外监督限制。若任何 close、signal、wait 或组消失确认失败，阶段不得通过，错误逐项保留。

父级 signal/deadline、子级资源与回收事实必须来自实际收据。不能仅输出预期字符串作为资源证明。

## 原件和身份

QUALIFICATION.json 在阶段之间持续原子替换保存，失败前缀不覆盖成成功。收尾将其固定字节保存为 VALIDATION.json，并与实际 qualifier 源、完整 stdout/stderr 一起写入 OBSERVER_QUALIFICATION.zip。ZIP 上限 32 MiB；超过就拒绝归档通过并保留原文件，不截断日志冒称完整。COLLECTION.json 单独记录 ZIP 身份、逐成员 SHA、包含归档的墙时、最终源身份和最终验收；它不自嵌入 ZIP，避免循环哈希。

源文件集合与 nextest 二进制在使用前后复核；记录工具源 SHA、CPU 时间、子进程 maxrss 和磁盘余量。maxrss 是系统报告的子进程峰值指标，不被误称为整棵树的聚合峰值。原件在执行后通过原请求收集，立即保存 functions store 与 Git，/tmp 只作为可重建缓存。

具体入口参数：

    python3 qualify_observer.py eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e

唯一请求身份在提交执行时固定，未知只恢复原输入和原身份。程序独占输出目录拒绝重复启动；失败后不换目录自动重跑，先保留失败并报告其范围。

## 启动前增量准入

根审阅后的窄修正仅增加真实源集合/普通文件检查，并清除全部继承 CARGO_PROFILE_*。QUALIFIER_ADMISSION_PATCH.diff 保留相对 650ae158 的最小源码差异。源与测试公式、36 次计划函数执行、时限和资源预算均不改变。

launch_observer.py 先读取固定路径的原始 qualifier 字节，核对上述新 SHA-256，再直接编译并执行同一份已经核对的字节；不重新读取另一个代码版本。远端写入及运行使用本任务自有路径，正式启动前还须完成原 nextest upload 的 commit 并核对完整归档身份。
