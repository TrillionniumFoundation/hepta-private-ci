# 保留原输入预约祖先的 Ledger Decision V3：纯核心候选

本切片只实现账本的结构、持久化编码和消费者版本边界。当前是未编译、未原生测试的候选，不能视为已资格化产品链路。父版本是本地组合 `fa8ce7204f68378a1c20375e3b018d3cb14826fe`，其树 `16d8ade9cdbd4491037d5c4032951f078989b75c` 包含已审 Stage B 草稿；Stage B 自身仍需独立原生资格化，不能由本地提交编号推断已发布或已通过。

## 本切片的具体行为

- 为 `AuthenticatedDecisionV3` 分配新 event tag 11。既有 tag 0–10 的字段编码保持不变；V3 内嵌完整 tag 7 字段表示，并增加原预约引用、输入上下文、结果/轨迹/策略承诺和信任分发版本。内嵌字段不是旧 V2 签名，也不允许向旧消费者降级。
- 同一 episode 的决策必须引用原历史预约的 record ID、sequence、event digest、chain digest 和完整输入 context digest。其他合法 episode 可在其间推进账本，因此原预约是精确祖先，不要求一直占据最新头。
- 决策的 snapshot、objective、policy、Generator/Controller、证书链、签名公钥、scope、authority epoch 和根信任分发版本必须与预约一致。预约或决策撤销后不能占用新 ID 重新执行；历史精确回放只返回历史事实。
- 原预约撤销使其 V3 决策在活动投影和索引检查点中失活。旧 Outcome、Dataset、LearningEpisode、DecisionReplay 和 unlearning 消费路径显式拒绝缺失完整预约祖先的 V3 数据；此处不新增 V3 奖励、训练、Outcome 或采用权限。
- decoder 在调用既有 decoder 前先检查内嵌事件长度与精确 tag 7，拒绝递归 V3、错误 tag、截断和尾随数据。

## 五个有区别力的原生测试候选

1. 非最新头的精确预约祖先、候选列表规范化后的精确回放、撤销后的永久 episode 占位和冷恢复。
2. 21 个祖先或身份/信任字段替换、缺失预约和已撤销预约均失败且账本不变。
3. 旧消费者不能丢弃预约；同 objective 另有旧 V2 决策也不能让旧 Dataset 静默漏掉活动 V3。
4. 完整编码往返、每个严格前缀、最大伪长度、错误/递归 tag 和尾随数据。
5. 实际 DurableLedger 文件与独立读取/恢复路径，历史精确回放不写新字节、不产生新执行权。

## 明确尚未实现

此切片的 `canonical_envelope_digest`、`canonical_trace_digest` 和 `prepared_policy_digest` 是非零且进入事件字节的结构承诺；纯核心不能自行证明这些承诺来自一次实际 worker。测试也明确使用断言数据，未假扮真实 Generator 或物理执行。

后续必须在真实产品路径提供：原 RunStart 和 live capture 的私有首次 ACK、实际 worker 入口的当前授权与 admission deadline 复查、由内部实际调用生成的不可伪造 completion、独立的新 V3 签名域、同一生产 writer 上的后置签名提交、UNKNOWN/超时不重发语义，以及保留全部祖先的后续消费 profile。公开可 Clone 的现有 envelope、receipt 或 prepared policy 不能替代这些能力对象。

本切片不证明上游模型或用户授权、独立用户数量、训练收益、公开 PoUW、跨数据库原子性、最终模型生成能力或长期组织涌现。不存在 BP 速度或模型质量实验结果。
