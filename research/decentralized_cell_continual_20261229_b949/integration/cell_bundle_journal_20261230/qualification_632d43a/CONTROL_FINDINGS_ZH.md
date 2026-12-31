# Journal r2：真实编排控制原件

CI-only源 `632d43a2af72fd64e4f49383751bd2323b2196fa` / tree `4a1221f9ef08547a4e8c369a407ebe1f7fe5a2b2`，唯一直接生产父为最小fixture修复 `04c4b740a34e294cb0353386d0b2427889efffdc`。仅新增原五个CI/说明路径，5/5全文与冻结本地字节一致。激活分支尚未创建，实际push-run查询0项。

本次先冻结5新源+3原helper的8份字节，之后真实执行原12个Python编排控制：**12/12通过，exit0**，unittest **0.053s**，整个受控subprocess **0.862349497s**。原log **6294B**，SHA256 `5c5ef15a58636b8952b6d918ff4f95f9763ae18febd4fe4f22b356f77c264e59`。8输入执行前后bytes/SHA/Git blob全部相同；原INTENT/RESULT/完整log保持。

该控制只运行Python编排与模拟日志/子过程，不运行Rust、模型、MCP或真实file witness，不能计为新13项通过。原525e的真实12通过1失败及两次失败尝试已独立封存9a0611623f138964cc16c541b3ea45874cfef7f6，不转记到本源。

实际静态AST比较确认runner的所有函数/类与525e完全相同，12控制源码AST与字节保持。差量只绑定新branch、生产commit/tree和修复后的test blob，并附原失败说明；原13名称、算法门、原profile、110min/120min、成功后的fix→fmt和无后测保持。

等待对本完整固定对象的根复核与唯一激活，未派发新Rust资格。
