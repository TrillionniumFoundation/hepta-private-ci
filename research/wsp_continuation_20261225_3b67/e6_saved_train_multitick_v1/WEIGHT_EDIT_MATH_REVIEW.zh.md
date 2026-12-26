# 多 tick 组合：独立数学与核心静审

审阅者：weight_edit_research。只读审阅，不运行任何模块、fixture、图解析、PMF、模型、fit、TRAIN/TEST 或求解器。

范围：完整读取 `PROOF_AND_SCOPE.zh.md`，重点审 §4–5；完整读取 `composite.py`，重点审 `certify_world` 与 `pooled_certificate`。不把本记录当作 `saved.py`、入口、资源/来源门或动态资格的完整审查。

绑定：proof 12199 B，SHA256 `de71ee72933be2c0629e20585065100dc8faab37e68b5109085f668bbd9185df`；composite 11098 B，SHA256 `d4c3ecc00737071bcf048512592865b339f82e926460ca3f504aaf4b4871b05b`。

## 结论

在已声明的完整有限因果 DAG、固定 law/终端条件核与精确费用状态语义下，未发现所审数学和核心实现的阻断。

1. **使用候选占用正确。** `validate_values` 对全部状态核原策略 Bellman 三分量；`q_vector` 对 continuation 使用带已累计费用的 child value，对 terminal 使用实际终端函数。随后 `certify_world` 用候选前向得到的 `mu` 加权旧 Q 优势，与两个完整根分布的向量差核相等，没有错用七个单层计划的原占用求和。
2. **全局 inclusive calls 没有重复 +1。** 保存 suffix 的 N 是终止 tick+1；终端 Q_N=tick+1，continuation 直接取 child 的 N 期望。这与固定终端函数的性能差恒等式一致；换成剩余调用数时的另外一种递推没有混入本实现。
3. **旧零占用的新到达状态被保留。** 全支持行为表初始为完整缓存动作，只有固定 `selections` 改写；选中状态要求原占用严格正。新到达状态因此只能 fallback 到原缓存，且实现再次显式核该条件。其优势为零仍依赖已核全部 Bellman 行，不能只因未选中就省掉这一来源门。
4. **严格性不要求所有旧目标继续可达。** 某世界选中集合非空时，最早选中 tick 之前策略完全相同，该层至少一个原正占用目标仍有候选正占用。每个选中优势的固定 η 目标严格正，其他贡献非负，因此候选加权下界严格正。实现核 `selected_positive>0` 与 `lower>0`，并保留失去占用的选中行。
5. **pooled 与单世界风险没有混同。** pooled 原 η 确为 baseline 最优时，Δrisk≤20Δhinge、ΔJ≥Δmean−5Δhinge−.01Δcalls；单世界则另保留 `slack=η+20H0−risk0`，只能给 ΔJ≥lower−slack/4。代码在两处使用的界与证明一致，没有推出逐世界真实风险/J 必定改善。

同一物理输入的 exact-fee 别名仍是抽象策略可区分的状态；本检查不证明原 147/159 网络具备该观察或参数表达能力。预期调用数非增也不是逐路径前缀停止保证。本记录没有重算原七方案或组合分布，未授新执行、采纳或生产权限。
