# 持久 ClockOrgan Owner：首次机械执行前独立审阅

## 1. 结论与执行状态

**当前五文件可作为预注册版本发布；在下述固定范围内，没有剩余静态阻断。此结论不是测试通过记录。** 根任务仍须发布并核验远端 blob，再授权首次机械执行。审阅者未导入新 Owner、未构造模型、未创建数据库、未运行测试或新增 `Stem.step`，也未生成随机样本。

本审阅负责事务、事件语义、崩溃窗口、竞争、输入所有权和工作账；完整状态与数学一致性另有独立状态审阅。本文核对了最终五文件全文，并额外阅读冻结 `ClockOrgan` 全文和 `Stem.step`/状态校验/加载相关片段。源码审阅不能替代后续真实跨进程结果。

## 2. 精确源码范围

路径均相对 `tools/hcsn/clock_organ_owner_20261230/`；读取前后核对以下 SHA-256。五文件共 1,082 行、60,833 字节。

| 文件 | 行数 | 字节 | SHA-256 |
|---|---:|---:|---|
| `codec.py` | 254 | 12,826 | `65515a971bd563464dc7f8d6d67802c736d56cc4c0ba58b38bb87dfe4e3502d4` |
| `owner.py` | 213 | 11,001 | `f061127118793cd254640d148f9043218a48f548630502dfcdf6f24c0caaa79f` |
| `worker.py` | 112 | 5,254 | `532131394688c00873ec32e0136fce91129cf41f0f9dc57eabf2adb31ac5bc2c` |
| `qualify.py` | 399 | 22,393 | `9bf418fbd1b6ca8856815c4b4dfd03a979923551bf7530df384476ba317d1f8c` |
| `PROTOCOL_ZH.md` | 104 | 9,359 | `c796e4923b05664a8f3e924ceaa3abe2decfc642f6e2678f6488654772fab6d2` |

冻结 Clock 源码的绑定为 `8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6`；其预注册引用为 `8085f98a61193c461fbe61a5786c77d794d374f8`，结果发布引用为 `50e89500d0c1b33963646dd19b5f794614865ff4`。Owner 中的 40 位提交字段本身不证明该提交已远端发布；该事实由根任务的独立发布核验提供。

## 3. 事务与事件语义

`BEGIN IMMEDIATE` 发生在读取当前完整状态、检查重复事件及执行新事件之前。事务内再次核对数据库身份、checkpoint SHA、完整恢复约束、revision、连续事件前沿和最后事件的 state SHA。每个操作都重新加载，没有跨调用的缓存 actor。

事件主键是 `(session, seq)`，不是观测编号。相同 seq/kind/规范输入返回原保存回执；更改 kind 或任一输入字节被拒绝。旧事件重取不调用 `predict/observe/terminal_query`。返回位于 `with transaction()` 内的重复路径也须先执行上下文退出的 COMMIT，才会向调用者返回。新事件则在事件插入、session CAS 更新及 COMMIT 全部完成之后返回序列化回执。

forecast 的完整私有 pending 先成为已提交 checkpoint，下一 observe 才能使用它。输入在等待事务锁之前复制为 Owner 自有 `<f8` 数组，验证、哈希及实际计算使用同一副本。别名控制专门覆盖“复制和哈希之后，调用者修改原数组”的窗口，不声称解决调用者在复制过程中同时写数组的任意数据竞态。

观察计算或后续校验失败只影响局部临时 Organ；未提交的 session/event 不可见。event 插入与带旧 revision/旧 state SHA 的 CAS 在同一事务中，失败会回滚。已提交但未向父进程交付完整回执的事件可按相同请求重新取回。query 关闭会话并占用事件序号，之后同 seq 的 query 只读取旧回执。

