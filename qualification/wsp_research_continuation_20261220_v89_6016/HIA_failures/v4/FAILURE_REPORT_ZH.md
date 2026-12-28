# V4 一字来源生命周期：实际失败记录

原 controller 的权威终态为 `failed / exit 2`；科学驱动原始 `RESULT` 保留 `FAILED_OR_UNKNOWN`，错误是 `ValueError: EXACT_FIXED_WORD_GATE_CORE`。原件 1,280 字节，SHA-256 `85f7042a8418ea137e8ef6cab907fe2e6a53130937c047faac3c049e3d1001ff`。实际 wall 为 31.06443972280249 秒。`RESULT.original.json` 为原始字节，未改写状态。

## 失败位置与两种字节身份

正常 worker 返回并保留的 canonical Core 是 2,338 字节，SHA-256 `31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d`。旧来源常量误绑定 2,339 字节的导出文件 SHA-256 `54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d`。直接逐字比较证明：导出文件严格等于 canonical 字节后追加一个 LF；两者 JSON 内容相同，但执行来源摘要不同。两件原始字节随本记录保留，详见 `CORE_BYTE_IDENTITIES.json`。

本次正常来源检查因此拒绝继续。没有对字节执行 strip，也没有双摘要兼容。后继 V5 以独立源码/构建身份只绑定 canonical 来源，旧导出身份继续单独保留并明确拒绝；后继资格不回写这次失败。

## 实际执行范围

完整原 MCP trace 共 807,200 字节、39 行，SHA-256 `af78339f7bde10f7ea1ee36b4b75a59f4dd6fb3be3676980302c79867f282a94`，已完整取回并校验。17 次工具请求为：`hia_artifact` 8 次（4 次新工件、4 次完成后观察），`hia_candidate` 1 次，`hia_context` 1 次，以及 worker namespace 的 `process_start` 1 次、原 `process_wait` 5 次、原 `process_read` 1 次。公开投影 `MCP_TRACE_COUNTS.public.json` 从完整原 trace 提取请求序号与工具名，不包含私人配置或完整工具目录。

实际 `hia_verify / hia_emit / hia_evaluate / hia_evaluate_owned / native patch / restore` 均为 0 次；模型前向与梯度步均为 0。candidate 的 Core admission 已完成，尚未进入验证、发码、评价或权重事务。因此没有产生可宣称成功的 HIA-to-weight join，也没有逆工件或生产回滚结果。

原 runtime 子进程正常退出 0，stdout reader 已 join，没有发送强制信号；controller 输出完整、持久、未截断，未超时、未取消、未自动重试。旧配置/历史/源码检查完成且未变，未复制旧 owner，未安装 runtime。公开控制终态见 `CONTROL_TERMINAL.public.json`。

本任务原计划仅检验一个真实 F32 word 的来源与不可变工件机制，始终标记 `UNQUALIFIED_PARTIAL_EDIT / NO_SCIENTIFIC_EVALUATION`；不代表 3,072 字完整 cohort、实际 BA 预算、NDU 控制或模型质量已合格。原结果中的 quality、production、full_3072_join 三项均为 false。
