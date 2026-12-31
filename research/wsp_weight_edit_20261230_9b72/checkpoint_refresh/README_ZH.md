# Pocket4 有界只读状态复查

观察时间：**2026-12-30 13:04:29.241310–13:04:29.351520 America/New_York**，对应 UTC 18:04:29。较本轮原模型身份观察 10:08:46.565940 晚 2 小时 55 分 42.675370 秒。本次只刷新状态、候选 manifest、forward 注册凭据和少量运行状态；此前模型实验及权重身份分析保持原冻结版本。

## 当前结论

本次新读到的控制状态仍是 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，完成 114、失败 2、运行 0、已准入 0。控制文件自己的更新时间是 13:04:24.225；不能把守护进程存在当作模型正在训练。受限同 UID 进程观察只见两个 resource guard、feed、source-readiness 和 shadow-source；本次未见早先的 consumer-launch 模块。

候选 ID 仍为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，任务 ID 仍为 `c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286`。本次实际读取的 manifest 为 219353 字节，SHA-256 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`，与原观察完整文件摘要相同，且与控制器注册的候选 ID 匹配。

**没有新候选、没有新 forward 试验或收益证据。** 当前注册仍是 `NO_FORWARD_TRIAL`、`future_observations=0`、`trial_allocated=false`、`registration_is_performance_result=false`，原因 `NO_CONTINUOUS_OPEN_WINDOW_FITS`。其注册检查事件时间仍是 **2026-11-05 06:52:00.349 NY**；训练截止仍是 **2026-11-04 17:15:00.959 NY**。13:04 的读取不能把这两个历史事件变成今天发生的训练或验证。

## 与原观察的区别

| 项目 | 原观察（NY 10:08–10:10） | 新观察（NY 13:04:29） |
|---|---|---|
| 控制器任务数 | 完成 114 / 失败 2 / 运行 0 / 准入 0 | 同值，由新控制文件独立读取 |
| 当前候选 manifest | `4e394fc9…ca6a9`，219353 字节 | 摘要及长度均相同 |
| 行情分段 | 失败 13 / 报价 0 | 当前分段失败 304 / 报价 0 |
| 行情健康 | `CAPTURE_UNAVAILABLE`，无新鲜报价 | 同状态；更新时间 13:04:28.207 |
| source-readiness 评估类型 | `STALE_HOLD_HEARTBEAT` | `FULL_SOURCE_ASSESSMENT` |
| source-readiness 结论 | `HOLD_NEW_FUSION_WINDOW`，可用 0 / 不可用 24 | 同结论；更新时间 13:04:15.737 |
| execution 服务 | `activating/auto-restart`，退出状态 6；累计 NRestarts 9853 | 同运行状态，退出状态 6；累计计数 10193 |
| gateway 服务 | `active/running`，PID 1665924；累计 NRestarts 1248 | `active/running`，PID 2722776；累计计数 1291 |
| TCP 4002 | tcp6 LISTEN | 仍见 tcp6 LISTEN |

行情分段会轮换，**不把新旧分段失败次数相减或相加**。本次只提取了当前健康与计数，未再次提取底层 feed 失败原因分布，不能把原来的 `SOCKET_CONNECT_FAILED` 计数冒充新测量。

当前 source-readiness 路径由活跃 source-readiness 进程参数中的既有状态路径定位，读取时对描述符与路径前后身份核对。虽然评估类型已从历史心跳变为完整源评估，但仍报告 24 个 `INPUT_UNAVAILABLE`，`source_revalidation_pending=true`、`cached_result_may_grant_ready=false`。三项理由仍是历史跨度不足、最新权威报价不新鲜、端点与路径覆盖不足。所报最新源报价仍是 **2026-11-03 23:59:12.990 NY**。

控制器本次仍报告 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`、`HOST_FULL_MEMORY_PSI_PRESSURE`、`TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。这些是控制器当前输出，本次未独立采样内存与 PSI。控制器另报告自动交易 false、已发送订单 0、canonical agentd owner 未连接；这些字段不是完整 broker 历史账本审计。

各取最近 5 条 execution/gateway 日志，只保存时间、消息摘要和筛选后的原因码。新日志仍出现 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 与 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT`。服务 active 或 TCP LISTEN 均不能证明 broker API、行情或订单权威终态健康。**本次没有读取 OMS 或执行 E5 全账本复核**，之前关于 E5 的证据仍保留其原观察日期。

## 执行范围与证据

唯一审计任务 `1a2c81ff953-49c7-25b80` 使用固定 key `9b72-pocket4-readonly-refresh-20261230-v1`，正式终态为 succeeded、exit 0，输出 complete/durable、terminal publication confirmed。没有未知启动后换 key 重跑。

预算为 30 秒超时、50% CPU 配额、128 MiB、nice 15。脚本自身报告 wall 0.110235941 秒、Python process CPU 0.018187993 秒；CPU 数值不包含 systemctl/journalctl 子进程、远端管理与运输开销。读取五个小 JSON 文件共 315489 字节；扫描 992 个 `/proc` 条目（上限 4096），检查四个服务和总计十条日志。没有模型前向、梯度、生产文件写入、服务重启、broker 请求或下单。base/adapter/OMS 读取字节均为 0；任务管理器自身留存审计收据及输出不属于应用状态写入。

本次 **没有重新读取或哈希 643835514 字节基座，也没有重新校验 adapter 张量**。manifest 中的 base ID、adapter SHA 只是本次 manifest 所声明的身份；旧张量与基座核验仍引用 10:08 的原证据。所有观察顺序执行，不是系统级原子快照。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `audit_pocket4_readonly.py` | 9757 | `3af83eba1d029e56a622bda2d44c5376c7725a140c136475cf93735e7feec0ac` |
| `REQUEST.declared.private.json` | 10320 | `329e2bd2c33ba09389ca2a51296c7d81f917cac148d250c0f457e25c0caccc53` |
| `RESULT.original.json` | 14468 | `b7233b82d8d4942f1255286ac328f86741b4f5f2270aa8da7663a6815052d81c` |
| `LIVE_STATUS_REFRESH.public.json` | 7392 | `d5354dae163114c2e2e4ad99d53dbbc3d8f03a9083081d202bf8ed3672cf2f02` |

`RESULT.original.json` 由正式 process_read 返回的完整十六进制字节还原，与其 UTF-8 text、长度和 EOF 交叉核对；未对原始科学/审计输出重排 JSON。`START.original.private.json`、`STATUS.original.private.json`、`READ.original.private.json` 保存原工具凭据。公开摘要只摘录必要运行信息；详细路径保留在本任务受控原始证据中。
