# 持续金融反馈的贴现首达算子：Green 收缩、参数灵敏度与重置组合

本文件是纯数学证明与接口范围。没有执行新的金融求值、首达 oracle、求积、模拟或训练面板。数值实现与准入要求另见 [NUMERICAL_CONTRACT_ZH.md](NUMERICAL_CONTRACT_ZH.md)。

## 1. 对象、假设与单位

考虑 active 段的一维过程

\[
dX_t=\varepsilon g_\eta(X_t)\,dt+\sigma\,dW_t,\qquad 0<X_t<L,
\]

其中 \(\sigma>0,q>0,L>0\)，\(\eta\) 在整个样本路径 / 周期中固定。记 \(D=\sigma^2/2\)、\(k=\sqrt{q/D}\)，\(\tau_0,\tau_L\) 为两端首达时间，定义

\[
u_q^L(x)=\mathbb E_x[e^{-q\tau_0};\,\tau_0<\tau_L].
\]

这是持续依赖当前状态的漂移，区别于此前每个窗口内冻结常漂移的算子。但它只输出一个实数 q 下的贴现首达量，不是有限时间 CDF 或即时 spike current。

假设如下。

1. 每个 \(g_\eta\) 在 [0,L] 上有界、连续且 Lipschitz。可作 Lipschitz 延拓后构造强解，在首次到达端点时停止；延拓的外部取值不影响这个停止问题。
2. 在所讨论的参数邻域内，\(\|g_\eta\|_\infty\le M\)，并且 \(\eta\mapsto g_\eta\) 到 \(C([0,L])\) 的映射为 Fréchet \(C^1\)。方向 \(\zeta\) 的导数范数记为 \(M_1(\zeta)=\|D_\eta g_\eta[\zeta]\|_\infty\)。
3. 当前参数灵敏度结论固定 D、q、L、\(\varepsilon\)。若这些也随参数变化，需要额外对 Green 核 / 边界 / 源项求导，不能遗漏。
4. 只有第 8 节涉及半无限域；该节另要求同一个漂移在整个 [0,∞) 有全域有界、适定的延拓。

金融通道可以指定为 \(g_\eta=c_\eta-p_\eta\)。若已经证明 \(0\le c_\eta,p_\eta\le1\)，则 M=1。固定线性组合也可使用，但必须给出相应的全区间 M；不能仅检查若干状态点。通道正性、全局停止准入和参数正则性是接入前提，不由本 Green 定理自动证明。

q 是神经 / 物理时间的贴现率，不是金融实现中某个同名变量。g 可无量纲，\(\varepsilon\) 的单位为距离/时间，D 为距离²/时间，k 为距离⁻¹；下述收缩率因此无量纲。没有在此引入随机时钟或机械极限定理。

## 2. Green 表示及正号

零漂移解为

\[
u_0(x)=\frac{\sinh(k(L-x))}{\sinh(kL)},\qquad
v_0(x)=u_0'(x)=-\frac{k\cosh(k(L-x))}{\sinh(kL)}.
\]

令 \(R_q=(q-D\partial_{xx})^{-1}\) 为零 Dirichlet 边界的解算子，其核为

\[
G_q(x,y)=
\frac{\sinh(k\min(x,y))\sinh(k(L-\max(x,y)))}
     {Dk\sinh(kL)}.
\]

核在对角线连续，x 导数在 x=y 的跳跃为 \(-1/D\)；因而
\((q-D\partial_{xx})G_q(\cdot,y)=\delta_y\)，两端 G=0，且 G≥0。

贴现首达边值方程为

\[
Du''+\varepsilon g_\eta u'-qu=0,\qquad u(0)=1,\ u(L)=0.
\]

