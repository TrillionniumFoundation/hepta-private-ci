# 三个解析例子：回归系数、风险边界与路径求导的范围

本文支持主报告 §5.2、§5.6 的表述修正。三个例子均为精确解析；
没有执行采样、模型拟合、参数扫描或修改冻结科学结果。

## 1. 一步回归不必等于瞬时 BSDE 系数

在标准 Brownian 过滤下，取有限 $T>0$，

\[
U_s=\int_0^s v\,dW_v,\qquad dU_s=s\,dW_s.
\]

这是 driver 为零、终端为 $U_T$ 的平方可积 BSDE，瞬时系数为 $Z_s=s$。
给定 $0\le t<t+h\le T$，令 $m=W_{t+h}-W_t$。条件均值为
$E[m\mid\mathcal F_t]=0$、$E[U_{t+h}\mid\mathcal F_t]=U_t$。
由 Itô 等距与交叉等距，

\[
\Sigma=E[m^2\mid\mathcal F_t]=h,\qquad
B=E[(U_{t+h}-U_t)m\mid\mathcal F_t]
=\int_t^{t+h}v\,dv=th+\frac{h^2}{2}.
\]

因此精确条件回归给出

\[
Z_{\rm reg}=B/\Sigma=t+h/2\ne Z_t=t.
\]

其投影剩余项为 $\int_t^{t+h}(v-t-h/2)dW_v$，条件方差是 $h^3/12$。
矩方程可以完全求对，同时仍存在有限步长投影差异。
这不否定在额外一致性条件下用一步回归逼近连续 $Z$。

## 2. 负半方差不只可能出现在零风险点

固定 $\mu\in\mathbb R$、$\sigma\ne0$，取总回报
$R=\mu+\sigma W_T$。其所需指数矩对任意有限实数 $\rho$ 均存在，且

\[
E[e^{-\rho R}]=\exp\!\left(-\rho\mu+\frac{\rho^2\sigma^2T}{2}\right),
\qquad
\mathrm{CE}_\rho(R)=\mu-\frac{\rho\sigma^2T}{2},
\]

其中 $\rho=0$ 使用连续延拓。因此对每个有限 $\rho$，

\[
\partial_\rho\mathrm{CE}_\rho(R)
=-\frac{\sigma^2T}{2}=-\frac12\operatorname{Var}(R).
\]

对应 BSDE 的完整解为
$U_t^\rho=\mu+\sigma W_t-\rho\sigma^2(T-t)/2$、$Z_t^\rho=\sigma$，
driver 为 $g=-\rho|z|^2/2$，终端为固定 $R$。
零风险负半方差公式是一种一般化简结论；不能把“零风险”写成这种等式成立的必要条件。

## 3. 路径 law 奇异不排除同驱动重参数化

令 $\theta>0$ 为固定扩散参数，$S_t^\theta=\theta W_t$。
本节的 $\theta$ 只是扩散系数参数，并非原始 NDU 的偏好规则变量。
在同一 Brownian 概率空间中，路径 tangent 直接存在：

\[
\partial_\theta S_t^\theta=W_t.
\]

若 $f\in C_b^1(\mathbb R)$，有界导数与 $E|W_T|<\infty$ 允许交换求导，故

\[
\frac{d}{d\theta}E[f(S_T^\theta)]
=E[f'(\theta W_T)W_T].
\]

另一方面，在连续路径空间中，沿固定 dyadic 分割的平方增量和几乎处处收敛到
$\theta^2T$。对于不同的正数 $\theta_1,\theta_2$，这个极限分别定义不相交的全概率集合，
所以两份连续路径 law 互相奇异。不能把其中一份当作另一份的可微 likelihood-ratio 参考 law。

两件事同时成立：完整路径的同测度密度法可能不可用，同驱动的路径导数仍可用。
这里讨论的是连续路径 law；有限时点边缘分布仍可以有共同密度。
这不授予推理 actor 未来噪声，也不免除具体目标的可微与可积条件。
