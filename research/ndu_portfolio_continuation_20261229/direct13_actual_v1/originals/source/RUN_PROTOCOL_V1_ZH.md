# Direct13 本地有限运行与原件交付

状态：SOURCE_ONLY_PENDING_ROOT_CONCRETE_AUTHORIZATION。此文件不是科学通过记录。

## 原科学包与单次范围

完整科学包为 052f38f27dff27a4ae2d5691f6b0e262ebff3551，25 件逐字保持；ROOT 源码接受为 8f3042323c57bbab41ec3b95d2e5b5f4c2837ab4。原 active13 generation 为 b481cc991d1708c6cab166088bd4bb748db59dca3f08c51eec9d6d318f450a05。外层 source freeze 冻结全部源、环境和运输文本；科学入口另核自己的原 generation，不运行作者 freezer 重生科学元数据。

唯一请求 ndu-direct13-local-ca8ebade3ce1-v1，跨所有路线科学上限 1、此前 0。14 次公共调用属于 13 组，固定 evaluation entered/completed 为 24/21、硬 cap 总和 79；候选原件 seal 读回后才进入 13 次独立参考，其中 12 返回、1 预声明 checkpoint 停止。所有候选、参考和故障收费均不退。这里的 head 更新只使用原合成规格，不读取自然数据、模型、媒体或调用 native 求解器。

原资格 CLI 是 qualify_direct13.py --out NEW_ROOT --expected-source-generation EXACT，不是此前 --bundle 形式。新 child 仅经 runpy 调用该原入口一次。BUILD_RUN 只作字面 AST、文件身份和具体 argv 检查，不调用 fixtures/候选/参考。

## 环境、资源和时间

本地 Python、NumPy 2.3.5、实际 NumPy 扩展和映射的 BLAS 原件以 LOCAL_ENVIRONMENT_BEFORE_V1 与 RUN 的 21 个当前 pins 为准；所列是选择的环境原件，不是全部动态依赖的完备证明。观察 f855bc/0 只导入 NumPy，不构造科学数组或调用候选。之前因 functions runtime 替换而无结果的环境读取单独保留，未计科学。

沿已保留的云入口故障和 ROOT 允许的小型本地路线；不会把旧观察解释为云永久不可用。新输出与 host 根必须均不存在，解释器和全部固定源再逐字检查，CPU 0 可用且 /tmp 至少 128 MiB 才可进入。

CPU affinity 为单 CPU 0，六个数值线程变量在 NumPy import 前固定为 1。每进程硬 RLIMIT_AS 为 1 GiB，科学入口原 RLIMIT_CPU 为 120 秒。没有创建或验证 owned cgroup 全树内存上限，aggregate 字段保持 null/false。AS、RSS、BLAS 编译时 MAX_THREADS 与实际线程环境不能互相替代。

原科学 cooperative clock 为 90 秒。child 在原入口前另设不可续期的 90 秒 SIGALRM，成功返回与 disarm 后再次检查同一 monotonic 起点；失败使用原 first-error 机制。科学树监督 100 秒并保留原最多 5 秒 kill/reap；driver 持久 deadline 112 秒；producer 总工作 120 秒，余下工作仅收尾/归档，不增加科学预算。正常出口及 flush/disarm 后仍核时间；持续 clock 错误不得被诊断覆盖。

原 completion_supervisor 与 actions_io 文本逐字复用。只监督本进程拥有的子孙；真实 ECHILD 是最终归档的前置，未知 PID 保持 null。无自动重试；任何执行状态未知只观察原身份，不能重新提交。

## 容量闭包

科学 Writer 原门保持：16 MiB/512 件，正常每件 512 KiB，FAILED 至多 1 MiB；正常总额 15 MiB/511 槽，另留 1 MiB/1 槽。源码保守正常上界 352、有限失败 353，是上界而非成功必须等于该数。检查器由 ORIGINALS、candidate seal、case outcome 的连续事件 pins、3 个原 fault intent、13 对 reference intent/outcome 构造完整实际集合，并验证所有原 bytes/SHA、F64 words 与数组字节；不会重新运行数值核或参考。

科学子进程 hard FSIZE 为 2 MiB，从而不截掉原失败 reserve；实际科学正常文件仍按独立 Writer 门。stdout/stderr 各 2 MiB，全部保留。父进程 FSIZE 40 MiB 供 ZIP，host 流在归档前按 2 MiB 分别验收，不能把后验验收称写盘 quota。

actual 全部文件上限 28 MiB/576 件；manifest 预留 512 KiB 与 external host 两流 4 MiB，manifest 最多 256 KiB。正常 scientific<=352，加原15外层件小于此门；失败与 partial 仍计全部容量。静态源最多 2 MiB，host 两流与 CAPTURE_GATE 合计最多 4 MiB+32 KiB。完整 archive payload 最多 36 MiB/704 成员，ZIP 最多 40 MiB，whole worker 最多 80 MiB。source/actual/host/capture manifest 全部按真实字节计算，无以 ZIP 压缩率代替展开总量。

## AUTH、交付与失败保留

正授权必须绑定准确 request/RUN/source packet/AS-only 范围。顶层 complete_source_packet_blob 是 CAPTURE 的严格前置；任何字段缺失都在科学之前拒绝，不默认补值。

CAPTURE 在 ECHILD 后冻结原 source、全部 actual、host 两流和 gate，逐成员分块读回 CRC 与原字节，才写 archive receipt。随后同一 ORCHESTRATE 调用在返回模型前保存非空 ZIP 与 receipt 到 Library，记录真实 Library file id/version，另存不可变 carrier。Git 只读回原件；不把摘要重造为遗失的原输出。

Library xattrs 按真实 [{name,value}] 数组规范化。保留已返回 Library id/version，冲突则失败，正常设置后 getxattr 逐项核对；元数据操作失败不再次上传 ZIP，也不重复科学。该修订源于 Bridge20 已保留的 5c790b/1 和独立数据修正 9ef682/0，并不改变旧 Bridge 原文。

科学失败和运输失败分开记录；FAILED/partial、非零退出、source mismatch、超时、未知、Library gap 均不包装成资格 PASS。原件遗失不授权科学重跑。成功必须同时有原科学 COMPLETE/QUALIFICATION、精确收取、真实退出 0、ECHILD、全部源/环境一致与 Library 完整身份。

范围仅固定合成 BINARY64_DIAGNOSTIC：严格全局 gap、自然律校准、自然任务净收益、生产部署和整个树硬内存上限仍未知；执行权限 DENY_ALL。
