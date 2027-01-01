# Pocket4 交付时状态：2026 年 12 月 22 日 10:40（纽约）

本次保存观察显示，已知 Laya 控制器仍登记为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，训练任务计数为 **RUNNING 0、COMPLETED 114、FAILED 2、ADMITTED 0**。相较 12:37 UTC 的前次观察，阻塞列表新增 `HOST_FULL_MEMORY_PSI_PRESSURE`，并保留 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。默认采集段为 **FAILURE 249、QUOTE 0**；固定候选、adapter 与 base manifest 的完整 SHA 均与前次相同。

这是一次已完成的有界只读观察。观察时间为 **2026-12-22 15:40:05.685359 UTC / America/New_York 10:40:05.685359（EST）**；前次为 **12:37:30.155669 UTC / 07:37:30.155669 EST**。证据来自现存状态文件和已知工件，跨文件不构成原子快照。本出版阶段只读取保存材料，未再访问 Pocket4。

## 1. 当前记录与前次比较

| 项目 | 本次保存观察 | 解释范围 |
|---|---|---|
| 控制器状态 | `HOLD_NEW_TRAINING_FORWARD_WINDOW` | 已知 `control/status.json` 的记录 |
| 训练任务计数 | ADMITTED 0 / RUNNING 0 / COMPLETED 114 / FAILED 2 | 不代表全主机进程盘点；114 不能解释为累计参数更新次数 |
| 控制器阻塞项 | `HOST_FULL_MEMORY_PSI_PRESSURE`；`TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT` | 前项为较前次新增的记录；本次没有重新测量 PSI 或空闲内存 |
| 默认采集健康状态 | `CAPTURE_UNAVAILABLE`，`quote_fresh_now=false` | 来源为已知 `input/status.json` |
| 当前采集段 | FAILURE 249 / QUOTE 0 | 前次为 218 / 0；失败记录增加 31 |
| 采集器进度记录 | capture_records 249；consecutive_failures 249；completed=false | 状态文件仍写 `process_state=RUNNING`；未用 `/proc` 核实进程存活 |
| 数据刷新记录 | `training_data_refresh_performed=false` | 本次投影字段的保存值 |
| 固定候选与最新登记 ID | 相等 | 只比较同次读取的固定工件与控制器记录，不追查新路径 |

控制器另记录 `completed_jobs_are_cumulative_updates=false`、`optimizer_reset_each_job=true`、`optimizer_reset_between_epochs=false`。因此不应把 COMPLETED 114 描述成同一模型连续完成了 114 次累积优化更新。

最新候选登记仍为 `NO_FORWARD_TRIAL`、`trial_allocated=false`、`future_observations=0`，且 `registration_is_performance_result=false`。这个零只属于该条既有登记。它不改变项目中另行保存的 evaluation-only WATCH 226 行证据，也不否定独立 CPU 完整前向研究；本次不作全项目 future 样本总数结论。

## 2. 工件身份

同次投影中的逻辑候选与父身份：

- candidate_id：`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`
- parent_id：`76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`

