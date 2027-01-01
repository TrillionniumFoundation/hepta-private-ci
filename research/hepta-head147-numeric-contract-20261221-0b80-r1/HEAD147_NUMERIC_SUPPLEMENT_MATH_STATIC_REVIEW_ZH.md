# 147 safe-anchor 数值补充：独立数学静审

审阅对象为 /tmp/wsp0b80-head147-numeric-contract-preparation-v1/NUMERIC_CONTRACT_SUPPLEMENT_ZH.md。仅阅读全文与代数核对；没有读取真实参数、hidden、世界或 evaluator 数据，没有执行 Fraction/IEEE 夹具、DP、solver、模型或任何新候选。

未发现数学阻断。实际保存父 Q 字的精确差 m 加实际存储增量的精确线性项，再加四项 producer 误差差，等于实际候选 gap；若使用已舍入的 mhat，额外 m−mhat 确实不可省。该恒等式需要同一特征、mask 与固定评分，原稿已经明确。

对 Aδ≥b，λ≥0 的 dual 号向正确：D=λᵀ(b−Ad)−||Aᵀλ||²/2。给出的 gap 恒等式和 ||δ−δ*||²≤2 gap 在 primal/dual 可行时成立；不能把不满足任一可行性门的零代数 gap 当最优或准入。目标是距已保存非零 direct_q147 参考 d，未退化成最小化距父参数。

first-legal 下，合法低索引不安全动作相对实际父赢家的保存 gap 必严格正；精确 half-gap 不会因 subnormal 舍入退为零。实际参数保存后的球约束仍需另核。用观察父 gap 做截距保证的仅是代理原点可行性，不能替代新权重的实际原 producer 全域赢家验收。

可加调用数的逆拓扑改进方向正确。共同 pooled 父阈值给出的混合 CVaR 充分条件成立，且没有误把各世界独立最优阈值当同一个 pooled 阈值。前提仍是 canonical reward/fee/hinge 的同一完整状态域和同一 law；父 action 的零优势依赖这些值按该确切合同计算。期望调用计数不增不是物理成本或 wall/能耗证书。

本 note 只核数学正文。后续 12 个工程夹具仍须按其完整冻结源码/协议独立审阅；这里没有给出实际 BLAS 误差界，也没有证明任何 147 参数候选安全或有益。
