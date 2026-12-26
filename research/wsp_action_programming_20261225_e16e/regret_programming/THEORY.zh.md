# 用轨迹遗憾构造权重编辑目标

本实验在 fresh512 已暴露直接 ray 的父策略尾部风险回归之后设计。新拟合只读原 development177；已有确认结果和原始失败保留。模型、159维编辑域、半径、解析 decoder 与全局 NDU 定义不变。

## 价值差的对象

固定一个有限 DAG 世界、learned 转移规律和风险支撑参数 eta。状态包含累计费用；每个动作在价值中承担一次当前调用成本。令 V* 为同一个固定 eta 支撑目标的 Bellman 值，Q* 为执行指定动作后遵循该教师的值，g(s,a)=V*(s)-Q*(s,a)≥0。对任意使用同一状态与转移语义的确定策略 pi，终止边界相同，则望远镜展开给出

\[
V^*(s_0)-V^\pi(s_0)=\sum_s d_\pi(s)g(s,\pi(s)),
\]

其中 d_pi 是从共同初始状态访问该状态的概率。该式比较的是固定 eta 支撑目标，不能直接把教师称作真实 pooled CVaR/NDU 的全局最优策略。

对费用增广状态的拓扑序，定义 u(root)=1，其余 u(s)=min(1, sum over incoming legal continuation edges of u(parent)*P(edge))。任一策略的访问概率都不超过 u：归纳使用动作选择概率≤1，且 DAG 的某状态最多访问一次，故可以截到1。这里对所有合法动作求和只会扩大上界。它可能很松，但无需假设编辑后仍跟随教师轨迹。

## 凸上界

令 a*(s) 是固定教师动作，m_theta(s,a) 是候选打分中 a* 对 a 的优势。对于固定正 margin kappa，当 argmax 选择 a≠a* 时必有 m_theta≤0，因而

\[
g(s,a)\mathbf 1\{\pi_\theta(s)=a\}
\le \frac{g(s,a)}{\kappa^2}[\kappa-m_\theta(s,a)]_+^2.
\]

结合 u≥d_pi，在177个世界等权平均后，右侧以 u*g/kappa² 加权的总和上界教师与候选的固定 eta 价值差。每个优势对159个参数是仿射函数，因此这是凸的平方 hinge 目标，可以沿用已验证的球约束活动集二次求解器。所有无法由159维参数改变的 score pairs 仍贡献一个固定常数，不能为了让上界好看而删除。

本实现对 RHS 和正权重从精确分数向上包络；矩阵由原 binary64 特征的精确 dyadic 数值构成。数学上界针对这个 real-affine score 模型。数值求解的对偶间隙和原 F64 forward 行为分别检查；不把浮点目标值冒称一个全平台严格上界。

另一个预定消融把 u 换成教师实际访问概率 d_teacher。它通常更紧、更省计算，但不再上界任意新策略的访问概率。保留这个消融可区分“加入遗憾权重”与“采用全策略占用上界”的效果。

## 与最终 NDU 的连接

若收益为 R、调用数为 C，固定 eta 支撑函数为 F_eta(pi)=E[R]-gamma eta-gamma/(1-alpha) E[(-R-eta)_+]-cost E[C]。真实 NDU 的 CVaR 变分定义给出 J(pi)=max_eta F_eta(pi)，因此 J(pi)≥F_eta(pi)。只有一个经正确数值界定的 F_eta 下界已经高于基线 J 时，才可由这个方向推出 NDU 提升。一个较低的 surrogate 或更高的 teacher agreement 本身仍不够。

本实验因此继续对每个冻结方向做完整轨迹 NDU ray 搜索，并以实际 F64 动作、两套 law、两个父基线的均值/风险/调用约束独立验收。它不会把固定 eta 价值保证误当作三个硬预算同时成立。
