# 既有研究归属与连续动作的附加假设

本附录与 THEORY_ZH.md 一起构成 root_dynamic_allocation_bridge_v1 的条件声明，不改变原数学稿任何字节。

## 已有的误差桥

在固定 main commit 2b59076f64d65e5068fddbbae5590b07c517368f 上，
research/ndu_portfolio_continuation_20261229/output_allocation_error_v1/THEORY_SOURCE_ONLY_V1_ZH.md
（Git blob efd3aa35adecd0b263cacbde210fe52f8ac62764）已经给出：

- 式(5)的近似梯度、LMO及点积上界。
- 式(6)–(7)的系数统一误差与真实采用策略的局部损失。
- 式(12)–(13)的有限时间层全局策略损失传播。
- 共同样本、真实可行集、非仿射 continuation 误差及不变域的必要条件。

根已全文读取这份原稿，并全文读取本轮审计的 ALLOCATION_ERROR_BRIDGE_ZH.md。一般的“局部误差可传到初始值”已有上述研究基础；本次新稿不能被归为从零提出这一点。

本次接线重点是：同一 π 的 Bellman residual；f4/473a 的概率约束 G+；同时间、无人工折扣的有限 fuel Reset；当前两次 Flow/一次 Reset 的 14/5 系数；以及物理 δ、risk_h=cδ、折扣与事件费用的明确连续时间一致性。main 原稿使用含 logcosh 的隐式 H 逆及其 Lipschitz 常数 C，整个 H 逆一般没有现金平移性质，不能直接改名为 G+。

## 连续动作与 Bellman 表示

正文定理1在有限节点、有限可行动作图中不需要可测选择问题。对连续动作或连续状态版本，还须将以下假设列入合同：

1. 值有界，动作域非空，并已建立所比较矩形策略类的 Bellman 表示。
2. 转移、费用、law 和合法动作图具有适当可测性，且存在所需的可测 ε-optimal selectors；若声称精确最优策略取得，则需另具使最大值取得与可测最优选择成立的条件。
3. 状态包含所有影响后续预算、目标、控制约束和持久输出的字段；共享 actor 或跨状态耦合约束不满足矩形拼接时，Bellman 值仅按正文所述作为松弛上界。
4. 各公式的 sup 及误差界覆盖全部合法竞争动作与其后继，不能以有限未覆盖的配置样本替代。

在这些条件下，正文按有限 rank 的不等式归纳保持不变。若 Bellman 表示或统一状态覆盖尚未建立，传播公式仍是条件接口，而不是已经取得的连续控制策略资格。

本附录未新增项目函数、模型、求解器或 HIA 的执行。

