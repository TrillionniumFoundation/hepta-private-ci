# 持久 MEM：真实 SQLite owner 四进程结果与独立归档复核

日期：2026-12-21。结果：**本切片的真实研究 owner 生命周期验收通过，归档与本地独立复核通过。**

HIA 首事件寄存器已接入既有 `CellOwner` 和 population typed dispatch。实际执行了提交、跨进程恢复、原回执零新增调用重放、陈旧请求拒绝、RESET 后重新写入、原 owner checkpoint restore，以及真实 native 完成但提交前退出的 pending 保留。本次没有重跑学习，也没有把这个冻结寄存器声明为 learned memory、Rust owner 采用、生产激活或 RSI。

## 1. 完整证据及固定身份

| 项目 | 实际值 |
|---|---|
| 原执行 host | `rog` |
| root 报告的执行 job | `1a29921121d-d253-41c5` |
| 原执行目录 | `/home/qian-qi/hepta-cell-8250-memory-owner-v1` |
| 完整归档 | [HIA_MEM_OWNER_EVIDENCE.tar.xz](HIA_MEM_OWNER_EVIDENCE.tar.xz) |
| 归档大小 | 243,080 bytes |
| 归档 SHA256 | `c6955c20fa0b6234ff4e1fc067a234d8720ac217e7d06422743eed403b2dc396` |
| 实际 HIA 库 SHA256 | `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8` |
| 归档成员 | 141 个普通文件：140 个清单成员，加清单自身 |
| 冻结源码比对 | 116 份，当前源码与归档逐字节一致 |

下载分四块，每块检查独立 SHA256，并从第一块开始固定同一个 remote version；所有块顺序、长度、EOF 和完整文件 SHA 均通过。[DOWNLOAD_RECEIPTS.json](execution_owner_v1/DOWNLOAD_RECEIPTS.json) 保留传输元数据。

本地验证拒绝重复路径、绝对路径、父目录跳转和非普通文件；逐项核对清单的 140 个成员大小与 SHA，并确认清单恰好覆盖除自身之外的全部归档成员。没有忽略多余成员，也没有把清单自身声称为自包含摘要。[ARCHIVE_VALIDATION.json](execution_owner_v1/ARCHIVE_VALIDATION.json) 保留逐项结果与 116 份冻结源记录；[VALIDATE_ARCHIVE.py](execution_owner_v1/VALIDATE_ARCHIVE.py) 是实际使用的复核程序。

原始归档完整保留，没有重打包。关键 JSON 和进程日志按原字节导出到 `execution_owner_v1/`；SQLite 与完整执行源码都仍在归档中。

## 2. 四个真实进程的结果

| 阶段 | 退出码 | 本进程新增 HIA 调用 | 实际验收内容 |
|---|---:|---:|---|
| live | 0 | 10 | 原 owner 创建并提交；WRITE/HOLD/READ；原请求重放；陈旧 checkpoint/epoch/revision 拒绝；占用 WRITE 拒绝；另一 run 的 RESET 与新 cue |
| cold | 0 | 2 | 新进程打开同一数据库；历史请求重放零调用；新的 READ；再次原样重放；恢复真正保留的 WRITE checkpoint；旧 owner epoch 拒绝；新 epoch 继续 READ |
| pending-kill | 79，符合预定 | 1 | 真实 native 与返回 frame 验证完成；在原 `_settle` 入口、事务提交前主动退出 |
| pending-cold | 0 | 0 | 新进程保留 pending；同请求、新请求、checkpoint、未知 readback 四条路径全部拒绝重跑 |

原命令、退出码和外层 wall time 保留于 [EXECUTION.json](execution_owner_v1/EXECUTION.json)，正常阶段详细结果分别见 [live.json](execution_owner_v1/live.json)、[cold.json](execution_owner_v1/cold.json) 和 [pending-cold.json](execution_owner_v1/pending-cold.json)。三个正常返回阶段记录了不同 PID；pending-kill 的预定 79 由外层进程日志保留，没有把它隐藏为普通成功退出。

本地核查只运行只读 SQLite/整数 checker，**没有新增 native 调用、owner 请求或训练步骤**。

## 3. 首 cue 精确保留与版本语义

此 owner 功能 fixture 固定 `width=5`、`kernel_generation=7`，首 cue 的 Q24 整数为：

```text
[134217728, -134217728, 1, -1, 0]
```

即实际值 `[8, -8, 2^-24, -2^-24, 0]`。live READ、独立进程冷 READ、原 checkpoint restore 后 READ 均保留这五个整数，误差逐项为零。这里不是 float 容差比较。[OWNER_DB_SUMMARY.json](execution_owner_v1/OWNER_DB_SUMMARY.json) 给出从只读 SQLite 快照直接解码的最终状态。

