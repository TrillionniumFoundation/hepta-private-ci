# 从匹配扩散到真实优化器：保留隐藏状态的代价差

日期：2026-12-22（America/New_York）。本篇是 Itô 公式、动态规划与已有论文残差方法的明确特化，目标是给“参数场控制对应实际训练”一个可执行的检验接口。它没有证明真实 SGD 自动满足匹配噪声，也没有重新宣称论文中已存在的二次条件矩恒等式为新理论。

## 1. 名义控制与实际完整状态

令 G≻0、ε>0。名义模型的值函数 V∈C^{1,2} 满足

\[
\partial_tV+\tfrac\varepsilon2\operatorname{tr}(GD^2V)
-\tfrac12\nabla V^\top G\nabla V=0,
\qquad V(T,y)=\lambda L(y).
\tag{1}
\]

实际连续优化器完整状态是 X（含权重、动量、上下文等），并满足 dX=b(t,X,a)dt+σ(t,X,a)dW。观察坐标为 Y=ψ(t,X)。这里 ψ 在验证前固定为时间与完整状态的函数。沿途重新拟合或随机刷新观察映射时，必须另外计入坐标刷新、跳变或相应随机场项；不能只代入下面的确定性 Itô 公式。对 ψ∈C^{1,2}，令

\[
\widetilde b^a=\partial_t\psi+D\psi\,b+
\tfrac12\operatorname{tr}(\sigma\sigma^\top D^2\psi),
\quad
\widetilde Q^a=D\psi\,\sigma\sigma^\top D\psi^\top.
\tag{2}
\]

每个分量分别计算式(2)的 trace。它们一般依赖完整 X，而非只依赖 Y。给实际动作声明对应的名义控制 u(t,X)，定义

\[
r_b=\widetilde b^a-u,\qquad
r_Q=\widetilde Q^a-\varepsilon G,
\]

并写实际运行与终端成本为

\[
c(t,X,a)=\tfrac12u^\top G^{-1}u+r_c,
\qquad
\Phi(X_T)=\lambda L(Y_T)+r_\Phi.
\]

时间、能量或通信成本只有在明确单位转换后才能进入 r_c，不能把参数平方范数直接当实际计算秒数。

## 2. 精确连续时间恒等式

假设以上量可积，Itô 随机积分为真鞅（或满足足够条件使局部化极限可交换）。实际策略产生的占据律下有

\[
\begin{aligned}
J_{\rm real}(a)-V(0,Y_0)
={}&\frac12\mathbb E^a\int_0^T
\|u+G\nabla V(t,Y_t)\|_{G^{-1}}^2dt\\
&+\mathbb E^a r_\Phi+
\mathbb E^a\int_0^T
\left[r_c+r_b^\top\nabla V+
\tfrac12\operatorname{tr}(r_QD^2V)\right]dt.
\end{aligned}
\tag{3}
\]

证明：对 V(t,Y_t) 用 Itô 公式，以式(1)代替其时间导数；将三项
uᵀG⁻¹u/2+uᵀ∇V+∇VᵀG∇V/2 完成平方。所有期望取实际策略的状态律。即使观察场不是 Markov，完整状态 X 仍允许式(3)成立。

若 |r_Φ|≤δ_Φ、‖∇V‖≤C₁、‖D²V‖op≤C₂，则残差项绝对值可由

\[
\Delta_a=\delta_\Phi+
\mathbb E^a\int_0^T
\big[|r_c|+C_1\|r_b\|+
\tfrac12C_2\|r_Q\|_*\big]dt
\tag{4}
\]

控制，其中 ‖·‖_* 是核范数。没有全域导数界时，可直接使用实际占据律下的乘积积分，只要可积且有真正的上界。名义反馈 u=−G∇V 使平方项为0，但漂移、协方差和成本残差仍然存在。

要比较真实最优策略，需要更强信息：若全部声明候选策略的残差绝对值统一≤Δ，且某实际动作能实现名义反馈，则 J_real(a*)−inf_a J_real(a)≤2Δ。若实现产生平方误差 K，则上界为 K+2Δ。仅在一条已观察轨迹估计了小残差，不足以推断这条统一最优性界。

## 3. 真实离散优化器无需先声称扩散极限

