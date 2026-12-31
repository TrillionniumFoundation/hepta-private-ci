# 固定 law20：本地一次运行与同调用归档协议 V1

状态：SOURCE_ONLY；具体 ROOT 授权前候选、fixture、reference 计数均为 0。

## 固定科学来源

科学包为 973e8976932657d07e6c25d16999e67f7906b37c 的全部 54 原件；
原 SOURCE_FREEZE_V1.json 保留旧文件名和 V2 内容，50 payload 不改。
ROOT 源码接受为 7e98d76cdc84c24a3cd1632c0c25c34c86ee9940。
本轮只增加运输和直接字段收取，不另写科学 runner，不修改原阈值。
20 个原 candidate 调用中 17 optimize、3 evaluate_at，10 返回、10 拒绝。
完整候选 84 原件 seal 后才导入原独立 Decimal reference。
点最多 20、backup 最多 22、reference 最多 25、root 最多 27；
参考 h 最多 7560。所有计数是原包上界，不要求动态产物一定达到上界。

## 环境与实际入口

选单一 /tmp 自有目录，固定 Linux Python 完整 sys.version 和 ELF SHA。
公开云最后一次只读观察保存在 basis/CLOUD_EVALUATE_V1.json；不操作旧 UNKNOWN。
同一 request 所有路线科学上限为 1；无自动重试、无额外 fixture。
ROOT 授权绑定 RUN SHA、request、完整不可变 source packet 及 AS-only 范围。
入场先核源码、解释器和声明的标准库/扩展文件身份；实际前再次要求 128 MiB 可用。
fresh actual/launch 根 create-only、无符号链接父路径，不复用旧输出。
实际科学 CLI 是 RUN_QUALIFICATION.py --bundle SOURCE --output NEW_OUTPUT。
脚本正常返回 SystemExit(0)；child 只将 None/整数 0 识别为成功，其余保留原失败。

## 时间与退出

原科学持续时钟 240 秒，证据 cleanup 绝对截至其 entry 开始后 270 秒。
原 Linux subreaper supervise 的科学进程树截止 270 秒，随后原最多 5 秒清理。
driver 从导入开始 285 秒持续闹钟，整个 capture 进程为 300 秒。
source/环境预检在 8 秒内，child 入场在 driver 起点后 12 秒内。
即使首异常出现，原件诊断、两流关闭和子树清理仍尝试，后来错误不替代首错。
success 必须同时具备 tool exit0、科学返回0、三处 ECHILD/无后代、
source/env 前后不变、直接字段收取通过及最终 postflush/postdisarm 时钟通过。
历史科学标签 SOURCE_ONLY 不追改，由实际原件另附状态。

## 资源和容量

固定 CPU0；每个相关 Python 进程 soft/hard AS 精确 512 MiB。
science child soft/hard FSIZE 4 MiB；原科学 JSON writer 仍 2 MiB。
parent 为归档使用 soft/hard FSIZE 24 MiB，child 只收紧，不扩大科学门。
不存在已核验的 aggregate cgroup tree 内存门，明确 PER_PROCESS_AS_ONLY。

|集合|上限|含义|
|---|---:|---|
|科学输出|8 MiB / 192 files|原 frozen Store，允许名 168，正常最多 167|
|actual 工作根|20 MiB / 256 files|科学、child 两流及运输 gates/manifest|
|host 两流|各 128 KiB|关闭后量测的接收门；不声称 stream quota|
|静态源码和 control|1 MiB|原54件、新运输、BUILD四输出、AUTH|
|归档展开 payload|22 MiB / 384 members|actual+host+完整静态源+归档 manifest|
|完整 ZIP|24 MiB|生成、逐 member CRC/SHA/字节核验后 create-only 保存|
|worker 完整保留集合|48 MiB|上述原始工作树、源码、完整 ZIP 和 receipt，不把 ZIP 代替原件|
|平台返回 stdout|至多64 KiB receipt|完整 ZIP 由同次 orchestration 直接转存 Library|

这些是明确的写入/接收门；单文件有 RLIMIT_FSIZE，总目录容量不是文件系统硬 quota。
归档在最终 ECHILD 后读取原字节；不反序列科学对象，不重算函数或再导入 fixture。
ZIP 校验逐声明长度分块至 EOF，不使用无上限解压接口，关闭异常保首错。
归档名排序为 Path.parts；科学 seal 保留其原 lexical 顺序，manifest 保留原 Path 顺序。
所有失败/partial 尽力原样归档；失败不将原 TERMINAL 或原工具退出改成成功。

## 同调用持久化

CAPTURE_ONCE 返回之前完成非空完整 ZIP、CRC/原字节回读、原件再次身份读回。
工具只输出完整小 receipt，避免将多 MiB ZIP 误当可无上限内联 stdout。
唯一 ORCHESTRATE_ONCE.js 在同一次 functions 调用中等待原 session 终态，
随后立即把 ZIP 和 receipt 转存 Library，再保存包含完整 tool responses、
Library 标识和原 receipt 的不可变 Git carrier 并逐字读回。
网络转存耗时不计为科学运行；此阶段不调用任何科学入口。
科学 exit0 不单独代表交付完成；Library ZIP 成功、字节数和 carrier 身份另判。
若 Library 或 carrier 传输失败，保留 TRANSFER_GAP，严禁据此重跑科学。
后续只允许从既有原件补收。独立实际验收仍须读取完整原件，不拿 receipt 替代。

## 无外推声明

仅固定小标签合成任务、声明的 paid catalogs 与原同点界限。
P05 未访问上界、P06 无评价及 P08 reservation stop 均原样保留。
不声称 every_search_gap_closed，不声称参考有 outward roundoff proof。
自然校准、真实 online planning fee、NN/native/训练均未由本任务建立。
