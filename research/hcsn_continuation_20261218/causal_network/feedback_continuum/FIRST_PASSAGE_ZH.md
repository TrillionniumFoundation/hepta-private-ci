# 有界速度边界的首达积分方程与局部扰动界

日期：2026-12-18（America/New_York）。状态：独立审阅前推导稿。
本文件没有运行数值面板，没有改变已有冻结离散映射。它为相邻的反馈理论
固定下边界符号、显式统一常数和最近一段速度变化的扰动界；不声称首创
首达 Volterra 方法。边界为确定性群体律，不与单条 Brownian 轨迹共同变化。

## 1. 设定与绝对连续性

令 `X(t)=x+σW(t)`，`x>0, σ>0`，`β(0)=0`，
`β(t)=∫_0^t v(s)ds`，其中 `v∈L∞[0,T]`、`|v|≤M`。
边界为 Lipschitz 连续，允许速度跳变。定义

\[
 \tau=\inf\{t>0:X(t)\leq\beta(t)\},\qquad
 q_\sigma(t,z)=\frac{e^{-z^2/(2\sigma^2t)}}{\sigma\sqrt{2\pi t}},
 \quad c_\sigma=(\sigma\sqrt{2\pi})^{-1}.
\]

相对距离 `X−β` 有有界确定性漂移 `−v`。有限时域上 Girsanov 密度满足
Novikov 条件，两条路径律相互绝对连续。将路径律通过“触及零的时刻”
推出，有限时刻的首达测度相对于恒定边界 Brownian 首达测度绝对连续。
因此存在 `f∈L¹(0,T)`；这里尚不预设 f 连续。超过 T 或永不首达的
剩余概率不影响有限时刻密度。

对 `z≤β(t)`，连续路径到达 z 必须已经触及边界。强 Markov 性给出

\[
 \Phi\!\left(\frac{z-x}{\sigma\sqrt t}\right)
 =\int_0^t f(s)\Phi\!\left(
       \frac{z-\beta(s)}{\sigma\sqrt{t-s}}\right)ds.                 \tag{1}
\]

对 z 微分并令 z 从下方趋近 `β(t)`，得 Fortet 密度恒等式

\[
 q_\sigma(t,x-\beta(t))
 =\int_0^t f(s)q_\sigma(t-s,\beta(t)-\beta(s))ds.                  \tag{2}
\]

首先按几乎处处 t 理解。微分与极限由 `cσ f(s)(t−s)^(-1/2)` 控制；
其在时间三角域上的积分有限，所以 Fubini 给出所需的几乎处处可积性，
没有提前使用尚未证明的 `sup f<∞`。

## 2. 消去瞬时速度的第二类方程

在 (1) 取 `z=β(t)`，对 t 作弱微分。积分对角迹为 `Φ(0)=1/2`，
其余导数由弱奇性 `(t−s)^(-1/2)` 控制。`β'=v` 几乎处处存在，故

