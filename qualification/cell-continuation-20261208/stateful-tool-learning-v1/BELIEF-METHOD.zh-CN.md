# 公开工具条件记忆：可恢复集合，而非概率估计

本阶段只对已经准入的 `admission-v1/public/source-*.json` 做纯计算。`public_belief.py` 不读取 owner 审计、原 PLAN、SQLite 或私有回执。完整 checkpoint 内保留实际公开正文，恢复时重新解析、推导并比较规范 JSON；布尔和整数不能借 Python 的宽松相等规则混淆。

在明确的八函数双射假说类内，每个完整 new/OBSERVED probe 产生一个数值约束。先逐 token 取可行函数交集，再枚举满足全局双射的赋值。任一真实假说若满足全部约束，必在相应交集中，DFS 将遍历到它；DFS 只选交集内且未被使用的函数，因此返回的每个赋值也满足全部约束和双射。这是有限假说集合的正确性论证，不是任意程序语义或随机环境概率保证。

每个 context 最多 8! = 40320 个赋值；无约束完整 DFS 为 109601 个节点。输入最多 256 个不同公开正文、16 个 context。实际数值函数计算次数和 DFS 节点数都写入派生结果；这些是算法工作计数，不是假定零 CPU 或物理指令计数。

请求身份为 `(context_id, world_id, request_id)`。episode 变化不取消持久世界的去重语义；不同世界不合并请求。完整 context 元数据必须与同一 opaque ID 保持一致。相同 source ID 的相同 bytes 幂等；不同 bytes 全部保留，所有受影响请求隔离。不同 request 语义、多个 new 回执、显式冲突/隔离或原始与 replay 结果不一致也隔离对应请求。replay、ACK、read、拒绝和 UNKNOWN 仍保留曝光，不增加函数标签。

冲突来源的正文变体数与 source ID 数分别报告，不能把多种互不兼容的自声明解释为多次真实独立曝光。该 Python 模型不认证 owner：来源继续 `content-bound-external-unanchored`，native authority=false、qualified risk=null、NO_ADOPTION、science N=0。

原公开二十条正文给出四个有效 probe：32 次函数值计算，k0/k1/k2/k3 分别只剩 increment/decrement/double/negate，其余有 24 个兼容双射。完整恢复保留该结果；只读移除 k0 支持再重建时为 120 个兼容双射。后一个动作是显式模型资料重建，不是 native Replay 撤权、历史曝光删除或全模型 unlearning。后续 child 必须让原生 owner 再验证完整所读来源；prior 里的旧正文不自动产生今日访问权。

这套 fixture 的映射本来公开且固定。这里的 24 是以受限正文和声明假说为条件的集合大小，不是针对全部公开知识的后验，也不构成隐藏工具发现、泛化或七 Cell 净收益。新的科学 cohort 仍未开始。

八项必要测试覆盖原二十条完整曝光、相同 source 的冲突变体、跨世界/跨 context、replay/UNKNOWN、请求语义冲突、跨 episode 重复、全局双射不一致与完整 checkpoint 恢复/篡改。第一次测试有一个断言失败：测试仅改变 context revision，原公开解析器正确地更早拒绝了它，因此尚未到达待检查的 context alias 门。失败输出与完整当时源码 ZIP 已保存。第二次仅同时改变测试 request revision，使该测试进入目标检查；生产实现未改，八项通过。两次测试均无新增工具调用、工具 worker、神经 forward 或科学样本。

本阶段完成纯 reducer 及恢复语义。下一阶段冻结独立 stdin ABI 后，才执行真实新进程的公开正文读取、checkpoint 输出与冷恢复。当前尚未宣称已有 native Artifact 采用或下一任务普通入口。
