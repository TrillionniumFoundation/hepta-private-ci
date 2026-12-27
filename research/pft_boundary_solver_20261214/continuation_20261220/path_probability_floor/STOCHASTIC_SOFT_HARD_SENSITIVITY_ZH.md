# 软硬随机边界的代价敏感性与两个一致有界判别

这是 STOCHASTIC_ENDPOINT_REACHABILITY_ZH.md 与其独立审阅的解析补充。仍只考虑确定初末点、确定加性噪声的标量线性控制，不把结论外推为 Transformer 参数识别。新增模型运行和数值实验为 0。

## 1. 定义与显式量

沿用
\(dX_t=u_tdt+\sigma(t)dW_t\)、\(X_0=x\)、确定目标 y、T>0、
\(\sigma\in L^2(0,T)\)，控制逐步可测且有限二次运行能量。
W 是相对于所选过滤的 Brownian motion。记 \(\Delta=x-y\)、\(r=T-s\)、
\(a_\beta=1+\beta T\)，\(\beta\ge0\)。

软终端最优控制是

\[
u_t^\beta
=-\frac{\beta\Delta}{a_\beta}
-\int_0^t\frac{\beta\sigma(s)}
{1+\beta(T-s)}dW_s.
\]

分别定义最优运行能量、终端均方误差和终端伴随二阶矩：

\[
E_\beta=\frac12\mathbb E\int_0^T(u_t^\beta)^2dt,\quad
M_\beta=\mathbb E(X_T^\beta-y)^2,\quad
A_\beta=\mathbb E(Y_T^\beta)^2.
\]

由显式解、Itô 等距和 Tonelli，有

\[
M_\beta=
\frac{\Delta^2}{a_\beta^2}
+\int_0^T\frac{\sigma(s)^2}{[1+\beta(T-s)]^2}ds,
\tag{1}
\]

\[
A_\beta=\beta^2M_\beta
=
\frac{\beta^2\Delta^2}{a_\beta^2}
+\int_0^T\frac{\beta^2\sigma(s)^2}
{[1+\beta(T-s)]^2}ds,
\tag{2}
\]

\[
E_\beta=
\frac{\beta^2T\Delta^2}{2a_\beta^2}
+\frac12\int_0^T
\frac{\beta^2(T-s)\sigma(s)^2}
{[1+\beta(T-s)]^2}ds.
\tag{3}
\]

最优总成本是 \(J_\beta^*=E_\beta+\beta M_\beta/2\)，不是单独的
\(E_\beta\)。

## 2. 代价敏感性：误差是惩罚系数的导数

由最优值显式式逐项求导，

\[
\frac{dJ_\beta^*}{d\beta}=\frac12M_\beta,
\]

\[
\frac{d^2J_\beta^*}{d\beta^2}
=
-\frac{T\Delta^2}{a_\beta^3}
-\int_0^T
\frac{(T-s)\sigma(s)^2}
{[1+\beta(T-s)]^3}ds
\le0.
\tag{4}
\]

积分求导合法：一阶导数的积分核被 \(\sigma^2\) 控制，二阶导数被
\(2T\sigma^2\) 控制。于是总成本随 β 单调不减且凹，终端 MSE 单调不增。

