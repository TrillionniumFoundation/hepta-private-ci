## 生产语义接线增量：固定 main cc50d7e / research 39c0ecd

本轮固定读审而非新运行。九个核心 crate 的 src 库存并集 541 路径全部列出，语义覆盖另列：120 条阅读记录 / 1,606,061 B，含明确部分范围和历史记录；前次 58 条只沿原范围复用。不得称全仓语义已读完。完整 pin 与逐文件表见 production_semantic_audit_v1。

**已实现且应复用：** Cell journal/witness 与真实 inference-control、冻结 Q24 Cell/router/head 数值计算、有限 generation DP 与原 completion owner、Native AppServer 的真实输出关联、独立 Observer 的持久学习 capture，以及 owner-terminal tabular fit/发布/predict。HCSN 工具里也有实际 Q/belief 网络与训练源码，但未成为普通生产 NDU provider。

**分支差异必须保留：** main Agentd 的 NDU→intuition 可行集门未接；research 已以同次私有 receipt.take 加 evaluated/rejected、完整 candidate IDs/body generation 门修复。research 也已有 scalarization 全入口和 aggregate resident-memory 修复，不能重复生成相同补丁。main 的 staged Cell 等相邻实现又有 research 固定树缺件，二者不是简单包含关系。

**历史实际回归：** 59395 固定源三项 3/3 PASS（NDU 被拒候选重注入 1 项 + journal 2 项）；453 项未运行。当前 signed test blob 相同，但当前 product/runner 有后续 source delta；这不是整个当前 HEAD、全部 9 项 signed tests 或四模态 E2E 通过。旧失败 fixture 保持失败历史。

**目标不是一个定义：** 生产只读 context planner 优化验证记录数/编码字节；通用 NDU evaluator 做 Q32 多轴聚合、硬门和 Pareto/scalarization；有限 generation 可用 ExpectedValue 或 host 指定 η 的 entropic DP；本轮 320 叶研究才固定 η=5 root moment、P1078/C512/Wε。recursive.rs 是给定路径的有限 Q32 backward recurrence；canonical_continuation 是暂停/恢复流程，均不能直接标成已训练的一般递归 NDU。

**当前最小接入工作：** 先沿现有 Native generation loop 完成真实 per-step producer，把当前 Cell/readback、完整 action/profile、真实输出 JSON-mask、当前资源观测和原 session snapshot 连接到一次 NDU 准入；继续用原 FinalUse、validator、未知/取消和不重复 dispatch 语义。已读私有 receipt 生命周期排除了跨 prepare 重放；缺的是 host 数值来源的真实实现，不应为字段名字再加破坏合法 deferred context 的新 gate。

新 Cell/library 包 dd55e2e… 的 7 件 / 57,118 B 窄接口检查未发现确定新阻断：完整 input/current Cell → observation → 原 execute/completion 门保留。它不消费 Agentd 私有 NDU receipt、不自动映射 Cell candidate 为 action；新 8 项有限 scalar fixture 尚不能当真实多模态模型。CLI 当前走 Native AppServer，库 API 与 CLI 之间的 per-step provider 由原单一实现工作继续闭合。

完整四模态 encoder/共享语义状态、校准 continuation/joint law、真实 decoder/质量与全部物理成本仍缺端到端证据。局部 HIA、固定表 LP、root/内部 law 数值认证都按各自输入与前置条件保存，不能代替这些边。此轮没有新训练、模型、H、Cargo、宿主或 ref 操作。
