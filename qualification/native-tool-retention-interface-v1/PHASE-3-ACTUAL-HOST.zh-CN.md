# 阶段 3：实际 Host 的显式 retention 入点

状态 **PRETEST，0 Rust 测试 / 0普通任务 / 0工具调用**。依赖 9fe19d716 的真实存储原语和 1c16839d 的同 Registry 联合边界。

`prepare_retention_plan_v1` 持原 Host mutex，重新核实际 CURRENT cut、全部原 Replay、同 owner / consumer / workspace / parameter scope，固定原完整 owner lease SHA、CURRENT anchor、全部原 use（完整 Memory 与原期限在 digest 内）和显式保留终点。该计划是数据，不是权限。原完整来源内容继续由唯一 SQL 事务存入 H，授权计划不替代原件。

新 `hepta.memory.retention-owner.v1` binding 与旧七 OPERATIONS 完全分离。实际管理员必须通过原 Registry 另行签发；它只能覆盖该 exact plan，并受原 Memory owner 窗口限制。没有新增 root、issuer 或数据复制迁移。旧 Memory lease、本人的 JSON、伪造 witness 都不能替代这项新 grant。

实际执行顺序：

1. 在原 Host 锁中重新比对原 cut、完整 source identity 和实际 Replay；读取两项真正 Registry token。
2. 同一原 Registry mutex 内，两项当前权限共同检查，原 source 时间再次检查后，仅执行有界本地 Pending CAS；全部原 witness 和 CAS 返回保留。
3. 唯一 SQLite 事务调用 H/A 原语，完整保存 prepared、实际 commit ACK、原 source 时窗 postcheck。失败/不明不重投。
4. 成功后重新计算完整 recovery anchor。到实际 Current CAS 时再次联合真实两项权限，并在最后检查原 source 时间；全量 hash/I/O 不放在这个最后时间门之后。任何早先失败保留 Pending，不用旧 Current 回退。
5. 返回完整原报告：Pending、SQL、Current、末尾权限检查分别保存。已提交 SQL 或已返回 Current 不因后失败被抹掉。后续撤回不会改写这份历史报告。

同 Host mutex 覆盖原源检查、SQL 和 Current 发布，防止正常 Host 源变更插队；两个 Registry 权限的撤回用实际同一锁排序。它不宣称跨独立管理员的无限原子事务。调用方必须在进入之前持久化 exact intent；Pending 或不明提交只能通过将来显式原件 reconciliation，不能自动重跑。

两项新增实际 Host 测试源码分别覆盖：明确新 admin grant → 真 SQL ACK / Current → 同原 lease 与 floor 冷重开 → 原 12 秒 Replay/Memory 到期后仅历史 H 存在 → 原 policy 撤回拒绝；以及旧七操作权限、新 retention grant 撤回均在 Pending 之前拒绝。**测试尚未运行**。

此阶段仍不发行 U，也没有把 `inspect_retained_replay_history_v1` 结果升级为 CURRENT；当前回读的声明只是历史数据。下一最小阶段需在实际 source/SQL 锁中重核完整 H/A/全祖先撤回，复用同 owner 当前权限，另行发出至多 120 秒的 U 并在数值消费入口重新核验。普通 namespace adapter 必须同时保留原 namespace / root /角色当前门；跨 namespace 根到期维持 HOLD。
