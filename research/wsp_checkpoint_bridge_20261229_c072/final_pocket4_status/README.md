# Pocket4 末次只读状态与 checkpoint 身份

有效观察窗口为纽约时间 2026-12-29 23:32:10–23:32:16（UTC 2026-12-30 04:32:10–04:32:16）。开始和结束使用 clock.curr_time 记录，分辨率为 1 秒。两份状态文件及两个文件身份分别读取，不构成原子快照。

## 实际观察

| 项目 | 状态或身份 |
|---|---|
| 调度状态发布时间 | 纽约时间 23:31:52.609 |
| 调度状态 | HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE |
| 训练 jobs | ADMITTED 0、RUNNING 0、COMPLETED 114、FAILED 2 |
| 当前预检阶段 | NEW_TRAINING_RESOURCE_PREFLIGHT |
| 调度器报告的阻断 | HOST_AVAILABLE_MEMORY_BELOW_8GIB、HOST_FULL_MEMORY_PSI_PRESSURE、HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE |
| worker lease / 训练数据刷新 | false / false |
| 评价状态发布时间 | 纽约时间 23:32:14.666 |
| active prediction workers / promotion performed | 0 / false |
| 最新候选身份 | 与本轮固定 child 相同 |
| child adapter | 9988 字节，SHA 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| child manifest | 219353 字节，SHA 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9 |

状态文件的 last_candidate_id 仍为 8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a，与被审 child 绑定。adapter 和 candidate manifest 的完整文件 SHA 都未改变。这里只证明最新候选身份未漂移，不把它改称生产在线 checkpoint 已激活。

调度器保留的该候选注册状态仍是 NO_FORWARD_TRIAL、future_observations=0、trial_allocated=false、registration_is_performance_result=false。其 checked_at_ms 是更早的原注册记录，不能把本次文件读取时间冒充新验证时间。这个状态不是新发生的模型质量拒绝。

评价器的 REJECTED=71 是原发布状态中的累计计数，本检查不进一步分类它们。latest_quote_ms=null 的原字段范围明确是 OUTCOME_SOURCE_SNAPSHOT_NOT_GLOBAL_SOURCE_HEALTH，不能由它判断整个 feed 当前是否健康。两份文件报告 automatic_trading=false、broker_orders_sent=0；本检查本身没有执行任何订单操作。

## 范围和读取故障

本次只调用文件读取、完整文件摘要及有界目录定位工具；没有启动远端进程、模型前向、训练、服务写入、硬件准入试验或 ledger 扫描。资源阻断来自当前调度器报告，没有将它当作新的独立硬件测量。RUNNING=0 的文件状态也不能扩写为所有宿主进程都不存在。

初次路径假定把 status.json 放在候选根目录、把 candidate.json 放在 artifact 的父目录，均未命中。一次失败的多文件读取返回非 JSON 诊断，摘要解析随之失败；那次并行的两份元数据响应未保留，不宣称其内容。之后仅以有界目录列表确认实际 control/status.json 和 artifact/candidate.json，再读取准确路径。有效窗口内的最终结果和完整摘要保存在 STATUS.public.json。查找失败不是模型执行失败，也没有触发科学矩阵重跑或服务重试。

本末检发生在独立 CPU 完整矩阵结果复核之后。所有旧科学结果和 manifest 均保持原字节，本目录只增加新的末次观察证据。
