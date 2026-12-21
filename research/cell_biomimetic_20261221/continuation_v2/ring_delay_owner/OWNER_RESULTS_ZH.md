# HIA 环形延迟记忆接入原 CellOwner：真实四阶段结果

日期：2026-12-21。范围：冻结容量 C=5、lag=4、kernel generation=7 的单线程研究 owner 资格。

## 1. 结论

本轮已把原先独立资格通过的 HIA ring-delay 库接入仓库现有 SQLite CellOwner，真实执行 PUSH→READ 的完整宏事务、RESET、独立进程恢复、历史请求重放、restore 后旧 epoch 拒绝，以及 PUSH 已完成但 READ 未执行时的进程退出与 pending 恢复。四阶段退出码为 **0 / 0 / 79 / 0**；79 是夹具明确安排的退出点。原只读 checker 和下载归档后的第二进程 checker 均成功，输出逐字节相同。[RUN_RESULT](execution_owner_v1/RUN_RESULT.json)、[首次检查](execution_owner_v1/INDEPENDENT_CHECK.json)、[第二次检查](execution_owner_v1/SECOND_INDEPENDENT_CHECK.json)。

最终数据库包含 **19 个已结算请求，其中 15 个接受、4 个已知前检拒绝；29 次已提交 native 调用，另有 1 次崩溃前已实际完成但未提交的 PUSH**。15 个接受请求是 14 个 PUSH→READ 和 1 个 RESET。拒绝请求仍由原 owner 留存 receipt，不计作有效数值状态更新。[SQL 对账](execution_owner_v1/INDEPENDENT_SQLITE_SUMMARY.json)。

这闭合的是这一冻结研究组件从真实 HIA proposal 到原 owner admission、一次完整状态结算、跨进程恢复和未知执行保留的路径。原 HIA 数值源、库、通用 lifecycle、原 persistent MEM/pair 源与证据均未修改；本轮没有重跑先前 2,185 次数值资格或 2,048 次公平输入调用。没有新增训练、任务质量实验、Rust owner 生产接入或 RSI 结论。其他六职责只作为原 population 的未使用占位组件，SQL 中其他职责 intent 数量为 0。

## 2. 冻结来源与执行身份

| 项目 | 实际值 |
|---|---|
| Root 已确认发布的源码提交 | 59fdc22f4e3e997afa3329ececce77b278203a87 |
| 本次 source freeze SHA-256 | f00230d1bc23b5b8d820e722cc9d8fc5923ca94d275aa31ebec6dcb9d32d1cb8 |
| 资格源码 | 112 份，运行前与归档后逐文件匹配 |
| 原数值文件 | 12 份，原样复用 |
| 原数值 source freeze SHA-256 | a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416 |
| 原库 | libcell_ring_delay_q24.so，33,576 B |
| 原库 SHA-256 | aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0 |
| 原 B3 SHA-256 | 8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a |
| 唯一实际资格 job | 1a299ac598f-d253-4c7e |
| 稳定执行 key | hepta-ring-owner-8250-four-phase-v1 |
| 外层实际结果 | succeeded，exit 0，output_complete=true，无自动重试 |
| 只读归档构建 job | 1a299b13be1-d253-4ce5，exit 0 |
| 下载后第二进程核验 job | 1a299b6e49f-d253-4d67，exit 0 |

完整 argv、cwd、环境、稳定 key 见 [OUTER_EXECUTION](execution_owner_v1/OUTER_EXECUTION.json)，实际终态见 [TERMINAL_STATUS](execution_owner_v1/TERMINAL_STATUS.json)。四阶段在 /tmp/hepta-ring-owner-8250-qualification-v1 使用新数据库；原库来自 /home/qian-qi/hepta-cell-8250-delay-v1/build。本次没有编译。

[SOURCE_FREEZE.json](SOURCE_FREEZE.json) 的“尚未运行”字段是执行前冻结的历史状态，故保留原字节；本报告和运行 receipts 记录其后实际执行的结果，未倒写原冻结输入。

