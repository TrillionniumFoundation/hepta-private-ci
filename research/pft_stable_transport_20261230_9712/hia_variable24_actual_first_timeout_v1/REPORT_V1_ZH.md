# Variable24：首个工件登记超时，数值资格未执行

本轮仅调用了一次已准入的 `runQ16Variable24V2`。其首个 `hia_artifact` 请求使用原 key `pft971240-q16-variable24-v2-core-artifact`，返回非 JSON 的 MCP 错误文本：`-32603: MCP request timed out`。本地记录该 RPC 往返为 120.082 秒；这不是服务 CPU 时间。

冻结协调器随后在 JSON 解析处抛出 `SyntaxError`，将状态保留为 `STOPPED_SyntaxError`。服务是否已经登记工件未知；没有取得 server-issued artifact ref。不能把这一结果写成 Core 拒绝、资格失败或登记未发生。

本协调器尚未调用 context 创建、candidate、verify、emit、encoding verify 或 evaluate。因此本链没有派发 VM、native 或 build；服务器登记这一步的工作及费用仍未知。计划的 48 VM、48 native、两次 build 均未取得执行证据。没有调用 adopt 或模型。完整保全 checker 的前置条件不存在，本轮尚未调用它；不把缺失产物伪造成校验通过。

原请求、唯一原响应、完整 stopped state 和原源身份均保留。没有换 key、重启协调器、清 state 或重开旧 context。后续若需要对账，必须限定原 key/原实参并保留此次超时与解析错误；该记录本身不宣称对账已经进行。

公开投影仅包含本实验的 Core 登记请求和该调用的错误。完整状态另存私有 Library；未读取或发布 global ledger、其他任务、凭据或账户资料。原完整 state 的 SHA-256 为 `fa0e4524facde3118e1210d9d9f2728b048b13ec2ed8426f1e9cb9c83ac77f35`，81533 B。准备源冻结 SHA-256 为 `716b0d8f87b22ba8a451686f73d104d27d5f222f49c2cff21f0b1d99d63a2b62`。
