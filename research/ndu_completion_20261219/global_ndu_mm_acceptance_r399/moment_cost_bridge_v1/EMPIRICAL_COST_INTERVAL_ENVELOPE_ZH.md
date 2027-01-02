# NDU：真实费用区间的经验终值包络

本推论接续已发布的有限样本两矩与费用桥接稿，目标是直接使用每次尝试的净终值区间。它给出可用于候选选择与权重编辑验收的数值界；本稿未运行新模型、求解器或实验。

## 1. 固定对象与统计事件

在评价数据之前冻结有限策略集 \(\Pi=\{\pi_1,\ldots,\pi_K\}\)、任务分布、信息权限、单位与固定样本数 \(n\)。同一策略的 \(n\) 个真实完整尝试满足主稿的独立同分布条件；同一行的不同策略可以使用共同随机数。所有净终值处于共同支持 \([L,U]\)，并固定
\[
D=U-L,\qquad h=(L+U)/2,\qquad V_{\max}=D^2/4,\qquad
\beta\ge0,\quad\delta>0,\quad\beta D\le1.
\]
经验 NDU 使用分母为 \(n\) 的经验方差：
\[
J_n(y)=\bar y-\beta\delta\left(\sqrt{1+v_n(y)/\delta}-1\right),\qquad
v_n(y)=\frac1n\sum_i(y_i-\bar y)^2.
\]
对置信预算 \(\alpha\in(0,1)\)，令
\[
t=\sqrt{\frac{\log(4K/\alpha)}{2n}},\quad
r_\mu=\min(D,Dt),\quad r_q=\min(V_{\max},V_{\max}t),
\]
\[
e_v=\min(V_{\max},r_q+D r_\mu),\qquad
E_{\mathrm{stat}}=r_\mu+\beta\delta\left(\sqrt{1+e_v/\delta}-1\right).
\]
主稿的共同两矩事件以至少 \(1-\alpha\) 的概率同时保证
\[
|J_{\mathrm{pop}}(\pi_j)-J_n(Y_j)|\le E_{\mathrm{stat}}\quad(1\le j\le K).
\]
该事件针对真实完整尝试的终值。区间端点和评价后选出的策略不必是独立随机样本。

## 2. 整个区间盒上的精确经验包络

设所有原始尝试同时满足 \(L\le l_{ji}\le Y_{ji}\le u_{ji}\le U\)。端点可以由数据、费用账单及尚未结算事项共同确定。对任意 \(y\in[L,U]^n\)，
\[
\frac{\partial J_n(y)}{\partial y_i}
=\frac1n\left(1-\frac{\beta(y_i-\bar y)}
{\sqrt{1+v_n(y)/\delta}}\right)\ge0.
\]
不等式使用 \(y_i-\bar y\le D\)、分母至少为 \(1\) 以及 \(\beta D\le1\)。沿连接盒内两点的线段积分，得到逐坐标单调性。因此
\[
\boxed{\ J_n(l_j)\le J_n(Y_j)\le J_n(u_j)\ }.
\]
两个端点本身属于盒，所以这也是盒上经验 NDU 的精确最小值和最大值。若各次费用之间还有联合约束，端点未必同时可行；它们仍给出包含真实值的外包络，但不声称已求得较小联合可行集的精确极值。

## 3. 总体策略值和最终选择

在同一个统计事件上，每条已完整评价的策略具有总体区间
\[
\underline J_j=J_n(l_j)-E_{\mathrm{stat}},\qquad
\overline J_j=J_n(u_j)+E_{\mathrm{stat}}.
\]
给定数据依赖的任意最终选择 \(\hat j\)，包括参考树求解器或权重搜索器输出的已评价候选，
\[
\boxed{\ \max_{j\le K}J_{\mathrm{pop}}(\pi_j)-J_{\mathrm{pop}}(\pi_{\hat j})
\le \max_{j\le K}\overline J_j-\underline J_{\hat j}\ }.
\]
这条直接候选界已经包含选择不足，不再机械叠加同义的求解器 gap。若同时具备主稿的模型拟合和部署界，另一个合法界 \(B+\max_jE_j+E_{\hat j}\) 可以与此界取最小值；两者必须在同一个已证明的联合事件上成立。两个各自声称 \(1-\alpha\) 的事件，不能未经联合处理就仍按 \(1-\alpha\) 使用其最小值。

若费用区间只以概率 \(1-\alpha_{\mathrm{cost}}\) 同时覆盖全部尝试，总失败预算至多为 \(\alpha+\alpha_{\mathrm{cost}}\)。确定的真实账单区间不额外消耗统计失败预算。

## 4. 一个精确代数例子

取 \(\beta=\delta=1\)、支持 \([-1,0]\)、两个样本区间 \([-1,-1/2]\) 与 \([-1/2,0]\)。经验包络为
\[
\left[\frac{1-\sqrt{17}}4,\ \frac{3-\sqrt{17}}4\right],
\]
宽度恰为 \(1/2\)。若选取各区间中点作为 anchors，再使用主稿的一般对称误差模量，则 \(c_\mu=1/4,\ c_q=3/16\)，所得双侧宽度为 \(\sqrt5-3/2>1/2\)。此例只比较同一数据盒上的确定性费用包络，尚未加上相同的总体统计半径。它表明单调域内可以保留费用不确定性的方向，而非一律先压缩成对称幅度。

## 5. 实现接口与适用范围

实现应保留完整原尝试索引、净终值区间及费用来源，同一行的质量和成本配对计算。UNKNOWN 记录仍占原分母；只有费用为 None 且具有独立成立的上界时，才能使用对应宽区间。没有净终值界时不能生成该保证。

计算下端点时，对风险项使用向上的根界；计算上端点时使用向下的根界；统计误差使用向上的界。所有比较均可沿用主稿的有理见证接口。浮点近似结果不能未经误差处理直接当作向外包络。

这里比较的对象是同一完整冻结候选集；它不提供未评价策略、任意连续神经参数类、不同信息权限或不同部署分布的最优性结论。改变采样停止规则、评价分布或候选生成方式时，须使用主稿中对应的全时事件或新批次规则。若 \(\beta D>1\)，坐标单调性不再得到保证，应使用主稿的一般两矩误差界。\(D=0\) 时所有终值相同，半径和同类遗憾均为零。

## 来源与审阅

基础推导见 [MOMENT_COST_SOLVER_REGRET_BRIDGE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/872b871757c5e0f5925d24f9c7c82ffb38fa71e7/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/moment_cost_bridge_v1/MOMENT_COST_SOLVER_REGRET_BRIDGE_ZH.md)。本推论的偏导、盒上积分与统计事件衔接已由独立审阅代理复核；其提出的同时覆盖、固定候选类、联合失败预算和向外数值取整条件均已纳入上文。新科学调用为零，现有物理准入字段保持原值。
