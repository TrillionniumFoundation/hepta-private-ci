# Pocket4：05:20 完整只读更新

三份文件分别生成于纽约时间 2026-12-21 05:19:43.475（control）、05:20:07.990（evaluation）和 05:20:09.026（input）。这是三个独立文件的完整读取，不能当作跨文件原子快照。

控制器为 `WAITING_FOR_NEW_MATURE_LABELS`，114 completed、2 failed、0 running、0 admitted；成熟标签与可用未预留成熟标签均为 0。候选仍为 `8fe51f…bf5a`。本次没有重读完整 adapter，ID 相同不代替新权重逐字核验。

资源 blockers 当前为空，manual hold=false，MemAvailable=13,014,573,056 字节，full memory PSI avg10=0、avg60=0.05。worker launch authority 仍为 false，source check=`NOT_PERFORMED_FOR_STATUS`。资源诊断和日历窗口不能代替新鲜数据与实际入训资格。

collector 进程为 RUNNING，但数据为 `CAPTURE_UNAVAILABLE`。当前 segment `1797848323933075087-4a89e444` 中有 18 次 `SOCKET_CONNECT_FAILED`、0 条 QUOTE。此前 04:45 观察的 323 次失败属于不同 segment；不能相减或据此宣布故障率下降。当前 last_valid_quote 为空。控制文件中的累计 source quote 数也不是这次 segment 的新鲜 quote 数。

evaluation 仍为 71 REJECTED、1,005 observed、3,431 censored、0 active prediction，promotion=false。当前候选保留原 `NO_FORWARD_TRIAL` 与 future_observations=0；这是缺少未来试验，不是已观测的未来收益失败。autotrade=false，订单为 0。

历史 completed 作业数不表示 adapter 连续更新 114 次。原 PRICE episode 为 32 行、4 epochs、64 steps；独立 ACT 的 40 行、20 pairs、最多 80 steps 不能并入 PRICE 或 encoder 训练计数。本轮没有 forward、训练、权重写入、服务变更或交易操作。

完整 6 成员私有包为 13,344 字节，SHA-256 `8c1ad010c24f35a8b7e659decd35ffaff773b7dee9ccf4711cfc5c6658b45136`，Library `libfile_fde3_f-c8e79b2f29b881918a476f2df8a9f4cc_8da960a3c0b48191a74898256d846263` v0。公开 `pocket4/PUBLIC_SUMMARY.json` 保存全部三文件的字节数、SHA 与版本。

先前 04:45 的未归档本地文件随执行环境替换而未恢复；本报告使用这次重新完整读取的原件，不把新观察冒充旧文件恢复。已归档 checkpoint、训练诊断和实际研究结果均按原 SHA 恢复。
