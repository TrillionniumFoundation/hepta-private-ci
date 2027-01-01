# HIA 返回包解析：保留未知服务结果

Variable24 原首个请求返回 MCP `isError=true` 和非 JSON 超时文本。旧协调器保留原回执后直接 JSON.parse，因此本地状态成为 STOPPED_SyntaxError。服务是否已经登记 Core 仍未知。

本模块在任何解析前检查 MCP 错误标记；错误、非 JSON、歧义文本、数组/null/布尔 payload 均抛出带 serverOutcome=UNKNOWN、retryAllowed=false 的专用异常。有效对象只交给原应用合同继续核查，不凭“可解析”断言应用成功或授权。函数不修改原 envelope，不调用工具、不登记工件、不重发、不生成 issued ref。

已运行一次本地 Node 有限控制：12/12 通过，其中一例逐字使用公开保存的原 218 B 超时回执（SHA-256 2ee6a387ec2ddf31d94d2e8600bbc98c63e33e930a7935976b5766a6f33816ce），另外九例检查错误及畸形 envelope 的停止路径，两例检查正常对象的纯解码。所有十条失败路径均未进入后继占位计数，输入全文前后相同。没有运行原 HIA 协调器或服务。

这是独立解析函数的实际测试；原协调器、冻结源码、唯一实际请求及 STOPPED_SyntaxError 历史保持原样。后续协调器源修订可将原 response 的解码调用替换为本函数，但仍须保留已存状态与原身份，不能把这次单元测试解释为重新派发 Variable24 的许可或服务结果对账。原 request、budget、key 和 workload 没有改变。

执行完整结果见 ACTUAL_CONTROLS_V1.json，调用回执见 EXECUTION_V1.json。Node 旧代堆上限64MiB不是进程RSS硬界；工具观察 wall 0.167627856 秒不作为性能结论，完整CPU/RSS没有测量。
