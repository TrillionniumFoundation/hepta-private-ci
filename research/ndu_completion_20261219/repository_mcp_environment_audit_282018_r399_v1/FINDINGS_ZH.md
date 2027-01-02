# 完整源码结论与边界

## F1：合法client error不结束已登记的server request（P1，源码可达）

固定327的lib.rs将JsonRpcMessage::Error交给MessageProcessor::process_error；
message_processor.rs 256–258仅log。相同入口的正常Response则调用notify_client_response。
OutgoingMessageSender::send_request先把oneshot Sender<Value>存入pending表，再发送elicitation。
表的唯一正常退休路径是notify_client_response按id remove。
因此，在执行或补丁审批elicitation已发出后，客户端返回该id的合法JsonRpcError时，
对应Sender仍在表中，已经spawn的on_response仍可无限等待，不会形成denied或其它终态。
这是逐调用源码反例，尚未运行真实Rust复现。不能称任意网络断线均有同样后果。

最小后继应把callback变为typed Result，保留原ErrorData的code/message/data，
将有id的error定向送达并只退休该id；unknown/no-id不能消耗其它请求。
正常Response及重复/迟到的第二终态须保持“首个已退休终态生效”。

## F2：outgoing发送队列关闭仍遗留pending（P1，同一窄修范围）

outgoing_message.rs 50–60先insert，随后忽略UnboundedSender::send失败。
若receiver已经关闭，请求不可能由该队列送出，却仍保留Sender与等待receiver。
后继须在send失败的同步入队路径直接移除该id并送出typed transport failure，不能伪造success。

Exec回调的oneshot接收Err只log/return（exec_approval.rs 119–122）；
Patch对应分支已经submit denied（patch_approval.rs 110–119），是必须保留的反证。
JSON成功值但反序列化失败时，两路径原本均denied。修复要覆盖typed client error和receiver失败，
保持原approval_id/turn_id、Patch id和所有真实审批权限，不自动重派执行。

## 已读反证

ActiveTurnRegistry同一个std锁覆盖warning查找及finish/remove/同步发response，
不能把warning顺序表误诊为check/use竞争；原两test支持数值/字符串ID和同request复用。
ExtensionEventSink把warning按UTF8边界限制为256字节，外部五test均完整读，0运行；
该局部限制不等于outgoing总队列有界。
Environment selection显式共享connection并要求owner config另一前件，removed listener明确abort；
同id/cwd/roots复用旧Environment是原测试选择的语义，不另报stale handle bug。
available_decisions Some([])不走默认集合；protocol Resource.size保留checked i64/u64转换，
不能重复把已有修复或不同层的权限投影算作新发现。

## 尚未闭合，未塞入F1/F2修复

start_thread/start_turn后才register，启动中cancel可能查不到active；需真实取消完成合同另审。
两个不同request若Steered至同一turn可覆盖registry反向项；须结合SessionIo消费语义再定影响。
TurnAborted/ShutdownComplete在runner仅通知不结束；不能跳过真实下游事件顺序证明就断言挂死。
lib的lines无整行字节上限、outgoing无界、writer I/O错误及join结果被忽略确属本文件事实；
不能据此自行加cap或改本次审批修复的运输合同。
ConfigBuilder/环境owner授权、MCP catalog auth和Hepta paid-cost来源仍在各自真实消费者，
本批不替其签发验证/授权或研究完成结论。
