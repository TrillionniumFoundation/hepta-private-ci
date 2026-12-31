# MCP 清理、费用与 stdio 审计

# OutgoingMessageSender：确认、回调与取消范围

固定源 codex-rs/app-server/src/outgoing_message.rs；85f378d4738b655294ff3b31647a2817ba87232c；Git dcb670a4a47ecd34b11e468f9eeec97618e41a2b；全文 1451 行（包括文件内测试定义）。

## 生产行为
它同时拥有有界 outbound channel、server-request 回调表和 connection-scoped incoming-request context。发 server request 时先登记 oneshot callback，再 enqueue；显式 send error 会移除 callback。已登记的 thread 请求可按 request ID 排序重放，thread cancellation 和全局 cancellation 在一个 lock 内取走条目，再同步发原 error 或关闭回调。普通连接关闭只清相应 request context，不能误称取消全部 server approvals；后者有独立的 thread/全局语义。

响应和错误先取走 request context，再 enqueue；不存在由这份源码保证的网络送达收据。send_server_notification_to_connection_and_wait（634–653）把 write_complete oneshot 交给下层并等待，未自带 timeout。文件内测试确实定义了 write-complete 信号的等待行为，但没有执行。

## MCP 关联核对
这次另取并限定阅读 lib.rs/message_processor.rs，完整重读 support transport.rs/connection_cleanup.rs，均不计新增 canonical。正常 ConnectionClosed 把清理放入 JoinSet，非强制退出会 drain；所以先前 MCP stop_matching 的局部取消窗口不能直接升级为正常断线泄漏。明确可取消这些 cleanup 的强制退出仍属另一条生命周期合同。

transport.rs 对可断开的慢连接用 try_send/full→disconnect，stdio 则等待 writer.send；stdio 仅在 stdout.write_all 后发 write_complete。故 MCP 在送达确认 await 时不监听认证/终止的局部事实成立，但是否必须立即取消以及外层 runtime 最终收束不能靠这份局部源码判定。当前没有已执行反例或源码修复。

不把 analytics track_notification、request context gauge 或 emitted_at 时间戳说成可用于 NDU 的费用结算。


# MCP 请求处理：实际 runtime/cwd/权限入口

固定源 codex-rs/app-server/src/request_processors/mcp_processor.rs；85f378d4738b655294ff3b31647a2817ba87232c；Git 23831743f13e40d9cd01f79b23e6b0fc8f6d9dd3；全文 566 行。

真实 tool-call 先 load_thread，再 ensure_direct_input_allowed，再写入 threadId metadata 后由同一 CodexThread::call_mcp_tool 执行。已有对象 meta 的 threadId 被可信参数覆盖；非对象 meta 原样交付，未假称所有 meta 一定有该字段。结果经原 outgoing.send_result 返回。该入口不是绕过批准规则的旁路。

resource-read 若有 threadId，沿真实 thread runtime；originCallId 仅 hosted apps 使用，且无 threadId 时明确拒绝 originCallId。无 thread 的分支使用配置 cwd 作为 local stdio fallback，named environment 的 cwd 由其正常 runtime 合同提供。输出反序列化回 McpResourceReadResponse，并保留关联 origin_call_id。

OAuth/status/resource/tool 的后台任务通过 tokio::spawn 与当前 RPC 返回分离；本文件没有为每个 task 返回 JoinHandle/取消句柄。OAuth success 才 invalidates runtimes。这里审的是普通功能/生命周期，不研究密码机制。外层是否允许取消这些后台任务须配套 owner 入口；未据 spawn 本身声称生产泄漏。

status list 先收完整 catalog/runtime snapshot，再合并 server names、sort/dedup、按 cursor/limit 分页。分页 limit 不是前置内存 cap，数据来源是已配置 catalog，而不是据此构造未核的任意攻击输入。


# Thread usage UI：后端估计的消费与有限刷新

固定源 codex-rs/tui/src/chatwidget/thread_usage.rs；85f378d4738b655294ff3b31647a2817ba87232c；Git 9907aa1c694ee401dfa2ddb44da2de1bbbea249c；全文 429 行。

