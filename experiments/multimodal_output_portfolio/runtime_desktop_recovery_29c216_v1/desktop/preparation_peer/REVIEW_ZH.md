# Desktop V2 独立准备源码增量审阅

## 结论与范围

**ADMIT_SOURCE_ONLY_PREPARATION_V2**。在本次完整差分与来源核对范围内，没有发现阻止 V2 安装、CONTROL prepare 元数据生成及其后唯一环境准备的确定源码缺陷。这个结论只准入新的准备源码；没有调用下载器、pip、模型、F/R、H 工具或任意候选函数，也没有将准备成功、网络可用性、当前资源余量或 first F 成功写成已发生。

正式科学根为 `runtime_hia_desktop_projection_v2/science`，SOURCE_MANIFEST 4897 B / `1fbd42eaedb4e8a6ecb3a612c021a7eecc403b63976d84b421369cec566c48b1`；完整源码 ZIP 128553 B / `4b55a71d83da2799cf9469a87c3d81efd7058abdd8d25d9d00d811c370faee82`。39 payload 与 40 ZIP 成员逐字核对，27 Python 仅 AST/compile；安装器另 1 AST。完整身份、ZIP CRC/EOF、差分与保存 metadata 共 231 项通过。检查器没有导入候选，实际进程 exit 0、stdout 107 B、stderr 0，耗时见原 PROCESS.json。这些是元数据检查，不能称为 231 次环境实验。

本次继承既有两份独立 V1 源审：`repo_audit_desktop_projection_peer_v1/HANDOFF.json`（956ae5c7…）与 `repo_audit_desktop_projection_fr_peer_v1/HANDOFF.json`（d04bf77b…）。本报告不改写它们，也不把其 source-only 结论追认为 V1 实际通过。

## 原失败及新命名空间

V1 的实际 job `1a2bc4a9910-49c7-73ec` 保持失败。REPORT 17127 B / `35882d314175e68320800d2662101deb9a8001208cf3bcc1dc8c2dea93eb6a05`，RECEIPT 854 B / `c674c71cdd0e62082d3234cd18704fe22dad1d6e948669d8d98c1fab0dd2474c`。本次将作者 provenance 中六份 REQUEST/START/STATUS/LOGS/REPORT/RECEIPT 与根保存原件逐字核同；正文中的 commands=[]、model_calls=0、target_reads=0、passed=false、18 个下载记录、4615155 个接收字节也作了保存数据关系检查。这里没有重新运行或重分类旧下载。

新根是 `/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v2`。安装、CONTROL prepare、真正 prepare 及之后每行 F/R 均使用显式 V2 root/key。旧 wheelhouse 的允许访问范围只有原固定 39 个文件名及已固定 SHA 的两份失败 REPORT/RECEIPT，没有任意缓存扫描或原件覆盖。

## 四处科学差分

1. `controls/desktop_prepare.py`：新增失败来源读回、精确完整旧 wheel 复用、read1 小块读取和对应实际账本。
2. `controls/desktop_io.py`：只改固定 REMOTE 为 V2。
3. `controls/desktop_contract.py`：只改 prepare/F/R 的 V2 key；路径由 REMOTE 派生。
4. `DESKTOP_ENVIRONMENT_CONTRACT.json`：新增显式 network_recovery、公网读取方式说明、准备说明及 shared_root。

其余 35 payload 全部原字，包含原 F/R 数学、全部 13 encoder 依赖、normal 准入、typed 保存与独立读回、ep_entry 的数值/资源门。完整合同比较也核定：39 个 wheel 的全部 URL/大小/SHA/metadata、39 包、15 模型资产、11 Transformers 源、原资源 limits、base interpreter 要求、repair_only 范围均不变。未用摘要代替整个嵌套对象比较。作者 `metadata/V1_TO_V2.patch` 与从两完整目录独立生成的四文件差分逐字相同。

## 旧 wheel 复用的实际门

`previous_preparation`（desktop_prepare.py 348–390）先读固定 SHA 的旧失败 REPORT/RECEIPT，要求真实旧 job/root/MF、report 与 receipt 对应、旧 passed=false、无 pip/模型/目标，并把两份完整原字写入新 WORK。旧条目的 complete 只记历史，不作复用条件。

`reuse_wheel`（393–459）只接受当前 regular、single-link、当前 uid、0600、无 symlink 路径、有限长度的指定文件。先以完整读到 EOF 的 SHA 核同原 recipe；不完整或异字仅登记一次新完整 GET，旧文件不续写。完整匹配后，重新以 O_RDONLY/O_NOFOLLOW/O_NONBLOCK 打开原件，创建新的 O_EXCL 目的文件。逐块复制再次计算全 SHA/长度/EOF；比较旧 fd 与路径的 dev/inode/size/mtime/ctime/mode/uid/nlink，fsync 新文件，再完整回读新文件并同步目的目录，最后复核旧 metadata。

