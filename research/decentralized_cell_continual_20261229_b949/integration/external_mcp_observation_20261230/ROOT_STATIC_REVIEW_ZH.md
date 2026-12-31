# 外部普通 MCP → Cell 集成：根代理静态审阅与来源

本次集成固定来源 `3c3f6e5d33ebc24fe9e3347aceacf2fe3a135707`，完整树 `567eaf3f307458c704233ea5f994e9f074ecbf75`。其直接前身为 `ba680890dbabf350cd16af612afdc0a3bc13a591`，再前为 `2273472c87119079e7336029fbca75867feaf78e`；三批均在客户端实际请求入口 `42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c` 之上。根分支当前父 `b04074a1b56842c6f6bcd58490cccba3fcbaceda` 相对 42ca 的 36 个变更路径与本批 27 个路径没有重合。

合入完整 24 个 Rust 路径、3 个阶段说明，另加本记录。根代理已读取捕获/公开投影/原治理回执/独立 Store/Replay 五模块、外部 Cell profile/parser/encoder/observation/proposal、重构后的 Native prepare/driver/backend/source 及四个真实宿主回归与四个 parser 控制源码。此次是静态范围与对象边界审阅，Rust 执行数为 **0**，没有以源码断言代替执行结果。

观察入口使用原 ordinary client 实际发送的完整 TurnStartParams、同一连接 thread/turn 通知及同 home 原治理 owner 的真实回执。Storage 与 Replay 许可独立；公开记录与声明的 teacher version 不是跨运营商的来源认证。完整 Memory 文档仍受 64KiB 上限，个别字段通过捕获上限不保证整个存储对象必然通过；原 source append 后发生的失败保留真实部分回执。

物理路径固定原完整请求字节，使用所选两份权重 payload、原 FinalUse 发行与 worker WAL，观察前后复验来源和实际 current owner。外部提案要求双门控及真实可写 Cell owner。新增入口不接受任意 SharedEncoderDriver，也不从 JSON 重建观察、Replay 或执行权限。单次有限 [server, tool] 分类尚不等于工具参数生成、多步 Agent 策略、语义表示质量或有净收益的持续训练。

新增真实测试源码使用 ordinary client 进入原 Agentd ingress，原 model-only Native driver 保留。正例的原治理模式明确为 Shadow，候选产生后并未自动发布、采纳或修改 CellState；三个独立进程用例拒绝零调用、多调用、失败调用，保留已经发生的外部效果。新四个 parser 控制仅使用无权限合成文档。原 CI11 Native MCP 失败用例完整保留，新回归不能替代它们。

下一资格必须绑定同一固定源的 CLI、这八个新增控制和受共享 Native refactor 影响的原生回归，按仓库 `just test` → scoped `just fix` → 最终 `just fmt` 顺序保留全部原始结果。正在队列中的 42ca 客户端/采纳回归对应另一固定源，不能用于授予本批新源码的资格。
