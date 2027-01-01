# Gap22 本地运输 V1：源码草稿与一次运行合同

状态：SOURCE_ONLY_PREBUILD。本文和新运输源码尚未做 metadata BUILD、AST、科学调用或结果读回。原 45 件科学文件逐字复用已接受的 packet 28892789db6e76fc87d64dcaecc3e12a669e202b；ROOT 源码接受为 12c05d64e8682a4f02b94154d3434038f5c8e38f。新来源目录、解释器和运行 AUTH 必须另行由真实 metadata BUILD 绑定后审阅。

## 固定科学与入口

本轮只运行原 22 次候选（P01..P08、R01..R14），先封存并逐字读回 119 个候选原件，才导入原检查器及独立参考并调用 8 次。正常 180 文件、允许失败集合 196 名称、62 事件、829/824 原语尝试/完成、1683/1681 checkpoint 尝试/完成、2340 参考步骤均来自原冻结账本。不得增加预热、fixture、参考、候选、根求解、有限差分或模型调用。运输检查只读已有原值，不生成第二份参考。

唯一科学 CLI 使用原 RUN_QUALIFICATION.py 与参数 --source-root、--output、--freeze-sha256。原 freeze 为 12776 B / SHA256 11af101ec6f957a94d80c11f8e9ca8894e6cb5a670b73206bf41979df50548a2。两个原 Python 包根由原入口自己设置，不改 init 或依赖。科学原文件不继承运输源码的当前状态，也不把 SOURCE_ONLY 历史标签改成已执行。

固定准备根为 /tmp/ndu-gap22-local-transport-ca8ebade3ce1-v1；actual 和 host 分别为 /tmp/ndu-gap22-local-actual-ca8ebade3ce1-v1 与 /tmp/ndu-gap22-local-launch-ca8ebade3ce1-v1。request 为 ndu-gap22-local-ca8ebade3ce1-v1。全路线科学上限 1、已发生 0。源码、actual、host 不能重叠；actual、host 必须 create-only。ROOT 正 AUTH 在完整具体 RUN 后另封，必须含原 complete_source_packet_blob、request、run SHA 和 AS-only 范围。

## 时钟与真实资源范围

科学子进程只使用原 Phase：180 秒科学期、每 public call 5 秒、清理最多 30 秒且绝对不超过开始后 210 秒。Phase 自己拥有该子进程的 SIGALRM；science_child 不装另一计时器。原输出后、失败日志后、disarm 后的 monotonic 门全部保留。原先已截止或有首错的结果不能因写出 QUALIFICATION 变成通过。

父进程复用原 completion_supervisor：215 秒树监督；launcher 的实际输出后/flush 后/disarm 后门为 225 秒；capture 的最外层 240 秒包含原调用、终止、归档、CRC/逐字验证和回执输出。child 要求父进程 PID 正确且启动门在父时钟 5 秒内。父亲的 3 秒启动预算也保留。工具 0、leader 0、无 adopted descendants、三层 ECHILD 与最终时钟必须同时成立；报告里的早期 passed 不能取代最终工具退出。

Linux Python >=3.11、实际绝对解释器及完整 sys.version 必须由 metadata 读取；固定 CPU 0 必须确实在 affinity 内。科学进程硬 RLIMIT_AS=512 MiB、RLIMIT_CPU=210 秒、RLIMIT_FSIZE=4 MiB；外层硬 AS=1 GiB、CPU=240 秒、FSIZE=160 MiB。CPU affinity 为单核，六线程环境变量均为 1。没有 cgroup aggregate-memory 证据，必须写 PER_PROCESS_AS_ONLY、aggregate verified=false/bytes=null，不把两层 AS 相加当作整树硬限额。更大的外层 AS 只服务原字节读回/归档，不放宽科学 AS。

## 产物与归档容量

