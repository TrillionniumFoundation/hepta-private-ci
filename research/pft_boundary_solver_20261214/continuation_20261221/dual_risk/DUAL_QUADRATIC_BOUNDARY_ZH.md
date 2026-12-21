# 保留原能量的独立硬风险边界求解

2026-12-21。固定来源为 `ed2970a1f59e9e55323c51a4b20930cdede86fd9` 下 `continuation_20261220/path_probability_floor/functional_kl/COVARIANCE_QUALITY_GUARD_ZH.md` 第7节。该来源明确：风险度量投影不保证另一个原能量度量下降，双二次型问题仍需另行处理。本文补上该数学接口和等式边界参考实现。

## 1. 问题、范围与可行性

令更新为 \(U\in\mathbb R^{d\times q}\)，原能量度量 \(Q_0\succ0\)，风险矩阵 \(C=F^\top F\succeq0\)。定义

\[
E_0(U)=\tfrac12\operatorname{tr}(U^\top Q_0U),\quad R(U)=\tfrac12\|FU\|_F^2.
\]

本次实现解决

\[
\min_U E_0(U),\qquad AU=B,\qquad R(U)\le b.\tag{1}
\]

例如 \(A=[H;P]\)、\(B=[HU_{source};0]\)，固定已有候选的目标 logit 增量，同时严格保护 \(PU=0\)。固定特征实数模型下，目标 logits 与概率完全保留。它在同一个仿射边界内优化，不等于在全部满足路径概率 floor 的 logits 中求最优更新。后者的理论扩展在后文单列，当前程序只实现(1)。

等式可行当且仅当 \(AA^\dagger B=B\)。若(1)可行，其可行集闭凸，目标严格凸且强制有界，故最优解存在且唯一。允许 \(C\) 奇异和 \(A\) 冗余。

有限经验风险矩阵只提供该矩阵下的控制。只有事先成立的分布协方差上界才能接上人口损失保证。以下数学结论针对实数；源码为普通 float64 诊断，不提供区间算术包围。

## 2. 一次白化保留整个等式零空间

等式上的唯一最小能量解为

\[
U_0=Q_0^{-1}A^\top(AQ_0^{-1}A^\top)^\dagger B.
\]

取 \(V\) 为 \(\ker A\) 的 \(Q_0\)-正交基，满足 \(AV=0\)、\(V^\top Q_0V=I\)。最优性另给 \(V^\top Q_0U_0=0\)。全部等式可行更新唯一写为

\[
U=U_0+VZ,\qquad E_0(U)=E_0(U_0)+\tfrac12\|Z\|_F^2.\tag{2}
\]

实际构造取 Cholesky \(Q_0=LL^\top\)，对 \(\widetilde A=AL^{-\top}\) 做 SVD，令 \(Z_0=\widetilde A^\dagger B\)，\(N\) 为其标准正交零空间基。于是 \(U_0=L^{-\top}Z_0\)、\(V=L^{-\top}N\)，不形成逆矩阵或正规方程。

## 3. 最小风险、端点和有限乘子的闭式解

记 \(M=FV\)、\(D=FU_0\)。取仅含正奇异值的分解

\[
M=S\Sigma T^\top,\quad \Sigma=\operatorname{diag}(\sigma_j),\quad
J=S^\top D,\quad D_\perp=D-SJ.
\]

\(S^\top D_\perp=0\)，所以

\[
R(U_0+VZ)=\tfrac12\|\Sigma T^\top Z+J\|_F^2+\tfrac12\|D_\perp\|_F^2.\tag{3}
\]

最小可达风险为 \(b_{min}=\tfrac12\|D-SS^\top D\|_F^2\)。全部风险最小解满足 \(T^\top Z=-\Sigma^{-1}J\)，剩余 \(\ker M\) 分量增加(2)的能量。故该集合中的唯一最小原能量解为

\[
U_\infty=U_0-VT\Sigma^{-1}J.\tag{4}
\]

