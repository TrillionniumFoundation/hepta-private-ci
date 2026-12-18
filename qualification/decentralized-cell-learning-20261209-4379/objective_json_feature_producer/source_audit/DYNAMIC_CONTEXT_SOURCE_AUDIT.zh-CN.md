# 动态 context 正文与 Replay 训练来源的剩余边界

本页只审查 `3ffe1e370c2759322f6598b1221e11e7521f4c8e` 的原有源码；逐文件 SHA 在 `DYNAMIC_CONTEXT_SOURCE_AUDIT_PINS.json`。它不是所有研究分支的穷尽结论，也没有运行新的模型、取得用户轨迹或执行用户工具。

## 已有正文，存在何处

`hepta-agentd/src/cognitive_context_core.rs::read_with_retrieval_context_and_learning` 确实持有 `CognitiveContextSnapshot` 正文。查询为 1..2048 字节，结果上限为 4 项。原 Memory owner 首先观察候选和当前 snapshot/read receipt，核对 memory ID、revision、content digest 与 scope；排序后才 materialize 原始文本，再限制整个 JSON 的大小。返回前重新验证当前 Memory cut、ranker 和 retrieval context。这里处理的是 Memory recall 的已选文本，不是完整用户 prompt、外部 Agent 的所有中间动作或结果。

`hepta-agentd/src/cognitive_context.rs` 在这一结果外层构造受认证的当前上下文：把 `plan` 置为 `None` 后按原 DTO 序列化，交给 `plan_authenticated_observed_context`。其输入还包含 owner、body generation、source snapshot、read digest、request binding 和记录身份。request binding 覆盖 query、limit、request ID 及当前 retrieval/ranker 身份。owner 内部登记的 `ContextPlanLeaseV1` 是私有结构，使用 1 秒单调时钟有效期。协议 DTO 可以反序列化，不代表任意 DTO 已获得该私有租约。

## 为什么不能直接把这份 context 当训练样本

该路径证明的是当前 Recall 读取及即将使用正文的关系，没有自动授予 `SharedExperiencePurposeV1::Replay`、模型参数 scope 或训练采用权限。现有 `ContextPlanLeaseV1` 的短期内存登记也不是可长期恢复的历史正文 journal。一次合法 recall 后发生修订、删除或共享授权撤销时，训练消费者仍需重新遵守原 source owner 的规则。

`intelligence_product_runner.rs` 构造 `AgentContextAttachment` 时持有的是 `envelope.context_receipt_digest` 与 envelope/RunSnapshot 身份。`lane_b_runtime` 和 `native_control` 的相关接口保留 digest/fence/generation，但在所审固定源码中，没有把上述完整正文自动转成持久化、可 Replay 的历史输入来源。尤其不能把 context receipt 的 32 字节直接解释为语义 embedding；它是承诺值。

Objective 输入路径已经能绑定原认证 `RunStart` 的目标正文和原编译摘要。这个目标正文能够成为实验输入，但不包含随后所有动态记忆、用户消息或动作前环境。新增 canonical JSON profile 也不扩大这一来源范围。

## 可实施的下一小段与它的前置条件

若继续接动态 context，最小 owner 边界应位于原已验证 snapshot 的 producer：在正文发布给动作执行方之前，从原 owner 对象构造私有历史 capture，保存精确 canonical bytes、owner/body generation、request binding、各原 memory revision/content identity，以及真实的 run/context 对应关系。应使用原持久化原语和严格只增格式，不接受调用方自报的 `available_at`。

历史 capture 的后续学习读取还需独立取得当前 Replay 授权，并逐项绑定和重新验证所有构成该 context 的 Memory source。当前 Objective join 的单 source 合同不足以宣称支持任意多源 context。只有这样的来源对象与实际 encoder profile、request、epoch 和 feature digest 同时绑定，才有资格继续谈动作前语义输入的学习；它仍不证明 encoder 物理上在动作之前运行。

本轮没有把 Recall 租约改成训练许可，也没有自行增加跨 owner 原子事务或把未知教师概率填成 0/1。这些边界是后续实现需要满足的真实条件。