原科学 writer 的 128 MiB / 256 文件与分名称上限完全不改：WORK、失败日志 4 MiB；RETURNED/REFERENCE 1 MiB；普通 JSON 64 KiB。正常 180 名称与固定允许 196 名称由原 OUTPUT_LIMITS 独立静态重构核对；失败保留不能冒充正常集合。未列出的任何额外文件导致正常接受失败。

新运输 actual 总帽 140 MiB / 224 文件，包含原科学 128 MiB、两个科学流、SOURCE/RUN/AUTH/资源/监督/直接字段读回及终态；最后 2 MiB 为收尾保留，输出目录总入口扫描最多 320。host 两流各 1 MiB，归档阶段 host 合计最多 2 MiB+32 KiB（包括 CAPTURE_GATE）。源代码与全部静态控制、AUTH 合计不超过 2 MiB。静态 freezer 最多 87 行，另加四个生成控制和 AUTH 后最多 92 源件。完整归档最多 320 成员：actual224 + source92 + host3 + manifest1；当前实际静态行数还需 BUILD 逐件确认，不得靠丢文件压帽。

完整 ZIP 展开帽 148 MiB，ZIP 帽 160 MiB，全工作区字节帽 320 MiB，启动前至少 512 MiB 可用。148 MiB 足以包括 actual140 + source2 + host2.03125 与 manifest 余量；320 MiB 足以包括同一 raw 副本及 ZIP、receipt。此为有限运行/验收帽，不保证任意共享磁盘或内存波动中成功；越界保留原失败，禁止重跑。原 source freeze、RUN、AUTH、全部 actual/host 原字节只归档一份，archive 自身不会递归纳入。

归档必须在完整 ECHILD 之后进行；成功时必须存在原 SUPERVISION、TERMINAL_GATE、RESULT_READBACK 与科学 QUALIFICATION/RESOURCE 成功语义。随后按 Path.parts 排序，逐成员有界分块解压校验原 bytes/CRC/SHA，再读全部原文件确认未变。失败可归档已有 prefix 和原错误，但不得把未产生的目录或原件补成空结果。首异常和 traceback 保留，close/flush/cleanup/诊断的后续异常只作为 secondary，所有清理动作仍尝试。

## 元数据 BUILD 与交付

BUILD_RUN.py 只进行字节/hash、AST、原冻结名单重构、解释器/选定标准库 identity、空间和 fresh-root 检查；它不导入科学模块，不调用 fixture/candidate/reference。实际环境快照只覆盖所列解释器/标准库文件，不宣称完整动态链接库指纹。原 45 源全集、4 MiB 输入读帽、source 总 1.8 MB/目录扫描 512 项、sys.path 与实际 CLI 均需匹配。生成 basis/LOCAL_ENVIRONMENT_BEFORE、SOURCE_FREEZE、RUN、LOCAL_INVOCATION、BUILD_RECEIPT，全部 create-only；不重生原科学 freeze。BUILD 失败保留 partial，不用它声称实际资格。

ORCHESTRATE_ONCE.js 只在确切正 AUTH 后填入当前 LOCAL_INVOCATION JSON 和唯一 SHA；先记一次提交，再观察原 process session，UNKNOWN 不重新 exec。capture 返回前已生成非空完整 ZIP 与 receipt；同一个 orchestration 在交还模型前分别保存二者至 Library，验证两份成功 id/实际大小及 xattr 实际读回。不能把远端路径当本地或绕过 Library host helper。若任何转存/identity 失败，保留 TRANSFER_GAP 和已保存对象，不重新上传已成功对象，更不重跑科学。

工具终态/各输出/Library 回执的 carrier 随后存 immutable Git 并逐字读回。Git 只保留当前研究的允许原件，private transport 凭据不得进入公开结果。scientific ZERO_EXIT 与 COMPLETE delivery 是独立状态；真实候选/参考首轮不得因任一交付异常重置为 0。实际数学接受仍待 ROOT 从完整原件独立复核；physical_cost、calibration_coverage、physical_model_feasibility 和自然模型质量保持 null。