| run / 时点 | owner epoch | owner sequence | memory epoch | accepted revision | present | 结果 |
|---|---:|---:|---:|---:|---:|---|
| main，live 结束 | 0 | 7 | 1 | 3 | 1 | 原 cue |
| main，cold 与 restore 后结束 | 1 | 11 | 1 | 2 | 1 | 原 cue |
| reset，结束 | 0 | 5 | 2 | 5 | 1 | 符号相反的新 cue |
| pending，故障后恢复 | 0 | 0 | 1 | 0 | 0 | 原空状态 |

恢复较早 checkpoint 会使 memory revision 回到旧值，同时原 owner 增加自己的 epoch。本次真实执行验证了两种代数不能互相替代：旧 owner epoch 的新 request 被拒绝且没有 HIA 调用；新 owner epoch 的合法 request 才继续读取。历史同 ID 请求返回原回执，不是把旧请求当作新执行。

RESET 在另一个 run 中把 memory epoch 从 1 增至 2，立即 READ 得到 invalid/全零，随后新 WRITE/READ 得到新 cue。因此观察到的持久性具有明确 RESET 边界，未通过偷偷重写原 cue 制造成功。

上述是 width 5 的真实 owner 功能验证；数值 ABI 的宽度与边界验证属于此前独立的 HIA qualification。一般的 accepted-sequence 精确保留依据仍是 [CONTRACT_ZH.md](CONTRACT_ZH.md) 的整数复制归纳，而不是从这组有限案例外推无限运行。

## 4. 请求、拒绝与成本账本

独立重算三份 SQLite 快照得到：

| 记录类别 | 数量 |
|---|---:|
| committed intents | 15 |
| 接受的内存操作 | 10 |
| 调用 native 前的陈旧 checkpoint/owner epoch 拒绝 | 3 |
| 调用 native 后的 stale revision / occupied WRITE 拒绝 | 2 |
| committed intent 中的真实 native 调用 | 12 |
| 真实 native 完成、尚无 committed receipt 的调用 | 1 |
| 保留的 pending intent | 1 |

15 条 committed intent 包含显式拒绝；不能把它们全计为接受的内存更新。拒绝回执的 `state_applied=true` 表示 owner 原样提交旧状态，操作是否接受以 `output.accepted` 为准。相同请求的重复调用没有新增 intent、回执或 HIA 执行。

12 次已提交 native 调用的测量时间合计 **130,684 ns**：live 为 85,770 ns，cold 为 44,914 ns。已提交 work units 合计 **75**，包括 12 次 native 路径各 6 units，以及 3 次 host 前置拒绝各 1 unit。这些是本小型功能 fixture 的账本值，不是大规模吞吐、学习成本或端到端加速结论。

pending 分区保留原 reservation **8 units**，剩余 **9,992 / 10,000 units**；owner epoch/sequence 仍为 0/0，memory 仍为空，没有伪造 receipt。该调用的原始耗时和实际 work 在 owner ledger 中未知，独立 checker 明确保留 unknown，不把它们算作零。pending-cold 自身为零 native 调用，是另一项已经实测的事实。

原始 `pending-cold.json` 有一个报告字段细节：helper 返回的 owner `status` 对象被阶段总状态 `PASS` 覆盖。原 SQLite、真实断言和独立 checker 都保留并验证了状态；本轮仅通过只读 SQL 将 owner epoch、sequence、空 state、pending 与 reservation 导出到 `OWNER_DB_SUMMARY.json`，没有修改已执行的 harness 或重跑结果。

## 5. 本地独立复核

下载后只提取 owner 证据至新建只读副本，所有文件设为只读，目录禁止新增内容。调用当前冻结的 `check_owner_evidence.py`，它不导入 `CellOwner` 或 native runtime，也不执行归档内脚本。

checker 逐条重算原 request fingerprint、整数转移和 readout、回执 state digest、work units、reservation 和生命周期 sequence；比较前后快照，确认旧 intent/receipt 字节未改，并核对历史重放没有重复计入 native_calls/native_ns。结果为 exit 0；本地 [LOCAL_INDEPENDENT_CHECK.json](execution_owner_v1/LOCAL_INDEPENDENT_CHECK.json) 与 ROG 的 [INDEPENDENT_CHECK.json](execution_owner_v1/INDEPENDENT_CHECK.json) **逐字节完全相同**。

原证据副本在检查前后逐文件 SHA 一致，完整归档与 116 份冻结源码也保持不变。实际本地命令与退出码见 [LOCAL_CHECK_EXECUTION.json](execution_owner_v1/LOCAL_CHECK_EXECUTION.json)，checker stdout/stderr 一并保留。

可复核结论是：这个冻结持久 MEM 已经通过既有 Python 研究 owner 的真实提交、冷恢复、历史重放、版本隔离与 pending 保留流程。call 后 commit 前缺少 durable native readback 的限制仍存在；本次故障实验验证它会保留未决状态而不重复执行，没有宣称自动完成所有崩溃点。learned 写入/重置策略、容量与淘汰、多细胞科学收益、Rust owner 集成、生产采用和 RSI 仍需各自的实现与证据。
