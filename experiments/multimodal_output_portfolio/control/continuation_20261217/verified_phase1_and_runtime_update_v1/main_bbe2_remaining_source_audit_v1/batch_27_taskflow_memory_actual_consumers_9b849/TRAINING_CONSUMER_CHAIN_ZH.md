# Batch27 实际消费者与训练证据边界

所有行号均指固定 9b849 原件，精确 blob 在 SOURCE_IDENTITIES.json；本表是源码语义，不是运行回执。

|环节|本批明确消费者/合同|能支持的判断|本批不能支持的判断|
|---|---|---|---|
|输入与检索特征|mem1_fast_memory.rs 1–212；generation_bound_tests.rs 29–124|外部输入 key/target 与 snapshot/cue/encoder 身份绑定|没有从四种原始模态现场运行 encoder|
|局部数值更新|fast_memory_tests.rs 1–418；mem1 示例 update/predict|FastMemoryV1 有给定向量的更新、预测、精确状态 checkpoint/restore 合同|不代表训练全模态基础模型或 NDU 目标|
|递归 forward|engram_tests.rs 276–329、1492–1835|给定固定点参数的 HNMF settling 可改变检索顺序；资源和 eligibility 有界|没有梯度训练、随机多输出过程或最优控制证明|
|实际候选来源|generator_tests.rs 511–575；generation_bound/decision 完整测试|产品构造意图集中到 SQLite owner adapter；current view 与 completeness 被显式区分|lexical 源码扫描不是调用图证明；digest/propensity 不是已执行或全局穷尽|
|上下文消费|context-compiler v2_tests.rs 全文 1713 行及四个配套测试|实际序列化字节、最终预算、mandatory groups 和交付身份合同|受控 ByteTokenizer/验证器/provider receipt 不等于线上编码器和真实生成|
|目标与风险|objective 六测试文件|结构、认证 admission、单位/映射/资源、受限可行性与明确 Exhausted|没有求解连续 NDU/HJB/Merton 问题|
|输出组合名字|prompt-optimizer graph_tests/lib_tests|给定 gain/cost 的有限 factor 选择、图冲突/替代和预算|不证明动态 stochastic portfolio 最优性，也不估计或训练 gain|
|提示词持久化|prompt-registry durable_payloads_tests.rs 1–327|真实 prompt payload 字节、manifest 选择、未知耐久性与正常冷恢复合同|prompt realization 不是数值模型 weights checkpoint|
|任务与外部计算|scheduler.rs 147–175；hcsn_job.rs/hcsn_taskflow.rs；authorized_effect.rs|Agentd 所有调度面、持久 intent/attempt/observation 和原身份 recovery|candidate/handoff digest 不证明 artifact 实际载入或采用；本批没调计算资源|
|只读 qualification|taskflow_kernel.rs 1–35；execution boundary 全文|结构前沿和完整历史只读重放，authority=false|不可宣称是新的 HIA/model/provider 运行器|

研究实施上应继续把 raw encoder 的实际调用回执、NDU 算子、全参数梯度/更新、数值 checkpoint 字节与消费者加载/采用分别绑定。控制面恢复成功是这些任务可持续运行的工程前提，不可代替科学质量门和全局最优性证据。本批三项修复设计只处理控制面状态的一致性。
