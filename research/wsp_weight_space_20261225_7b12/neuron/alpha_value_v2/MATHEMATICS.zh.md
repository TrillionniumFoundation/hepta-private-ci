# 完整 belief 的固定 η 解析价值头

## 固定可观察节点

令 b 是33个隐藏 CTMC 状态的概率行向量。z 包含 tick、budget、pending、broken、原状态记账字段以及独立维护的精确累计费 f。给定 public 世界，这些字段决定合法动作、下一观察完成边界和费用。目标是 tick6 的符号，即使提前提交也不能改目标时间。

固定η和λ=5，定义 `Uη(r)=r−λ(−r−η)+`。价值 V 计入当前和未来每次决策 c，包括终止。固定z的终点条件是线性的：设 `d_t=T_t ... T_5 1_positive`，`u_plus=Uη(1−f)`、`u_minus=Uη(−1−f)`、`u0=Uη(−f)`，则

\[
\alpha_{STOP}=(u_0-c)\mathbf1,
\quad\alpha_{CALL}=(u_- -c)\mathbf1+(u_+-u_-)d_t,
\quad\alpha_{PUT}=(u_+ -c)\mathbf1-(u_+-u_-)d_t.
\]

这些公式包括真正的两个终点收益分布，而不是把均值代进风险函数。检查 `b·alpha` 使用完整 belief，不只使用当前 sign 或输出头的标量 belief。

## 观测归一化消去

对 continuation a 的可观察结果 y，令 `K_(z,a,y)` 为隐藏转移和该结果似然的联合核。无观测时K=T；due时，failure核为 `f_fail T`，成功符号y核为 `(1−f_fail) T diag(e_y)`。所有结果核行和合计为1。failure独立于隐藏状态；它改变可观察 broken，而CTMC的First-Passage/Reset继续包含在T中。

结果概率 `p_y=bK_y1`，若正则后验 `b_y=bK_y/p_y`。若子节点已有有限向量集Γ_y，

\[
p_y V_y(b_y)=\max_{\alpha\in\Gamma_y}bK_y\alpha.
\]

若p_y=0，则非负核给bK_y=0，该分支贡献为0，不需要定义不可达后验。由各分支选择互相独立，continuation的完整向量集合为

\[
\Gamma_{z,a}=\{-c\mathbf1+\sum_yK_y\alpha_y:
\alpha_y\in\Gamma_{z_y}\}.
\]

与三个终点集合取并，即得 `V_z(b)=max_(alpha∈Γ_z) b·alpha`。有限时域递推证明此式对整个单纯形成立；不是仅对35个检查点作插值。35点用于发现代码/源语义错误，不能替代该证明。向量由核、费用和终点函数直接计算，无监督损失或梯度训练。

## 统一 STOP 基准、Call/Put 与 continuation

复用原风险分解，令 `A=(u_plus−u_minus)/2>0`，`rho=u0−(u_plus+u_minus)/2`。归一化动作分数为 `(V_a−(u0−c))/A`。STOP得0，CALL得`2p−1−rho/A`，PUT得`−(2p−1)−rho/A`，其中p=bd_t。

对于continuation，`V_a=−c+E[V_next]`，所以分数是 `(E[V_next]−u0)/A`；当前c恰好抵消，不能重复扣一次。这个分数本身也是固定z下的max-affine函数。因A与STOP基准对所有动作相同，统一变换保持strict >的最小索引tie规则。

费用f必须成为可观察节点的一部分。若将不同累计费合并，Uη的折点和子节点风险尺度可能变化；同一个alpha集合就不再有上述依据。同样不能把不同remaining horizon、pending完成边界或broken状态合并。完整belief足以描述隐藏动态，但不足以替代这些可观察控制量。

## 可证明与尚未证明

这是一套有限POMDP的α向量构造在现有风险/费用/延迟观测任务上的直接实现，不将一般max-affine结构声称为新理论。它为新增价值头提供可复核编译目标，也说明只拟合一个线性Q为何可能受限。

该证明针对明确归一化后的checkpoint-word参考核，不声称对任意F64过程都逐字线性；旧risk159保存边的法律仍独立。固定η最优亦不等于全η全局NDU最优，三硬预算需要外部约束。两步截断策略是有限资格对象，没有完成全时域、全部177世界或未知分布的收益验证。

向量数随观察分支笛卡尔积增长，系数分母随有理数回推增长。这些是实际成本，必须给计数、bit长及序列化大小，不能用“解析”隐去。原生HIA可先用有界外向区间；发生交叠时abstain，或进入另行批准的大整数合同。不能默认旧512bit算子足以承载新α系数。
