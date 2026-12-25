# Pocket4 最后一次有界只读状态刷新

本次唯一原 H `1a29f0c1002-d253-c1f2` **durable exit 0**，完整 stdout **12,872 B**、stderr **0 B**。观测开始于 **2026-12-22 18:38:18.097109 UTC**，对应 **America/New_York 2026-12-22 13:38:18.097109（EST，UTC−05:00）**。只读取既有状态、小型 checkpoint 文件、当前已记录 capture 段的有界首尾，以及两个既知用户服务的只读状态与短 journal 尾部。

## 当前记录的状态

| 项目 | 本次保存的观测 |
|---|---|
| 控制器 | `HOLD_NEW_TRAINING_FORWARD_WINDOW` |
| 训练任务计数 | ADMITTED 0，RUNNING 0，COMPLETED 114，FAILED 2 |
| 当前 blocker 字段 | `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT` |
| 自动交易 / 本记录 broker orders | false / 0 |
| 本记录 training data refresh | false |
| 当前 input 进程字段 | RUNNING；该字段不表示训练或报价可用 |
| 当前 capture 状态 | `CAPTURE_UNAVAILABLE`，当前段 FAILURE 227、QUOTE 0 |
| 最后三条完整 capture 失败记录 | 全为 `SOCKET_CONNECT_FAILED`，原工具 exit 4 |
| Execution 用户服务 | activating / auto-restart，ExecMainStatus 6，NRestarts 51,878 |
| Execution 最近六条日志中的错误码 | `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` |
| Gateway 用户服务 | active / running，NRestarts 6,522 |
| Gateway 最近六条日志中的旧失败 | `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT`，exit 7，随后已记录 restart |

Gateway 的 running 是进程状态，不能据此认定它已经提供可用报价。两个文件和两个服务分别读取，整个观测不是跨文件原子快照；capture 的状态计数与记录 sequence 也不应相减当作新增独立市场样本。

15:40 时控制器还列出 `HOST_FULL_MEMORY_PSI_PRESSURE`，本次 blocker 列表未列出它。本次没有重新探测内存或 PSI，不能把这一字段变化写成主机内存压力已经消失。COMPLETED 114 是保存的任务累计计数，原 lineage 仍注明这些任务不是累计权重更新，且每任务重置 optimizer。

## 与 15:40 checkpoint 身份的关系

固定 artifact 的 candidate ID 仍与控制器 `last_candidate_id` 一致：`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`；父 ID 也未变。本次不跟随新路径、不读取进程中的模型内存，因此描述的是控制器记录的 checkpoint 引用。

| 已有文件 | 字节 | 本次 SHA-256 | 与 15:40 比较 |
|---|---:|---|---|
| candidate.json | 219,353 | `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` | 完整 SHA 和 stat 均相同 |
| adapter.safetensors | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` | 完整 SHA 和 stat 均相同 |
| base-manifest.json | 1,416 | `3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701` | 完整 SHA 和 stat 均相同 |
| 大型基座 model.safetensors | 643,835,514 | 本次不读取正文或重算 SHA | dev/ino/size/mtime/ctime/uid/gid/mode/nlink 均与 15:40 相同 |

这些记录支持延续此前 checkpoint 身份的现有证据：小文件现在重新核过完整字节，基座依靠此前内容身份加本次稳定元数据。它不是本次再次对约 644 MB 基座作完整字节证明。所有普通文件描述符前后 stat 稳定；路径逐段不跟随符号链接，正文使用 O_NOATIME 且不降级。

## 范围、成本与原回执

源只使用原固定六个端点，另读取 input/status.json 已给出的、受固定子树与文件名格式限制的 capture 路径。capture header 仍绑定 collector SHA `d129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6`。其 prefix/tail 各最多 8 KiB；只输出最后三条失败的白名单字段，不输出 QUOTE 正文，也不称完整 capture 链已验证。

本次读取文件正文 **257,214 B**，三次只读系统命令合计接收 **6,147 B**。终末记录 self CPU **0.007266016 秒**、已等待子进程 CPU **0.021829 秒**，wall **0.076646122 秒**。self CPU 和 wall 从主函数开始计时，不包含此前解释器导入及工具传输等待；子进程 CPU 来自已等待子进程统计。终末输出刷新后还有 CPU/wall 检查，原 H 的完整 durable exit 0 一并作为完成条件。

合同为父 CPU soft/hard 3/4 秒，三个顺序子进程各 1/2 秒，每进程 AS 128 MiB、NOFILE 32；完成时合计 CPU 验收门 6 秒，父 alarm 10 秒，H 请求单核/256 MiB/12 秒。合计 6 秒是完成验收，不是跨进程统一硬 CPU 限额。系统命令只读 systemd 状态与指定 journal，未调用行情或交易接口。

全部结果见 [RESULT.json](RESULT.json)、[OBSERVED_COMPARISON.json](OBSERVED_COMPARISON.json)、[TERMINAL.json](TERMINAL.json) 和 [SAVED_BYTE_CHECK.json](SAVED_BYTE_CHECK.json)。[原 H 请求](H_REQUEST_FROZEN.json)、[开始回执](H_ORIGINAL_START.json)、[完整终态及日志读取回执](H_ORIGINAL_TERMINAL.json)、[stdout](stdout.raw) 与 [stderr](stderr.raw) 原字保存。

0 模型前向、0 训练、0 新报价请求、0 下单、0 服务启动/停止/重启、0 配置修改、0 基座正文读取。没有进行故障修复，也没有据这次状态读取生成新的质量或收益结论。
