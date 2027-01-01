# event_processor_with_human_output.rs：完整 1–526 行复核

1. create_with_ansi 初始化样式、reasoning 显示开关、最终消息状态和 token usage 缓存。[41–65] render_item_started/render_item_completed 将指定的 app-server ThreadItem 转成终端文本；未匹配项走空分支。[67–207] 这里展示工具/协作状态，不新增工具执行或权限。
2. process_server_notification 在 Completed 时可由 turn.items 的最后 AgentMessage（否则最后 Plan）更新最终消息，并置 emit_final_message_on_shutdown=true；Failed 和 Interrupted 清消息、关闭最终输出并请求 shutdown；InProgress 继续运行。[226–366、485–499] print_final_output 只在该标志及 last_message_path 同时存在时调用 handle_last_message。[376–381] 旧调用返回 unit，因此文件写入错误不能由该调用返回至 exec。这是 P1-EXEC-OUTPUT-IO 的 human 路径。
3. 最终文件尝试之后，原实现仍按 usage 和 TTY 条件呈现 token 数与最终消息。[383–416、507–522] 这里是 token 展示，不是计费：ThreadTokenUsageUpdated 保存通知里的 token_usage；blended_total 使用 max(input−max(cached,0),0)+max(output,0) 的整数表达式。[296–299、501–505] 本文件没有把这些观测数标定为物理成本，也没有 NDU 费用消费点；未扩大成全仓无该接线的结论。
4. config_summary_entries 读取已解析配置与 SessionConfiguredEvent；reasoning_text 按开关选择原 content 或 summary。[419–483] 本批读取其完整逻辑，但未把依赖函数的实现或全部 stdout/stderr 错误处理一起认定为通过。外置 tests 模块只由 524–526 声明；原 audit7 未全文读取该外置测试，Rust 未运行。
5. 四消费文件的 current 0468e4d948f5bf1b7df18da420a5bfc58319dcd3 原字同一性保留原 CURRENT_IDENTITY.json；本轮复读此固定 85f 全文，不新增覆盖。

更正：旧笔记“计费展示”应为“token 展示”；“然后输出”须保留原 usage/TTY 条件，不能说任何分支都必定打印最终消息。