核心：[native_ring_delay.py](../../../../scripts/hepta_cells/native_ring_delay.py)、[native_ring_runtime.py](../../../../scripts/hepta_cells/native_ring_runtime.py)。边界与冻结命令见 [CONTRACT_ZH.md](CONTRACT_ZH.md)、[RUNBOOK_ZH.md](RUNBOOK_ZH.md)。新增 exact-type population 路由只允许规定 MEM/frozen 组合。

## 3. 实际四阶段与恢复行为

| 阶段 | 独立 PID | 实际退出 | native 调用 | native 耗时 ns | 外层记录的阶段墙钟 ns |
|---|---:|---:|---:|---:|---:|
| live | 2827753 | 0 | 25 | 97,099 | 149,611,028 |
| cold | 2827785 | 0 | 4 | 37,801 | 137,038,132 |
| pending-kill | 2827817 | 79（预定） | 1 | 24,375 | 122,165,552 |
| pending-cold | 2827849 | 0 | 0 | 0 | 132,994,385 |

以上 PID 来自各真实进程报告，退出来自原 driver 等待子进程得到的返回码；并非将同一进程内重新构造对象称为冷启动。[PHASE_EXITS](execution_owner_v1/PHASE_EXITS.json)、[live](execution_owner_v1/live.json)、[cold](execution_owner_v1/cold.json)、[pending-cold](execution_owner_v1/pending-cold.json)。

### 3.1 正常持久化与历史不足

每个 PUSH→READ 请求执行两个真实 HIA 调用。两次返回仅是 proposal；原 owner 在最后一次 SQLite settlement 中提交完整 ring checkpoint 与宏状态。RESET 是独立、明确的一调用宏。

lag=4 的前四次 READ 返回 valid=false；第五次已积累足够历史，返回 valid=true、value_q24=0。实际读到零和历史不足严格区分。全夹具 14 个 READ 中有 4 个 valid、10 个不足历史，均与原整数 reference 逐项一致。这里没有把直接查看 SQLite 状态作为免费任务 READ；数据检查耗时另列。

完整 payload、cell/run、组件 identity、source-state digest、owner epoch、宏 sequence 和两次 native 的 counter 容量在首个 native 调用之前检查。上层预算先为整个宏预留；容量遍历工作量用于逻辑成本核算。外来状态验证同时约束累计 PUSH/RESET 数与 count/head，可拒绝不能由本宏 profile 到达的结构状态。9 个冻结纯检查和静态复核记录已在执行前发布。

### 3.2 冷恢复、重放与 restore

cold 是第二个真实进程，读取同一 owner 数据库。它重放 3 份原 receipt，随后恢复较早完整 checkpoint，owner epoch 递增为 1。在新 epoch 提交旧 epoch 的新 request 得到已知拒绝且 native=0；合法新请求可以继续。restore 后再次重放历史 request 仍返回原 receipt，没有追加 native 调用。只有两个实际新合法宏贡献 cold 的 4 次调用。

本轮 4 个前检拒绝包括旧 owner epoch、错误 source-state digest、非法宏 frame，以及 restore 后旧 owner epoch。它们都在首个 native 之前返回，分别结算 1 个逻辑 work unit，不改变数值 checkpoint。

### 3.3 PUSH 后 READ 前的真实退出

pending 分区先有 5 个已结算 PUSH→READ；原状态为 epoch=1、revision=sequence=10、count=5、head=0，slots 为 [Q, 2Q, 3Q, 4Q, 5Q]，Q=2^24。

新宏为 PUSH(6Q)→READ。第一步实际 HIA 返回成功后，夹具立即以 79 退出，没有执行第二步 READ，也没有执行 owner settlement。原始返回帧记录 revision=11、head=1、slots=[6Q, 2Q, 3Q, 4Q, 5Q]；该帧作为未提交 proposal 原样封存，不能解释为已提交状态。[PENDING_NATIVE_RETURN](execution_owner_v1/PENDING_NATIVE_RETURN.json)。

