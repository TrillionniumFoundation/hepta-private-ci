# 真实 head 编辑、会话续用和冷恢复：本轮结果

## 已闭合的具体接口

本轮把当前 direct event stem 已有的真实持久 checkpoint、有限保留点 head patch 和状态快照连接成一个可执行的研究会话。它支持一次 **固定主体、固定 encoder / preprocessing / projection / source / 数值配置的 base→edited-head 迁移**。实际 `(b, ready)` 与事件游标在采用时保持，只有明确 head 身份与 generation 从 7 前进到 8。下一段实际 forward 使用新 head；新进程可以从同一已采用记录恢复并重放。

当前应使用 [session_v2.py](../../../tools/hcsn/editing_continuation_20261228/session_v2.py)。初版 [session.py](../../../tools/hcsn/editing_continuation_20261228/session.py)、原协议和全部原回执保持冻结。版本 2 只修复读回时验证字节与解析字节不一致的风险，并明确绑定自己的来源身份。

这不是从零获取语义表示的实验。外部输入是显式数值序列，编辑目标是 ACT 第 0 坐标增加 `0.03125`，保留集是两个给定 hidden 向量。结果不能证明任意旧任务保持、真实行动改进、一般长期记忆、分布式 writer 排他或生产 Agentd 已调用这个研究接口。

## 三组完整证据

| 运行 | 实际模型与配置 | 检查 | 三进程套件墙钟 | 最大单 worker RSS |
|---|---|---:|---:|---:|
| [local_v1](results/local_v1/EXECUTION.json) | 持久化 smoke，37,212 参数，CPU Float32 | 54/54 | 28.3243 s | 313,404 KiB |
| [Pocket4 v1](results/pocket4_v1/results_0p1b/EXECUTION.json) | 已有只读 0.1B，100,824,092 参数，CPU Float32 | 54/54 | 32.2245 s | 1,179,828 KiB |
| [local_v2](results/local_v2/EXECUTION.json) | 独立 smoke，增加两个精确字节替换负控 | 56/56 | 24.2103 s | 313,800 KiB |

每组由 baseline、adopt、resume 三个真实独立进程组成，输入共七个 event，前三个发生在编辑前，后四个用于同进程续用及冷恢复比较。每组共有 18 次主体 event forward，另有一次隔离的 head 计算。所有正常路径、明确拒绝、原始 NPZ、源码快照、标准输出和标准错误均保留。计时包含进程启动、导入、加载、校验、负控与写盘；它不是单次编辑延迟，也不是相对 BP 的训练速度。三组环境与版本不同，不对这些套件时间作速度排名。

0.1B checkpoint 的真实 manifest SHA 为 `c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c`；208 个物理 chunk 共 403,322,992 字节被 loader 逐字节校验。配置为 Pocket4 的 CPU、Float32、每次一个 event 的 sequential scan、两个 Torch 线程；不是 GPU 结果。独立原生任务 [完成状态](results/pocket4_v1/QUALIFICATION_STATUS.json) 记录 exit 0、输出完整且持久。外层 stderr 的 110 字节 `rocSHMEM` / `libnuma` 提示也[原样保留](results/pocket4_v1/qualification.stderr)，没有从记录中抹去。

### 0.1B 的实际变化与保持

实际目标输出差为 `0.03124997951090336`，两个给定保留点上的最大绝对误差为 `2.9802322387695312e-8`。采用当下的 boundary、ready、cursor 原字节不变；同样后续输入下的 hidden、终端状态、其他六个 head，以及 ACT 未编辑坐标均保持原字节。编辑后的同进程与新进程 suffix 的十个保存数组（hidden、七个 head、b、ready）逐字节相同。[采用回执](results/pocket4_v1/results_0p1b/adopt/REPORT.json) 与[恢复回执](results/pocket4_v1/results_0p1b/resume/REPORT.json)列出每项数值和拒绝原因。