SQLite 的单写者与 `BEGIN IMMEDIATE` 语义支持此序列化设计，见 [Transactions](https://sqlite.org/lang_transaction.html)。[WAL 文档](https://sqlite.org/wal.html)与 [synchronous 文档](https://sqlite.org/pragma.html#pragma_synchronous)界定了本地文件系统和 FULL 同步的前提；本审阅没有把进程 SIGKILL 等同于断电或任意存储故障测试。环境元数据查询显示 Python 3.12.16 / SQLite 3.55.0；这次查询没有创建数据库。

## 4. 固定执行计划与真实工作账

`instrument` 先调用真实冻结 `Stem.step`，成功返回后才递增并输出遥测，不替换数学。子进程 stdout 不属于 SQLite 事务，因此提交前丢弃的工作仍可计入。该账适用于已登记的受控故障位置，不保证在任意指令处硬杀都能完整记录最后一次返回。

| 工作位置 | 预期真实核心调用 | 静态核对 |
|---|---:|---|
| driver：12 次观测加 query 的直接参考 | 26 | 每观测两 core，query 两 core |
| driver：竞争胜者的两个观测参考 | 4 | 不执行 query |
| driver：输入别名窗口 | 2 | 一个合法观察；准备 forecast 为零 |
| 子进程：连续持久 Owner | 26 | 12 次观察加 query |
| 子进程：三个中途恢复段 | 26 | 8 + 10 + 8，后两段读取既有 checkpoint |
| 子进程：完整故障恢复链 | 28 | 26 次提交链，加 2 次提交前算完但回滚 |
| 子进程：两轮竞争 | 4 | 每轮两个进程，只接受一对 core 更新 |
| **总计** | **116** | **driver 32 + 子进程 84** |

正常计划创建 19 个工作子进程；其中三个按设计以 SIGKILL 结束，其余正常退出。重复 forecast/observe/query、无效输入及 checkpoint 拒绝、数据库重新打开、私有 pending 校验都应增加零次 `Stem.step`。它们仍执行 JSON、哈希、概率和只读 readout 运算。

checkpoint 内的 `forward_calls` 只记录该已提交分支的语义前沿，不能作为总成本。预期 2 次提交前丢弃由独立 stdout 遥测保留；总账的 116 不可被简化成提交状态里的计数。

## 5. 故障、竞争和负对照的判别力

三类故障分别位于 forecast COMMIT 后、observe 两次真实 core 返回且 SQL 写入但 COMMIT 前、observe COMMIT 后而父进程收到完整回执前。它们验证不同边界。恢复比较完整 checkpoint 和保存回执；分段进程从非零中间状态继续，故不把从初态重放误称为恢复。

两个竞争进程各自持有独立连接，在请求事务之前等待释放。相同请求应得到相同回执且合计仅两次 core 返回；不同输入应只有一个胜者，实际胜者输入用于新的直接参考。该测试提供两连接并发请求证据，未穷举调度，也未强制两个进程在某条 SQLite 内部指令同时执行。

负对照已避免容易混淆的拒绝原因：future-seq 使用合法 READY；复数使用合法 PENDING、正确 seq 与形状，只给 nuisance 加虚部，并检查具体错误；checksum 只修改 SHA、保留合法完整 state。它们不依赖“会话已经关闭”或“schema 本来错误”而意外通过。错误身份、状态形状/数值域、时钟、候选、margin、重复损失及 pending 等另由独立 fixture 覆盖。

审阅中发现并已修正的 runner 问题是 `select` 后 `TextIOWrapper.readline()` 可能在部分行处无限阻塞。最终 `qualify.py` 已改为二进制管道、单调时钟绝对 20 秒 READY 截止时间、`select + os.read` 累积到换行；已读 prefix 在正常收集与清理路径都保留。其余子进程使用 40 秒 communicate，失败清理以 kill 和 5 秒 communicate 收集原字节日志。这里静态核对的是固定工作进程的受控流程，不是对操作系统不可终止状态或再次存储耗尽的无条件可用性保证。

## 6. 完整恢复与适用边界

两个 core 的 b/ready/theta、身份、cursor/time、离散 receipt，两个组合器及 HMM 的 log 状态，margin/EWMA、累计损失和完整 pending 均有显式存储。restore 使用冻结运算顺序从当前状态重算只读 readout，并在独立影子对象上验证 pending；最终使用原存储 pending。它不推进 renewal，也不重新产生整段输入历史。

跨字段约束能拒绝所登记的不一致；它不是任意合法 JSON 都可追溯到某条真实历史的形式证明。HMM 两种累计损失的 `1e-10*max(1,n)` 是固定诊断容差。上限处拒绝新 forecast 而允许 terminal 的控制流已静态核对，未执行接近计数上限的历史。runtime 身份也不是全部 CPU/BLAS/libm 二进制指纹。

本模块的预期增量是同版本、同环境下的完整持久恢复和事件一致性。它不改变权重，不新增学习算法、任务准确率、HIA 原生执行面板、设备授权或持续自我权重编辑能力。数据库 SHA 用于本范围的一致性核对，不抵御恶意共同改写全部字段或整个数据库回滚。首次运行即使成功，也只能据实际日志确认固定机械合同；不得以这份静态预审先写成“116 次通过”。
