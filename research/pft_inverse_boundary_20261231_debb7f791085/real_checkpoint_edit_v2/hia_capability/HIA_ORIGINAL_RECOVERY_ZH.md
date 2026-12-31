# HIA 原请求恢复核查

## 结论

两个既有 HIA 只读发现请求仍未取得可确认的终态。按照父任务提供的精确原参数，分别重读 examples 和 manifest 第二页后，服务返回原来的 request digest 与 job ID；两者仍为 `HIA_OPERATION_UNKNOWN`，阶段为 `runtime_observation`，恢复动作为 `observe_original`，且没有 report artifact。没有创建替代请求、切换 provider、编译、执行候选或采用新代码。

这次观察不能记成 HIA 示例解析失败、语言不支持、后端执行失败或实验完成。它能确认的是：这两个原请求的结果目前无法取得。

## 做了什么，哪些结果不构成终态

| 查询方式 | 本次次数 | 实际返回 | 能支持的结论 |
| --- | ---: | --- | --- |
| 原 host/job 的通用 process_status | 2 | INVALID_ARGUMENT | 通用状态接口没有提供终态 |
| 原 host/job 的通用 process_read | 2 | INVALID_ARGUMENT | 通用日志接口没有提供结果 |
| 相同参数的 HIA describe/read | 2 | 同一原 request digest、同一 job，HIA_OPERATION_UNKNOWN | 身份没有变化，原操作仍未得到确认终态 |

先前保存的 manifest 第一页为 16,000 字节，并明确带有下一页 cursor。它不是完整 manifest，因此本次没有声称核验过完整 manifest SHA，也没有把缺页内容补写出来。第二页恢复使用原来的 24,000 字节分页参数，未用另一页大小、另一个 cursor 或新的入口替代原请求。

完整参数、原身份及所有原始响应保存在 `original_recovery_review/` 私有目录。公开摘要只保留状态和能力范围。

## 当前后端合同的独立核验

对已经取得的完整 backend artifact 内容重新计算 SHA-256，2,637 字节与 artifact 声明精确一致：

`18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76`

其已声明 profile 为 `hepta.hia.program.direct-linux-x86_64.v1`，列出 54 个操作码，覆盖整数、布尔、比较、调用、借用与字节 buffer 等操作。该列表没有显式浮点、矩阵乘法或张量操作码；外部 ABI 声明的是整数／布尔标量及字节 buffer 快照。合同还明确 `self_hosted=false`、`universal_backend_refinement_proved=false`。第一段 manifest 另声明编译 worker 由 hosted-python 承担；不能把这些字段描述成完整编译链已经自举。

这些是固定的已观察后端合同事实。它们不等于整个语言在所有 profile 下的永久能力上限，也不排除未来增加受验证后端。整数／字节机制的可表达性同样不等于具备经过资格核验的高效浮点张量计算。

因此，在当前 PFT 权重编辑任务里，HIA 可以作为后续研究的受约束程序表示、数据结构和原生代码验证接口候选；本次没有提供它能替代现有 Torch/BLAS 浮点求解、完成高效去中心化训练或带来性能收益的实验证据。单个验证 profile 的证明，也不能扩展成任意程序的端到端正确性或执行许可。

## 正常恢复路径与当前 blocker

正常恢复路径是继续沿相同 HIA 工具与精确原参数观察原操作，等待服务返回绑定原身份的终态和 retained report／artifact。当前缺少的恰是这份原操作终态证据。外层 INVALID_ARGUMENT 不授权创建替代请求；unknown 不证明原操作没有发生。

本轮已执行一次这样的精确恢复观察并保留结果，不作无限热轮询。需要服务端对原操作结果恢复出可读取证据之后，才有依据读取完整内容、验证整个 manifest 或继续下一依赖步骤。当前未修改服务、provider、准入策略或任何生产状态。

## 材料对应

- 能力原件：`backend.private.json` 与 `manifest_page0.private.json`。
- 原 examples 首次未知响应：`examples.private.json`。
- 本轮逐请求回执、原参数及完整 backend 校验：`original_recovery_review/`。
- 公开安全摘要：`HIA_ORIGINAL_RECOVERY_PUBLIC.json`。