数据库仍保留旧完整状态和一个 pending intent；receipt 为 null，保留完整预留 16 个 work units。原 owner sequence 仍为 5，remaining=9,919。第四个独立进程对同请求、新请求、checkpoint 和无依据 readback 四条路径全部拒绝，native=0。没有把纯核可重算性解释为历史执行确认，没有自动重跑未知宏。

崩溃后、恢复前的 main/WAL/SHM 原字节已全部保存：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| owner.sqlite | 200,704 | 97d233e7a23178e885cd8d9e7310e7672116c2ea935686e367e6e07c23e7431f |
| owner.sqlite-wal | 12,392 | 01aa05dd5a95caea9d023eea1f7eae0dff8f9a1e267b653951bd8685b3ee7062 |
| owner.sqlite-shm | 32,768 | 6cc8d6e3b7fb1dada7e41aa2c6e9a3472f110964987c50d5542edec0ea5062d6 |

见 [CRASH_STORAGE](execution_owner_v1/CRASH_STORAGE.json)。最终关闭后的主 DB 与封存 final snapshot 完全相同，SHA-256 为 a3f2afd36cfbee0db15cf65b7c7aef8b005443ac0290bc29094810318eb80ac0。

## 4. 成本：数值状态、完整组件、owner 分开计量

以下是这一次有限功能资格的原测量值归并，不是重复抽样性能基准，不支持速度提升、等算力或任务质量结论。[COST_SUMMARY](execution_owner_v1/COST_SUMMARY.json) 保留原纳秒与字节。

| 项目 | 已结算 19 个请求合计或范围 |
|---|---:|
| native 调用 | 29 |
| native 时间 | 134,900 ns = 0.134900 ms |
| component invocation 时间，含上述 native | 3,836,790 ns = 3.836790 ms |
| owner framework 时间 | 55,743,876 ns = 55.743876 ms |
| owner roundtrip 时间 | 59,580,666 ns = 59.580666 ms |
| 额外检查已持久状态的时间 | 24,225,001 ns = 24.225001 ms |
| 全部四进程及原 checker 的外层墙钟 | 620,694,594 ns = 0.620694594 s |
| 原数值 checkpoint（接受宏） | 84 B |
| 单次调用源/目标/命令 ABI 总量（接受宏） | 260 B |
| 带 guards 与结尾字节的 ctypes 活跃 buffer 峰值（接受宏） | 359 B |
| 整宏预构造命令（PUSH→READ） | 144 B |
| 实际完整 state JSON | 451–454 B |
| 实际 input JSON | 203–215 B |
| 实际 output JSON，含已知拒绝 | 163–1,051 B |
| 实际 receipt JSON，含已知拒绝 | 828–1,727 B |
| 已结算 input/state/output/receipt JSON 总量 | 4,028 / 8,584 / 16,080 / 28,775 B |

故不能把 84 B checkpoint、260 B ABI 或 359 B native buffer 称为完整组件/owner 内存。完整状态还包含 schema、identity、cell/run binding、宏 revision/sequence；owner 另有 intent、receipt、checkpoint、epoch 和 SQLite 持久存储。本次最后主 DB 为 200,704 B，另保留各阶段副本和崩溃侧文件。

live、cold、pending-cold 的整进程 peak RSS 分别为 46,170,112、46,223,360、46,301,184 B，包含解释器、导入依赖和 owner；没有声称这些是单 kernel 的专属占用。pending-kill 在显式退出点没有记录 CPU/RSS，报告保留缺失。进程 CPU 时间包含多线程依赖活动，不能直接与该阶段局部墙钟作效率比值。

逻辑工作定义为 1+(C+1)×native_calls。C=5 时，PUSH→READ=13、RESET=7、已知拒绝=1，故 14×13+1×7+4×1=193 个已结算 work units；未知宏继续占用原 admission 预留的 16。此公式反映容量扫描次数，不是硬件周期或 FLOPs。额外未提交 PUSH 实测 24,375 ns，因此全程实际 30 次 native 合计 159,275 ns。

owner roundtrip 合计只覆盖这 19 次请求，不包含所有 setup、restore、重放、日志和进程启动工作；整次外层墙钟覆盖更广，两者不应互换。

