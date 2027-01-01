# event_processor_with_jsonl_output.rs：完整 1–630 行复核

1. EventProcessorWithJsonOutput 维护 raw_to_exec_item_id、todo、usage、critical error 和最终消息状态。[58–101] map_item_with_id 只转换支持的 ThreadItem；空 reasoning 和不支持项可被忽略。[142–313] started_item_id/completed_item_id 用 ThreadItem::id() 对应的 raw_id 关联输出 item_id；不是本文件的 call_id 字段。[315–355]
2. collect_thread_events 将一条通知转换为零个或多个 ThreadEvent，完成时还会补出尚未结束的 started items。[358–373、409–590] process_server_notification 依 collected.events 的 Vec 顺序逐项 emit。[603–609] 因此只能声称“已收集结果按插入顺序输出”，不能声称对原通知无损保序；Hook、TurnDiff、未知项等可以没有输出。[462–464、555、586] emit 的序列化错误转成 JSON error 行。[103–115]
3. Completed 允许由 turn.items 恢复最后 AgentMessage/Plan，打开最终文件输出；Failed 清消息并按 turn.error→last_critical_error→默认文字产生失败事件；Interrupted 也关闭最终文件输出。[375–389、501–553] print_final_output 的旧签名返回 unit，共享 handle_last_message，因此 P1-EXEC-OUTPUT-IO 同样覆盖 JSON 模式。[619–625]
4. usage_from_last_total 取最后缓存的 token_usage.total，缓存缺失时使用 Usage::default。[117–128、497–500] 这是输出协议默认值，不证明零实际费用。ResumeAgent 映射为 Exec CollabTool::Wait 的确存在；这里只是输出形状投影，不能据此断言控制器调度/权限改变。[235–295，特别 249]
5. 本轮完整复读 1–630；原四 current 消费源同一性仍引用原 CURRENT_IDENTITY.json。原 audit7 的外置 JSONL tests 未全文阅读；后继 -o 修复另行补读并调整其一个 Result 调用，但此差别不回填为旧批已测。所有 Rust/模型/外部工具执行均为零。

更正：撤回 call_id 关联说法；收窄“保留原 event 顺序”为 Vec 输出顺序，明确原通知到输出不是无损一一映射。
