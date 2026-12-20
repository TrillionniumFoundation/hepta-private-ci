# Batch22 历史进度措辞勘误

READ_PROGRESS_027.json 保留原字节，Git dbe9c56efcfd99cb474c0aac0304a54b12a3328a。其中 driver.rs 摘要的“All six send paths”应为“五个实现写入点，共覆盖九条逻辑消息：app-server 五条、MCP 四条”。

五个实现写入点是 app start_turn、app send_control、MCP start_thread、MCP continue_thread、MCP send_control；控制消息复用 send_control。此更正仅修正计数措辞，原源文件、可见阅读范围、50 文件并集与取消状态推理均未改变。最终 SOURCE_READ_NOTES.json、REPORT_ZH.md 和修复设计使用五个写入点。

历史进度文件记录了开始时正式 993、候选前置 1043 的事实。ROOT 随后以 cd9665 正常验收 Batch21，当前冻结前置为正式 1043；不回写历史文件。