\[
 \begin{aligned}
 f(t)={}&\left[2\beta'(t)+\frac{x-\beta(t)}t\right]
                 q_\sigma(t,x-\beta(t))\\
 &-\int_0^t f(s)\left[2\beta'(t)
              -\frac{\beta(t)-\beta(s)}{t-s}\right]
                 q_\sigma(t-s,\beta(t)-\beta(s))ds.
 \end{aligned}                                                   \tag{3}
\]

用 (2) 消去两项 `2β'(t)`，得到

\[
 \boxed{f_x^\beta(t)=g_x^\beta(t)+\int_0^t K_\beta(t,s)f_x^\beta(s)ds},
                                                                    \tag{4}
\]
\[
 g_x^\beta(t)=\frac{x-\beta(t)}t q_\sigma(t,x-\beta(t)),\qquad
 K_\beta(t,s)=\frac{\beta(t)-\beta(s)}{t-s}
              q_\sigma(t-s,\beta(t)-\beta(s)).                    \tag{5}
\]

积分号前是正号。g、K 可以为负，其和才是非负首达密度。`β=0` 时
`K=0, f=xqσ(t,x)/t`。`β(t)=vt` 时，`g=(x/t−v)qσ(t,x−vt)`、
`K=vqσ(t−s,v(t−s))`；再用 (2) 得 `f=xqσ(t,x−vt)/t`，与线性边界
反高斯密度一致。

### 连续解与唯一性

`|K(t,s)|≤Mcσ(t−s)^(-1/2)`。在 C 和 L¹ 上，Volterra 算子的 n 次幂满足

\[
 \|K^n\|\leq
 \frac{(Mc_\sigma\sqrt\pi)^nT^{n/2}}{\Gamma(n/2+1)}.               \tag{6}
\]

任意有限 T 上 Neumann 级数都收敛，不要求整段 `\|K\|<1`。
正初始间距使 `g(0)=0` 连续。核在对角线外连续；截去宽 ε 的对角条带后
用普通连续性，条带贡献由 `2Mcσ√ε` 控制，所以 K 把连续函数映为连续函数。
(4) 在 C 中有唯一解，L¹ 唯一性把它与实际首达密度识别起来。取这个
连续版本，`f≥0, ∫f≤1, f(0)=0`。

## 3. 对所有有界速度边界统一的常数

定义

\[
 A=\frac{x^2}{2\sigma^2},\qquad
 H_p(A)=\left(\frac{p}{eA}\right)^p
       =\sup_{t>0}t^{-p}e^{-A/t}.
\]

由 `|β(t)|≤Mt`，指数项满足
`exp(−(x−β)²/(2σ²t))≤exp(Mx/σ²)exp(−A/t)`。因此可取

\[
 G_x=e^{Mx/\sigma^2}c_\sigma
          [xH_{3/2}(A)+MH_{1/2}(A)],                              \tag{7}
\]
\[
 F_x=G_x E_{1/2}\!\left(\frac{M\sqrt T}{\sigma\sqrt2}\right),
 \quad E_{1/2}(z)=\sum_{n\geq0}\frac{z^n}{\Gamma(n/2+1)}
                =e^{z^2}\operatorname{erfc}(-z),                 \tag{8}
\]

使 `\|g\|∞≤G_x, \|f\|∞≤F_x`。这些有限常数可能很松，不是已测网络
条件数、实际迭代数或部署时限。

对 `d=x−β(t)` 的导数，可取

\[
 C_x=e^{Mx/\sigma^2}c_\sigma\left[
 (1+2Mx/\sigma^2)H_{3/2}(A)
 +\frac{x^2}{\sigma^2}H_{5/2}(A)
 +\frac{M^2}{\sigma^2}H_{1/2}(A)\right]                           \tag{9}
\]

作为 `|∂_d[dqσ(t,d)/t]|` 的上界。核的距离导数则满足

\[
 \left|\partial_d\left[\frac d u q_\sigma(u,d)\right]\right|
 \leq c_\sigma u^{-3/2},                                        \tag{10}
\]

因为 `sup_z |(1−z²)e^(−z²/2)|≤1`。

## 4. 只改变最近 δ 时间段的速度

两条速度在 `t≤t0` 相同，在 `[t0,t0+δ]` 的差不超过 D；各自均不超过 M。
允许 cohort 在任意 u 出生，初始距离仍为固定 x，其相对边界取
`β(t)−β(u)`。任意长度 a 的区间内，边界增量差至多 `min(a,δ)D`，所以

\[
 |\Delta g|\leq C_x\delta D,\quad
 |\Delta K(t,s)|\leq c_\sigma\min(t-s,\delta)(t-s)^{-3/2}D.
\]

用 `f1−f2=Δg+K1(f1−f2)+(K1−K2)f2`，注意密度差 e 在 t0 之前为零：

\[
 \|e\|_\infty\leq C_x\delta D+2Mc_\sigma\sqrt\delta\|e\|_\infty
       +4c_\sigma F_x\sqrt\delta D.                             \tag{11}
\]

这里 `∫_0^T min(a,δ)a^(-3/2)da≤4√δ`。旧历史的变化没有被错误地乘上
一个与 δ 无关的系数。当 `2Mcσ√δ<1`，

\[
 \boxed{\|f_1-f_2\|_\infty\leq L_x(\delta)D,\quad
 L_x(\delta)=\frac{C_x\delta+4c_\sigma F_x\sqrt\delta}
                   {1-2Mc_\sigma\sqrt\delta}\longrightarrow0.}  \tag{12}
\]

常数对全部出生时刻统一。若出生在 t0 之后，只需缩短积分区间，界仍成立。

## 5. 对速度函数的 Fréchet 可微性

在有界 L∞ 速度邻域内，`v↦β` 是有界线性积分映射。g 的二阶距离导数
由有限个 `t^(-p)e^(-A/t)` 控制，因固定 x>0 而有界。所以 g 的 Taylor
余项在 C 范数下为 `O(\|δv\|∞²)`。

对 K 的二阶距离导数，存在有限常数 Dσ 使
`|∂_d²K(u,d)|≤Dσu^(-2)`。乘以 `|δd|²≤u²\|δv\|∞²` 后，
积分算子 Taylor 余项不超过 `DσT\|δv\|∞²/2`；一阶变化的核由
`cσu^(-1/2)\|δv\|∞` 控制。这同时给出 Fréchet 余项和导数局部连续性。
结合 (6) 的一致 resolvent，

\[
 Df[v](w)=(I-K_v)^{-1}
       \{Dg[v](w)+DK[v](w)f[v]\}.                               \tag{13}
\]

上述估计在紧三角域 `0≤u≤t≤T` 对全部 cohort 出生时刻统一，其对角值为零。
后续固定正不应期 renewal 可直接使用这个族。这里固定 x、σ，没有由此
宣称离散整数 delay 的梯度存在。

## 文献位置与核对范围

Gür、Pötzelberger 的正式论文
[On the empirical estimator of the boundary in inverse first-exit problems](https://doi.org/10.1007/s00180-020-00989-x)
引言式 (2)–(4) 给出上边界版本的 Fortet CDF/密度关系。本轮实际读取了
出版社全文相应部分，经符号翻转写成本仓下边界版本。
Peskir 的
[On integral equations arising in the first-passage problem for Brownian motion](https://doi.org/10.1216/jiea/1181074930)
是相关原始文献；本轮只取得出版元数据及作者摘要页，未把其未取得的正文
当作逐式核对。本文 (3)–(13) 给出独立推导，不把来源的统计逆边界结果
当作网络训练定理。
