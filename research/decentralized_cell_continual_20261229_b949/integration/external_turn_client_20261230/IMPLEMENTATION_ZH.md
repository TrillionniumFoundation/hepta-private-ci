# 实际 turn/start 请求与响应绑定

新增start_turn_observed_v1与私有字段的RemoteAppServerObservedTurnStartV1。先有界流式序列化完整TurnStartParams（最多64KiB），再经原连接发送同一owned params；保留实际响应的请求/连接/版本/home字段。超界先拒绝、真实服务与解码错误仍返回原错误。无Deserialize或任意DTO构造入口，Debug不输出正文。

该值记录参数序列化与实际客户端请求路径，不是JSON-RPC原线缆字节、终态完成、效果许可或训练许可。服务端报告的版本/home也不构成跨运营方认证。外部capture还需绑定原thread、全事件、owner receipt和Memory许可。原Worker身份、工具空路由、pending请求去重和既有remote实现均不变。新增独立模块与lib导出，无依赖/锁文件改动。

四项Rust控制已写入：精确上限/UTF8超界；实际WebSocket握手和完整参数/响应绑定且超界不发；实际服务拒绝；实际错误响应类型。独立静态复核未见阻断，Rust运行与随后scoped just fix/fmt仍待实际执行。这是传输功能，不能标成MCP正向端到端或质量通过。
