# Pocket4 最终只读状态观察：2026-12-22 12:37:30 UTC

**记录到的训练控制器处于 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，已运行作业数为 0；固定 candidate、base manifest 与 9,988 字节 adapter 的完整摘要仍与 09:20 UTC 观察一致。** 当前阻断码为 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。这是指定六条已知路径的定时观察，不是全机进程盘点，也不是模型效果或生产采用证明。

观察起点为 **2026-12-22 12:37:30.155669 UTC**，对应纽约 **07:37:30.155669 EST**。控制器文件自身时间为 12:37:22.142 UTC，输入状态文件自身时间为 12:37:26.050 UTC。各文件分别核对读取前后 descriptor 身份；跨文件没有原子快照保证。[完整投影结果](RESULT.json) 与 [前次对照](OBSERVED_COMPARISON.json) 保留了这一边界。

## 1. 当时记录的状态

| 项目 | 本次观察 |
|---|---|
| 作业计数 | ADMITTED 0、RUNNING 0、COMPLETED 114、FAILED 2 |
| 控制器状态 | HOLD_NEW_TRAINING_FORWARD_WINDOW |
| 当前阻断码 | TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT |
| 自动交易、订单 | automatic_trading=false；记录的 broker_orders_sent=0 |
| 输入进程记录 | process_state=RUNNING；这是状态文件字段，未读 `/proc` 验证进程 |
| 当前采集分段 | FAILURE 218、QUOTE 0；consecutive_failures 218 |
| 输入健康 | CAPTURE_UNAVAILABLE；quote_fresh_now=false；last_valid_quote_unknown=true |
| 训练谱系字段 | completed_jobs_are_cumulative_updates=false；optimizer_reset_each_job=true |

因此不能把 COMPLETED 114 写成 114 次连续累积权重训练。最新注册条目仍记录 `NO_FORWARD_TRIAL`、future_observations=0、trial_allocated=false，且 `registration_is_performance_result=false`；该条目自身 `checked_at_ms=1793879520349` 是历史注册时间。它不证明整个项目没有其它独立前向或未来样本证据。[原投影及时间字段](RESULT.json)

## 2. 实际读回的权重身份

| 已知工件 | 本次完整读取字节 | SHA256 | 与 09:20 观察 |
|---|---:|---|---|
| candidate.json | 219,353 | `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` | 相同 |
| base-manifest.json | 1,416 | `3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701` | 相同 |
| adapter.safetensors | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` | 相同 |

candidate 的逻辑 ID 为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，与当时控制器记录的 latest ID 相同；parent ID 为 `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`。本次没有沿目录名猜测其它候选或搜索新路径。

643,835,514 字节的基座 model.safetensors **只经 O_PATH/fstat 读取元数据，正文读取为 0 字节**。保存的设备、inode、长度、owner/mode、link count、mtime/ctime 与前次一致；这不等价于本次重新计算基座内容 SHA，也不应覆盖先前完整基座读取的独立证据。[比较范围](OBSERVED_COMPARISON.json)

## 3. 原事件、读取边界与成本

唯一原事件是 `wsp0b80-pocket4-currentness-final-observation-v1`，H job `1a29dc1be19-d253-a4a5`，request digest `d4b12a7814d9d9100ce85aae0415779638cbef75de8da400fa7085e4e87814c5`。原终态为 succeeded、exit0；output_complete、output_durable、terminal_publication_confirmed 均为 true。stdout 完整 6,631 字节、stderr 0 字节，无超时、取消或自动重试。[原终态](H_STATUS_RAW.json) [完整读取回执](H_READ_RAW.json)

本次读取五个小文件正文共 **240,830 字节**，再读取基座 stat。完整路径逐层 fd-relative、O_NOFOLLOW，正文必须 O_NOATIME 且没有降级重试；文件要求 regular、UID1000、nlink1、非 world-writable。基座仅 stat 的合同不同，不把其 nlink3 错写成正文读取门已通过。原始配置、环境、账号、凭据、样本、tensor 载荷未输出；保存内容是白名单标量投影、摘要和元数据。

记录的 **CPU 0.003689179 秒、wall 0.006536894 秒是在 RESULT 序列化前采样**，不是整个工具往返或终末完整 CPU。源码在 TERMINAL flush 后仍验证 CPU≤3 秒、wall<5 秒；原 H durable exit0 证明该最后门通过，但没有另记录精确 post-flush 数值。Python CPU 软/硬限为 3/4 秒、AS128 MiB、NOFILE32、alarm5 秒；H 请求为 1 CPU、128 MiB、8 秒，未把请求字段冒充独立 cgroup 测量。[冻结协议](PROTOCOL_FROZEN.json) [原请求](H_REQUEST.json)

原事件没有导入 Torch、运行模型、训练、改服务、下单或写生产文件；没有读取 `/proc`、systemctl、journal、HFX、OMS 或新内存状态。本次发布只在本地核对原字并整理报告，没有再访问 Pocket4 或重放探针。

## 4. 可复核来源与公开范围

[probe.py](probe.py) 为 12,029 字节，SHA256 `5a3eec0c83a6f15b724bb412dac25da7c188f064e31024f018b75e18e3c79b1e`。[SOURCE_EVENT_ONLY.diff](SOURCE_EVENT_ONLY.diff) 显示相对先前已审源仅事件名称一行变化，六条路径、投影规则及预算均未改。

冻结协议 SHA256 `885341f617c79a6f1bbd510d143604df6e7ce824d4d449197bf767fa3877921a`；RESULT 为 7,855 字节，SHA256 `4d14aefad41bdafcf268c56823d8af37e6c6bc47c524fa75ea3e645d76024ed2`。本地保存字节核验见 [SAVED_BYTE_CHECK.json](SAVED_BYTE_CHECK.json)：原 H launch argv 与源/协议完全一致、完整 stdout 解码与 RESULT 一致、同一 job 终态链完整、三份 checkpoint 文件摘要及基座 stat 对照成立。

公开仓库只保留此源码、协议、投影结果及原 H 控制回执。没有公开原状态文件全文、原样本或 tensor 载荷，也没有把“文件未变”转写成“模型质量已提升”。
