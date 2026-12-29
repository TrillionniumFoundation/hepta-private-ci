# 连续风险预算的有界状态表示与辅助控制能量界

状态：新增完整数学推导，已独立审阅；原稿及逐项审阅见 reviews/。接续已发布的 continuous_risk_budget_bridge_20261225；本文件没有启动数值试验、训练或云作业。

## 1. 要解决的具体问题

已有风险预算桥证明，完整输出的外部指数矩约束可以由非负辅助过程表示：

\[
dM_t=-(\eta c_tM_t+\kappa_t)\,dt+\Gamma_t^\top dW_t,\qquad
M_0=m_0,\quad M_\tau\ge L_\tau.
\]

该表示允许无界的鞅控制 \(\Gamma\)，且原来的“条件期望加常数松弛”构造没有把 \(M\) 放进最自然的剩余费用上界。这里证明：在同一有界费用与终止核假设下，可以同时限制风险状态、预算丢弃率和辅助控制的条件二阶能量，而不改变可行物理策略集合。点态限制 \(\|\Gamma_t\|\le G\) 不在结论之内。

## 2. 假设与合同

沿用风险预算桥的可见过滤 \(\mathcal F_t\)、完整初始信息 \(\mathcal F_0=\sigma(I_0)\)、有界停止时间 \(\tau\le T\) 和 Brownian 鞅表示性质。对固定、已知的联合条件法则，令

\[
C_t=\int_0^{t\wedge\tau}c_s\,ds,\qquad
0\le c_s\le\bar c,\qquad
0<\underline L\le L_\tau\le\overline L<\infty .
\]

这里 \(L_\tau=\mathbb E[e^{-\eta(Q-D)}\mid\mathcal F_\tau]\) 包含完整联合输出及尚未实现的 decoder 随机费用；\(\eta>0\)。控制适应真实可见信息，内部 NDU 仍为原物理策略对应的适定递归效用。

设

\[
K=e^{\eta C_\tau}L_\tau,\quad
U(t)=e^{\eta\bar c(T-t)}\overline L,\quad
R_0=\mathbb E[K\mid\mathcal F_0].
\]

则 \(\underline L\le K\le U(0)\)。固定物理策略可行的条件为 \(R_0\le m_0\)。由于所有物理策略均有 \(R_0\le U(0)\)，允许的初始预算可先取
\(\min\{m_0,U(0)\}\)；这一操作不改变物理可行性，并且不会增加 encoder 外层约束的左侧。因此以下采用

\[
R_0\le m_0\le U(0).
\tag{1}
\]

初始预算和 \(R_0\) 都可以依赖完整初始信息 \(I_0\)。不同物理策略的 \(R_0\) 一般不同。

## 3. 有界状态表示定理

**定理。** 对满足 (1) 的每个物理策略，都存在与它使用相同可见过滤的辅助过程，使得：

\[
\underline L\le M_t\le U(t),\qquad 0\le t\le\tau,
\tag{2}
\]

\[
0\le\kappa_t\le\eta\bar c\,U(0),
\tag{3}
\]

\[
\mathbb E\!\left[\int_0^\tau\|\Gamma_t\|^2dt
 \,\middle|\,\mathcal F_0\right]
\le\frac{(U(0)-\underline L)^2}{4},
\tag{4}
\]

同时满足原预算动力学、\(M_0=m_0\)、\(M_\tau\ge L_\tau\)，且 \(e^{\eta C_t}M_t\) 为 class-D 非负上鞅。反之，任何满足原动力学及该终止条件的这类过程都保持原外部约束。因此加入 (2)–(4) 作为存在性限制，保留相同的可行物理策略集合及相同的原 NDU 最优值。

### 证明

令 \(N_t^R=\mathbb E[K\mid\mathcal F_t]\)。有界性与鞅表示性质给出

\[
N_t^R=R_0+\int_0^{t\wedge\tau}H_s^\top dW_s .
\]

由于 \(K\) 在 \(\tau\) 时已可见，表示在 \(\tau\) 后可取零 integrand。对 \(t\le\tau\) 定义

\[
R_t=e^{-\eta C_t}N_t^R
 =\mathbb E[e^{\eta(C_\tau-C_t)}L_\tau\mid\mathcal F_t].
\]

非负费用与剩余时间上界给出
\(\underline L\le R_t\le U(t)\)，而 \(R_\tau=L_\tau\)。Itô 乘积公式给出