| 工件 | 本次完整读取字节 | SHA-256 | 与前次 |
|---|---:|---|---|
| candidate.json | 219,353 | `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` | 相同 |
| adapter.safetensors | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` | 相同 |
| base-manifest.json | 1,416 | `3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701` | 相同 |

大基座 `model.safetensors` 的保存大小为 **643,835,514 B**，本次使用 O_PATH/fstat，内容读取 **0 B**。保存的 stat 身份与前次相同，但本次没有重新哈希基座正文；不能据此宣称完成了新的基座全字节核验。控制器与输入状态文件的内容 SHA 已变化，实际原值及逐文件 fd 稳定标记均保存在 [RESULT.json](RESULT.json)。

## 3. 唯一执行身份与成本

事件 key：`wsp0b80-pocket4-currentness-delivery-observation-v2`。原 H job：**`1a29e68e7be-d253-b4dd`**，host 为 pocket4，`reused=false`。保存终态为 succeeded / exit 0，`output_complete=true`、`output_durable=true`、`terminal_publication_confirmed=true`，无超时、取消或自动重试。

完整 stdout 为 **6,673 B**，stderr 为 **0 B**；两通道均从 offset 0 读到 EOF，seen/stored/next_offset/size 一致，synced=true、truncated=false、log_errors=null。stdout 保留 START、投影结果、TERMINAL 三行。参数中的实际 `-c` 源与原 `probe.py`、协议原字分别相等。

| 成本或限制 | 保存值 / 合同 | 计量边界 |
|---|---|---|
| 五个小文件实际内容读取 | 249,778 B | 另一个基座路径只 stat；总内容上限 430,080 B |
| CPU 观察值 | 约 0.004128873 s | `cpu_before_result`：在结果序列化与输出之前取值，不是完整 Python 或 H 事件 CPU |
| wall 观察值 | 约 0.004952392 s | `wall_before_result`：同样只计到结果生成前，不是完整 H wall |
| Python 限额 | CPU soft/hard 3/4 s；AS 128 MiB；NOFILE 32；alarm 5 s | 原源码设置；TERMINAL flush 后仍检查 CPU≤3 s、wall<5 s |
| H 请求 | CPUQuota 100%；MemoryMax 128 MiB；nice 15；timeout 8 s | 保存请求值，不从该终态推导独立 cgroup 资源实测 |

本次读取使用固定六路径、逐组件 NOFOLLOW、五个内容文件 O_NOATIME、逐文件前后 fd 身份检查；NOATIME 失败没有回退。仅输出白名单标量、工件摘要与文件 metadata，不导出原环境、账户或凭据。工件内容保持私有，公开的是身份和投影。

## 4. 结论的边界

该观察确认了保存路径上的当前登记状态与小工件身份。探针完成并不表示训练已恢复、行情已恢复、资源守卫可通过或模型质量提高。没有 Torch 导入、模型前向、训练、服务操作、broker/socket 动作、生产写入、systemctl 或 `/proc` 读取；也没有重试此前的资源拒绝或修改任何门槛。

输入采集器状态文件中的 RUNNING 与训练任务队列的 RUNNING 0 描述不同对象，不能混为同一个正在训练进程。新增内存压力项是控制器报告，未独立定位具体占用进程或根因。本次也未更改默认采集器、交易设置或 checkpoint。

## 5. 可复核材料

- [probe.py](probe.py)：实际原字源码，12,032 B，SHA `38960bc9b19cf6055912c48731f8d6d8024774758efd12eeb0a7a1d7ad00a5c4`。
- [SOURCE_EVENT_ONLY.diff](SOURCE_EVENT_ONLY.diff)：相对前一已审源码仅修改事件常量；读取逻辑与预算不变。
- [PROTOCOL_FROZEN.json](PROTOCOL_FROZEN.json) 与 [H_REQUEST.json](H_REQUEST.json)：固定协议、源身份及原请求。
- [RESULT.json](RESULT.json)：7,901 B，SHA `50857c5f57b71efa0f962327c8408f8e3ea48c29b4ab36a03db477a26e9483e5`；[OBSERVED_COMPARISON.json](OBSERVED_COMPARISON.json) 保存前后比较。
- [SAVED_BYTE_CHECK.json](SAVED_BYTE_CHECK.json)：ROOT 对原 H、完整通道、源与 argv 的保存字节核验。
- [H_START_RAW.json](H_START_RAW.json)、[H_STATUS_RAW.json](H_STATUS_RAW.json)、[H_READ_RAW.json](H_READ_RAW.json)：原工具回执；[stdout.raw](stdout.raw)、[stderr.raw](stderr.raw)：原通道完整字节。

本目录不含模型正文、原始行情、账户配置或新科学实验。发布使用这些已保存原件和本说明，所有公开文件须在固定 Git 提交完整字节读回。
