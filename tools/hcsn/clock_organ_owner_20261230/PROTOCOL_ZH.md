# 双细胞组合器持久 owner：固定机械验证协议

## 1. 范围与执行顺序

本模块为已发布的 `ClockOrgan` 添加本地持久状态 owner，不改 core、readout、时间常数、HMM 假设或在线组合规则。依赖为 clock 预注册 `8085f98a61193c461fbe61a5786c77d794d374f8` 及结果发布 `50e89500d0c1b33963646dd19b5f794614865ff4`。fast/slow NPZ 来自 `7df9370e0c632f2ddf4288cd02ab5cccf7231c2b`，按原 SHA 核对。

先完成协议、源码和独立静态审阅，根任务发布后逐远端 blob 核验，再授权完整机械执行。运行前不导入新测试、不执行新 `Stem.step`、不生成随机面板。40 位十六进制协议字段只提供引用，其格式检查不证明远端提交已经发布。

目标为同版本、同 runtime 的完整中途恢复、事件幂等与事务一致性。没有训练、GPU、外部 LLM、真实设备操作、准确率评价或持久自编辑采用。

## 2. API 与事件序号

`ClockOwner(path, create=True, protocol_commit=...)` 仅创建尚不存在的数据库。普通构造打开既有库，拒绝当前 code/model/runtime 身份不符。`create_session(name)` 建立初始会话。

序号表示事件，并非观测编号：

```python
owner.forecast(name, 0)
owner.observe(name, 1, numeric32)
owner.forecast(name, 2)
owner.observe(name, 3, next_numeric32)
owner.terminal(name, 4)
```

新事件使用当前 revision。已存在 seq、相同 kind 和规范输入返回原保存回执，不再调用 core；同 seq 改 kind 或输入被拒绝。终端 query 可幂等取回，只能在无 pending 时新执行。最大观测计数 `2**52-2`；达到上限拒新 forecast/observe，仍允许 terminal，避免无法完成的 pending。

输入先拒绝复数/非数值 dtype，再复制成 owner 自有连续 `<f8` 数组，校验 numeric32、有限域及第 0 维 ±1，然后哈希。后续哈希与执行只用该副本，调用者等待锁时修改原数组不会改变事件。规范输入的不同字节，包括干扰坐标，属于不同请求。

## 3. 完整 checkpoint

采用显式 JSON，不使用 pickle，不从文件执行代码。恢复检查 key 集、类型、有限性、形状、数值域、身份和前沿。

保存两 core 的独立身份、完整 boundary/ready/theta、cursor/physical_time/receipt；margin、EWMA 及固定 decays；两 gate 的原始 log_weights、三专家及混合累计损失；HMM 固定 12 候选顺序、p/h、log_odds、log_weights、候选与混合损失、观测计数；last/total/closed/forward_calls；全部 12 方法累计损失；完整私有 pending。

pending 包含 HCSN/EWMA 的 experts/weights/mixture，及 HMM 的 prior_log_odds、log_plus、log_minus、mixture 和两种 mixture_log。不能只保存公开概率，不能以已下溢的 exp 权重代替 log 权重。

设已提交观测数 n：

| 阶段 | 两 core cursor/physical_time | HMM observations | checkpoint forward_calls | revision | pending |
|---|---:|---:|---:|---:|---|
| READY | n | n | 2n | 2n | 无 |
| PENDING | n | n | 2n | 2n+1 | 完整锁定值 |
| CLOSED | n+1 | n | 2(n+1) | 2n+1 | 无 |

恢复会执行验证算术：从已存 b/memory 按冻结 `Stem` 原运算顺序重新计算 readout，核对 margin；用独立影子 `predict()` 核对 pending 私有量。没有 renewal 推进、`Stem.step` 或新对外预测。验证后 observe 使用原存储 pending，不用影子值替换。故称零 core 前向的恢复验证，不称零计算。

两 gate 的 fast/slow/uniform 与 mix 累计损失和顶层重复字段严格交叉核对。HMM log-domain 与 probability-domain 累计允许固定诊断容差 `1e-10*max(1,n)`；这不是向外舍入认证。有限合法 checkpoint 也不是对全部历史的形式证明。

身份绑定 codec/owner、冻结 clock 源码、NPZ SHA 及 model/core/runtime ID。现有 runtime_id 绑定 NumPy 版本、机器字节序与五个执行源，不是全部 BLAS/libm/CPU 二进制指纹。只验证实际同环境跨进程恢复，不主张任意平台逐位相同。

## 4. 原子提交

使用 SQLite WAL、synchronous=FULL、foreign_keys=ON。metadata 保存身份；sessions 保存 revision、完整 checkpoint 和 SHA；events 主键 `(session,seq)`，保存 kind、规范输入字节/请求哈希、完整回执/哈希和 state SHA。

`BEGIN IMMEDIATE` 后重读完整状态，核对连续事件前沿和最后事件 state SHA。局部计算成功后，event 插入与 session revision/state SHA CAS 更新处于一个事务。COMMIT 后才返回新回执。不存在跨操作 actor 缓存，也不以 core_id 重贴旧状态。

