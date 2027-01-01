# 回归源码与辨别力（全部 UNRUN）

所有新定义位于独立 client_transport_stderr_tests.rs；现有 client_transport_tests.rs 与 client.rs 内测试保留原字。共八个函数：七个跨平台 reader/duplex/error 例，一个 cfg(unix) 真实 child/initialize/日志例。没有执行、编译或生成通过计数。

1. preserves_short_lines_crlf_blank_lines_and_unterminated_eof：同一输入含普通 LF、空行、CRLF 与 EOF 裸 CR，完整比较片段对象和终态 None。
2. exact_buffer_line_and_crlf_do_not_create_empty_fragments：8192 字节正文加 CRLF、随后空行、8193 字节带 LF 长行；完整比较分片及 line_complete，检出边界多造空行或误丢 CRLF。
3. duplex_reads_preserve_utf8_across_fragment_and_read_boundaries：真实 Tokio Duplex 容量七字节，正文 8191 个 ASCII 后接 euro/beta；scalar 同时跨实际读与分片边界，比较完整结果并 join writer。五秒为 fixture watchdog，未改仓库门禁。
4. long_line_yields_before_lf_or_eof_and_survives_cancelled_next：真实 Duplex、writer 先送 16387 字节，然后 await oneshot；reader 必须在 LF/EOF 都未出现时产出两个 8192 片段。writer 完整写入 ack 后，对 next_fragment 做一次 Pending poll 并 drop；释放 writer 才发送 LF 和 tail，再完整比较。原 Lines 在 LF/EOF 之前不能给这两个事件。一次 poll 不证明确切底层挂起位置。
5. invalid_utf8_and_incomplete_eof_remain_read_errors：非法字节和 EOF 未完成 scalar 返回原 InvalidData；先有一条有效短行时先保留它再返回后续错误。
6. io_error_is_returned_after_an_already_emitted_long_line_prefix：明确的 AsyncRead 错误注入器先给 8194 字节再给 BrokenPipe。断言已产出前缀及原 kind/message；不冒称真实 OS 故障。
7. eof_after_one_extra_byte_is_drained_without_reading_again：同一个测试 AsyncRead 给 8193 字节，仅允许一次 EOF，之后若被读就给错误。断言两个精确片段和 None。它能区分漏掉 self.eof 的草稿分支，而不靠忙等超时；该注入器不是物理文件故障或运行复现。
8. real_stdio_client_logs_fragments_before_child_lf_or_eof：真实 ExecServerClient::connect_stdio_command → sh child → JSON-RPC initialize/initialized → stderr pump。脚本完成原有握手后输出 16387 个 x，但不写 stderr LF 并继续等待 stdin；客户端仍持有时必须观察两个实际 debug 片段。当前线程 runtime + 局部 tracing subscriber 捕获事件，不设全局 subscriber，不加 production test hook。捕获队列固定八槽，当前输入最多几个片段。原整行 Lines 分支此时不记录 debug，故该例验证生产接线，而非只测孤立 parser。正常 client drop 保留原所有权；此例不声称同步 reap。

已有默认 tracing 和 tracing-subscriber 依赖、Tokio io-util/process/macros/runtime/sync/time/test-util 均来自附包原 manifest。新 fixture 不启动 provider、真实网络服务或第一方新 binary，不修改环境或 sandbox 配置。sh 是该 crate 原有 Unix stdio fixtures 的现成前件。

源码资格不等于实际门禁。Root 需在完整固定 source/lock 上按 NORMAL_GATE_PLAN.json 顺序执行整个 codex-exec-server package 的正常 test → fix → fmt；不能仅执行这八个名字就宣布 crate 通过。