\[
dR_t=-\eta c_tR_t\,dt+e^{-\eta C_t}H_t^\top dW_t.
\tag{5}
\]

定义 \(\mathcal F_0\)-可测、此后不变的数

\[
\lambda=
\begin{cases}
\dfrac{m_0-R_0}{U(0)-R_0},&R_0<U(0),\\[6pt]
0,&R_0=U(0).
\end{cases}
\]

由 (1)，\(0\le\lambda\le1\)；第二种情形必有 \(m_0=R_0=U(0)\)。取

\[
M_t=(1-\lambda)R_t+\lambda U(t),\quad
\Gamma_t=(1-\lambda)e^{-\eta C_t}H_t,\quad
\kappa_t=\lambda\eta(\bar c-c_t)U(t),\qquad t<\tau.
\tag{6}
\]

在 \(\tau\) 后停止全部动力学。(2)、(3)、初值及终止不等式由凸组合直接得到。又有

\[
\begin{aligned}
dM_t
&=-\eta c_t(1-\lambda)R_t\,dt
  -\lambda\eta\bar c\,U(t)\,dt+\Gamma_t^\top dW_t\\
&=-(\eta c_tM_t+\kappa_t)\,dt+\Gamma_t^\top dW_t .
\end{aligned}
\]

此外
\[
e^{\eta C_t}M_t=(1-\lambda)N_t^R+
 \lambda e^{\eta C_t}U(t)
\]
在停止前介于零与 \(U(0)\) 之间；第二项的漂移为
\(-\lambda\eta(\bar c-c_t)e^{\eta C_t}U(t)\le0\)。
故它是有界的 class-D 上鞅，原风险预算桥的可选停止论证适用。

条件 Itô 等距和 \(e^{-\eta C_t}\le1\) 给出

\[
\begin{aligned}
\mathbb E\!\left[\int_0^\tau\|\Gamma_t\|^2dt
 \,\middle|\,\mathcal F_0\right]
&\le (1-\lambda)^2
   \bigl(\mathbb E[K^2\mid\mathcal F_0]-R_0^2\bigr)\\
&\le (1-\lambda)^2
   (U(0)-R_0)(R_0-\underline L)\\
&\le (U(0)-\underline L)^2/4.
\end{aligned}
\]

第二步由非负变量
\((K-\underline L)(U(0)-K)\) 取条件期望后展开得到，不依赖额外的分布假设。这证明 (4)。反方向从 \(e^{\eta C_t}M_t\) 的上鞅性质与 \(M_\tau\ge L_\tau\) 得 \(R_0\le m_0\)。构造不改变固定物理策略的动作、输出法则、费用或原 NDU 目标，故可行集合的投影及最优值保持。证毕。

## 4. 对数值方法的含义

风险状态可限制在一个明确的移动有界域
\(\underline L\le m\le e^{\eta\bar c(T-t)}\overline L\)。辅助丢弃率也可以限制在确定的有界区间。这缩小了连续风险预算问题的状态与一个控制方向，且不是通过裁剪实际失败轨迹获得。

构造中的 \(R_t\) 使用给定策略的真实条件未来指数矩。它是已知法则下的存在性构造，不是无需学习条件律即可在线计算的算法。一般适应策略也不自动产生有限维 Markov 表示。

(4) 是条件积分能量界，不是点态控制界。它不能证明把 \(\Gamma\) 裁成任意固定盒子后仍保留最优值；在无界辅助控制下，HJB 的比较、可行域边界和离散收敛仍需单独处理。已有紧动作集、无预算扩散的 \(B\) 边界比较不能直接套到 \(M\) 上。移动域的边界数值处理也必须保持原终止约束，不能以“更新后 clip 回区间”代替。

原风险桥可以对每个可行物理策略取 \(\kappa=0\)；本构造则用显式的非负 \(\kappa\) 同时取得自然的移动上界。两种表示的辅助轨迹不同，所投影出的可行物理策略相同。

## 5. 来源与可核查范围

本文直接给出凸组合、Itô 动力学和条件二阶矩的完整构造。假设、完整输出条件化、原预算动力学与反向可选停止沿用已发布的 [连续风险预算桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8fc65a902e21f5ea7864321f83d09b89d6122c0/experiments/multimodal_output_portfolio/continuous_risk_budget_bridge_20261225/THEORY_ZH.md)。没有使用新的外部经验数据，没有把数学推导计为模型实验，也没有宣称一般连续控制问题已经求解。
