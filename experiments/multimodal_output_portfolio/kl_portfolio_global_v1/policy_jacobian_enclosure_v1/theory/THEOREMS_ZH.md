# 由已保存区间包围最优策略 Jacobian

## 1. 目标与前提

既有 `policy_differentiation_theory_v1` 已推导精确内部最优组合的隐式导数，并保留了近似组合的 Jacobian 误差问题。这里给出可实现的严格包围方法。它不把区间分割程序本身写成可微程序。

固定有限动作支持、有限 Q、eta>0、tau>0、正先验 p0，目标为

\[
F(p)=-\eta^{-1}\log\sum_i p_i e^{-\eta Q_i}-\tau D_{KL}(p\|p_0).
\]

令 p* 为唯一最优组合，hat p 为已保存的内部有理可行组合。原 exp 区间 A_i 包围 shifted a_i=exp[-eta(Q_i-q)]；m=min lower(A_i)>0，M=max upper(A_i)。假设

\[
\gamma=\tau-\frac{(M-m)^2}{4\eta mM}>0,
\qquad \|p^*-\hat p\|_1\le d\le2.
\]

d 可以采用已审驻点界 min(2,epsilon/gamma)，或其他严格已证界。原 exponential 的共同平移不改变 w、方差比例及本结论。所有下面的区间都使用精确有理端点运算或严格向外舍入。

## 2. 包围最优解处的中间变量

概率差坐标和为零，故单坐标变化至多 d/2。定义

\[
P_i=[\max(0,\hat p_i-d/2),\min(1,\hat p_i+d/2)],
\quad \mathcal S=(\sum_iP_iA_i)\cap[m,M],
\]
\[
W_i=A_i/\mathcal S,\quad R_i=(P_iW_i)\cap[0,1],\quad V_i=R_i-P_i.
\]

它们分别包含 p_i*、S、w_i=a_i/S、r_i=p_i*w_i、v_i=r_i-p_i*。S 的分母至少为 m。独立区间盒放宽相关性只会扩大包围。

再定义

\[
\mathcal Z=\left(1-\frac{\sum_iP_iW_i^2-1}{\eta\tau}\right)
\cap[\gamma/\tau,1].
\]

真实 E_p w=1，所以括号表达式等于 zeta=1-Var_p(w)/(eta*tau)。原全局方差界给 zeta>=gamma/tau，方差非负给 zeta<=1。交集因此包含真实值且严格正。空交集必须报输入、前提或实现不一致，不能删除失败或重选数据。

## 3. Q 与先验 logits 的 Jacobian

构造

\[
\mathcal T_{ij}=\frac{P_i\delta_{ij}-P_iP_j}{\tau}
+\frac{V_iV_j}{\eta\tau^2\mathcal Z},\qquad
\mathcal B_{ij}=W_i(\delta_{ij}-R_j).
\]

则

\[
(J_Q)_{ij}\in\sum_k\mathcal T_{ik}\mathcal B_{kj},
\qquad (J_\ell)_{ij}\in\tau\mathcal T_{ij}.
\tag{1}
\]

证明是已审精确恒等式 J_Q=TB、J_ell=tau*T 的区间包含关系逐次组合。T 的表达式消除了显式 1/p，因此无需 P_i 的下端严格正；真正最优点的内部性仍由正 prior 和 tau 保证。该结果不扩到 tau=0、prior=0 或 gamma=0。

## 4. eta 与 tau 的导数

令 U=sum_i R_i Q_i。定义

\[
b_{\eta,i}\in W_i[\eta^{-2}+(Q_i-U)/\eta],
\quad (J_\eta)_i\in\sum_k\mathcal T_{ik}\mathcal b_{\eta,k}.
\tag{2}
\]

tau 路需要 log(p_i*/p0_i)。有无需调用新 log 的全局包围

\[
L_i=[-D,D],\qquad D=(M-m)/(\eta\tau m).
\tag{3}
\]

证明：最优驻点满足 p_i*/p0_i=exp[-w_i/(eta*tau)]/Z0，Z0 为 prior 加权的同一组指数。log Z0 在最小和最大指数的对数之间，故 log 比值绝对值至多 (max w-min w)/(eta*tau)。而 max w-min w=(max a-min a)/S<=(M-m)/m。实现只需原保存有理端点；这不是重新数值调用超越函数。

如果 P_i=[l_i,u_i] 且 l_i>0，可进一步与

\[
\hat L_i+[-h_i,h_i],\qquad
h_i=\max(\hat p_i-l_i,u_i-\hat p_i)/l_i
\tag{4}
\]

相交。hat L_i 是已验收的原 log(hat p_i/p0_i) 区间，可由原 kl_terms[i]/hat p_i 恢复。(4) 来自 log 导数 1/x 在两点之间不超过 1/l_i 的均值定理。l_i=0 时保留 (3)，不能除以零。

精确 T*1=0，因此

\[
(J_\tau)_i\in-\sum_k\mathcal T_{ik}L_k.
\tag{5}
\]

这里先用精确代数恒等式消去常向量，再对其余表达式包围；不要求每个区间端点组合也满足 T*1=0。

## 5. 量化代入估计误差

在同一 hat p 上将 P_i 改成精确点区间，使用原保存 log 区间，可计算隐式公式代入估计的包围。该估计不是分割程序的导数。对于这个非驻点估计，不能使用仅最优点成立的 (3) 来缩小其 log 区间。

若真实最优 Jacobian 第 ij 项在 [L_ij,U_ij]，代入估计在 [hat L_ij,hat U_ij]，则

\[
E_{ij}=\max(|L_{ij}-\hat U_{ij}|,|U_{ij}-\hat L_{ij}|)
\]

包围两者绝对误差。矩阵诱导 1-范数误差至多 max_j sum_i E_ij；因此其反向向量 infinity 范数误差至多该数乘 ||bar p||_infinity。eta/tau 的标量方向用 sum_i E_i 给 L1 导数误差。

该计算只使用已保存的有理组合、exp/log 区间及严格 d；无需新优化器、模型、目标或有限差分。区间相关性损失可能使界较宽，应原样报告。固定精度的 exp/log 原件也有残余区间宽度，所以 d 趋零并不自动保证总宽度任意小；要取得任意小误差需同时提高原语精度。

## 6. 与训练及实际结果的关系

本构造为数学最优策略提供灵敏度区间，可用于带误差预算的 VJP 接口。它没有声称当前神经网络训练凸、硬 codec 可微、动态质量获胜或整个 IEEE 图严格包围。状态、物理、utility preference 和费用的外层依赖仍须完整连接。

本文是新推导，尚未执行该区间构造。可复用已完成固定矩阵的 C01/C03/C04/C05；C02 的当前 gamma 下界不正，不能通过本接口。其原全局目标差依然有效。

来源：提交 df933cc3775fac1296f27e331e2a53359f866bfe 中 kl_portfolio_global_v1 的完整实际 ZIP、独立14768项读回、policy_differentiation_theory_v1 与 stationarity_readback_v1。独立同行审阅、实现与实际结果另行保存。
