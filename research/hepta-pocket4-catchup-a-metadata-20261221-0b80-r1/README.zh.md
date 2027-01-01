# Pocket4 catchup 最小只读 A：完整失败记录与后续边界

本次唯一 A 探针已经终结：**FAILED / exit 1，固定错误码 `CONFIG_FILE_COUNT_LIMIT`**。不重跑，不修改原源码、上限、请求或终态。它确认 execution 服务在观察时没有 MainPID、处于自动重启；它没有读取配置正文、HFX/OMS 文件身份或正文，因此尚不能判定历史 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 的具体分支，更没有恢复默认 collector。

## 1. 原始身份与完整回收

| 项目 | 原始记录 |
|---|---|
| event / idempotency key | `wsp0b80-pocket4-catchup-meta-v1` |
| host / job | `pocket4` / `1a29bf9a45b-d253-7b95` |
| 观察时间 | 2026-12-21 23:19:21 America/New_York（原记录 2026-12-22T04:19:21.579512+00:00） |
| H request digest | `259c6543f3ab45fb91513de4c2c86779bbe331ddf4f17827319d53bab0632c9b` |
| 源码 | 24,505 B，`18a6c0d406bf03cc82b5432b3ae04f7ce89740a7d50a741fdc2215ef527fb7fa` |
| 正式协议 | 4,559 B，`597989762e654eb9c437324451600da96ce892b8740683976154330e6e383b54` |
| stdout | 3,167 B，`5272539c78f527737c52325c9fb7870b41b8d51569dd8dd64d6c4ea8f9700bed` |
| stderr | 0 B |

原 H 回执为 `state=failed, exit_code=1, timed_out=false`；`output_complete`、`output_durable`、`terminal_publication_confirmed` 均真，两个日志的 seen/stored 长度与原 hex 字节完整一致，均未截断。完整 `EVENT_STARTED / RESULT / TERMINAL` 三条 JSONL 原字与全部原工具结果留存。恢复时只读取已有原 job，没有第二个 probe。

## 2. 这次究竟读到了什么

仅第一条固定 `systemctl --user show heptatrader-execution.service` 完整执行并返回 0。捕获 stdout 903 B，stderr 0 B；观察到：

- `MainPID=0`。
- `ActiveState=activating`，`SubState=auto-restart`。
- `ExecMainStatus=6`。
- 当前 invocation 与启动单调时间已保存于脱敏结果，不据此推断早期失败的完整输入。

随后进入无 PID 的 configured-only 路径。源先确认 `EnvironmentFiles` 唯一匹配既定 execution.env、fragment 恰为一个，再要求候选路径**总数最多 4 且全部互异**。这两个谓词共用 `CONFIG_FILE_COUNT_LIMIT`；原 A 没有输出路径列表、数量或两个分项布尔。因此准确结论是“配置引用门拒绝”，不能仅凭错误码断言现有配置内容错误，也不能单凭它断言当时确切有多少个引用。

已有较早原字观测可解释这一门可能过窄：2026-12-21 22:17:33 America/New_York 的保存 systemctl 输出列出 execution **1 个 fragment、6 个 drop-in**。加上 A 固定且已通过绑定门的 execution.env，旧引用清单为 **8 个互异路径**。该旧清单是后续有界 metadata 方案的种子，不能冒充 23:19:21 当时未导出的清单。旧文件 `NARROW_SOURCE_OBSERVATION.jsonl` 为 18,513 B / `d3e7b5b863f8844a43f1d8b2483eea398ada48c2351be40e26a4d748ff057884`；其中原 command stdout 为 1,556 B / `def28ae67ae76d817230b9bebdcb0b8bbdfd43a502b6598063eb41cc0c6e04c1`。

拒绝发生在读取任何配置之前。计数显示 config 文件读取尝试 0、元数据目标 0、组件 open 0、proc 读取 0。第二条 journalctl 没有启动。HFX1/HFXR1 正文、journal magic、journal 其余正文全部 0 B；`environment_binding=unresolved`，不声称 configured environment 已完成求值。

## 3. 成本与禁止行为

运行采用原 Pocket4 Python 3.14.4、uid 1000、单 CPU affinity `[0]`、nice 15。结果记录的自身 CPU 加已回收子进程 CPU 在 terminal 前为 **0.021078 s**（self 0.018566 s、child 0.002512 s）；自身 max RSS 21,344 KiB、子进程 max RSS 11,824 KiB。内部 guard 到 terminal 前为 0.0067296 s，单条 systemctl wall 0.0060523 s。这些都是明确位置的快照，不替代全进程/解释器退出时间；H 已给 durable 非超时终态。

父 CPU 3 s、每个串行子命令 1 s、父/子 AS 各 128 MiB、Python guard 8 s、H supervisor 10 s、输出 32 KiB 等原限制保留。H CPUQuota 100% / MemoryMax 256 MiB 仅为请求值，未宣称实际 cgroup 独立核验。守护进程处理 systemctl 的 CPU 不计入 SELF+CHILDREN；本地系统 IPC 被允许，未宣称机器内所有通信为零。

模型、encoder、训练、DP、broker 请求、业务 socket probe、生产 Replay/Init/PreparePrivateState、生产锁和生产状态写入均为 0。没有读取模型 base。没有保存或输出账户、凭据正文、金额、环境原文或日志自由文本。

## 4. 下一步及仍然未解决的问题

先提交一个独立、范围更小的**配置引用 metadata 投影**方案：使用上述已保存 8 路径种子，一次安全 systemctl 属性绑定当前引用；只输出计数、与已知集合/顺序的关系和逐项 `O_PATH + fstat` 身份，0 配置正文、0 proc environment、0 HFX/OMS/journal、0 journalctl。引用改变或超界时保留拒绝，不追逐新路径。

这不是重跑 A，也不将 A 的 FAILED 改为成功。新的源、输入、上限与独立事件需要根审；目前尚未执行。完整 B parser 仍要等实际配置文件大小/身份、允许信息范围和纯解析源码闭包齐备后单独冻结。不能以 tail、宽松 JSON、调用生产 Replay 或解除 hold 替代它。

并行 a467 分支已有独立 evaluation-only WATCH226：固定提交 `2774fcb798a41622b0f460108866a548cda38aac`，报告 `61c12ed59cf648f52ce35278ecf9ae6cc6adc97aedc8ee3bc1f3921508fdda51`。因此旧默认路径的 future=0 不再扩展为全项目无未来证据。本次 A 针对默认 execution/collector；没有重新执行 WATCH、读取其行级标签或用其选择参数。原 552 CPU/NOOP FAILED 和真实模型质量边界全部保持。

## 5. 留存

完整档案包含已批准原方案、原 DRAFT、最终源码/协议/请求、两份独立审查、原 start/status/read 回执、完整 stdout/stderr、解析视图及保存字节检查。解析视图只是原日志的投影；原字从不被替换。本报告中的失败、未读取和未判定均是交付的一部分。
