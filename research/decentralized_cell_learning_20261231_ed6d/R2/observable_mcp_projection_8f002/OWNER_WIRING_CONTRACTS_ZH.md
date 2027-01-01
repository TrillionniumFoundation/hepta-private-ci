# 下一步 owner 内接线合同盘点（只读，未实施）

固定源：hepta-private-ci@8f002e40209b849d55f56a33a35f3e006a63bf70。本文只审现有入口；当前代码候选仍仅为 adapter 完成事件投影，不含这里讨论的 host 接线。

## 已有单一入口能够复用

`hepta-infer-worker-host/src/native_app_server.rs` 的 `AppServerModelDriver::observe` 已是 live `RemoteAppServerClient::next_observed_event` 的消费者。`ServerNotification` 进入 `observe_event`，ServerRequest 仍走拒绝额外审批的分支，Lagged / Disconnected 会失去完整观察资格。下一小段应在此单一事件消费点借用同一个 observed event；没有理由新增连接、第二个 stream consumer、provider 或 scheduler。

同文件在实际 `send_authorized_turn_start` 之前已构造并序列化 `TurnStartParams`：`turn_payload`、`payload_digest` 和 `user_input_digest` 都在发送前生成。原 `AppServerRequestBinding` 的 admission 来源于 durable native record，generation 来源于 worker 配置，connection/version/home 来源于实际连接。原 final-use entry、owner health、cognitive context 最终复核、durable dispatch 和只允许 reconcile 的未知结果规则均须保留。

这条代码因果顺序提供一个可以复用的“发送前原始请求引用”。它不等同于每个中途工具决策时完整可见状态，更不包括隐藏推理、teacher 权重或完整候选集。

## 最小接线前必须明确的合同

| 合同 | 现有依据 | 本次投影之后仍缺什么 |
|---|---|---|
| 显式 opt-in / 保留范围 | `with_observation_owner` 及 `NativeTurnObservationOwnerV1`，默认无 owner | 现有 API 只承诺 terminal turn 观察。不能静默把已有 terminal opt-in 扩大为工具参数/结果轨迹采集。应在同一 owner 上新增窄的、默认关闭的 MCP scope/capacity 配置。 |
| 前置上下文内容与用途 | 发送前 `turn_payload` 与 user input digest | 为 feature 消费者固定 context profile。第一小段可明确仅引用原 turn/start 输入；不得称其为每个中途动作的完整状态，也不得把后来的 tool/result/工具名加入同次动作输入。 |
| 预期 call 关联 | 原流中已有 ItemStarted / ItemCompleted | 在合法 thread/turn 的 ItemStarted(McpToolCall) 记录 call ID 对原始前置引用的关联；选择的 server/tool/arguments 不能混入该引用的输入正文。没有对应 start 或发生丢流时，不从 completion 反造已验证前置状态。 |
| owner / source 真实性 | dispatch 前 durable record 与实际连接派生 binding | 在 owner 内部构造引用，重用这些来源；公共 adapter 参数本身只是关联一致性检查，不能把同改 intent + digest 的自述升级为 owner receipt。 |
| 容量与故障行为 | native capture 已有记录数、payload bytes 与 refusal 计数 | MCP 的 pending 数量、累计投影字节、重复 call ID、跨 turn、丢流需要独立计数；只保留白名单投影，不 clone 全部 MCP raw event。容量拒绝不得改变原来已经授权的模型执行结果。 |
| 重复与变化 | terminal capture 对 request_id 的重复内容做精确一致性检查 | 同 call 的完全重复只能计一次；同 ID 内容变化应拒绝该采集资格，不能覆盖后悔改写或触发工具重跑。 |
| 发布时点 | `native_run_control.rs::run_bound` 在 durable settle 后才 `owner.publish` | 工具观察应继续受原 physical-call / owner-health / settle 边界约束，不把中途看到工具完成直接当成已结算成功。 |
| 来源恢复 | 现有 PendingNativeTurn 只来自 fresh successful physical call | replayed journal JSON、未知 dispatch 的 reconcile、历史 thread/read 不能反造同一次 live MCP 轨迹。 |
| 整轮失败与选择偏差 | 现有 capture 只发布成功整轮，failed/cancelled/reconciled 不建立 pending | 若沿此最窄范围扩展，必须记录“成功整轮内的有限工具观察”，不能声称完整轨迹；失败工具可以发生在成功整轮中，工具状态仍不等于 reward。 |
| 持久数据版本 | 原 `NativeObservedTurnV1` digest 域为 `hepta.native.observed-turn.v1` | 不能把新工具字段偷偷加进原 V1 digest 语义。优先独立明确版本的 sidecar，引用既有 parent turn identity；是否持久化须先定义容量、撤销和 replay-use 合同。 |
| later training / sharing | native capture 文档明确不授权分享、训练或完整工具轨迹；Agentd replay-use 另行校验 | 投影或 local capture 不自动发 Replay grant，也不自动向 Cell 生产更新。复用当前 source policy / exact revision / consumer / workspace / parameter_scope / artifact_consumer 校验。 |
| 训练标签与动作字典 | HeadLearningContract 有固定 encoder/schema/normalization/objective/prior/generation/action 合同；production ledger 的 Decision/Outcome 分工已存在 | 工具名字符串不是固定动作字典，Completed 不是 utility，观察到选择也不提供 propensity 或完整候选集合。新 target producer 必须另行约束并保留 unknown；本次不能补零、猜概率或自动选优。 |

