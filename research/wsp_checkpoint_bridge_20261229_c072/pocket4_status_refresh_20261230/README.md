# Pocket4 状态与 feed：第二次末检

本次观察窗口为纽约时间 2026-12-30 00:57:22–01:00:14（UTC 05:57:22–06:00:14）。原纽约 2026-12-29 23:32:10–23:32:16 快照仍保留在 final_pocket4_status/，原字节未改。本包是不同时间文件读取形成的非原子观察，不将文件状态扩写为全部宿主进程清单或新的硬件准入测试。

## 当前观察

| 项目 | 本次原文件报告 |
|---|---|
| 训练调度 | HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE |
| ADMITTED / RUNNING / COMPLETED / FAILED | 0 / 0 / 114 / 2 |
| 当前阻断 | HOST_AVAILABLE_MEMORY_BELOW_8GIB、HOST_FULL_MEMORY_PSI_PRESSURE、HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE |
| worker lease / 训练数据刷新 | false / false |
| active prediction workers / promotion | 0 / false |
| 评价累计计数 | REJECTED 71；本检查未逐项判定拒绝原因 |
| child adapter | 9,988 B，SHA 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| candidate manifest | 219,353 B，SHA 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9 |
| collector 当前段 | QUOTE 0、FAILURE 233；全部失败原因计数为 SOCKET_CONNECT_FAILED |
| 既有记录尾部 | 只读最后 5 行，均为 SOCKET_CONNECT_FAILED，tool exit 4，时间戳未重写 |
| readiness | HOLD_NEW_FUSION_WINDOW，usable 0、unusable 24，INPUT_UNAVAILABLE 24 |
| readiness 报告的最新源 QUOTE | 纽约 2026-11-03 23:59:12.990，原 epoch 1793768352990 |

child 与 manifest 的完整文件 SHA 均与原快照一致，last_candidate_id 也仍指向该被审 child。这证明被读候选身份未变，不证明生产 activation。保留的 NO_FORWARD_TRIAL、future_observations=0 和 NO_CONTINUOUS_OPEN_WINDOW_FITS 来自旧注册记录；原 checked_at_ms 没有被替换成当前读取时间，也不是新的模型性能拒绝。

feed status 的快照早于 collector 文件，前者记录 FAILURE 225、后者记录 233；这与非原子、持续更新的状态相容。本包没有把它们强行合并成同一时点。两者均报告有效 QUOTE 为 0、没有 last_valid_quote；尾部五行提供最近持续连接失败的直接既有记录。

readiness 的最新源 QUOTE 是该服务报告值，不是本审查新做全库扫描的结论。其状态为 STALE_HOLD_HEARTBEAT，source_revalidation_pending=true、cached_result_may_grant_ready=false。该文件发布时间为纽约 00:59:47.847，source_assessed_at 为 00:58:47.816；报价年龄在发布时约 56.04 天。评价器自身 latest_quote_ms=null 的范围仍只是 OUTCOME_SOURCE_SNAPSHOT_NOT_GLOBAL_SOURCE_HEALTH，未被用来单独判定整个 feed。

## 读取一致性与保留失败

control、evaluation、feed、collector 均通过一次完整小文件 binary read 取得；完整响应的版本和 SHA 保留在 STATUS.public.json。两个 checkpoint 身份用原 H file_info 完整摘要取得，没有读取完整 checkpoint payload。active segment 来自同一既有 feed status，尾部只读 5 行，没有目录扫描或历史 ledger 扫描。

readiness JSON 超过单次 64 KiB 分页限制且持续更新。两次 expected_version 分页的第二块都被工具拒绝 source version changed；两份不完整数据未拼接、未当作一致快照。一次按缩进匹配的只读 view 没有命中，因为原文件是紧凑单行 JSON；该查找失败也保留。

随后唯一启动一个标准库小进程，从同一已知 readiness 文件的单个 descriptor 读取，cap 131,072 B，校验读取前后 fstat、精确字节数、schema 和 period。实读 70,849 B，SHA 7c34deebb89a51caa0f78476fcac5315c76f13e9cef22dbd3433c1d73a6ff28c，路径后查仍为同一 inode。它只读状态及自身 cgroup，不调用模型、collector、broker、服务管理或训练。

该作业 ID 为 1a2c588b02c-49c7-1dbe9，原 durable succeeded/exit 0，stdout 1,899 B、stderr 0；128 MiB/CPU 100%/nice 15/30 秒合同下，观察峰值 17,960,960 B、OOM 为 0。这是一个文件状态读取进程，不计为科学实验。原 stdout 字节与终态投影分别保存在 READINESS_ORIGINAL_STDOUT.public.json 和 READINESS_EXECUTION.public.json。

原执行源码保持精确字节并留在私有存档；为避免发布私有路径，公开源是明确标注的路径脱敏审阅副本，未被执行。READINESS_SOURCE_EXPORT.public.json 绑定两个版本的摘要和唯一脱敏差异。原读工具响应、失败回执与含私有定位字段的生命周期均留私有；公开只列其摘要。

本轮新增模型前向、训练、行情请求、订单/撤单、服务写入、历史 ledger 扫描全部为 0。当前连接故障的观察不授权跳过原 E5 订单终态缺口，也不表示已经恢复原行情源。
