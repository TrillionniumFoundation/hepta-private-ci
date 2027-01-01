# exec_events.rs：完整 1–320 行复核

1. ThreadEvent 是 serde tag=type 的 exec JSONL 输出枚举，包含 thread/turn/item/error 事件；ThreadItem 的 details 使用 flatten，ThreadItemDetails 使用 snake_case 标签。[8–37、75–133] 这些 Rust/serde/TS 类型由 JSONL processor 映射和 emit，定义的范围不是 app-server 全协议。[JSONL 103–115、142–313]
2. Usage 的五个 i64 字段记录 input、cached input、cache-write input、output、reasoning output；类型派生 Default，cache_write_input_tokens 单独有 serde(default)。[59–73] 类型本身没有单价、货币、机器费用标定或预算执行逻辑；不能把默认零值解释为零成本实测。
3. 命令、文件、MCP、collab、web-search、todo 类型保存命令文本/状态/结果等结构。[148–320] MCP 的 content/result 保持 JsonValue 形状；CollabTool 只有 SpawnAgent/SendInput/Wait/CloseAgent，producer 将 ResumeAgent 映射为 Wait。[220–294；JSONL 235–295] 缺少独立枚举项不是权限绕过或调度错误的单独证据。
4. 本文件全部内容是类型/import/文档；没有 encoder、NeuralCell、HIA、NDU 控制器调用，也没有工具 dispatch 实现。此结论仅限这个完整文件，不能推成全仓结论。
5. 本轮完整复读 1–320；当前版本未因本次勘误另作 fresh full-source 获取。未运行代码生成或测试，无新增 canonical 信用。
