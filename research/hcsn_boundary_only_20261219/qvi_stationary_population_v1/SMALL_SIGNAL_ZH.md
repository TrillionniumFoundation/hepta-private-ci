# 固定绝对 reset 的精确边界小信号响应

这里继续采用 [STATIONARY_REWARD_ZH.md](STATIONARY_REWARD_ZH.md) 的 μ=−v<0、D>0、固定 H、r>0、常边界 b0<H 的归一化再生稳态。记 `d=H−b0`、`j0=(r+d/v)^{-1}`。这份补充求解真实连续模型的线性化方程，不是两矩闭合，也不是任意非线性边界的完整闭式解；尚未以冻结的 Volterra 求解器做独立动态资格。

## 1. 固定物理坐标下的边界形变

取固定坐标 `x=y−b0`，而不是随边界运动的坐标。考虑小的实值边界扰动 `b(t)=b0+εh(t)`，初始总体与不应期历史均为基准稳态；取 h(0)=0 并保持足够正则，保证有限时间的吸收边界 shape derivative 存在。对扰动取 Laplace 变换，Re s>0，记一阶密度系数为 p1(x,s)、事件系数为 j1(s)、输入为 ĥ(s)。

基准吸收边界给 `p0(0)=0`、`p0'(0)=j0/D`。由 `p(b(t),t)=0`，

\[
p_1(0,s)=-\frac{j_0}{D}\widehat h(s).\tag{1}
\]

reset 位置 H 固定，所以 source 位于固定 x=d，没有 reset 位置的一阶导数。只因固定等待 r，释放源乘 `e^{-sr}`：

\[
(s-D\partial_{xx}+\mu\partial_x)p_1
=j_1(s)e^{-sr}\delta_d.\tag{2}
\]

真实事件 flux 为 `J(t)=D ∂_y p(b(t),t)`。计算移动观察点的一阶项时，必须保留基准密度二阶导数：

\[
j_1=D\partial_xp_1(0,s)+D p_0''(0)\widehat h,
\qquad Dp_0''(0)=\frac{\mu j_0}{D}.\tag{3}
\]

遗漏 (3) 的后半项会得到错误分子。

## 2. Resolvent 与事件传递函数

使用主平方根，令

\[
\Delta_s=\sqrt{v^2+4Ds},\quad
\lambda_s=\frac{-v+\Delta_s}{2D}
=\frac{2s}{v+\Delta_s},\qquad
\gamma_s=\frac{v+\Delta_s}{2D}.
\tag{4}
\]

Re s>0 时，`Re λ_s>0`、`Re γ_s>0`、`D λ_s γ_s=s`。吸收半线前向 resolvent 为

\[
G_s(x,d)=\frac{e^{\mu(x-d)/(2D)}}{\Delta_s}
\left[e^{-\Delta_s|x-d|/(2D)}
-e^{-\Delta_s(x+d)/(2D)}\right].\tag{5}
\]

它满足零 Dirichlet 边界、source 处 `−1/D` 的导数跳跃，并且

\[
D\partial_xG_s(0,d)=e^{-\lambda_s d}.
\]

因此 (1)–(2) 的解为

\[
p_1(x,s)=-\frac{j_0}{D}\widehat h(s)e^{-\gamma_sx}
+j_1(s)e^{-sr}G_s(x,d).
\]

代回 (3)，利用 `γ_s+μ/D=λ_s`，得到

\[
j_1=j_0\lambda_s\widehat h+j_1 e^{-sr-\lambda_sd},
\quad
\boxed{\chi_J(s)=\frac{j_1}{\widehat h}
=\frac{j_0\lambda_s}{1-e^{-sr-\lambda_sd}}.}\tag{6}
\]

Re s>0 时分母中指数的模严格小于1，故该半平面没有事件响应极点。计算小 s 时，应采用 (4) 的有理化表达式与复数 expm1，避免两处相消；这只是稳定计算建议，尚未提供全舍入复数验证器。

## 3. 两个独立一致性检查

由 `λ_s=s/v+O(s²)`，分母为 `s(r+d/v)+O(s²)`，所以 s=0 是可去奇点：

\[
\boxed{\chi_J(0)=\frac{j_0^2}{v}
=\partial_bj_0,}\tag{7}
\]

与精确稳态的边界导数一致。

活动质量与等待质量的线性响应必须相消。由活动质量平衡 `M_dot=−J+J(t−r)`，

