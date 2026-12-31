# Unsmoothed32 pocket4 一次运行与持久原件协议 V1

状态：SOURCE_ONLY；具体 BUILD 只处理源码、AST、身份和参数。科学执行必须另有 ROOT 对本轮 RUN 的授权。
请求固定 ndu-unsmoothed32-pocket4-ca8ebade3ce1-v1；所有路线累计至多一次，当前科学调用为零。
原本地109件草稿已封存 d27231d0b3f4ab956d2199919560a40c90d30ed6，BUILD=0、科学=0、没有AUTH。
本路线改绑已配置 pocket4，现有 /usr/bin/python3.14 实际3.14.4及18项环境身份；历史云错误不代表永久不可用。
不触碰自然46、旧镜像、原生测试或其他 UNKNOWN 作业。

## 1. 原科学与唯一入口

完整 a886fddf6a2ee33cd41e553737893ebdb295e6be 中91文件逐字置于 science/。
原 SOURCE_FREEZE_V2.json 仍绑定87 payload，SHA256 为
3643d8914405306692bfdc2c6fbfe1300376c64bf5ba86d420b2727d826f06d9。
不修改任何候选、fixture、参考、错误门限、JSON writer 或预算。
唯一科学 CLI 是原 RUN_QUALIFICATION.py --bundle science --freeze-sha256 原SHA --output 新science目录。
Python 使用当前 pocket4 实测绝对路径、完整 sys.version、18个解释器/标准库/共享库文件身份。
未导入 NumPy、Torch 或任何科学模块来构建 RUN。

32次公共调用依次为24行、4点、4批次；期望11返回和21指定拒绝。
固定135原件候选封存完成后，才有8次 exact-row 与2次 Decimal110参考。
68个完整批次行仅在原字相同后复用既有行参考；76完整行不称76独立自然样本。
外层检查器只读取原始 JSON、完整SHA/引用、保存计数与名单，不重新调用候选或参考。

## 2. 时钟与完整进程树

原 q_clock.Clock 独占科学子进程 SIGALRM：240秒共享科学期，最多30秒清理，总上限270秒。
它明确拒绝已有 timer。新 science_child 不预装第二个 timer，以免在首个科学调用前制造 EXISTING_ALARM。
进入前检查不存在 timer；返回后检查原钟已disarm，并以单调钟核外层270秒。
父监督器复用已通过 Direct13 的 completion_supervisor 原字节。
deadline_seconds 取270减父进程已耗时；cleanup 保留其原5秒边界；任何超时均不能通过。
驱动器持久 alarm/monotonic 上限288秒；外层 capture 包含末端归档，上限300秒。
没有新科学重试、失败换例或重建输出。未知启动只观察原进程，不推出零调用。
父子及最终 capture 均要求真实 waitpid 的 ECHILD；只有完整退出后才收取最终目录。

## 3. 真实资源与容量

CPU affinity固定0，AS硬限额512MiB按进程实施；没有本任务 aggregate cgroup内存帽的证据，字段保持false/null。
科学单文件 FSIZE硬限额8MiB。原 science目录64MiB/256文件，正常207、允许250，包含partial和manifest。
外层父进程 FSIZE为108MiB以允许完整ZIP；不能把该值描述为科学文件帽。
actual目录含原科学、两份科学流及运输原件，累计84MiB/288文件：
64MiB科学 + 至多2×8MiB科学流 + 4MiB运输余量。
两个独立host流分别4MiB，CAPTURE_GATE另至多32KiB；整个冻结源码含控制件至多4MiB。
完整归档展开上限100MiB/448成员，ZIP上限108MiB；整个worker原件+源码+ZIP+收据上限208MiB。
执行与metadata BUILD均要求任务目录所在文件系统至少512MiB可用。
新三个owned根均为 /home/alex/.local/share 下本任务独立目录；完整远程H调用另请求CPUQuota100%和MemoryMax1GiB。
在实际自有cgroup证据未核前，仍只声称进程级AS，不把请求值填成实测aggregate帽。
这些目录/ZIP/host容量由有限扫描和末端验收实施，不冒称磁盘硬quota或所有失败都能继续写完整诊断。
原科学writer独立实时检查64MiB；容量本身失败时保留已写原件与首错，不截断成成功。

归档保留源、actual、host每个完整原始字节，按Path.parts确定顺序。
内存归档同时保有≤100MiB payload和≤108MiB ZIP；最坏另一次ZIP缓冲及最大8MiB成员读回仍受父进程512MiB AS门。
任何实际分配失败按原首错保留，不升级内存限制。
源级容量推导只说明有限输入边界，不声称已经实测通过。

## 4. 原件归档与有界取回

CAPTURE_ONCE 在同一H调用内，子树退出之后生成非空ZIP，逐成员有界解压核CRC/长度/完整字节，再核原件未变。
producer返回之前，ZIP、ARCHIVE_RECEIPT、完整actual/host/source均已在自有远端目录保留。
一次外部 ORCHESTRATE 只发起本轮稳定key；仅观察返回的原job id，不换key、不自动retry。
完整权威终态及两流读取之后，严格验证单一receipt，再读取该确切ZIP和receipt。
文件native file_info给完整size/SHA/version；每次binary_read绑定同一版本、固定offset和至多65536字节。
每个base64原字节块创建私有Git不可变JSON对象并全文逐字读回；全部块和最终同版本身份齐全后记录Git字节交付完整。
JS只核native版本、offset、长度和源receipt全SHA相等，不冒称其自己重新计算完整ZIP SHA；ROOT可独立重组验证。
无H status私有nonce或SSH目标进入公开carrier；原始私有控制响应仅保存到私有orchestration缓存。
累计读取上限108MiB/1728ZIP块，加一份至多65536B的receipt；不读任意其他路径。
捕获的外层两流各至多65536B；host原两流另在ZIP中按原4MiB各项计量。

本地执行器offline，Library的本地上传接口不能把远端路径当Codex本地路径。
因此本路线的delivery_status明确为TRANSFER_GAP，Library状态PENDING；完整Git字节链单独报告，不冒称Library已保存。
在本地恢复后可仅数据物化同一原ZIP/receipt并保存Library，不再次计算科学。
若任一读取/保存失败，保留已取得块和原远端ZIP，未取得部分明确缺口，绝不为转存重跑科学。
Git对象写入不是branch/ref改动；之后仍由唯一publisher按正常FF发表准入范围内原件。

## 5. 源绑定与实际验收

BUILD从q_contract的字面列表及原OUTPUT_LIMITS重建207/250/135集合，不import任何科学源码。
完整91来源先按bytes/SHA/Git逐件核；生成transport freeze、RUN、INV和BUILD收据后不再重建。
ROOT授权必须含完整source packet Git blob、RUN SHA、请求、max1和PER_PROCESS_AS_ONLY范围。
源码与环境执行前后逐字相同、实际exit0、ECHILD、原科学207集合及全部引用/保存计数、完整远端Archive与可核的Git原字节载体齐全，
方可提交ROOT实际资格审阅；Library未保存时交付缺口仍另列。pending原source标签保留，实际接受另记。

producer认证、自然校准、理想head误差、完整host成本及聚合内存仍未知。
两个点为合成法定预测输入，不改写为真实自然模型质量提升。
