# event_processor.rs：完整 1–48 行复核

1. EventProcessor 是 pub(crate) trait，声明配置摘要、typed notification、warning 和默认空的 print_final_output；该最终方法的旧返回类型是 unit。[13–29] CodexStatus 只有 Running 与 InitiateShutdown。[7–11]
2. handle_last_message 把 None 转成空串，调用 write_last_message_file，再在原消息为空时打印“wrote empty content”警告。[31–40] write_last_message_file 调用 std::fs::write；失败仅 eprintln，仍以 unit 返回。[42–48] 因而旧代码在写失败时也可能继续打印“wrote empty content”，不能把该文字作为成功落盘证据。
3. 真实调用链是 main::main→run_main→run_exec_session→两种 processor 的 print_final_output→handle_last_message→write_last_message_file。[main.rs 28–39；lib.rs 246、562–582、660–688、1133–1141；human 376–381；JSONL 619–625] 旧笔记中的 exec::run 不是该源码中的函数名，现明确撤回。
4. 在服务端 turn 成功、error_seen=false、其他前件完成且 -o 为已有目录的源级情形，std::fs::write 的错误没有返回边，run_exec_session 仍到 Ok(())。[lib.rs 1074–1141] 这是可达静态反例；未执行该情形，不声称观察到成功退出或数据事故。主二进制的 anyhow::Result 入口本可接收返回错误，但旧 helper 没有将此错误送达。[main.rs 28–39]
5. 最小修复义务是保留 typed I/O 错误并穿过私有 trait/两实现/正常返回链；保持现有成功字节与服务器失败的退出地位。独立候选 91548e07e219ab976e14a7c4a6e0af72961634bb 已封，但仍 SOURCE_ONLY。它不增加权限、重试、费用或 cap，也不承诺原 fs::write 的原子性/持久性。
6. 本轮完整复读 1–48；原 current 0468 源身份见 CURRENT_IDENTITY.json，未改原 audit7 或其 ledger/remaining，新增 canonical 信用为零。