风险因子 SVD 避免形成 \(M^\top M\) 后条件数平方；风险残差形式避免两个大数相减。秩为零时 \(U_\infty=U_0\)，风险在等式集合上不变。

给定 \(\eta\ge0\)，最小化 \(E_0+\eta R\) 的逐奇异方向一阶条件给

\[
U_\eta=U_0-VT\operatorname{diag}\left(\frac{\eta\sigma_j}{1+\eta\sigma_j^2}\right)J.\tag{5}
\]

这等价于用 \(Q_\eta=Q_0+\eta C\) 重算等式最小能量解，但可复用一次白化和一次风险 SVD。记 \(a_j=\|J_{j,:}\|^2\)，则

\[
R_\eta=b_{min}+\tfrac12\sum_j\frac{a_j}{(1+\eta\sigma_j^2)^2},\quad
E_\eta=E_0(U_0)+\tfrac12\sum_j\frac{\eta^2\sigma_j^2a_j}{(1+\eta\sigma_j^2)^2}.\tag{6}
\]

\[
R'_\eta=-\sum_j\frac{\sigma_j^2a_j}{(1+\eta\sigma_j^2)^3},\qquad E'_\eta=-\eta R'_\eta.\tag{7}
\]

风险连续非增，原能量连续非减；若 \(R_0>b_{min}\)，风险严格递减。完整预算分支是：

- \(b<b_{min}\)：不可行。
- \(b=b_{min}\)：直接用(4)，不虚构有限乘子。
- \(b\ge R_0\)：用 \(U_0\)。
- \(b_{min}<b<R_0\)：唯一有限根 \(R_\eta=b\)，用带括号标量求根。

对最后一项，任一可行 \(W\) 满足 \(E_0(U_\eta)+\eta b\le E_0(W)+\eta R(W)\le E_0(W)+\eta b\)，从而 \(U_\eta\) 最优且由严格凸性唯一。乘子在最小风险端点附近可以无界；有限括号耗尽不能改写成不可行。

源码 `risk_floor` 是在原风险因子上重新计算的 float64 风险；更小预算返回 `below_computed_risk_floor`，不是严格实数不可行证明。数值秩模糊带拒绝、原坐标残差和输入范围同时报告。严格数学下界不能仅由一个浮点截断值替代。

## 4. 原坐标双乘子下界

任取 \(\eta\ge0\)、\(\Lambda\in\mathbb R^{m\times q}\)。把 \(E_0(U)+\eta(R(U)-b)+\langle\Lambda,AU-B\rangle\) 在原空间完成平方，得到

\[
d=-\tfrac12\operatorname{tr}[(A^\top\Lambda)^\top Q_\eta^{-1}A^\top\Lambda]
-\langle\Lambda,B\rangle-\eta b\le E_0^*.\tag{8}
\]

对候选 \(U\)，令 \(G=Q_\eta U+A^\top\Lambda\)，则同一下界等于

\[
d=E_0(U)+\eta(R(U)-b)+\langle\Lambda,AU-B\rangle-
\tfrac12\operatorname{tr}(G^\top Q_\eta^{-1}G).\tag{9}
\]

精确可行时 gap 为 \(E_0(U)-d=\tfrac12\operatorname{tr}(G^\top Q_\eta^{-1}G)+\eta(b-R(U))\)。一般候选还包含 \(-\langle\Lambda,AU-B\rangle\)，不能省略。有限乘子下可取 \(\Lambda=-(AQ_\eta^{-1}A^\top)^\dagger B\)，或用任意有限乘子作下界；冗余等式不影响结论。

若实际约束是 \(\|AU-B\|_\infty\le\tau\)，下界需减 \(\tau\|\Lambda\|_1\)。浮点容差可行不能自动提供严格等式问题上界。源码保留带符号 gap，容许明确数值门内的舍入，不裁为精确零。

最小风险端点可能没有有限最优风险乘子；用(2)–(4)证明最优。源码此时的 multiplier/lower-bound/gap 为 `None`，并检查风险最小二乘法方程，避免伪造有限对偶结果。
