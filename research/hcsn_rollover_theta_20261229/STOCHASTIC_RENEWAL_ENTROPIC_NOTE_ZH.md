# 常率重复发放计数的精确 entropic 指标

## 1. 假设及与既有结果的关系

沿用 [随机 renewal lift](STOCHASTIC_RENEWAL_LIFT_ZH.md)：ready→inactive 以常率 `0≤h≤1` 发放并计数，inactive→ready 以常率 `ρ>0` 恢复；`R₀∼Bernoulli(a₀)`、`0≤a₀≤1`、`N₀=0`，初态独立于未来 Poisson 驱动。T≥0 是神经时间。此处 ρ 是恢复率，本轮为 `.5`，不是 moment-NDU driver 的折现参数。

本说明只核对数学，不运行实验，不修改旧 PGF 实现或 1,195 项资格。下面计算非线性计数指标本身，没有用 `exp(η E N_T)` 代替 `E exp(ηN_T)`。它也不包含随机边界 B 与计数的完整联合效用。

## 2. PGF 在 z≥1 上仍然有效

既有 thinning 构造给路径支配 `N_T≤P_T`，`P_T∼Poisson(T)`。因此每个有限 η≥0、T 都有

\[
E e^{\eta N_T}\le E e^{\eta P_T}=\exp[T(e^\eta-1)]<\infty.
\]

这一可积性允许对 z=e^η≥1 使用相同的倾斜前向方程。取列向量并按 `(ready,inactive)` 排列，

\[
A(z)=\begin{pmatrix}-h&\rho\\zh&-\rho\end{pmatrix},\qquad
M_T(\eta)=(1,1)e^{TA(e^\eta)}(a_0,1-a_0)^\top.
\]

令 `s=h+ρ`、`δ=e^η−1`、`D=sqrt(s²+4hρδ)`。原二态矩阵指数给

\[
M_T=e^{-sT/2}\left[\cosh(DT/2)
 +\frac{s+2h\delta a_0}{D}\sinh(DT/2)\right].
\]

定义

\[
\lambda=\frac{2h\rho\delta}{D+s}=\frac{D-s}{2},\qquad
q=\frac{h\delta}{D}\left[a_0-\frac{2\rho}{D+s}\right]
 =\frac{h\delta a_0-\lambda}{D}.
\]

将两个特征指数分开，精确得到 `M_T=e^(λT)[1+q(1−e^(−DT))]`。故所提公式成立：

\[
\boxed{\log M_T=\lambda T+
\log1p\!\left(q[-\operatorname{expm1}(-DT)]\right).}
\]

因为 `q≥−λ/D=−(D−s)/(2D)>−1/2`，括号中的乘法因子至少大于 1/2，不存在实数对数定义域问题。h=0 或 T=0 时计数恒零、log M_T=0；η=0 时同样 log M_T=0。

## 3. η=0 的连续延拓及风险上下界

定义 `C_η=log M_T/η`（η>0）、`C₀=E N_T`。记 `J=hρ/s`，则

\[
C_0=JT+\frac{h(a_0-\rho/s)}s(1-e^{-sT}).
\]

所有有限正指数矩存在，故 η→0 有 `log M_T=η E N_T+η² Var(N_T)/2+O(η³)`，从而 `C_η=E N_T+η Var(N_T)/2+O(η²)`。Jensen 与 Poisson 支配分别给

\[
\boxed{E N_T\le C_\eta\le T\,\frac{\operatorname{expm1}(\eta)}\eta\quad(\eta>0).}
\]

η=0 取极限为 `E N_T≤T`。这是期望及 entropic 指标的界，不是 `N_T≤T` 的路径界；使用物理时间的共同正时钟时，提案过程预算应相应采用累计神经时间。

## 4. 数值与模型范围

`expm1`、`log1p` 和有理化 λ 避免部分近零消减及显式 cosh 溢出，但尚非覆盖全部 F64 输入的稳定性证明。特别在 a₀=0、T→0 时，两个 O(T) 项相消，而真实 `log M_T=(hρδ/2)T²+O(T³)`；独立新实现需要小 T 处理及资格。理论上所有有限 η 的 MGF 存在，也不保证 `expm1(η)` 或中间乘积在 F64 中可表示。退化分支的函数值与参数单侧导数须分开处理。

这个结果精确处理常率、外生输入二态计数的一个 entropic 指标。一般时变 h 可另解倾斜系统；随机反馈、动作改变 law、条件多期效用及最优策略仍需相应状态、filtration、导数和动态规划定义。该公式没有证明一般非 entropic NDU 的双矩闭合，也没有证明完整 HCSN 或大模型的全局最优训练。