两个从同一 generation 准备的并发候选只有一个采用；另一个因 stale session 被拒绝。错误 generation、真实主体参数变化、encoder / source / profile 不匹配、坏 patch、候选模型或持久 patch 被改、游标已前进、已占用 publication marker、重复采用、未采用目录及损坏 snapshot 均未改变 live session。实际推理和采用使用同一进程内锁。采用前重新构造私有 head，不直接安装调用方仍持有的候选对象。

这种结构性保持来自当前 `HCSNStem.forward` 的依赖关系：head 在全部主体和状态更新之后执行，不反馈进主体。它要求后续外部输入相同。若编辑行动影响环境，随后输入不同，闭环状态轨迹没有保持保证。

## 读回风险与 v2 的修复边界

根代理独立审阅发现 v1 冷恢复先读取 marker / transition 计算 SHA，再重新打开同一路径解析 JSON。两次读取之间若文件被替换，解析对象可能不对应已验证字节。该问题没有被初版 54 项功能检查覆盖，因此 0.1B v1 结果保留为原版本功能证据，不能称 v2 的远端验证。

v2 对 marker 和 transition 各读取一次，验证该 buffer 后直接解析同一 buffer。新增两个负控在首次读取 marker 或 transition 之后，替换一组内部自洽、声明模型与 generation 相同、但状态不同的文件。旧受信 marker 不得授权替换状态：分别在 `verified JSON identity: transition.json` 和 `resume snapshot identity` 拒绝，live token 不变。[v2 协议](../../../tools/hcsn/editing_continuation_20261228/READBACK_V2.json)、[负控实现](../../../tools/hcsn/editing_continuation_20261228/readback_checks_v2.py)和[原始恢复回执](results/local_v2/resume/REPORT.json)均独立保存。

这次修复没有额外执行 0.1B 模型。v2 新增的加载、状态构造、校验也计账；没有给旧结果改版本标签。prepare / adopt 仍要求外部不并发改写输入 artifacts；这不是跨文件原子事务、跨进程 owner/fencing 或抗任意外部突变的系统。

## 成本与未闭合事项

0.1B v1 的总账包含 4 次 checkpoint 加载尝试、18 次主体 event、54 次模型指纹遍历、21,778,003,872 个指纹字节、315,700 个 head clone 标量、11 次 patch 校验尝试和 6 次快照写入。资格本身另做 14,518,669,248 字节的参数前后检查。完整汇总在 [COLLECTION_VERIFICATION.json](results/COLLECTION_VERIFICATION.json)。虽然只复制小 head，真实主体身份检查仍为 O(P)，不能把它称为零主体成本的采用协议。最高 RSS 是单 worker 的约 1.208 GB，不是整个宿主或进程树总峰值。

目前接口只支持一次编辑；不支持已编辑 head 的再次编辑、主体更新后的状态迁移、跨硬件继续、一般 rollback，也不自动产生语义目标。调用方提供受信 expected marker / binding / cursor；自身一致的摘要不能替代 owner 授权。文件系统实现使用 POSIX hardlink / no-follow / directory sync，资格只在 Linux 实测。生产 owner、外部监督/credit 和普通任务到真实 adoption 的链路仍需独立集成与评价。

## 原件保全和复核

Pocket4 [完整归档](results/pocket4_v1/evidence_0p1b.zip)共 2,070,636 字节，SHA `25d414b09849be93d70095cdbd250622b50f226ab75549aa85e15f999f87e880`。32 个版本绑定读取片段、61 个原始文件的长度与 SHA、17 个暂存来源以及三组运行中的来源映射全部命中。[原索引](results/pocket4_v1/EVIDENCE_INDEX.json)记录每个文件原始身份和 nlink；归档保留文件字节，解包不声称重现原 inode / hardlink 拓扑。

取回过程中一次批量读取返回非 JSON 响应；一次因计时槽协调暂停而丢失尚未提交的内存 cache，随后只重读缺失片段。它们是取证传输事件，写入[采集日志](results/pocket4_v1/COLLECTION_LOG.json)，没有重跑神经模型或更改原结果。独立[取证验证器](../../../tools/hcsn/editing_continuation_20261228/verify_collection.py)只核来源、归档和保存数组，不导入或执行模型；完整核验回执已保存。