\[
\chi_{\rm active}(s)=-\chi_J(s)\frac{1-e^{-sr}}s.
\tag{8}
\]

也可直接积分密度解：

\[
\chi_{\rm active}(s)
=-\frac{j_0}{D\gamma_s}
+e^{-sr}\chi_J(s)\frac{1-e^{-\lambda_sd}}s.
\]

用 `Dγ_sλ_s=s` 和 (6) 可精确化为 (8)，无需概率截断或归一化修补。零频时 `χ_active(0)=−rj0²/v`，也恰好等于稳态活动质量的 b 导数。

高频则有 `χ_J(s)~j0 sqrt(s/D)`（沿正实轴或虚轴高频极限）。因此连续边界并不自动使瞬时事件 flux 的高频增益有界。中心微分方程可能提供额外的 `1/s` 因子，但这需要闭环分析，不能从 B 的 C1 光滑性直接宣称整个动态网络不存在梯度放大。

## 4. 完整通道的小信号读出

同一 resolvent 还能给真实 Call/Risk 的一阶响应，不需要用它们的稳态值近似动态值。对通道 φ(x)，移动 gap 的读出为

\[
\delta M_\phi=\int_0^\infty\phi(x)p_1(x)dx
-\widehat h\,j_0\int_0^\infty\phi'(x)G_d(x)dx.
\tag{9}
\]

积分下端的边界项为 `φ(0)p0(0)=0`，包括 `P(0)=1` 的 Risk 通道。记

\[
L_\phi(\gamma)=\int_0^\infty\phi(x)e^{-\gamma x}dx,
\quad R_\phi(s,d)=\mathbb E_d\int_0^\tau e^{-st}\phi(X_t)dt,
\quad A_{\phi'}=\int_0^\infty\phi'(x)G_d(x)dx.
\]

则

\[
\boxed{\chi_\phi(s)=-\frac{j_0}D L_\phi(\gamma_s)
+e^{-sr}\chi_J(s)R_\phi(s,d)-j_0A_{\phi'}.}\tag{10}
\]

所有项均可解析计算。为了区分神经通道参数与 Laplace 频率，下面 λ 固定为通道参数，`κ=λ(v+Dλ)`：

\[
R_1=\frac{1-e^{-\lambda_sd}}s,\qquad
R_x=\frac{d-vR_1}s,\qquad
R_e=\frac{e^{-\lambda d}-e^{-\lambda_sd}}{s-\kappa},
\tag{11}
\]
\[
R_C=\frac g\lambda(R_e-R_1+\lambda R_x),\qquad
R_P=R_e-\lambda\partial_\lambda R_e.
\]

这里 s=0 的值取连续极限，即稳态稿 (4)–(6) 的奖励；s=κ 也是可去奇点，`R_e(κ,d)=d e^{-λd}/(v+2Dλ)`。直接数值评价 (11) 在这些位置不稳定，本文没有把该写法充作已验证浮点实现。

剩余闭式项为

\[
L_C(\gamma)=\frac{g\lambda}{\gamma^2(\gamma+\lambda)},\quad
L_P(\gamma)=\frac{\gamma+2\lambda}{(\gamma+\lambda)^2},
\]
\[
A_{C'}=g(T-F_e),\qquad A_{P'}=\lambda(F_e-F_P).
\tag{12}
\]

式 (10) 的零频极限应等于各稳态均值的 b 导数。它提供后续 Volterra 和小信号数值验证的独立解析目标；当前没有将未经执行的检查记为通过。

## 5. 对闭环稳定性问题的可操作表述

若控制器在该常输入稳态附近满足 `δb_dot,i=k_i δF_i`，其中原始中心控制器的 `k_i=B_i'(c_i)L_i>0`，那么右半平面的非零边界指数模态必须满足

\[
\left[\operatorname{diag}\left(
\frac s{k_i}+w_{Ci}\chi_{Ci}(s)-w_{Pi}\chi_{Pi}(s)
\right)-W\right]\delta b=0.\tag{13}
\]

窗口控制器需使用其实际局部系数，不能无条件复用 k_i。式 (13) 保留了真实 killed law、固定 reset 与等待时间，优于把静态 F_b 的特征值直接当作动态稳定性证明。但它仍只刻画线性化；完整稳定域、临界根、分支谱及非线性吸引域尚未被本目录证明或资格化。