进一步，由 \(E_\beta=J_\beta^*-\beta(J_\beta^*)'\)，

\[
E_\beta'=-\beta(J_\beta^*)''\ge0.
\tag{5}
\]

所以增加终端惩罚时，运行能量单调增加、终端误差单调减少；这两者的变化应分别报告。

## 3. 两个不同的一致有界门槛

记

\[
I_1=\int_0^T\frac{\sigma(s)^2}{T-s}ds,\qquad
I_2=\int_0^T\frac{\sigma(s)^2}{(T-s)^2}ds.
\]

对 s<T，\(\beta/[1+\beta(T-s)]\) 随 β 增加。由 (2)、(3) 和单调收敛，

\[
E_\beta\uparrow \frac{\Delta^2}{2T}+\frac{I_1}{2},
\qquad
A_\beta\uparrow \frac{\Delta^2}{T^2}+I_2,
\tag{6}
\]

允许右侧为正无穷。因此有精确等价关系

\[
\sup_{\beta\ge0}E_\beta<\infty
\iff I_1<\infty,
\qquad
\sup_{\beta\ge0}A_\beta<\infty
\iff I_2<\infty.
\tag{7}
\]

第一条控制有限能量硬终点是否可达，第二条控制终端伴随是否具有标准平方可积极限。有限个 β 实验本身不能证明这里对所有 β 的一致有界性。

另一方面，只要 \(\sigma\in L^2\)，(1) 的支配收敛就给出
\(M_\beta\to0\)，无论 I1 是否有限。小终端误差本身没有给出 (7) 的任何一个门槛。

## 4. 硬软成本差的精确分解

当 I1 有限时，硬终点最优控制 \(u^*\) 存在，最小成本
\(J_\infty^*=\Delta^2/(2T)+I_1/2\)。直接通分得到

\[
J_\infty^*-J_\beta^*
=
\frac{\Delta^2}{2T(1+\beta T)}
+\frac12\int_0^T
\frac{\sigma(s)^2}
{(T-s)[1+\beta(T-s)]}ds.
\tag{8}
\]

与控制强收敛的精确式结合，可进一步写成

\[
\boxed{
2(J_\infty^*-J_\beta^*)
=
\mathbb E\int_0^T|u_t^\beta-u_t^*|^2dt
+\beta M_\beta.
}
\tag{9}
\]

两项都非负。因而在 I1 有限的前提下，
运行能量空间中的控制误差与终端惩罚值都趋于零。

(9) 也可直接逐项验证：
确定性项使用
\(1/[Ta_\beta^2]+\beta/a_\beta^2=1/[Ta_\beta]\)；
噪声项使用
\(1/[r(1+\beta r)^2]+\beta/(1+\beta r)^2
=1/[r(1+\beta r)]\)。

同一 Brownian 驱动下，状态之差等于控制之差的时间积分，因此还有

\[
\mathbb E\sup_{t\le T}|X_t^\beta-X_t^*|^2
\le T\,\mathbb E\int_0^T|u_t^\beta-u_t^*|^2dt\to0.
\tag{10}
\]

## 5. 有限能量、控制强收敛与终端伴随发散可以同时发生

取 \(\sigma(s)=\sigma_0\sqrt{T-s}\)、\(\sigma_0\ne0\)。这时

\[
I_1=\sigma_0^2T<\infty,\qquad I_2=\infty,
\qquad
J_\infty^*=\frac{\Delta^2}{2T}+\frac{\sigma_0^2T}{2}.
\]

控制误差恰好为

\[
\mathbb E\int_0^T|u_t^\beta-u_t^*|^2dt
=
\frac{\Delta^2}{T(1+\beta T)^2}
+\frac{\sigma_0^2T}{1+\beta T}
\to0.
\tag{11}
\]

但终端伴随二阶矩为

\[
A_\beta
=
\frac{\beta^2\Delta^2}{(1+\beta T)^2}
+\sigma_0^2
\left[
\log(1+\beta T)-\frac{\beta T}{1+\beta T}
\right]
\longrightarrow\infty.
\tag{12}
\]

同时终端惩罚 \(\beta M_\beta/2=A_\beta/(2\beta)\to0\)。
因此，控制与状态良好收敛、终端损失贡献消失，并不意味着终端伴随梯度保持有界。这里的发散来自已明确的随机控制模型，不是对某个实际 Transformer 数值实现的实测结论。

## 6. 更弱的“噪声趋零且终端惩罚趋零”也不足以保证硬终点可达

一个不依赖常噪声的反例是 T=1、x=y，令

\[
\sigma(t)^2=\frac1{\log(e/(1-t))}\quad(0\le t<1),
\qquad \sigma(1)=0.
\]

σ 有界、平方可积，且真的随 t↑1 趋于零。然而

\[
I_1=\int_0^1\frac{dr}{r\log(e/r)}
=\int_1^\infty\frac{dv}{v}
=\infty.
\]

所以有限能量硬终点仍不可达，且 \(E_\beta\to\infty\)。

对终端惩罚，令 z=βr 可得

\[
\beta M_\beta
=
\int_0^\beta
\frac{dz}{\log(e\beta/z)(1+z)^2}
\longrightarrow0.
\tag{13}
\]

证明：把积分核在 z>β 处延为零。β≥1 时它被
\((1+z)^{-2}\) 控制；对每个固定 z>0，其分母对数趋于无穷，因此支配收敛适用。

这个反例说明：即便噪声连续衰减至零、终端 MSE 趋零、终端惩罚本身也趋零，运行能量仍可能无界。要升级为有限能量的硬边界结论，必须核验 I1；要再升级为标准平方可积终端伴随，则须核验 I2。

## 7. 对边界反推论证的限制

以上结果区分了目标误差、终端惩罚、运行能量和终端伴随四种量。它们不能相互替代。这里的线性动力学、噪声日程和严格凸运行目标已经固定；(1)–(13) 没有证明只凭一个模型的输入与输出就能唯一识别全部原权重，也没有提供去中心化通信或实际加速的实测证据。