forecast 必须先持久锁定 pending。observe 提交前死亡，event/state 一起回滚，但已执行计算仍计成本；提交后回执丢失，重试读原回执。WAL/FULL 依赖 SQLite 与实际文件系统；SIGKILL 是进程故障，不是断电测试。tmpfs 不是断电持久介质；校验和也不防整个数据库恶意回滚。

## 5. 固定机械用例

主序列为 12 个符号 `(1,-1,-1,1,1,1,-1,1,-1,-1,1,1)`。其余 31 维按 `worker.inputs()` 的确定性有界公式生成，无随机种子或潜在标签。竞态另用第 1 个观测的固定反符号候选；调度决定胜者，保存实际胜者输入，不将它算作新泛化样本。

发布前固定以下范围，不按执行结果增删：

1. 直接 ClockOrgan 连续计算，保存每个 forecast/observe/query 的完整 payload/checkpoint。
2. 单持久 owner 子进程执行 12 观测与 query；所有 payload 和完整最终状态等于直接参考。
3. 三个新进程分别执行 `[0,4)`、`[4,9)`、`[9,12)` 并 query。拼接回执等于连续 owner；后续进程从中间 checkpoint 开始，不从初态重放。
4. 观测 index=3 的 forecast COMMIT 后 SIGKILL；重开必须恢复原完整 pending，原 forecast 回执可幂等重取。
5. 随后 observe 两次真实 core 推进结束、SQL 写入但未 COMMIT 时 SIGKILL；重开后全 checkpoint/event 前沿等于原 pending，重试匹配参考。
6. 下一 observe 在 COMMIT 后、向父进程发完整回执前 SIGKILL；同 seq/input 重试零 core 调用取得保存回执，再继续完整尾部。
7. 关闭后的 query 跨进程幂等重取，完整回执不变且零 core 调用。
8. 两进程屏障后同时提交相同 observe，只执行一对更新且回执相同。下一事件提交两个不同输入，只能一方提交，另一方拒绝。最终全状态与记录胜者输入的直接计算相同。
9. 在输入已复制/哈希、尚未进入事务的受控线程窗口改变调用者原 ndarray；请求身份、计算和全状态仍等于复制前输入。
10. 拒绝异输入/异 kind 重放、越序、闭合后新观察、复数。future-seq 负例在合法 READY，相同操作正确 seq 原本可执行；复数负例在合法 PENDING、正确 seq/shape，只修改 nuisance 为 `.04j`，并核对具体拒绝消息。
11. 拒绝错误 core/runtime、b/theta 形状、非有限值、时钟、HMM 候选/计数、伪 margin、重复损失不一致、修改私有 pending、重复 JSON key。checksum 负例保留完整合法 state，只改其 SHA，避免混淆 schema 拒绝。

拒绝和旧回执重取不推进 core，既有完整状态应保持。所有子进程等待有界；超时/ready 失败后清理已启动的子进程并保留其 stdout/stderr 和已观察到的实际调用标记，不遗留后台计算。

## 6. 预期工作账与回执

计数包装器先调用真实冻结 Stem.step，成功返回后才发出 `actual_core_step_returned` 遥测。没有 mock 数值或替换权重。子进程遥测经 stdout 独立保存，不随 SQLite 回滚。故障注入位于两次返回后的明确窗口；不把任意指令处死亡也声称具有精确返回计数。

| 范围 | 预期新增真实 core 调用 |
|---|---:|
| driver 完整直接参考 | 26 |
| driver 竞态胜者的两个观测参考 | 4 |
| driver 受控输入别名窗口 | 2 |
| 子进程连续 owner | 26 |
| 三进程分段恢复合计 | 26 |
| 故障恢复链：26 提交链 + 2 提交前丢弃 | 28 |
| 两轮双进程竞态合计 | 4 |
| **合计** | **116** |

driver 32、子进程 84。checkpoint forward_calls 只表示已提交语义步；2 次算完但回滚的推进另计，不能被回滚抹掉成本。forecast、恢复校验、读旧回执、拒绝控制无新增 Stem.step，但仍有 JSON、哈希、读出和概率验证算术。

所有实际执行落在本任务 `/dev/shm/hepta-hcsn-127ab2eff1ed/` 的全新目录。保存命令、PID、UTC 起止、退出码、stdout/stderr、真实调用遥测、部分检查、失败原因及最终回执。首失败不覆盖、不静默重跑，源码、权重和输入不随结果修改。

授权后从仓库根目录执行，占位符必须替换为根任务已发布并核验的真实 owner commit：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -m tools.hcsn.clock_organ_owner_20261230.qualify --protocol-commit <PUBLISHED_OWNER_COMMIT> --output-directory /dev/shm/hepta-hcsn-127ab2eff1ed/hcsn-clock-owner-first-run
```

每步重新加载、验源与核对完整状态以恢复语义可审计为目标，不宣称端侧性能已优化。即使用例全部通过，也不会新增通用语义、全模态、设备授权、自动架构创新或无限 RSI 能力。