令 X_{k+1}=Ψ_k(X_k,a_k,ξ_{k+1})，Y_k=ψ_k(X_k)。对任何已固定的候选值函数 V_k，定义

\[
\delta_k(X_k,a_k)=c_k(X_k,a_k)+
\mathbb E[V_{k+1}(Y_{k+1})\mid X_k,a_k]-V_k(Y_k).
\]

则逐项条件期望相消，得到精确关系

\[
J_{\rm real}(a)-\mathbb EV_0(Y_0)
=\mathbb E[\Phi(X_N)-V_N(Y_N)]
+\sum_{k<N}\mathbb E\delta_k(X_k,a_k).
\tag{5}
\]

式(5)对非 Markov 的 Y 仍成立。条件矩必须以完整状态为条件，不能把不同动量或 replay 状态混合后当作同一转移。

若 V_{k+1}(y)=yᵀPy/2+qᵀy+c，实际与名义下一状态均值分别为 m,m₀、协方差为 Q,Q₀，则

\[
\mathbb E_{\rm real}V_{k+1}-\mathbb E_0V_{k+1}
=(Pm_0+q)^\top(m-m_0)+
\tfrac12(m-m_0)^\top P(m-m_0)+
\tfrac12\operatorname{tr}[P(Q-Q_0)].
\tag{6}
\]

这正是论文已有条件矩残差的形式，本轮用于连接名义积分器和测得的实际优化器。无需假设实际噪声 Gaussian。

对非二次 V，若其 Hessian 在所有相关线段上具有 Lipschitz 常数 M₃，增量 ΔY 的三阶矩有限，则相对固定当前 y 的二阶 Taylor 余项满足

\[
\left|\mathbb EV(y+\Delta Y)-V(y)-
\nabla V(y)^\top\mathbb E\Delta Y-
\tfrac12\operatorname{tr}\{D^2V(y)\mathbb E[\Delta Y\Delta Y^\top]\}\right|
\le\frac{M_3}{6}\mathbb E\|\Delta Y\|^3.
\tag{7}
\]

实际与名义比较需要两侧余项之和。高维场若无 M₃ 或三阶矩控制，不能只保留协方差差就声称完整误差已闭合。

## 4. 一个直接可证伪的隐藏动量反例

取完整状态 X=(Y,M)，dM=−κMdt、dY=(u+M)dt+σdW。相同 Y=y、不同 M=±m₀ 的两状态有不同瞬时漂移。只保留 Y 的模型无法同时精确表示两者的条件转移。这个反例不依赖维数或计算语言。

选择名义二次终端 λY_T²/2，G=1，名义噪声ε。则

\[
P(t)=\frac\lambda{1+\lambda(T-t)},\quad
V(t,y)=\tfrac12P(t)y^2+
\tfrac\varepsilon2\log[1+\lambda(T-t)].
\]

实际使用 u=−kP(t)Y 时，均值和方差满足

\[
\dot m_Y=-kPm_Y+m_0e^{-\kappa t},\qquad
\dot v=-2kPv+\sigma^2.
\]

本轮脚本同时积分实际代价、平方反馈误差、动量残差和协方差残差，并核对式(3)。保留 σ²<ε 的例子：即使使用名义反馈，实际代价也可低于名义 V(0,y)，说明名义值函数并非任意真实训练系统的下界。另保留同一 Y、不同 M 导致不同后续均值的记录。

这只是可完整核对的低维实现验证。真实 Pythia/动量优化器需要重复 minibatch 条件观测、实际状态映射和成本计量；该例未代替这些实验。

## 来源与关系

- [PFT 第3节 nonlinear field value identity 与选择界](https://github.com/TrillionniumFoundation/hepta-papers/blob/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb/papers/LLM_theory/source/sections/03_analysis.tex)，本次直接读取 blob `77b99207cddc0194951b3e1ce2d24bd516b24232`。式(6)的二次恒等式和统一候选误差思路已有，未重新登记为新理论。
- [上一轮匹配扩散模型](../../../continuation_20261221/dual_risk/local_parameter_field_v1/theory/matched_diffusion_v1/MATCHED_DIFFUSION_FBSDE_ZH.md) 的特定动力学是本篇名义模型来源。实际 optimizer 的漂移和协方差须通过式(2)独立核对。
