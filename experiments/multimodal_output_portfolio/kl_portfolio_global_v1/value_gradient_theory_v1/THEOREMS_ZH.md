# CE−KL 最优值的可微条件与训练误差

## 1. 明确对象

固定有限动作集、全正归一先验 p0、eta>0 和 tau>0。对动作值 Q 定义

F(p,Q) = −log(sum_i p_i exp(−eta Q_i))/eta − tau KL(p||p0)，

M(Q) = max_(p in simplex) F(p,Q)。

这里 p 是有限动作的随机选择分布。若 p 同时改变动作内部的物理轨迹、费用、偏好、动作支持或 Q，本节的固定 Q 内层问题不能替代该耦合控制问题。全部结论针对精确实数表达式；执行器提供的区间目标差须另行核验。

## 2. 最优分布在内部

令 a_i=exp(−eta Q_i)>0。CE 项在闭单纯形上光滑且一阶导有界。若某个最优分布 p 的第 i 项为零，从某个正项移动 epsilon 到该项，熵奖励的变化包含 −tau epsilon log epsilon；其余 CE、先验及正概率项变化均为 O(epsilon)。前一项在 epsilon→0+ 时支配其余项并为正，矛盾。因此任何全局最优分布的每个坐标都严格为正。

这依赖 tau>0 及 p0_i>0，不适用于本接口明确拒绝的零正则或零先验。

## 3. 一个可检查的唯一性条件

设 a_i in [m,M]，m>0；令 S=sum_i p_i a_i。对任意切向量 h（sum_i h_i=0）有

h^T Hess_p F h = (a·h)^2/(eta S^2) − tau sum_i h_i^2/p_i。

以 p 加权的 Cauchy–Schwarz 不等式给出

(a·h)^2 = (sum_i h_i(a_i−S))^2
≤ (sum_i h_i^2/p_i) Var_p(a)。

由 (a_i−m)(M−a_i)≥0，E[a^2]≤(m+M)S−mM，因此

Var_p(a)/S^2 ≤ ((m+M)S−mM−S^2)/S^2
≤ (M−m)^2/(4mM)。

最后一步可直接对 S in [m,M] 求最大值；最大点为 2mM/(m+M)。故令

gamma = tau − (M−m)^2/(4 eta mM)。

当 gamma>0 时，−F 相对于负熵 H(p)=sum_i p_i log p_i 至少 gamma 强凸，F 严格凹，最优分布唯一。由于 M/m=exp(eta osc(Q))，等价充分条件为

tau > sinh^2(eta osc(Q)/2)/eta。

这是充分条件，不是必要条件。当前公开矩阵包含不满足该充分条件的区域，因此仍需要已经冻结的全区间算法；不能用此结论把它改为局部驻点算法。

严格机器判定应使用 m 的可靠下界及 M 的可靠上界得到更保守阈值，不能以浮点近似正数代替严格 gamma>0。

## 4. 全局目标差转成分布误差

在 gamma>0 的条件下，由相对强凸的 Bregman 不等式及内部最优点的一阶条件，任意可行 p 满足

M(Q)−F(p,Q) ≥ gamma KL(p||p_star)。

证明方式是对 −F−gamma H 的凸性应用一阶不等式，并在 p_star 处利用梯度在单纯形切空间为零；边界 p 由连续极限处理。若已严格核得 M(Q)−F(p_hat,Q)≤delta，则

KL(p_hat||p_star)≤delta/gamma，

||p_hat−p_star||_1≤sqrt(2 delta/gamma)。

因此，当需要稳定的训练信号而不仅是近似最优值时，应同时报告目标差 delta 与该局部域的 gamma。只报告 delta 很小，不能在多极值或平坦区域推出分布很接近。

## 5. 包络梯度是风险倾斜权重

固定 p 时，

dF/dQ_i = r_i(p,Q) = p_i exp(−eta Q_i) / sum_j p_j exp(−eta Q_j)。

r 是归一化风险倾斜权重，通常不等于生成动作分布 p。在唯一最优点条件下，Danskin 包络结论给出 grad_Q M = r(p_star,Q)。训练外层 Q(theta) 时，

grad_theta M(Q(theta)) = sum_i r_i(p_star,Q(theta)) grad_theta Q_i(theta)。

这只免除了内层最优分布的显式导数；并不免除每个 Q_i 中的 Hepta 状态、物理参数、终端、费用及连续递归效用的全链导数。若 eta、tau 或先验也依赖 theta，必须加入它们的显式参数导数；冻结其权重不一定冻结其输入或输出。

若最优点不唯一，不能随意声称 M 处处可微。其方向导数为最优集合上这些线性型的最大值；单个近似最优分布给出的 r 也不能无条件叫作唯一真梯度。

## 6. 有界近似求解的梯度偏差

固定 Q 和 a in [m,M] 时，对任意 p,q，分式相减及 S_p,S_q≥m 给出

||r(p,Q)−r(q,Q)||_1 ≤ (2M/m) ||p−q||_1。

结合第4节，

||r(p_hat,Q)−grad_Q M(Q)||_1
≤ min(2, (2M/m) sqrt(2 delta/gamma))。

若每个动作值的参数梯度范数至多 B，则将右端再乘 B，就是只由内层近似优化造成的外层梯度误差上界。它未包括 critic 误差、浮点反向误差、状态估计误差、硬 codec 的不可微性或参数更新的二阶余项。若这些项存在，必须分别加入，不能以本上界一并覆盖。

## 7. 对当前实现的具体含义

已冻结求解器返回显式有理 p_hat、直接 primal 下界及全域上界，具备构造 delta 的输入。其保留的 a 区间与先验足以形成保守 gamma 和 r 区间，而不重跑数值模型。下一步只读分析可从原始返回计算这些界。

对接 Hepta 训练时，首先区分“近似最优值可控”与“近似梯度可控”。前者只需单调、现金平移和1-Lipschitz稳定性；后者在这里还需要 gamma>0、各动作 Q 的全链梯度以及明确的外生偏好。连续资源组合和相关噪声控制仍需在各动作值模型及可行控制域中明确建模。