整理得到 \((q-D\partial_{xx})u=\varepsilon g_\eta u'\)，所以

\[
\boxed{u=u_0+\varepsilon R_q(g_\eta u').}
\]

右端是正号。作为符号核查，正的常漂移把粒子推离 0，而 \(u_0'<0\)，故一阶修正 \(\varepsilon R_q(g u_0')\) 为负，与该物理方向一致。

定义 \(K_q=\partial_xR_q\)。对有界源项 f，\(R_qf\in W^{2,\infty}\)，其一阶导数连续。因此对积分表示求导合法：

\[
v=v_0+\varepsilon K_q(g_\eta v),\qquad v=u'.
\]

给出这个 v 的解后再定义 \(u=u_0+\varepsilon R_q(g_\eta v)\)，其导数正是 v，边界值也自动正确；没有额外假设 v 的积分约束。

## 3. 两个精确算子范数

### 3.1 \(R_q\) 的范数

G 非负，所以 \(L^\infty\to L^\infty\) 范数由常函数 1 给出：

\[
(R_q1)(x)=\frac1q\left[
1-\frac{\cosh(k(x-L/2))}{\cosh(kL/2)}\right].
\]

最大值在 x=L/2，因此

\[
B_q:=\|R_q\|_{\infty\to\infty}
=\frac{1-\operatorname{sech}(kL/2)}q.
\]

### 3.2 \(\partial_xR_q\) 的范数与极值位置

当 y<x 时，

\[
\partial_xG=-\frac{\sinh(ky)\cosh(k(L-x))}
                  {D\sinh(kL)};
\]

当 y>x 时，

\[
\partial_xG=\frac{\cosh(kx)\sinh(k(L-y))}
                 {D\sinh(kL)}.
\]

分段积分绝对值，令 a=kx、b=k(L-x)，得到

\[
I(x):=\int_0^L|\partial_xG(x,y)|\,dy
=\frac{2\cosh(a)\cosh(b)-\cosh(a)-\cosh(b)}
       {Dk\sinh(kL)}.
\]

不能笼统认为 I 从边界到中心总是单调。取
\(s=kL/2,\ r=k(x-L/2),\ z=\cosh r,\ c=\cosh s\)，有 \(1\le z\le c\)，分子成为

\[
2[z^2-cz+c^2-1].
\]

这是 z 的凸二次式，最大值在 z=1 或 z=c。两端对应的分子分别为
\(2c(c-1)\) 与 \(2(c^2-1)\)；后者比前者大 \(2(c-1)>0\)。因此最大值在 x=0,L：

\[
\boxed{C_q:=\|K_q\|_{\infty\to\infty}
=\frac{\tanh(kL/2)}{Dk}.}
\]

上界由 \(|K_qf(x)|\le I(x)\|f\|_\infty\) 给出。取 f≡1，在 x=0 有
\((K_q1)(0)=C_q\)，证明这个范数是精确值。若仅取开区间的本质上确界，连续极限仍给出同一数值。

## 4. 导数空间收缩、积分级数与误差

令 \(A_\eta=\varepsilon K_q M_{g_\eta}\)，其中 \(M_g\) 表示乘以 g。定义

\[
\rho=|\varepsilon|MC_q.
\]

若 \(\rho<1\)，则 \(v\mapsto v_0+A_\eta v\) 在 \(L^\infty(0,L)\) 上收缩，有唯一解

\[
v=(I-A_\eta)^{-1}v_0
=\sum_{n=0}^\infty A_\eta^n v_0.
\]

记 \(V_0=\|v_0\|_\infty=k\coth(kL)\)，有
\(\|v\|_\infty\le V_0/(1-\rho)\)。于是

\[
u=u_0+\sum_{n=1}^\infty
\varepsilon R_qM_g A_\eta^{\,n-1}v_0.
\]

这是收敛的积分算子级数。每个阶次仍需对 g 与 Green 核求积；它不是任意反馈函数下无需计算的有限闭式。

取

\[
v_N=\sum_{n=0}^{N}A_\eta^n v_0,\qquad
u_N=u_0+\sum_{n=1}^{N}\varepsilon R_qM_g A_\eta^{n-1}v_0.
\]

空和定义 \(u_0\)，并且 \(u_N'=v_N\)。误差满足

\[
\|v-v_N\|_\infty\le
\frac{V_0\rho^{N+1}}{1-\rho},
\]

\[
\boxed{\|u-u_N\|_\infty\le
\frac{|\varepsilon|MB_qV_0\rho^N}{1-\rho}.}
\]

当 \(\varepsilon=0\) 时直接使用零漂移精确解，无需迭代。对所有 L，
\(C_q<1/\sqrt{Dq}\)；因此更强的条件
\(|\varepsilon|M<\sqrt{Dq}\) 可以统一保证各有限截断域的收缩。

\(\rho\ge1\) 只表示这条 Neumann 收缩保证未准入，不表示 SDE 或贴现边值问题不存在，也不能将它命名为已证明的神经相变。

### 正性从停止过程获得

积分解满足原二阶方程且有界。对
\(e^{-q(t\wedge\tau)}u(X_{t\wedge\tau})\)，其中
\(\tau=\tau_0\wedge\tau_L\)，应用 Itô 公式；漂移项因边值方程消失。有限 t 上随机积分可积，随后让 t→∞，未停止部分由
\(e^{-qt}\|u\|_\infty\) 控制趋于零，得到

\[
u(x)=\mathbb E_x[e^{-q\tau_0};\tau_0<\tau_L].
\]

因此 \(0\le u\le1\)，内部状态实际上 \(0<u<1\)。这属于精确极限解 / SDE 的性质，**不能推断每个截断 \(u_N\) 或每个求积近似都位于 [0,1]**。数值结果必须带误差包含，再与已证明范围相交；交集为空应拒绝，不能无证据地裁剪点值冒充正确概率。

## 5. 金融参数场的灵敏度

对方向 \(\zeta\)，记 \(g_1=D_\eta g_\eta[\zeta]\)、\(w=D_\eta v[\zeta]\)。统一收缩及 g 的 Fréchet \(C^1\) 性允许对逆算子求导：

\[
w=A_\eta w+\varepsilon K_q(g_1v),
\quad
w=(I-A_\eta)^{-1}\varepsilon K_q(g_1v),
\]

\[
D_\eta u[\zeta]=\varepsilon R_q(g_1v+g_\eta w).
\]

所以

\[
\|w\|_\infty\le
\frac{|\varepsilon|C_q M_1(\zeta)V_0}{(1-\rho)^2},
\qquad
\|D_\eta u[\zeta]\|_\infty\le
\frac{|\varepsilon|B_q M_1(\zeta)V_0}{(1-\rho)^2}.
\]

逐项微分的级数也收敛。因为 \(D A^n\) 是 n 个乘积项之和，对上述 N 阶截断：

\[
\|D_\eta v-D_\eta v_N\|_\infty
\le |\varepsilon|C_qM_1V_0\,
\frac{\rho^N[(N+1)-N\rho]}{(1-\rho)^2},
\]

\[
\|D_\eta u-D_\eta u_N\|_\infty
\le |\varepsilon|B_qM_1V_0\,
\frac{\rho^N[(N+1)-N\rho]}{(1-\rho)^2}.
\]

这些是固定 x 坐标的导数。若原物理资产 V 固定而
\(x_0(\eta)=\log(V/b(\eta))\)，必须另加

\[
D_\eta[u_\eta(x_0(\eta))]
=(D_\eta u_\eta)(x_0)+v_\eta(x_0)D_\eta x_0,
\quad D_\eta x_0=-D_\eta b/b.
\]

不能把固定 log-distance 导数当成固定物理资产导数。若重置点 a 或 h 也依赖参数，同样需要链式法则。若允许 \(\varepsilon\) 变化，源项中的
\(\varepsilon g_1\) 应改为 \(D_\eta(\varepsilon g)\)；当前公式没有包括改变 D、q、L 的效应。

如果某个参数方向使整个驱动场 g 及初始 / 重置坐标都不变，那么这个新算子沿该方向的导数仍为零。Green 结构不会消除原通道已有的观察等价。

## 6. 求积与通道近似误差不能省略

以上级数尾界假定每次积分和 g 的值是精确的。实现中需额外计入两类误差。

首先，若 \(\widetilde g\) 满足
\(\|g-\widetilde g\|_\infty\le\delta_g\)，且两者收缩率分别不超过
\(\rho,\widetilde\rho<1\)，则同样的扰动恒等式给出

\[
\|u^g-u^{\widetilde g}\|_\infty
\le\frac{|\varepsilon|B_qV_0\delta_g}
{(1-\rho)(1-\widetilde\rho)}.
\]

这是全区间误差假设，不能用有限若干点的 R11/HIA 经验差替代。

其次，对一个数值函数 \(\widetilde v\)，若能够在整个 [0,L] 验证

\[
\|\,\widetilde v-v_0-\varepsilon K_q(g\widetilde v)\,\|_\infty\le r,
\]

则由收缩得到
\(\|\widetilde v-v\|_\infty\le r/(1-\rho)\)。若最终
\(\widetilde u\) 对 \(u_0+\varepsilon R_q(g\widetilde v)\) 的计算误差不超过 e，则

\[
\|\widetilde u-u\|_\infty
\le e+\frac{|\varepsilon|MB_q}{1-\rho}\,r.
\]

若残差使用的是近似通道，应再加上一条通道扰动界。只有有限 collocation 点残差小不能推出这个上确界条件。分片多项式 / Taylor 模型、导数余项和区间求积都必须作为真实成本记录。

## 7. 重置事件测度的 Laplace 算子

在无限域使用 \(U_q(x)=\mathbb E_x[e^{-q\tau_0};\tau_0<\infty]\)。每次命中 0 后，先冻结物理时间 h>0，再从固定 a>0 开始同一个 active SDE；初始状态为 active 的 x0>0，初次命中前没有额外等待。g、参数和 \(\sigma\) 不随周期编号或绝对时间改变。

设 \(S_n\) 为第 n 次事件时间，允许 \(S_n=\infty\)。强 Markov 性与确定性重置使

\[
\mathbb E[e^{-qS_n}]
=U_q(x_0)\,[e^{-qh}U_q(a)]^{n-1}.
\]

这不需要常漂移，也不要求第 n 次命中等价于距离 nx0 的单次首达。后一个特殊恒等式在一般状态反馈 g 下不能沿用。

对事件计数测度
\(H(dt)=\mathbb E[\sum_{n\ge1}\delta_{S_n}(dt)]\)，Tonelli 与几何级数给出

\[
\boxed{\widehat H(q)=
\int_0^\infty e^{-qt}H(dt)
=\frac{U_q(x_0)}{1-e^{-qh}U_q(a)}.}
\]

令 \(r=e^{-qh}\)、\(d=1-r\)。由于 \(0\le U_q\le1\)，分母至少为

\[
1-rU_q(a)\ge d>0.
\]

故算子有限且 \(\widehat H(q)\le1/d\)。当 h→0 时这个统一界变差，不能将固定 h>0 的误差常数无条件延伸到 h=0。

有限域同一公式可用 \(u_q^L\) 代替 Uq，但它对应的是：任一 active 周期先命中 L 就永久终止的被杀事件过程。L 不是被偷偷添加的第二个 spike/reset 规则。

若 \(A=U_q(x_0)\)、\(B=U_q(a)\)、\(Z=1-rB\)，参数链式法则是

\[
D_\eta\widehat H=\frac{D_\eta A}{Z}
+\frac{A[(D_\eta r)B+rD_\eta B]}{Z^2},
\]

其中
\(D_\eta A=(D_\eta U)(x_0)+U'(x_0)D_\eta x_0\)，
\(D_\eta B=(D_\eta U)(a)+U'(a)D_\eta a\)；
q 固定时 \(D_\eta r=-qrD_\eta h\)。
第 5 节已证明有限域的这些导数；无限域导数及其截断误差需要另行控制，不能只凭下一节的值误差界宣布同精度导数。

若两个合法概率对 \((A,B),(\widetilde A,\widetilde B)\in[0,1]^2\) 满足差值界 \(\delta_0,\delta_a\)，则

\[
\left|\frac A{1-rB}-\frac{\widetilde A}{1-r\widetilde B}\right|
\le\frac{\delta_0}{d}+\frac{r\delta_a}{d^2}.
\]

当两点误差都不超过 \(\delta\)，右侧合并为 \(\delta/d^2\)。浮点 r 本身也需要误差控制，或直接对整个商做区间计算。

这里的 \(\widehat H\) 是事件测度的 Laplace 变换。若 \(m(t)=\mathbb E N_t\)，则
\(\int_0^\infty e^{-qt}m(t)\,dt=\widehat H(q)/q\)；若事件测度有密度 j，则其 Laplace 变换为 \(\widehat H(q)\)。这没有给出任意有限 t 的 m(t)、CDF 或 j(t)。

## 8. 半无限域的上截断误差

现在另假设同一漂移
\(b_\eta(x)=\varepsilon g_\eta(x)\) 在整个 [0,∞) 有界且 Lipschitz，从而 active 强解非爆炸且适定，并且

\[
b_\eta(x)\ge m_{\min}:=-|\varepsilon|M\quad\text{对所有 }x\ge0.
\]

也可以使用另一个已经证明的更紧全域下界。这里只知道 [0,L] 上的 g 值并不自动满足该前提；若使用有界延拓，必须公开说明这是哪个延拓或对所有满足界的延拓取统一结论。

由强 Markov 性，对 \(0<x<L\)：

\[
U_q(x)-u_q^L(x)
=\mathbb E_x[e^{-q\tau_L};\,\tau_L<\tau_0]\,U_q(L)\ge0.
\]

把同一个 Brownian 路径驱动的过程与常漂移 \(m_{\min}\) 比较：
从相同起点 L 出发，在未停止版本中

\[
X_t-\bigl(L+m_{\min}t+\sigma W_t\bigr)
=\int_0^t[b_\eta(X_s)-m_{\min}]\,ds\ge0.
\]

可把 drift 以保持该下界的方式延拓到负轴用于比较；0 以前的首达不受该延拓影响。因此常漂移过程先到达 0，贴现首达量给出

\[
U_q(L)\le
\exp\left[-\frac{L(m_{\min}
+\sqrt{m_{\min}^2+2\sigma^2q})}{\sigma^2}\right]
=:\delta_L.
\]

所以

\[
\boxed{0\le U_q(x)-u_q^L(x)\le\delta_L
\quad(0<x<L).}
\]

这个比较不依赖有限域 Neumann 收缩条件；它依赖全域漂移下界、适定性和相同常数扩散。对 x0,a<L 的重置算子，进一步有

\[
0\le\widehat H_\infty(q)-\widehat H_L(q)
\le\frac{\delta_L}{(1-e^{-qh})^2}.
\]

该式控制值，不自动控制 \(\eta\) 导数、q 导数或反 Laplace 变换误差。

## 9. 已闭合的数学接口与未闭合部分

已给出的接口包括：状态依赖的一维漂移、准确 Green 核、精确导数算子范数、可检验的收缩条件、收敛积分级数及尾界、固定坐标参数灵敏度、重置事件测度的 Laplace 组合，以及在全域假设下的上截断值误差。

尚未在此实现或验证：金融通道全区间数值误差、连续函数残差上确界、验证求积器、无限域参数导数误差、实 / 复 q 的完整反演误差、有限时间 CDF/current，以及多神经元即时耦合后的联合状态问题。若 drift 还依赖其他神经元的随机当前状态或显式时间，不能把它当作同一个一维时间齐次 g(X) 直接套本几何级数。

精确路径仍有离散首达与重置。平滑的是贴现期望算子及其在声明条件下的参数映射，不是把路径事件从数学模型中删除。解析 Green 结构可以为 HIA 提供核与求积的实现对象，但并不免除求积成本、数值准入或训练目标本身的可达性检查。
