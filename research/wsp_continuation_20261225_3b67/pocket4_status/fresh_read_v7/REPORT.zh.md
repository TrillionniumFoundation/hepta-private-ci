# Pocket4 最后一次有界只读现场核验：v7

本次观察没有看到训练恢复或新候选登记：RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2，与 v6 相同。当前行情采集段仍无 QUOTE；execution 服务持续拒绝恢复。gateway 的 active/running 只证明该 unit 在运行，不能据此认定行情入口或 broker 会话已恢复。

## 观察时间与读取范围

三个状态文件通过官方完整小文件读取接口取得，各自绑定版本与 SHA；它们不是跨文件原子快照。接口调用区间为 **2026-12-26 04:39:09–04:39:33（纽约）**；文件内部更新时间分别为：

| 状态 | 内部更新时间（纽约） | 原件字节数 |
|---|---|---:|
| control | 04:38:50.607 | 16,396 |
| input | 04:39:09.953 | 2,871 |
| evaluation | 04:39:13.365 | 2,893 |

普通 service / bounded journal 观察发生在 **04:39:35.469–04:39:39.461**。原 durable job 已可信 succeeded/exit0，stdout 9,390 B、stderr 0 B，complete、durable、terminal publication confirmed 均为 true。该成功仅指只读诊断成功。

随后在 **04:41:31–04:41:34** 读取当前 control 明确指向、与 v6 相同的一个历史登记小文件，以核对候选 manifest 指纹；没有读取权重 payload。

## 当前训练和登记

| 项目 | 本次记录 |
|---|---|
| RUNNING / ADMITTED / COMPLETED / FAILED | 0 / 0 / 114 / 2 |
| control 状态 | HOLD_NEW_TRAINING_FORWARD_WINDOW |
| reason | TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT |
| 当前 blocker | HOST_FULL_MEMORY_PSI_PRESSURE；TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT |
| 最新候选 | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| 登记状态 | NO_FORWARD_TRIAL；training_state=COMPLETED；trial_allocated=false |
| forward future observations | 0 |
| 活跃 prediction workers | 0 |
| evaluation 历史计数 | REJECTED=71；observed=1,005；censored=3,431 |

候选登记事件仍是 **2026-11-05 06:52:00.349（纽约）**；其 training_end 是 **2026-11-04 17:15:00.959**。它是新读取的旧登记元数据，不是本轮新训练或 forward 收益结果。状态同时明确 completed jobs 不是同一模型的累积更新计数。

候选 manifest SHA 为 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`；登记的 adapter SHA 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，两者与 v6 相同。这是登记身份对账，不能替代对实际 checkpoint 原字重新验 hash；本次没有重新读取或扫描 643 MB 基座。

资源诊断记录 MemAvailable=10,664,312,832 B，高于所报最小 8,589,934,592 B，但 full-memory PSI avg10=8.83、avg60=9.79，系统仍给出 HOST_FULL_MEMORY_PSI_PRESSURE。原字段 causality=NOT_ESTABLISHED；不能从此快照归因某个具体进程。

## 行情、execution 与 gateway

当前 segment：QUOTE=0、FAILURE=37，全部失败原因为 SOCKET_CONNECT_FAILED，quote_fresh_now=false、last_valid_quote_unknown=true。该 segment 与 v6 不同，因此 37 不是可与 v6 直接相加或作差的累计数；这些是 capture 记录，也不是独立市场更新。

| unit | ActiveState / SubState | ExecMainStatus | NRestarts |
|---|---|---:|---:|
| execution | activating / auto-restart | 6 | 62,017 |
| gateway | active / running | 0 | 7,799 |

只读取 execution 最后 24 条 journal 记录，保存固定错误谓词与摘要，没有输出账户或订单正文。其中 3 条包含 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`，发生在纽约 04:38:09.526550、04:38:41.449519、04:39:16.962693。没有打开或改写恢复 ledger，也没有生成订单终态或授予 resume 权限。

当前输入状态把时间标为 OUTSIDE_REGULAR_FX_WEEKLY_SESSION，并报告下一常规日历窗口为 2026-12-27 17:15（纽约）。这只是保存状态的日历判断；它同时声明节假日/计划停机未证明、calendar 不授予行情订阅或交易权限。不能把下一日历窗口当成已恢复承诺。

控制状态仍记录 automatic_trading=false、automatic_promotion=false、broker_orders_sent=0；evaluation 的 canonical_owner_connected=false。观察器没有更改任何这些状态。

## 交付与限制

公开摘要保存三文件原 size/SHA/version、各观察时间及明示字段投影；私有包保存完整原读取回执、原文件、精确只读 source/request、可信终态和输出。公开摘要来自保存原件，不重跑查询或模型。

本轮为 3 个固定状态文件、1 个当前关联的历史登记元数据文件、2 次固定 systemctl show、最后 24 条 execution journal 的单次观察。0 模型/forward/训练/PMF；0 broker 请求、订单、ledger 访问、服务重启或控制状态写入。它不是全主机盘点，不证明新行情恢复、订单已完成、交易能力提升或生产采用。
