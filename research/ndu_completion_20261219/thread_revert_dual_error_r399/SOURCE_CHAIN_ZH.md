# 固定源码调用闭包与故障前件

全部候选前像与下列 supporting originals 来自研究提交 711b17178ac2beb5e5a6118c501c8f9c44666221。默认分支搜索仅用于定位路径；最终来源均为上述固定 ref 的完整文件。这里没有 current-main 全仓适用性或新增 canonical 信用声明。

## 请求与结果回传

- app-server/src/message_processor.rs 953–1046：正常 initialized request 进入既有 request serialization/RPC gate；handle_initialized_client_request 得到 Err 后 send_error，未再替换 code/message/data。1398–1406 将 ThreadRevert 路由到实际 ThreadRequestProcessor::thread_revert。
- request_processors/thread_processor.rs 728–750：只有 thread_revert_response 成功才发送原 response 和 thread/reverted；修复未改此段。
- 同文件 2333–2446 前像：list permit → loaded thread/direct-input/history-mode → runtime snapshot → subscription/shutdown-drain → shutdown/remove/cancel → store revert Result → reload Result →返回。只有最后两个 Result 合并变更。
- 同文件 2448–2548：完整 reload（stored summary/model context → resume_thread_with_history → id校验 →settings/client恢复 → listener → response/thread watch/status/cursors）原字保留，不能因原 revert Err 提前跳过。
- outgoing_message.rs 656–722：原 JSONRPCErrorError 放入 OutgoingError 并经原 connection sender；app-server-transport/src/outgoing_message.rs 全文的 OutgoingError/OutgoingMessage 使用原 serde Serialize。protocol rpc.rs 全文定义 code/message/可选Value data，保留嵌套原 data。

## 两个实际错误转换

- thread-store/src/local/mod.rs 532–537：revert_thread 调 local/revert_thread::revert，read_thread 调 local/read_thread::read_thread。
- local/revert_thread.rs 全176行：需要原state DB，依次持生命周期/live-writer/跨writer锁，读取SQLite当前path、resolve_current，读取首个SessionMeta；该首部错误包为 Internal `failed to read current paginated rollout PATH: IO`。本次不改持久cutover/不可变文件/CAS/失败清理。
- thread_processor.rs 6227–6236：Internal 映射成 code=-32603/message=`failed to revert session: thread-store internal error: ...`，data=None。InvalidRequest/Conflict保持-32600，Unsupported保持既有-32601。
- local/read_thread.rs 28–99、289–341、437–445：include_history=false 的正常SQLite元数据读取仍检查真实SessionMeta。read_required_session_meta_line 把IO包装一层Internal；stored_thread_from_sqlite_metadata 对存在但损坏的文件再包装一层Internal。
- thread_processor.rs 4811–4875、6109–6119：reload第一步 read_stored_thread_for_resume 经 thread_store_resume_read_error，得到 `failed to read thread: thread-store internal error: failed to read session metadata PATH: thread-store internal error: failed to read session metadata PATH: IO`。
- thread-store/src/error.rs 全55行：上述Internal的Display是 `thread-store internal error: {message}`。本包保留已经映射的完整RPC值，不重构/更改其既有底层错误类型。

## public JSON-RPC 故障 fixture 为何到达两阶段

测试先正常 paginated start + 一次loopback mock Responses turn；取 thread.path 的真实已物化首行，确认SessionMeta及paginated后，将其history_mode改为未知字符串，文件其余行不作为断言前件。没有删除SQLite条目、撤销访问权限、用生产hook绕过准入，也没有只直接调用一个错误合并 helper。

1. 初始 load_thread（thread_processor1060–1074）从已有ThreadManager取loaded runtime；history mode和snapshot来自原runtime，未借损坏文件偷偷跳过Paginated条件。
2. 真实 ensure_conversation_listener（thread_lifecycle142–267）使用原loaded handle/订阅；已有listener匹配即保持。事件循环269–419在ShutdownComplete处理后发送已注册drain完成，原生成和listener权限未改。
3. local/live_writer155–198的shutdown先正常recorder.shutdown；paginated projection失败只warn，sync_materialized_rollout_path234–274只同步现有SQLite路径，随后移除live recorder。损坏header不会被这条路径重写或作为mandatory shutdown projection错误提前返回。
4. rollout/recorder1632–1652、1697–1702、1750–1819、1823–1853：已有文件按append打开；meta在首次成功写入后置None；后续shutdown只追加pending items并flush。fixture已读到真实SessionMeta作前件，后续追加不会修复未知mode首行。
5. rollout/list1281–1315遇无法解为RolloutLine但合法JSON的session_meta时调用reject_unknown_thread_history_mode；recorder1120–1133在未知mode处立即Err，而不是依赖EOF。因此shutdown附加事件不会改变这个确定的头部错误来源。
6. resolver全216行保留SQLite对paginated当前path权威；正常canonical rollout filename使resolve_path取得rollout id，显式source_meta读取返回第一份错误。随后read_thread对同path的首部读取返回第二份阶段错误。
7. 新正常fixture比较完整JSONRPCError；原reload.await?只能发第二份单错，因此旧行为不满足期望。此为源码反例与资格设计，当前0Rust实际。

两个错误有同一损坏头部前因。报告不能据两个data字段声称两个独立物理故障，也不能据源码定义声称已复现事故。相反，原 first integration test 的 missing-turn →完整reload→第三轮成功路径保留，明确防止修成提前revert_result?。

## 范围和未改部分

没有改变 thread/rollback 的另一套pending_rollbacks/Core Op语义。thread/revert前置shutdown/drain/connection错误仍按原返回；reload中的所有副作用顺序、取消点、权限、成本/预算、持久性协议和重试不动。调用被取消或进程退出时不承诺发送错误；也不解决reload部分成功后失败的状态恢复。无跨store exactly-once、崩溃原子性或安全边界提升声明。

API README仅说明已接受的错误优先级/data语义。协议源码、生成schema、lock/manifests、normal runner均未修改。两个Rust变更所在现有文件已经承担该编排/回归，追加这一个局部match避免引入只引用一次的小helper或广泛API重构。
