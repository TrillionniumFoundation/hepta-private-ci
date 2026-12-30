# pocket4 HeptaTrader 只读实时审计

取证时间为 2026 年 12 月 30 日纽约时间约 10:08–10:12。多个快照分别读取，不作为原子状态快照。完整原输出保存在授权私有证据包；本目录公开身份摘要；没有模型 forward、梯度更新、模型写入、服务变更或 broker 请求。本轮已停止重复轮询。

实际状态为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`：114 个 COMPLETED、2 个 FAILED、0 个 RUNNING、0 个 ADMITTED。最新候选仍为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，注册为 `NO_FORWARD_TRIAL`，future observations=0。阻塞包括可用内存不足 8 GiB、内存 PSI 压力和训练/forward 时间窗不匹配。注册不构成真实收益结果。

实际部署链是 Laya 冻结基座加 2,379 个 F32 RowLoRA 参数，与 ROG 研究用的四个 HCSN speech checkpoint 不同。完整基座 643,835,514 bytes、170 个张量、321,908,998 个标量；完整流式 SHA256 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` 与 manifest 一致。当前 adapter 为 9,988 bytes，SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`；六个张量全部有限，候选 JSON 的 adapter 绑定匹配。

114 个完成任务不是 114 次累积训练：任务之间 optimizer 重置。PRICE 每个 episode 至多 32 个独立行、64 个 AdamW 步；ACT 是单独阶段，至多 40 个独立行、80 步。重复呈现不增加独立样本数，训练内指标不能换算为实时端到端收益。

当前行情片段只有 `SOCKET_CONNECT_FAILED`、QUOTE=0。片段轮转，不能将不同快照的失败计数相加。readiness 为 24/24 `INPUT_UNAVAILABLE`、0 usable，属于 stale hold heartbeat，权威来源重新验证仍待完成；最近权威 quote 仍为 2026 年 11 月 3 日纽约时间 23:59:12.990。

完整 OMS 重新读取 53,092,563 bytes，SHA256 `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80` 与此前 47,519 行 E5 审计字节完全相同。原先缺失的权威订单终态没有新增证据可闭合。执行器因 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 反复退出，网关存在 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT` 记录；瞬时 active 不等于 ready。

被动配置读取显示目标为 127.0.0.1:4002，TCP6 4002 有监听。没有发起 broker API 调用，因此监听不能证明 API、行情订阅、账户状态或缺失的 completedOrders / 零成交取消证据可用。未重启 broker、未解除 E5 保护，未把未知订单状态当作已终结。

这些外部输入和执行证据缺口不能由修改权重补造。HIA 参数生成通过、研究 checkpoint 的自重建改善和 pocket4 生产收益恢复必须分别陈述。

`LIVE_STATUS.public.json` 汇总上述观察、精确时间及原文件 SHA。原始输出和工具收据保留在授权私有证据包，不随本公开目录上传。该目录的审计结论仅对应本次实际观察时段。
