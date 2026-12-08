# L3a：真实 Generator 的原始预特征计划签名（PRETEST）

本阶段尚未编译、测试或格式化；没有运行 Qwen、程序、训练、抽样或科学任务。

新的 `FileReadoutPreFeatureGeneratorV1` 只接受私有构造的完整冻结计划，并核对同一实际 learning Arc、保护时钟和已登记 objective。它使用原 namespace 中真实 Generator 的文件 custody、正式 root 激活的 writer 和原签名 journal；没有任意正文签名 API。

签名发生后的当前性、编码和归档错误均保留原 `SignedLearningEvidenceV1`。实际 feature 方法必须消费新的非 Clone 签名类型；唯一 `FEATURE-INTENT` 写入后、原 process 调用前再次核真实 Generator 普通签名窗口。重复计划签名只能回读原 custody 原件，独立的 create-only 计划归档拒绝二次准入，不能重签或自动重跑。

返回的原始入点记录只证明当时完整计划的验证事实。后续 ModelUse 绑定这份记录的完整摘要；不会要求这份旧签名永久有效，也不会把它换成 Decision 或 FinalUse。真正 Decision 仍须下一阶段对完整分布、唯一原抽样、实际来源重新签名和 ACK。

新增两项机制测试源码：实际新 namespace 的 Generator 原件/唯一准入/零 ledger 事件，以及原计划正文被替换后拒绝 feature 入点并保存原签名。测试的模型身份是明确人工数据，未声明真实模型或来源准入。测试仍待父线统一原生 gate。
