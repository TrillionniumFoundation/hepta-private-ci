# Pocket4：纽约时间 2026-12-21 02:08 只读状态复核

三件完整状态文件分别更新于 2026-12-21T02:07:42.032000-05:00、2026-12-21T02:08:15.705000-05:00、2026-12-21T02:08:13.652000-05:00，不是原子快照。本轮仅读取既有状态，未启动训练、修改权重、调整资源门或发送订单。

训练计数仍为 114 completed、2 failed、0 running、0 admitted；最新候选仍为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。常驻进程和采集进程存在，不代表模型训练正在执行。

当前控制状态为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，资源准入拒绝原因是 HOST_FULL_MEMORY_PSI_PRESSURE。full PSI avg10=0.01、avg60=0.29；可用内存 10589212672 B，高于门中 8589934592 B，但这不替代其他资源条件。归因快照为部分采样、causality=NOT_ESTABLISHED；本轮没有把某个应用识别成已证实原因。

新的采集段 `segment-1797835717571671125-4d723058` 从 2026-12-21T01:48:37.651000-05:00 开始，记录 236 次 SOCKET_CONNECT_FAILED、0 条 QUOTE，data_state=CAPTURE_UNAVAILABLE。它与上次 00:42 快照不是同一采集段，不能把失败数 275→236解释为改善。

评价器仍无活动预测 worker、未晋升；71 个历史 REJECTED、1005 observed、3431 censored 的口径未改变。本次 source_scan_performed=false，latest_quote=null 仅属于该评价来源快照。最新候选的 NO_FORWARD_TRIAL 是既有登记状态，原 checked_at_ms 和 future_observations=0 保留，并非本次新增的模型性能拒绝。

本轮没有重新读取 checkpoint/adapter 字节，因此沿用此前已完成的实际模型核对，不声称权重在这次状态采样中重新校验。原完整 JSON 和工具返回留在私有证据包；公开摘要及逐文件 SHA 可以复核此次观察范围。