## 5. 完整归档与独立只读核验

完整原件：[RING_OWNER_EVIDENCE_V1.tar.xz](RING_OWNER_EVIDENCE_V1.tar.xz)。

- 字节：289,628；SHA-256：68163597634381e2beb89811c4ad021892c12d13e56309a027c049ead5758731。
- 171 个成员，含 1 份自身以外成员清单；170 个 payload 成员原始字节合计 2,738,914。
- 包含 135 份原 source/auxiliary 文件、全部原执行文件/日志、4 份已关闭数据库和 3 份崩溃 main/WAL/SHM、原 .so，以及原执行身份和只读归并结果。
- 压缩文件小于 500 KiB 门限，保留为一个完整文件，没有重压缩为不同“原件”或丢弃成员。
- 所有成功宏保留原最终 checkpoint、实际 READ 结果和各步来源/输出 digest；未声称保存每个成功 PUSH 的全部中间原始帧。故障点第一步 PUSH 的源、命令和原始返回帧则完整保留。

[ARCHIVE_INDEX](execution_owner_v1/ARCHIVE_INDEX.json)、[BUNDLE_MANIFEST](execution_owner_v1/BUNDLE_MANIFEST.json)、[远端逐成员检查](execution_owner_v1/ARCHIVE_VALIDATION_REMOTE.json)。

归档通过固定 file version 的 5 个 bounded binary_read chunk 下载到工具会话。每块及整件 SHA 校验后，原下载字节运送到新的 ROG 目录，由新进程安全展开，拒绝路径越界、重复、链接和非普通文件，逐项核对全部 171 成员、112 资格源码、12 原数值文件、135 份完整原 source/auxiliary 和原库。随后只对展开的原 DB 副本运行冻结的只读 checker 和整数 oracle，未构造 owner、未加载 HIA 库、未追加 native。

第二检查退出 0，JSON 与原 INDEPENDENT_CHECK.json **逐字节相同**，SHA-256=69e97c2b65e9974da16e122cc6e80aafa0e0c706d0b0876a8e60fd2ee80cad13。检查前后 171 成员全部未变，7 份 SQLite/main/WAL/SHM 文件未变，展开树没有新增文件。[第二进程核验](execution_owner_v1/ARCHIVE_VALIDATION_SECOND_PROCESS.json)、[第二检查命令与退出](execution_owner_v1/SECOND_CHECK_RUN.json)、[下载版本记录](execution_owner_v1/DOWNLOAD_TRANSPORT.json)。

由于共享执行器当时返回 HTTP 502，第二次检查实际仍在 ROG 的独立目录和进程完成，**没有宣称跨主机复算**。原资格 workspace、原 DB、原日志均未修改。归档构建和后续核验本身不添加资格调用；它们的脚本、终态和输出均单独保留。

## 6. 当前工程边界与工作区同步

本次新增运行能力限定为已冻结的 MEM/frozen ring 组件及其 exact-type 路由。真实资格支持已提交状态冷恢复、请求重放和未知执行阻断；未知执行没有持久 native readback，仍需明确的外部恢复决策，不能自动确认或重新执行。单 owner 的完整 ring 状态结算也不构成跨 owner 分布式原子性。在线可变 kernel、异构生产调度、训练更新、完整任务闭环与整 agent 稳定性均未在本次获得新结论。

Root 已发布精确源码。共享工作区的 4 个 canonical 文件同步另有显式记录：[CANONICAL_SYNC_STATUS](execution_owner_v1/CANONICAL_SYNC_STATUS.json)。本次唯一同步前检因执行器 HTTP 502 失败，未读取当前 population 基线、未写任何文件；不能因此把资格结果写作失败，也不能宣称本地同步已经完成。执行器恢复后，仅在两个 population 文件仍等于原冻结 base SHA、两个新增文件不存在或已等于目标 SHA 时才可原子同步；遇外来改动应保留并交 root 决定。计划中的逐文件 base/target identity 已写入该记录，冻结 source 和原证据不变。