ChatWidget 仅对有后端认证、可用 thread 且 Business/EnterpriseCbp 指定计划启用。按状态栏/标题的选择需求触发 AppEvent::RefreshThreadUsage；pending request 单槽抑制重复。完成时同时核当前 thread、state thread 和 request_id，并再次核返回 usage.thread_id。切 thread 会清状态但保留单调 wrapping 请求序号，避免直接复用旧 pending。

结算刷新固定 15/60/120 秒，错误重试 5/15/60 秒；replayed turn completion 不产生新刷新。它保留前次正估计以缓解临时零值，并在所选 credits/USD 增长后结束 settlement；这意味着展示值具有明确 UI 平滑语义，不等于每个新响应的逐字原始成本。若收到 Disabled，清估计并停刷新。

cancel_thread_usage_polling 清的是本地 pending/日程；它不持有或取消远端查询 task。迟到响应会被身份检查拒绝，不能把清 pending 描述成远端资源已停止。状态历史 handles 和界面重绘受同一结果入口更新。此链可作为成本观察入口，不能直接把差值当同一次输出的物理费用、完整 joint law 或可微 NDU cost。

外置 thread_usage_tests.rs 未在本轮读取/执行，不把声明当测试通过。


# Usage 菜单：显式确认、重试与幂等身份

固定源 codex-rs/tui/src/chatwidget/usage.rs；85f378d4738b655294ff3b31647a2817ba87232c；Git bd7a2f434ea97901e1ee5cb518fb3ee4c2d2d81c；全文 585 行。

/usage 的查看 token activity 与兑换 reset 是两项不同动作。Reset 先加载可用额度，picker 的 Arc<AtomicBool> 抑制重复 confirmation；确认页面默认选择 No。进入消费前必须匹配 pending idempotency key；消费入口清该 key 和 picker ID，再发新的 UI request ID。

每个 refresh/consume callback 核自己的 request ID，旧结果不覆写新页面。消费失败会保留并用于 Try again 的同一个 idempotency key；成功 Reset/AlreadyRedeemed 后刷新剩余额度，后续额度刷新失败也不改写已确认的成功。清 pending 请求时同时清 key、picker、rate snapshots 和相关视图。

这些是客户端动作选择/幂等接合，不证明服务端原子扣费、批准或重试已执行。没有把 reset credit 当神经控制权重/输出成本，也没有更改额度、确认、权限或自动执行规则。本轮没有调用兑换 API。


# Stdio 输入：当前仍适用的前置长度约束缺口

固定全文源 codex-rs/app-server-transport/src/transport/stdio.rs；85f378d4738b655294ff3b31647a2817ba87232c；Git 2d30296cd07430d98c02ec0e4e6f7b7380af80f4；全文 113 行。

start_stdio_connection 创建独立 reader/writer tasks 及有界 writer queue。reader 用 BufReader::lines().next_line() 收整行，尝试解析 initialize client name 后再调用 forward_incoming_message。EOF/读取错误后向 processor 发 ConnectionClosed。writer 顺序序列化、追加换行、stdout.write_all，之后才发 write_complete；没有将该确认说成用户消费或磁盘持久性。

本轮另实读 main ref，固定为 250f66a536c56451760de32e0323c76afc2dc960/tree93abf61bf197df5be1cd53dcf5ed1add03ded521。当前 stdio 源和 app-server/lib.rs 均与上述 baseline 原字相等。lib.rs 989–998 的正常 Stdio 分支直接调用此函数。当前 transport/mod.rs 202–256 在已完整接收字符串后才 JSON decode/queue；128-message CHANNEL_CAPACITY 不限制单行字符串分配。因此“单条 stdio 行可在解析/队列 admission 前无界增长”是当前源码缺口，不只是历史路径推测。

范围：尚未执行超长输入，不称已复现 OOM/事故；stdio 来源是本地客户端输入，并不把它自动称无认证远端路径。最小后继应在同一生产读取循环中使用有界分段读取，明确 payload cap/换行/CRLF/EOF/UTF-8 与超限终止语义；保留完整合法行行为及原 ConnectionClosed 路径，不能靠 JSON 解析后的检查补上前置分配。具体兼容 cap 需沿当前 transport 合同冻结，现未擅自选数值或改源码。
