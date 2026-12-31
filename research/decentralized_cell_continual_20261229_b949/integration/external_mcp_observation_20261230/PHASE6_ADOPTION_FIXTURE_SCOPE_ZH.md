# 外部采纳回归：真实宿主与发布夹具阶段

本阶段在 `2cd353d147a07db1baf788a6f531cdbaf1e4143d` 接口源码之上，增加后继集成测试需要的真实 owner 夹具。它没有执行测试，也未进入原冻结 3c3 的测试对象。

原 `ExternalLive` 增加 Pair 场景。第一轮四种原场景的事件序列和行为保持；Pair 额外提供第二次模型/工具响应，仍只有一个实际 Agentd/home 和 ordinary client。第二轮通过真实 thread/start 得到新的 opaque thread response，使用不同的 client-user-message identity、完整文字请求及 RPC identity，再由同一生产 capture 入口观察实际 MCP 始终事件和原治理回执。这里的“独立请求”指新的实际请求身份，不推论统计样本独立。

新增 publication 夹具复用真实 `PreparedCellHeadPublicationV1`、artifact owner 的 writer admission/CURRENT/ACK/cold load；原候选 payload、完整 trajectory 与 source binding 必须一致。夹具保留错 lineage 拒绝、实际 registry 只追加一次、发布时原 bundle 不变，以及旧代 batch 不能被新 head 重新贴标签读取的断言。

新增 adoption 夹具从实际 external capture 经独立 Store/Replay、两矩阵 FinalUse/WAL、dual Q24 更新得到候选，再由实际 publication 与两个 owner 组装原采纳计划。successor calibration 仍是明确夹具数值，不能计为测得的质量或安全性。

控制源码检查 stale revision 不得修改 owner；正确采纳后的完整历史 ACK、新 bundle/definition、epoch/revision、checkpoint reset、source frontier 与原训练 Replay 相互对应；原旧代 batch 被实际 current owner 拒绝，保留一次真实 API 尝试而不宣称已执行 head arithmetic。

这些文件都位于 tests/support。下一阶段的独立 integration target 将将其连接起来并覆盖后继新代输出和分开撤回两个来源。没有绕过旧 Native MCP 回归，也没有把本阶段未运行的断言记为通过。
