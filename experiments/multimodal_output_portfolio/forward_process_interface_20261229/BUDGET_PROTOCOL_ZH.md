# 共同生成接口的持久预算与快照前沿：V1 预运行协议

## 目标与执行边界

这个模块对同一台机器、同一份 SQLite 数据库中的多个生成过程提供共同的整数资源预算。encoder、HCSN cache、decoder、私有 RNG 由实际 adapter 保存；owner 仅保存固定身份、状态摘要、当前 epoch/revision、预算和动作账目。它是研究接口实现，尚未接入 Agentd 的生产动作授权。

SQLite 数据库是唯一预算权威。模型快照不含可恢复的余额。恢复必须匹配当前已经提交、仍 active 的 frontier，并原子递增 epoch；恢复前的执行者随后无法使用旧 frontier 准入。pending、failed、stopped 状态不能恢复。数据库文件本身被外部回滚、复制后作为第二个 owner、恶意修改数据库或绕过 adapter 直接调用模型，不在这一单机协议的保证范围内。

四个预算轴为 `dense_macs / neural_calls / events / output_bytes`，逐轴使用非负 63 bit 整数。它们不可相加成没有单位的总成本。峰值内存是存量，墙钟时间是测量，分别由实际 transport/adapter 记录；本模块不以静态预算代替这些测量。输入和输出支持、目标、模型版本、合法动作和资源公式身份必须固定；缺失必需模态不能用零分数补齐。

## 调用与守恒式

1. `BudgetOwner.create(path)` 只创建不存在的 owner，不能覆盖旧账本。`create_run` 固定目标摘要、初始预算和动作总数上限；同 run id 不能重置。
2. `register` 固定 process id、完整 Binding、初始状态摘要和实际合法动作集合。`legal_actions_digest` 必须等于 `action_set_digest(allowed_actions)`。初始模型编码同样应作为后续准入动作计费，注册不是隐含免费 encoder。
3. adapter 根据当前 phase 检查动作并计算真实路径的冻结资源公式；调用 `admit(frontier, operation_id, action, Cost)`。owner 在 `BEGIN IMMEDIATE` 事务内完成：核对前沿、拒绝重复 operation id、核对四轴余额、扣除预留、增加 revision、标记 pending 并写账。只有成功返回 ticket 后才允许 adapter 调用 Torch 或消耗私有 RNG。
4. `complete(ticket,new_state_digest,outcome)` 核对原 ticket，提交真实新状态。成功回到 active；实际失败进入 failed；终止进入 stopped。失败不退款；同 ticket 不能第二次完成。发射外部输出须在成功提交之后；外部消费者的恰好一次收件另需传输协议。
5. `restore(frontier,binding)` 核对所有身份和真实快照摘要，要求当前 active frontier，递增 epoch。它不改变 revision、状态摘要或余额。实际张量、RNG、pending token、phase 和历史的序列化摘要由 adapter 独立核对，epoch 不混入模型状态摘要。

令初始向量为 B0，各次已经准入的预留向量为 c_k。每个已提交数据库状态满足 B = B0 − Σ_k c_k ≥ 0，逐轴成立；所有管理事件不进入此和。admit 的锁覆盖读取余额和扣账，因此两个独立进程不能各自消费同一份旧余额。恢复增加 epoch，old frontier 不能再次准入；并发恢复只能有一个成功。

该论证按提交事务归纳：注册和恢复不改变 B；合法准入先核对 c≤B，再写 B−c；失败或成功完成不再次扣费、不退款；拒绝在回滚事务中没有状态变化。数据库提供的单写者事务顺序给出这些归纳步骤的顺序。这里的散列是输入身份与完整性索引，不承担授权或鉴权职责。

admit 成功后、模型调用前崩溃会留下保守预留和 pending。这笔预留不能叫已经确认的物理执行成本，也不能自动退款或从旧快照重试。`reservation_projection` 因此明确标作预留账目；真实调用日志和计数独立记录。该视图按 operation id 排序，是集合投影，不表示因果执行顺序。`inspect` 的 events 按数据库提交序号排序，也不等同于并行模型调用的完成顺序。接口没有把数据库事务与 Torch/外部发射组成一个不存在的原子事务。

## 预定资格

冻结五个文件：`__init__.py/budget_types.py/shared_budget.py/qualify_budget.py/BUDGET_PROTOCOL_ZH.md`，记录 SHA256，运行后逐字再核对。14 个案例全部保留：正常完成与终止；失败后同过程禁止重试、其他过程可继续；非法整数、五身份错误、错误状态/动作/输出字节超支、重复 run/process；修改 ticket、重放 operation id、pending 恢复；零成本动作总数限额；真实独立子进程在准入后以 exit 23 崩溃；4 次双过程争用余额；2 次同一 process 前沿争用；2 次同一快照并发恢复。

所有竞争使用 `spawn` 的两个独立 Python 进程、各自打开 SQLite 连接，以父进程同步开始。无论竞争赢家是谁，都必须只有一个准入/恢复成功。另一个在执行模型之前被拒绝。正常序列、每条错误路径和竞争之后，以全部 operation 的四轴预留求和独立重建余额，与 owner 余额比较，余额逐轴非负；登记和管理事件不能重复收费。崩溃案例必须观察到真实 exit 23、重新打开数据库仍保留 pending 和全部预留；不可把 pending 写成成功。

此阶段没有模型调用、训练、自然质量评分或 NDU 优化，不据此宣称生成质量提升。自然 adapter 的张量、RNG、实际 MAC 公式与跨进程续接资格由另一冻结协议检验。

执行上限：1 CPU affinity；每个进程地址空间 256 MiB；总作业墙钟 30 秒、聚合内存 512 MiB。预期执行数有限，不通过空等待拉长工作。成功标准为 14/14、所有子进程预期退出状态与独立守恒核对通过、源码前后不变。任何失败保留 PARTIAL、stdout/stderr、源与环境；修复要形成新候选版本，不能更改原结果。

## 文档依据

- SQLite Transaction，单写者及 BEGIN IMMEDIATE：https://www.sqlite.org/lang_transaction.html
- SQLite File Locking And Concurrency，rollback journal pager 语义：https://www.sqlite.org/lockingv3.html
- Python sqlite3，明确使用 `isolation_level=None` 和显式 BEGIN/COMMIT/ROLLBACK：https://docs.python.org/3/library/sqlite3.html

这些资料说明实现依赖的事务契约。操作系统、存储设备异常下的持久性仍依赖平台；这次资格不模拟电源故障或磁盘损坏。