## 建议的下一最小实现范围

可以复用原 owner，做“显式 MCP 观察 scope + 发送前原请求引用 + 在原 stream 中配对 start/completion + bounded pending projection”。这一阶段只输出局部观察，不给训练权限，不接 Cell 自动更新，不创建新的 provider。

前置引用的内容应首先固定为原始发送前 request profile；如果后续要求每个动作都拥有不断演进的完整 visible context，则必须先定义 producer 的 causal cut、具体字段、版本、容量和 provenance，不能仅凭 tool-start 时间戳声称已经解决。

新增 owner 范围必须与既有 terminal-only opt-in 明确区分。只因调用方安装了原 observation_owner，不应默认开始保留 MCP 参数/结果。对于无 opt-in 的普通 CLI、原审批拒绝、owner 健康检查和原终态结算，行为应保持原样。

原生验收应使用现有 App Server fixture 走公开 event spine：默认关闭不采集；合法 start/completion 对只采白名单；输入引用在 dispatch 前固定；完成内容改变不反写输入；错误 thread/turn/call、重复变化、容量满、Lagged、owner 失效、reconcile 不获得新观察资格；原授权执行结果不因 capture-capacity 拒绝而改变。fixture 只能证明接线行为，不是真实用户或真实 provider 训练效果。

## 源定位

- [native_app_server.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/native_app_server.rs)：`with_observation_owner`、发送前 TurnStartParams / adapter binding、原 final-use 与 stream loop。Git blob `9879a974af05c094450fe4fe3c02335035fd23b1`。
- [native_turn_capture.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs)：scope 限定、opaque local observation、capacity、post-settle publish、原 V1 digest。Git blob `a09659a2811107415306935ea6bb054d839289a2`。
- [native_run_control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-infer-worker-host/src/native_run_control.rs)：原授权运行与结算后 publish。Git blob `3fa347b310b5f00655d8ae0f0d83679763de0732`。
- [native_terminal_capture_protocol.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-agentd/src/native_terminal_capture_protocol.rs)：physical observation 与独立 Observer Outcome 的区别，prepared/commit/reconcile 边界及 exact source-use binding。Git blob `1ba49ba3a0a7cf900d2cd43cdfd460a2e131b3e4`。
- 其余 source-use、Decision/Outcome、readout contract 的已固定来源沿已发布的 `research/observable_agent_mcp_cell_audit_20261231/SOURCE_INDEX.json`；本次不把这些未接通的接口记为已完成闭环。

