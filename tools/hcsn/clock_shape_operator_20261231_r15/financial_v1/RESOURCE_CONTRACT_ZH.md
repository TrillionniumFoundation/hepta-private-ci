# R15 金融五矩资格的独立执行合同

## 固定科学源与当前状态

科学驱动固定在 7883ea30eff7ac4b747c76b915f725e2df631d3b，七份科学源由 4b141a8ebc9970b5ea700fe4d8b69dd658c14296 的 SCIENCE_SOURCE_MANIFEST.json 原字节绑定。该清单 2,414 B，SHA256 c8a5193fb86e83b8423a0c958a320f7d59ac6f1c112c18e4e44238d721bdc081。驱动 35,223 B，SHA256 1989317b551499e98c72866369a8b2e53cca0da6fb551f262d634f373c595bcb。库、目标、三个 C、三条 rate、两种存储格式、13 项总门均不改。

本增量只冻结包装与输入合同，并做标准库 AST/hash。当前新金融科学调用、四次 solve、字段写入、真实 wrapper/builder 执行均为零。AST 中完整拼接的 Colab 源预览不是已运行的普通输入构建；后者仍须实际复制和逐字校验四份原件。执行须另有根审和正式资源准入；不需要再次请求用户授权。

## 时间和 CPU

科学时钟保留驱动最早 ENTRY_STARTED，并共享给核心、旧字段准备器和 clock 编辑器。上限为 120 秒，最多四次 solve、349 步；失败不能重置时钟、追加调用或换目标。

独立 worker 从父 Popen 尝试时点计最多 180 秒，包含最多 30 秒 readiness。父实际监督取 spawn+180 与 payload 最早入口+210 的较早者。worker 入口还有默认且未屏蔽的 SIGALRM，期限取自身 180 秒与整个入口剩余期限的较早者；它不会延长父监督。worker CPU soft/hard 为 150/155 秒。

整个 payload 从首次导入后的最早单调时点起有默认、未屏蔽的 240 秒 SIGALRM；wrapper 只使用继承时点的剩余时间，不重置总钟。该 240 秒覆盖源物化、输入核验、门前准备、科学子进程、回收、原件归档、每个 ZIP 成员读回和最后收据。bootstrap 源准备另有 30 秒门；parent CPU soft/hard 最终为 60/65 秒。入口+210 后留至 +240 处理回收/归档，实际仍以最早总钟为准。

若进程被硬限直接终止，只能归档已经持久保存的前缀和外部终态；不能保证在 SIGALRM 后补写最终收据。正式 Colab profile 的 600 秒外部边界单列。源准备、plan、execute、collect 和传输的墙时另计，不计作内部科学时钟。ROG 回退必须实际使用 240 秒外部监督，不用平台默认值代替。

## 内存与一字节准入

父入口 AS soft 256 MiB，保留继承 hard 直至生成 worker；继承 hard 必须至少 768 MiB，不能自动突破它。worker 实际 AS soft/hard 768 MiB，父生成后再把 hard 降至 256 MiB。所有自有线程同一个实际允许 CPU；每进程 FSIZE 为 3 MiB、CORE=0。科学门打开时两个自有进程合计 AS 上限 1 GiB。这不是整台云主机、kernel 或代理进程的 aggregate memory 声明。

子进程 preexec 即设置 PDEATHSIG=SIGKILL 并实际 PR_GET 读回、检查父未变；exec 后再设置/读回一次并核父 PID/start_ticks。worker 创建新 session，父记录 direct-child PID、PGID、start_ticks。worker 在任何科学模块导入前校验十份实际源文件和四输入，写 READY 后等待唯一 G。父自身 AS hard 已收紧且 READY 含实际资源/源身份匹配时才发送 G。源码/输入门再核一次后才写 SCIENCE_STARTED 并进入原驱动。

Popen 尝试、真正调用进入、返回、未知分别记录。若调用返回未知，worker 数量保持 null；G 尝试开始至写入确认之间，科学尝试计数也保持 null。不能把缺目录、缺回执或传输超时写成零启动。

## 观察、终止、回收

父所有退出观察使用 waitid(WNOWAIT)，不以 poll/wait 提前回收组长。TERM 和 KILL 均在组长尚未回收、PID/PGID/start_ticks 与本请求匹配时发给该自有组；TERM 最多等待两秒，随后 KILL，最后 wait 最多八秒且不得越过既定清理窗口。只有完成组信号后才 wait。回收后仅做 killpg(...,0) 的只读组缺失观察，不对可能复用的组再发信号。

每个 fd 关闭、日志 flush/fsync/close、身份观察和清理异常各自捕获记录。某次 close 失败不能跳过后续清理。无返回的 Popen 不假写已回收；身份无法恢复时如实保持未知。默认总钟终止父时，PDEATHSIG 对 worker 发送 KILL，但不能凭此假造成功 wait/reap。

## 源文件与普通输入

