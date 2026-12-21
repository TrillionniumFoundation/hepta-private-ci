# B59：会话持久化、MCP 实际消费者与多模态研究接线审阅

## 范围与结论

本批完整阅读固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、根树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 的 50 个新路径：566,184 字节、16,195 行。50 份逐文件语义记录与 166 个完整可见段保留；3 个实际截断段 b59r091–093 计零信用，由新身份 b59r167–169 精确补回。没有运行项目、测试、模型、H、AST/import 或修改 ref。

本批完成时 ROOT 已正式接收 B58，前置为 2,893 / 12,636；本批唯一并集候选为 2,943，余 9,693。B59 尚未由 ROOT 接收。分类未决仍 217，本批未新增原分类器未决项。旧 scope 中 2,793 和中途恢复快照中 2,843 是真实历史观察，原件不覆盖。当前 main 和 DD25 的覆盖没有自动转移。ROOT B58 回执为 `2408895e76d058de5656ec974aa6308abc4fc6ff`，接受增量为 `9b8650a86cea649cdafa2b16b8f496278b765530`。

明确的新结论是：产品确有模型 provider、真实 ThreadManager、媒体协议和共享 token 预算消费者；本批 MCP 构造器却明确使用 `CognitiveRuntime::Absent` 并关闭本地 turn 生命周期。协议与扩展类型已经存在，并不足以证明研究用四输出模型、递归 NDU 或数值权重训练在该入口接通。[MCP 构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/message_processor.rs#L68-L144)

## 1. 完整消费链

| 完整阅读组 | 实际行为 | 本批能够支持的边界 |
| --- | --- | --- |
| memories/read 五文件 | citation/rollout ID 解析、读取使用量启发式 | 文本记忆引用与遥测，不是 encoder 或参数训练 |
| rollout 二十文件 | plain/zstd 读写、压缩维护、索引/分页、SQLite reconcile、逆向 ordinal 恢复及全部对应原测试 | 会话上下文与事件的持久化，不是模型 theta checkpoint |
| mcp-server 十九文件 | typed JSON-RPC、两工具、真实 ThreadManager、审批、warning 路由、mock provider 集成支架 | 工具调用和外部 provider 推理控制面；MCP prompt 仍是文本 |
| core/protocol/sample 六文件 | agent spawn/fork/resume、媒体事件映射、共享 token 账本、TurnItem、公开 API sample | 真实产品控制与展示接口，尚无研究 NDU/权重消费者 |

MCP 的 `prompt_request` 明确只构造 `UserInput::Text`，正常完成返回 `threadId` 与文本 content。它会把图像生成、realtime 等事件作为通知发出，但没有联合质量评分或动作分配。[runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/codex_tool_runner.rs#L33-L60) [事件与最终响应](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/codex_tool_runner.rs#L174-L398)

core 的事件映射确实保存 image URL/detail 和 audio URL；`TurnItem` 也有独立 ImageGeneration 与 Extension 类型。这里不执行媒体编码器。用户附件协议、assistant 文本及独立生成事件，需要与数值研究模型的输入和四个输出头通过明确 adapter 对接。[媒体映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/event_mapping.rs#L97-L177) [协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/protocol/src/items.rs#L40-L146)

## 2. F59-02：读取错误不能当作不存在后继续恢复写入

`reconcile_rollout` 第557行将 `get_thread(...).await` 的 Result 用 `.ok().flatten()` 合并成 Option。随后第558–565行只对已成功读出的 existing metadata 保护选定 rollout；第584行仍执行 upsert。第569–570行还据此决定是否恢复 memory_mode。这与原注释“扫描无法知道 SQLite 选定哪个 immutable rollout”直接相关。[完整主函数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/rollout/src/state_db.rs#L516-L601)

只读补充核对了 `state/src/runtime/threads.rs` 的实际 SQL：get_thread 会传播查询和 row 解码错误；upsert 的 ON CONFLICT 分支明确更新 `rollout_path = excluded.rollout_path`，同时更新 title 等字段。补读只用于结论，不增加新路径覆盖。[get_thread](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/state/src/runtime/threads.rs#L8-L62) [upsert](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/state/src/runtime/threads.rs#L874-L1012)

因此，静态可以确定错误状态的信息丢失：如果后续写入成功，代码可以覆盖此前未能读取的现存选择。本批没有制造数据库错误，也没有声称观察过现实事故。`read_repair_rollout_path` 的 fast path 同样只匹配 `Ok(Some(...))`，把“unreadable”送往 slow path，需一并明确 Err 的处理。[read repair](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/rollout/src/state_db.rs#L603-L673)

最小方向是在读取失败时记录原诊断并停止本次修复；只有 `Ok(None)` 可以种入新行，`Ok(Some)` 保持已有路径、title、memory_mode 的规则。保留原普通 missing-row 和 selected-path 测试，再添加私有 typed-result seam 的错误原子性回归。这个修复不自动解决读写之间的并发事务问题，也不改任何 owner、权限或历史边界。详细静态设计在 F59_02_MINIMAL_DESIGN_ZH.md。

## 3. F59-03：JSON-RPC error 没有完成对应审批回调

`OutgoingMessageSender::send_request` 先保存 request→oneshot sender，正常 response 会删除并完成它；`MessageProcessor::process_error` 对收到的 JSON-RPC error 只记录日志，不完成相同 ID 的 pending callback。发送队列已经关闭时的 send 错误也被忽略。这是有限的异步请求生命周期缺口，不需要网络或攻击复现即可从控制流确定。[pending callback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/outgoing_message.rs#L42-L80) [response/error dispatch](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/message_processor.rs#L224-L258)

普通修复应把匹配 ID 的否定终态交给原 waiter，并确保回调只移除一次、错误原因保留。不能把通信错误转换成批准。原 patch waiter 在 oneshot 失败时已经提交 denied，而 exec waiter 同类失败仅日志返回，后者需要按原审批合同补足终结语义。[exec waiter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/exec_approval.rs#L110-L145) [patch waiter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/src/patch_approval.rs#L101-L140)

建议的正常回归只使用内存通道和 typed JSON-RPC：正常响应、匹配 error、其他 ID、重复终态、已关闭发送队列。没有新源码应用或测试执行；不改审批条件或原 deadline。

## 4. 已撤销疑点及仍需缩小的边界

最初记录的 F59-01 同秒分页疑点，经原测试全文核查后撤销为“新缺陷”。原 `test_timestamp_only_cursor_skips_same_second_filesystem_ties` 明确要求文件系统 fallback 的 timestamp-only cursor 跳过同秒剩余记录，并说明 SQLite 主路径具有唯一毫秒排序。本批保留这一兼容限制，不能悄悄修改原断言。将来若需无遗漏 cursor，应另定兼容迁移。[原测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/rollout/src/tests.rs#L1540-L1677)

另外保留四项有证据但尚未证明全链故障的跟进：

- canonical rollout decoder 有浮点嵌套解析兼容处理，ordinal 逆向恢复仍使用 generic RolloutLine；B60 继续读 history payload，后续正常冷恢复数值 JSON 回归才可判断实际影响。
- plain search 检索原始 JSON 文本，而 compressed search 只检索合法 conversation text；需追到实际调用者确认 API 预期，不直接定性为错误。
- reply 可以 Steered 同一 turn，但每请求独立消费 next_event；取消只 unregister warning route，worker 没有被保存的取消所有者。这里需要单一事件流 owner/请求终态合同，尚未复现挂起。
- AgentControl 在新 child 交付、metadata/residency 提交后仍 await analytics、持久边和首个输入；局部函数没有后续 Err/cancel 的补偿。不能将 F49 另一入口的修复自动算作覆盖，也不能未经上层合同判断就移除 child。[spawn](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/agent/control/spawn.rs#L704-L796)

## 5. 正常测试与实际执行严格分开

本批读完的 MCP 集成 suite 只有四个原场景：exec 审批、patch 拒绝、指令与归因传递、skills warning。它们使用真实 native server 二进制和 mock SSE provider，原超时为60秒；本次未运行。rollout 的全部被选测试也只作静态读取。库内 fixture 存在，不等于原 gate 已通过，也不等于数值模型产生了这些输出。[原 suite](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/mcp-server/tests/suite/codex_tool.rs#L40-L601)

所有 git 对象均正常 create→完整 fetch 字节相等。元数据接收器只核原字节、SHA、固定树、范围、唯一并集与合同；不执行任何被审源。本包 Git-only，规划 Library 路径不冒称已经落盘。SOURCE_IDENTITIES、SEMANTIC_NOTES、READ_LEDGER 和 READ_RECEIPT 构成可独立接收的新50范围；此前2,893路径只引用原 ROOT 增量，不复制几 MB 旧语义记录。

## 6. 后续范围

NEXT_SCOPE_PLAN 固定下一50个未读路径，578,791字节，主要是 history canonical payload、event mapping 的原测试和 app-server 的实际 thread/turn/item/media 协议消费者。该计划没有授予阅读信用。已有失败与 UNKNOWN 记录全部保持，整体全仓审计与模型目标都尚未完成。