复制中失败不会退回网络重试；失败的记录与新目的前缀保留。读取导致的 atime 不在不变性声明中；这里认证的是字节及显式 token 字段，不声称整个文件系统没有副作用。原报告中两份全长但未后验完成的文件，只有本次完整身份验证通过才可能成为本次新复制输入，绝不被追认为旧成功。

最多复制 289775794 B 的完整固定 wheel。无 1.49 GB 模型权重复制或新下载。原模型目录的 15 资产与最多五个允许缺失小文件，仍走原独立身份与 create-only 门。

## 下载、资源、失败与收尾

`download`（260–344）记录任务进入、opener 进入、实际 response、读次数、bytes_received、EOF 与全文件后验。每次 HTTPResponse.read1 最多 65536 B；连接时 socket timeout 为 min(60, 原 work 剩余时间)。状态必须 200，无 Content-Range，identity 编码，存在的 Content-Length 必须精确；原 HTTPS/重定向 allowlist、最多五次重定向、四线程、最多 44 次初始请求、零自动重试保留。每次读取前经过同一 work/组合 CPU 检查。read1 和有限 socket timeout 不是网络成功保证，也不单独等于整个请求的 deadline。

成功要求所有新任务 complete，实际公网字节精确等于新计划文件之和；最大公网 body 289804235 B 不变。下载计划在发出请求前写入并读回。旧接收字节、新只读扫描/复制字节与新公网字节分账。复用的 wheel 不再 GET；所有固定 wheel 仍须在 pip 前完整 SHA 与原 metadata 准入。

原 work 900 s、closing 120 s、total 1020 s、normal 1080 s、父 AS 4 GiB、CPU soft/hard 240/270、组合 work CPU 225、成功 closing CPU 235 均保留。原五个安装/环境子命令及其独立上限不变；全进程 CPU hard 保守和 495 s 是上界，不是声明实际消耗。旧 CPU callbacks 与最终 archive/receipt 后的成功检查原字存在。ThreadPool 的等待也受同一绝对 closing 硬退出约束，不会为失败另给完整工作期。

`dio.Budget` 在 work deadline 首先锁定 closing deadline 并武装硬退出，再抛 WorkExpired；重复 close 不延长。到 closing deadline 直接非零退出。正常成功路径需要完整源后像、原报告、32 MiB 内的完整元数据 ZIP、各成员 CRC/EOF/SHA 读回、receipt、stdout 与最终时钟/CPU 检查。硬终止只保证此前已 fsync 的可用前缀，不能保证一定生成完整最终 ZIP 或 receipt。没有给此新源码扩展零 stderr 成功规则或静默抑制错误。

共享树 6 GiB/50000 文件、当前空闲盘 8 GiB、MemAvailable 20 GiB 是原实际准入门；本次未读取远端资源，也不把这几个数写成已预留容量。

## 可直接交根执行的准备入口

source 外 `controls/INSTALL_SOURCE.py` 6889 B / `5cf2ff271643bf70b29ede4a61c095ef0c5c5495c86422e7c45271e0720c26c0`，相对旧安装器只改 root、完整 ZIP 大小/SHA、MF SHA。其 create-only 或既有同字、40 件完整写入/读回、27 AST、prepare-only intent 逻辑未变。

`metadata/NORMAL_INSTALL_REQUEST.json` 178739 B / `a51b7de055488cbd750541c4f40e906793865c053392f1910ad3ae082abe7c18` 的 argv 中安装源与原文件逐字相同，stdin base64 解回完整 128553 B 源 ZIP；其余正常资源参数与 V1 同字，仅 key 更换。`metadata/NORMAL_CONTROL_PREPARE_REQUEST.json` 797 B / `b677a79a32d84f91c5054278ddf1b990a40a964ce98a2f4a36cd16aa1271d9f0` 仅改新 root/key/MF，固定 PREPARE_INTENT 的 SHA 与原字吻合。

合法顺序为根安装该完整源、执行 CONTROL prepare 得真实 PREPARE_BINDING/REQUEST，随后根按原唯一 V2 prepare key 执行。CONTROL 只生成元数据，不发服务或模型。之后 F 的真正前提仍是新准备的 complete normal、REPORT、SHARED_INVENTORY、RECEIPT、全 ZIP 和当前环境/模型身份；任何 null 模板、旧 V1 失败 job 或单独 metadata builder 输出都不能替代它。

本包没有批准尚未完整复审的 source 外 V2 FORWARD metadata builder。F/R 科学源继承关系已核定，实际新 F 请求及其真实准备 job 由根后续绑定。此报告支持先推进环境准备，不要求新增纯 fixture，也不扩展科学调用矩阵。
