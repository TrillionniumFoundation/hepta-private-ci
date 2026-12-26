# Pocket4：2026-12-25 23:28–23:29 纽约时间的只读状态

**当前记录仍是没有训练 job 运行、没有预测 worker、没有新报价进入本段采集。** 与 21:31 的快照相比，已完成 job 仍为 114，最新 candidate ID 也没有变化。新读取的三个文件分别独立带完整版本与 SHA256，不构成原子快照；没有启动模型、训练、broker 查询或服务修复。

## 新观测与旧事件分开

实际读取区间是纽约时间 **23:28:56–23:29:01**（UTC 04:28:56–04:29:01）。文件内部时间和身份如下；完整 version 字符串保存在 `FRESH_STATUS.public.json`。

| 文件角色 | 文件内部纽约时间 | 原字节 | SHA256 |
|---|---|---:|---|
| control | 23:28:24.593 | 16,404 | `97bac008d57d1969c90f35d67859c186211db41149262c110a370e5ed485f629` |
| input | 23:28:56.402 | 2,867 | `1c21b515ba0cb46bd53ce8bf54e43a96c25b7e1629478f0c619674239cf77529` |
| evaluation | 23:28:59.723 | 2,893 | `0446db218029bb6f39b94f6e908d04867973b428fb6ffc5ea6b4cb3a80bd5aea` |

**文件的新时间不是模型的新训练时间。** control 内嵌的最新 registration 检查时间仍是 **11 月 5 日 06:52:00.349**，所指 candidate 的训练结束时间为 **11 月 4 日 17:15:00.959**。它继续记录 `COMPLETED` training、`NO_FORWARD_TRIAL`、`future_observations=0` 和 `NO_CONTINUOUS_OPEN_WINDOW_FITS`，并明确 registration 不是性能结果。不能把今天刷新的状态文件时间写成今天完成了该模型训练或有效评估。

## 训练和准入

训练 job 计数为 `RUNNING=0 / ADMITTED=0 / COMPLETED=114 / FAILED=2`。状态是 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，当前两个 blocker 仍为 `HOST_FULL_MEMORY_PSI_PRESSURE` 与 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。

记录的可用内存是 **14,046,392,320 B**，高于最低 **8,589,934,592 B**；但 full-memory PSI 的 avg10 / avg60 为 **4.99 / 2.09**，内存压力门仍未通过。状态内的负载归因采样是部分覆盖，且明确 `causality=NOT_ESTABLISHED`；这些数值不能证明某个进程造成了压力。

窗口预检仍不 ready。声明的普通周历下一开窗是 **12 月 27 日 17:15 纽约时间**，但日历字段不证明节假日、计划停机、未来行情数据或 worker 准入。采集历史同时保留 `KNOWN_OPEN_FAILURE_UNRECOVERED`，不能用当前周末时段解释掉之前开市窗口的数据故障。

训练 lineage 继续报告“从配置父模型开始的有界连续 episode”：每个 job 重置 optimizer，epoch 内连续；价格阶段最多 32 个唯一行、64 个 optimizer step，辅助 ACT-only 阶段最多 40 行、80 step。114 个 completed job **不是**在同一模型上连续累计 114 次参数更新，也不是 114 个独立泛化验证。这里复述的是状态中的 lineage，没有重新读取 checkpoint 或验证训练数组。

## 采集、评估和路由边界

input 的 `process_state=RUNNING` 指采集进程，不是训练 job。该新 segment 从 **23:21:59.004** 开始；截止文件记录，共 **18 次 FAILURE、0 次 QUOTE**，失败全为 `SOCKET_CONNECT_FAILED`，`quote_fresh_now=false`，`last_valid_quote_unknown=true`。最新保留 probe 时间为 **23:28:30.154**。segment 计数不能与 21:31 旧段的 25 次失败相减后解释为改善。

evaluation 仍为 `active_prediction_workers=0`、状态计数 `REJECTED=71`，canonical owner 未连接。顶层记录数为 observed 1005 / censored 3431；兼容最终 progress 的闭合覆盖子集为 observed 475 / censored 1614 / pending 0，两者不是同一统计范围。闭合覆盖诊断明确不是模型性能结果，不能把缺少预测或被准入拒绝的 slot 改写成模型能力失败。

此前外部 **22:07** 的 API handshake 是另一个层次的观测。本次没有重读该原事件、没有连接 broker，也没有盘点当前 Unix socket listener。能据三份新原件确认的是：稍后的采集状态仍记录工具路由连接失败与本段零报价。API handshake 本身不证明 `market.get_quote` 的工具 socket 可达或报价已被 source admission 接受。

## 保存范围

路径从实际 Pocket4 service/config 字段及三个目标目录的文件名恢复，没有套用 ROG 的用户名。一次早期文件名搜索触及预定 2,000-entry 上限，保留为不完整发现，不作为不存在证明；之后直接读取已定位的三个 status 文件。所有失败发现、原工具回执、原 UTF-8 文件、完整版本、请求和时间均在同目录 `private/`。

公开文件只保留所需字段、字节身份与明确时间换算；绝对主机路径、进程 ID 和详细主机进程归因不公开。投影由 `PROJECT_SAVED_STATUS.py` 只处理已保存原件，`PROJECTION_RECEIPT.json` 记录来源。观察者本次 broker 查询、订单、服务/控制写、模型权重读取与重 hash、forward、训练均为 **0**；这些是本次操作范围，不是全 broker 账户活动声明。
