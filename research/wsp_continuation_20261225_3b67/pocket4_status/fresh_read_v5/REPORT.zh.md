# Pocket4 只读状态：2026-12-26 01:48 America/New_York

三个已知状态文件分别更新于纽约01:48:24.630、01:48:46.200、01:48:47.206，读取不是跨文件原子快照。[白名单字段与原文件身份](FRESH_STATUS.public.json)

训练状态为HOLD_NEW_TRAINING_FORWARD_WINDOW，原因TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT。RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2；候选SHA256仍为`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，活动预测worker=0。

行情为CAPTURE_UNAVAILABLE。当前新段58次SOCKET_CONNECT_FAILED、0条QUOTE；与上一快照分段不同，不能将两段失败数相减解释为同一累计计数。

MemAvailable=11760840704字节，高于8589934592最低门；full-memory PSI avg10=1.28、avg60=1.99，记录仍包含HOST_FULL_MEMORY_PSI_PRESSURE。这些字段不能单独确定连接失败或训练窗口不足的根因。

观察没有查询broker、下单、修改服务、重读模型大文件或触发训练。当前状态刷新不等于模型刚完成新训练，新行情forward收益仍缺少可验证数据。
