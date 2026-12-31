# 外部 MCP 原始观察与 Replay：源码阶段

基底是 `42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c`。本阶段接根代理新增的实际 `RemoteAppServerObservedTurnStartV1`，不改变 `hepta-infer-worker` 的 model-only 身份、空工具 registry、Native record、原 FinalUse 或原失败记录。

`ExternalMcpCaptureProfileV1::capture` 由已经持有普通外部客户端的宿主显式调用。它在实际发送同一个原 TurnStart 后独占该客户端的事件接收器，读取到原 turn terminal；没有把任意 DTO 或挑选后的事件列表传入的公开构造器。该 API 不创建客户端、不变更客户端身份、不回答工具授权或认证请求。遇到这类请求会把原 opaque event 交回调用方并拒绝采集；超时及失败不是“未执行”或可重投证据。

首版限新 thread 的文本请求、原 client user-message ID、一个完整且成功的直接 MCP 调用。未知公开工具映射、零/多调用、缺失始终、失败、取消、队列丢失及绑定冲突均拒绝。完整原 params 字节保留；不截断请求或改写 ID。额外上下文、client metadata、output schema、协作模式和非文本输入暂不支持，以免将其默认为公开用户正文。这里是有界输入适配，不是完整多步前缀模仿。

采集只序列化用户原请求与 MCP 的公开 server/tool/arguments/text result/structuredContent。Reasoning 等其他 item 不序列化；结果 `_meta`、content block 根 `_meta` 和 item 的 app context 等字段不进入新投影。Progress 仅计数和校验生命周期，不保存自由文本。任意业务正文不会被宣称自动脱敏，宿主须明确声明该 server/tool 的原 request/result 可公开；这仍不替代后续来源许可。

终态之后从实际 `HeptaEvidenceStore` 读回原工具 receipt，并要求该 store 的实际 home 与连接报告的 home canonical 路径相同，thread/turn/call、原治理工具名、两阶段决策和终态逐项一致。读回保留真实 Shadow/Enforce 和原 payload commitments，绝不从 JSON Value 重建原授权参数字符串。Shadow/NotEvaluated 只记录实际状态，不冒称治理批准、签名外部来源、收益或训练授权。

`ExternalObservedMcpTurnV1`、`ExternalStoredMcpTurnV1`、`ExternalReplayMcpTurnV1` 分开原现场观察、实际 Store/Memory ACK、独立用途许可。Store 需要原 owner；Replay 需要原 consumer/workspace/parameter scope、policy revision 与精确 Memory 原文，并在每次读取时重新查真实 Store。反序列化已保存 JSON 不能恢复 opaque 观察。Source append 后 Memory 失败保留已确认 citation，不假称跨库事务回滚。

采集计数为 adapter 的实际 request attempt、读取事件、识别 MCP 事件、投影保留字节、receipt 查询与耗时。外部模型/工具成本不在这些字段内，不作完整 PoUW 成本。当前未运行 Rust、未运行新的模型实验、未创建或重投 CI；本阶段仅为可审查源码检查点。下一阶段继续将此原 Replay 接实际选中两矩阵、独立 FinalUse/WAL、真实 feature generation、双目标门和可写 Cell owner，再准备真实普通外部宿主回归。
