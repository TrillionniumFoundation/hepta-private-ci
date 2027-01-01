# 写完成确认：有限源码调用范围

## 结论与口径

已把原 remote writer 的 `payloads.is_empty()` 观察接到实际 sender 和调用方。这不是本轮新修复范围；没有修改 sender、分片、远端序号、返回类型或确认协议。以下是固定源码结论，不是实际输出丢失记录。fs_watch 取消候选仅取消其自身等待，保留原 ack 接口。

本批完整读取的 supporting sources 共七件：outgoing_message.rs、transport.rs、command_exec.rs、command_exec_drain_tests.rs、fs_processor.rs、mcp_event_stream.rs、process_exec_processor.rs。它们已经不在 parent canonical remaining，因此全部只算支持复核，不新增 canonical credit。完整原文由本包与引用的 4e26c0d0bedafed7a3f5583bdf5664e1cbfb91a1 保全。

## 确认的实际含义

`OutgoingMessageSender::send_server_notification_to_connection_and_wait`（outgoing_message.rs 634–654）建立 oneshot，把 Some(write_complete_tx) 随目标 connection 消息送入 mpsc，再等待 receiver。收到 () 返回 true；发送者被丢弃则返回 false。这个 bool 不是最终客户端确认、持久化确认或业务成功结果。队列发送成功也不等于已被客户端接收。

`transport.rs` 136–174、200–238 保留该 optional sender。连接不存在、通知被过滤、可断连队列满/关闭时，消息和其 sender 被丢弃；旧 sender 接口据此得到 false。普通目标队列保持既有路由，没有另开 ack 旁路。

完整 remote_control/websocket.rs 已在父包 6e19ef102009e7b3b3a5afa993e485e82cb6c696 阅读；935–1067 的 writer 对每个逻辑 server event 调 split，遍历 payloads 并进行实际 sink.send，随后发 write-complete。segment.rs 336–354、391–395 在无法容纳/超出原总限制的分支可能返回 Ok(empty)。因此空结果也会走到 writer 发 ()，这条本地源码事实成立。它不等于验证了任一有限生产样本已经触发该分支。

## 实际调用方及差异

| 固定文件与位置 | bool 的实际消费 | 能得出的结论 |
|---|---|---|
| command_exec.rs 622–636 | select 把发送完成分支写为 _，不检查 bool | 只是对输出 delivery 的等待点；本函数不会据 false 改 exit code。原 stdio drain watch 能取消该等待。 |
| process_exec_processor.rs 650–663 | 同样忽略 bool，保留原 drain watch | 不能把一个错误 ack 自动升级为被验证的执行结果错误。 |
| process_exec_processor.rs 595–607 | ProcessExited 发送后忽略 bool | 该终态消息使用实际确认 API，但仍未观察消费真假。output_bytes_cap=None 是原 API 的合法分支；本批不生成大输出来触发 split。 |
| fs_watch.rs 129–138 | 忽略 bool | 此处确认问题和 owner 取消问题分开。当前最小候选只修发送 await 挡住 terminate，不改 bool。 |
| mcp_event_stream.rs 199–207、261–275 | 若发送返回 false 则 break；发送完成后才发布 active 的 ready Ok | 此 caller 确实以 bool 决定继续/启动成功。要声称空 split 在这条实际 hosted stream 上可达，还需该事件源大小/内容合同；本批没有完成这一额外前件，未称已复现或已修。 |
| mcp_event_stream.rs 284–294 | 终止通知的 bool 被忽略 | 不能把所有调用都概括成“false 导致失败”。 |

command output collector 使用 64 KiB coalescing hint；文件中还有来自 PTY 的单 chunk 大小注释。本批没有把注释当成完整上游硬上限资格，更没有生成 100 MiB 消息。FsChanged 的路径聚合与 ProcessExited 的未限额输出也未被运行；不从数学上可构造载荷直接推断已有现场事故。

## 版本和未覆盖项

上述 supporting full reads 固定在 8baf4a9d8d9867770b44947a9149796a4412a8d6；fs_processor 本次读取在 b6f389a4f765fa3265dd72920c5fb3b3480e3497。fs_watch、file-watcher/lib 和 outgoing_message 又分别逐字比对 b6f 当前固定头，完全一致。搜索结果随后显示 main 移动，只用来发现路径，未把新搜索头混入已固定语义资格。

没有扩读所有 hosted-stream 产生者、所有 transport backends 或所有进程输出大小限制。没有修改任何候选的 sender 语义。后续若要修 empty-payload ack，应另冻结具体 contract、前后像和回归，保持此处与 fs_watch 取消修复分离。