EXECUTION_SOURCE_MANIFEST.json 绑定七科学源、wrapper、原科学清单九项，连同它自身构成实际十文件源树；自身 hash 由 payload 参数绑定，不做自引用 hash。worker 和父检查完整文件集合，拒绝额外文件、符号链接、硬链接、路径逃逸。普通四输入逐件核完整字节和 SHA，前后再查；不宣称扫描平台输入目录的其他未消费内容。

四原件为 COMPACT_FIELD.json 1,003,249 B、VERIFICATION_RESULT.json 11,081 B、R11_RESULTS.json 179,016 B、DOMAIN_RESULTS.json 597,456 B，总计 1,790,802 B。全部来自已有固定原件，不产生新金融 oracle、重新提取或重新求解旧 FIELD。输入不是压缩编码嵌入 Python 源。

独立 builder 只用标准库、单 CPU、AS 256 MiB、CPU 15/20 秒、默认 25 秒 alarm。它把四原件复制至新自有 0600 普通文件并逐字读回，产生 hepta-private-input-manifest-v1，再校验普通文件源在构建期间未变；wrapper 本身不在 builder 中运行。完整 plain Python payload 必须满足 262,144 B、实际 AST 和源码清单读回后才 plan。

已实现的正式接线为 Colab private CPU600：--private-input-manifest、--colab-private-inputs-cpu600-v1、--colab-resource-profile private-ml-cpu600-as16g-art96m-v1、--timeout 600。维持单输入 4 MiB、总输入 8 MiB、普通输入 ZIP 9 MiB 原门。实际 payload 核对平台输入/进程 attestation、绑定 task、真实 code SHA 和四输入 inventory；actual profile 单列，不把 profile 的 AS16GiB 当成本模型用量。

首先 fresh 检查 Colab/Kaggle 正式能力、身份和资源，不能把历史 unavailable 当本次结果。当前 bootstrap 只实现已审的 Colab 普通输入与 ROG 普通文件路径；若 Kaggle 正式接口可接本包，须先冻结可审接线，不推测其支持或把 ready 自动当拒绝。只有两云在科学提交前明确不接受本固定任务，才能按已批准路径一次 ROG 回退。任何提交 UNKNOWN 都只恢复原身份，不切 provider 重派。ROG 工作及输入根须属于当前账户 home/work/hcsn-audit-3c210f35677b，并由实际磁盘检查拒绝 /tmp、tmpfs 和伪文件系统作为唯一原件位置。

## 完整原件、大小与终态

正常科学原件最多 36 件：18 字段、9 journal、4 五矩表、ALGEBRA_CONTROLS、LAST_SCIENTIFIC_PREFIX、可出现的 LAST_FACTORY_PREFIX、RESULTS 和 ARTIFACT_INDEX。加上 9 份正常 wrapper 原件、10 份源/清单、2 份 bootstrap 原件，正常上限 57 件；异常 pending、OUTER_FAILURE 等仍按实际保留，扫描上限 160 件。字段合计应为 216 B；不能把只有字段文件而无全局总门的运行称成功。

原科学单件上限为 3 MiB-8192 B、总量 30 MiB，journal 最多九卷、1,500 事件。wrapper 全原件扫描上限 31 MiB，科学前实际要求至少 96 MiB 可写磁盘。所有原件完整放入固定 12 个 ZIP_STORED，单卷不超过 3 MiB、合计不超过 31 MiB；不切断原文件、隐藏残差高阶或丢失败记录。未使用卷是明确空 ZIP。所有成员逐个重新解出校验姓名、长度与 SHA，不能只核 ZIP 总 SHA。

正式平台收集为 12 ZIP、R15F_RECEIPT、R15F_BOOTSTRAP_RECEIPT 及两份平台 attestation，共 16 件；ROG 没有两份 Colab attestation，因此是 14 件。最终主收据最多 256 KiB、bootstrap 收据最多 128 KiB、两 attestation 各最多 64 KiB，和 ZIP 总量合计低于 32 MiB。平台 96 MiB artifact 限额不能用来扩大本任务 31 MiB 原件门。

归档中的 WRAPPER_STATUS 是归档前快照，最终归档身份与实际时钟写在外部 R15F_RECEIPT；完成 ZIP 后的 COLLECTION stdout 及 bootstrap terminal stdout 都不在 ZIP 内，必须另存原始标准输出。最终准入同时要求 13 科学门、18 实际字段/216 B、完整源/输入后查、四 solve/349步及各项原计数、worker exit0/reap/组缺失、全成员归档读回、最终收据成功、两个 post-ZIP 终态与外部 exit0。源包科学门前失败仍提供显式失败占位 ZIP/收据；占位不能通过。

此合同只覆盖固定理想金融场的五矩、给定 rate/Fano 的解析参数字段及其数值误差；不声明通用模型训练优势、语义泛化、HIA 部署或旧 UNKNOWN 请求已完成。
