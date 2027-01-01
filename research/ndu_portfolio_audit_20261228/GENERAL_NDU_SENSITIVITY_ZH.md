# 一般标量 NDU 的固定反馈参数敏感度

日期：2026-12-28（America/New_York）。本轮仓库审计起点：dcf21de7635ae7f295f87748bee040bc49f62bd5。

本文给出一个可独立审阅的数学出口：在固定参考概率空间、固定有限终点与光滑反馈下，先解生成状态和标量递归效用，再用前向切向过程与标量伴随表示效用对模型参数的导数。它适用于下文明确的 Lipschitz BSDE 类，并不要求效用具有固定 entropic 形式。

在固定原始输入 law 下，核心导数由给定初始信息的条件期望表示为

\[
D_hU_0
=\mathbb E\!\left[
 \Lambda_T\bigl(\partial_\theta G\,h+G_sX_T\bigr)
 +\int_0^T\Lambda_t
     \bigl(\partial_\theta f\,h+f_sX_t\bigr)\,dt
 \,\middle|\,\mathcal F_0\right].
\tag{1}
\]

这里 \(X=D_hS\)，所有偏导在当前参数及当前解上求值，\(\Lambda\) 在第 5 节定义。式 (1) 是固定反馈族的参数敏感度，不是最优策略已经求得的证明。一般 NDU 在原始输入之间如何聚合，需要第 7 节的独立定义。

## 1. 与仓内规范的对应

[NDU_FBSDE_SPEC.md](../../docs/learning/NDU_FBSDE_SPEC.md) 区分前向偏好状态、递归效用、两个 martingale driver、不可变任务目标以及实际终端结果；其“Utility-to-parameter learning contract”要求为参数导数另给可微模型、伴随或 likelihood-ratio 依据。
[RECURSIVE_UTILITY.md](../../codex-rs/hepta-ndu/RECURSIVE_UTILITY.md) 描述的已实现基线则是有界、定长、固定点数的确定性反向递推。本文补足连续标量候选的一项数学依据，没有把该确定性实现重新标成通用 BSDE 求解器。

状态 \(S\) 可以同时包含生成 latent、cell 记忆、偏好 \(P\)、预算和持久条件。偏好坐标与生成坐标仍有各自语义。任务目标 \(J\)、合法性和评分单位由外部固定；它们不是通过“提高自身效用预测”任意改写的参数。

本文仅考虑已在同一标准 Brownian 坐标中写出的系统。若仓内两组 driver 来自相关噪声，须先声明其联合表示、协方差和 \(Z\) 的坐标变换；不能把一般 martingale 增量当成协方差为 \(dt\,I\) 的 Brownian 增量。若选定 filtration 还需要正交 martingale，本文不提供省略该项的许可。

## 2. 固定原始输入、参考噪声和可微反馈

设原始输入 \(R\) 取值于标准 Borel 空间且 \(R\sim\mu\)，其中包含当前允许观测的内容与 mask；\(\mu\) 是不随待求导参数变化的概率 law。取与 \(R\) 独立的 \(m\) 维标准 Brownian motion \(W\)，在固定乘积概率空间上使用

\[
\mathcal F_t
=\sigma(R)\vee\sigma(W_s:0\le s\le t)
\quad\text{的通常增广},\qquad 0\le t\le T.
\]

\(T<\infty\) 为固定确定时刻。Brownian martingale representation 在给定 \(\mathcal F_0=\sigma(R)\) 后成立。所有参数版本使用同一参考空间及同一 \(W\)；生成状态的分布仍会随参数改变，这种改变由状态映射的导数处理。

对 \(\theta\in\Theta\subset\mathbb R^p\)，考虑

\[
\begin{aligned}
dS_t^\theta
 &=b^\theta(t,S_t^\theta)\,dt
   +\sigma^\theta(t,S_t^\theta)\,dW_t,
 & S_0^\theta&=s_0^\theta(R),\\
dU_t^\theta
 &=-f^\theta(t,S_t^\theta,U_t^\theta,Z_t^\theta)\,dt
   +(Z_t^\theta)^\top dW_t,
 & U_T^\theta&=G^\theta(S_T^\theta).
\end{aligned}
\tag{2}
\]

\(S\in\mathbb R^n\)、\(U\in\mathbb R\)、\(Z\in\mathbb R^m\)。系数也可依赖 \(R\) 或适应的外部量，省略这些固定参数。随机终端函数须可测且满足下文条件；未纳入该 filtration 的额外未来噪声不能被略去。

这是三角结构：前向 \(b,\sigma\) 不依赖待解的 \(U,Z\)。若控制器直接以 BSDE 的 \(U,Z\) 为输入，系统可能变成全耦合 FBSDE，须另证适定性和线性化的可解性。

### 2.1 固定反馈不等于冻结动作轨迹

规定一族可微反馈 \(a_t=\pi_\theta(t,S_t^\theta)\)。例如闭环漂移为
\[
b^\theta(t,s)=b_{\rm phys}(t,s,\pi_\theta(t,s);\theta).
\]
对状态与参数分别求偏导时，
\[
\begin{aligned}
b_s^\theta&=(b_{\rm phys})_s+(b_{\rm phys})_a\,(\pi_\theta)_s,\\
\partial_\theta b^\theta
 &=(b_{\rm phys})_\theta+(b_{\rm phys})_a\,\partial_\theta\pi_\theta.
\end{aligned}
\tag{3}
\]
\(\sigma,f\) 按相同规则组合。实际动作变化为
\(D_ha_t=\partial_\theta\pi_\theta\,h+(\pi_\theta)_sX_t\)。
即使冻结策略权重，使某一参数块上的 \(\partial_\theta\pi_\theta=0\)，由状态改变引起的 \((\pi_\theta)_sX_t\) 仍须保留。重放固定动作并把它当成闭环总导数，会漏掉这部分。

本节不含在线 argmax、离散采样、硬切换或最优值算子的求导。被求导的是一个已给定的反馈族；参数在单次轨迹内保持不变。

### 2.2 Encoder 初值与持久条件

若
\[
c_\theta=E_\theta(R),\qquad
s_0^\theta=I_\theta(c_\theta,J,B_0,\mathrm{mask}),
\]
则
\[
X_0=D_hs_0^\theta
=\partial_\theta I_\theta\,h+
  (I_\theta)_c\,\partial_\theta E_\theta(R)\,h.
\tag{4}
\]

若 \(c_\theta\) 还持续进入 rates、策略或 decoder，可把它纳入状态并令 \(dc_t=0\)，其切向坐标保持 \(D_hc_\theta\)。也可在各系数中显式保留条件输入的链式项，两种表示须一致。固定的是原始输入 \(\mu\)，不是随 encoder 改变的编码后分布。

如果还有在 \(t=0\) 已揭示的随机 seed，它属于 \(\mathcal F_0\)。式 (1) 此时先条件于该 seed；在 seed 尚未揭示之前如何评价，需要另行声明聚合规则，不能通过去掉条件符号自动决定。

## 3. 一组足够且可检查的条件

以下条件取强，以完整控制参数差商、\(Z\) 项和伴随乘积的可积性；它们不是最弱条件，也不是所有一般 NDU 的统一定理。

固定考察点 \(\theta_0\)，取其闭包位于 \(\Theta\) 内的有界开球 \(B\)。所有常数对 \(\theta\in B\) 一致，微分断言在参数保持同一合法 profile 的邻域内成立。

1. **信息与可测性。** 使用第 2 节固定 filtration 和参考测度；\(b,\sigma,f\) 及其偏导对时间和外部随机性 progressively measurable，终端 \(G\) 及其偏导为 \(\mathcal F_T\) 可测。终点、原始输入 law、可行语义和噪声维数不随参数切换。
2. **连续可微性。** 对几乎处处的时间和样本，\(b,\sigma\) 对 \((\theta,s)\)、\(f\) 对 \((\theta,s,u,z)\)、\(G\) 对 \((\theta,s)\) 连续可微。初值映射 \(\theta\mapsto s_0^\theta\) 在 \(L^8(\mu)\) 中连续可微，其值与一阶导数在该邻域局部一致有界。不要求二阶导数。
3. **状态偏导界。** 存在 \(K<\infty\)，使
   \[
   |b_s|+\|\sigma_s\|+|f_s|+|f_u|+|f_z|+|G_s|\le K.
   \tag{5}
   \]
   这给出前向状态及 BSDE 变量上的统一全局 Lipschitz 性。
4. **参数偏导的增长。** 对相应变量和维数，
   \[
   \begin{aligned}
   |\partial_\theta b|+\|\partial_\theta\sigma\|
       +|\partial_\theta G|&\le K(1+|s|),\\
   |\partial_\theta f|&\le K(1+|s|+|u|+|z|).
   \end{aligned}
   \tag{6}
   \]
   因此在线性 driver \(f=r+\alpha u+\beta^\top z\) 中，
   \(\partial_\alpha f=u\) 和 \(\partial_\beta f=z\) 被允许；这两个参数偏导不必是有界随机变量。
5. **数据的八阶矩。** 对邻域内参数局部一致地有
   \[
   \mathbb E\!\left[
    |s_0^\theta|^8+|G^\theta(0)|^8+
    \left(\int_0^T|b^\theta(t,0)|dt\right)^8+
    \left(\int_0^T\|\sigma^\theta(t,0)\|^2dt\right)^4+
    \left(\int_0^T|f^\theta(t,0,0,0)|dt\right)^8
   \right]<\infty .
   \tag{7}
   \]
   期望包括固定 \(\mu\)；只研究单一输入时，改为该输入下的条件版本。八阶数据用于保证四阶差商余项的统一可积性。
6. **方程范围。** 没有遗漏的跳跃、reset、反射、参数相关停止时间、奇异测度改变或非光滑投影；这些操作若存在，应写入另一套模型。

记
\[
\|Y\|_{\mathcal S^q}^q=\mathbb E\sup_{t\le T}|Y_t|^q,\qquad
\|H\|_{\mathcal H^q}^q
=\mathbb E\left(\int_0^T|H_t|^2dt\right)^{q/2}.
\]
上述条件保证 \(S,U\in\mathcal S^8\)、\(Z\in\mathcal H^8\) 的唯一解，并给出下面线性方程的相同矩控制。前向估计来自 Lipschitz SDE 的 Itô/BDG 与 Grönwall 估计；反向估计来自 Lipschitz BSDE 的同类先验估计和固定点构造。第 4 节使用这些估计直接证明敏感度。

这些条件不要求 \(\sigma\) 非退化或可逆，覆盖零扩散与退化扩散；但所声明的 Brownian filtration 必须足以表示反向 martingale。二次 \(z\) driver、只有局部 Lipschitz 的 driver 或无界 \(f_z\) 需要另外的存在性、BMO/指数可积性和敏感度论证，不能直接引用本节。

## 4. 线性化 BSDE 与可微性证明

以下在 \(\theta_0\) 处计算，省略该上标。取方向 \(h\in\mathbb R^p\)，定义
\[
X_t=D_hS_t,\qquad V_t=D_hU_t,\qquad Q_t=D_hZ_t.
\]
\(X\in\mathbb R^n\)、\(V\in\mathbb R\)、\(Q\in\mathbb R^m\)；
\(\sigma^{(j)}\) 表示扩散矩阵第 \(j\) 列。

### 命题 1：前向与反向切向方程

在第 3 节条件下，参数映射在四阶空间中可微，其方向导数是下列方程的唯一适应解：

\[
\begin{aligned}
dX_t
 &=\left(b_sX_t+\partial_\theta b\,h\right)dt\\
 &\quad+\sum_{j=1}^m
   \left(\sigma_s^{(j)}X_t+
         \partial_\theta\sigma^{(j)}\,h\right)dW_t^j,
 &X_0&=D_hs_0^\theta,\\
dV_t
 &=-\left(H_t+a_tV_t+c_t^\top Q_t\right)dt
    +Q_t^\top dW_t,
 &V_T&=K_T,
\end{aligned}
\tag{8}
\]

其中
\[
\begin{aligned}
H_t&=\partial_\theta f(t,S_t,U_t,Z_t)\,h+f_s(t,S_t,U_t,Z_t)X_t,\\
a_t&=f_u(t,S_t,U_t,Z_t),\qquad
c_t=f_z(t,S_t,U_t,Z_t),\\
K_T&=\partial_\theta G(S_T)\,h+G_s(S_T)X_T.
\end{aligned}
\tag{9}
\]

尤其 \(Q=D_hZ\) 不能在求导 BSDE 时丢掉；它随后在伴随恒等式中被消去，并不等于零。

### 证明

**第一步：构造并控制切向解。** 式 (8) 的前向系数对 \(X\) 线性且有界，强迫项由式 (6) 和 \(S\in\mathcal S^8\) 控制，因此 \(X\in\mathcal S^8\)。终端 \(K_T\in L^8\)；由
\[
\int_0^T|Z_t|dt
\le\sqrt T\left(\int_0^T|Z_t|^2dt\right)^{1/2},
\]
有 \(\int_0^T|H_t|dt\in L^8\)。有界 \(a,c\) 下，线性 BSDE 唯一确定
\((V,Q)\in\mathcal S^8\times\mathcal H^8\)。

**第二步：前向差商收敛。** 对 \(\theta_\varepsilon=\theta_0+\varepsilon h\)，定义
\(\delta S^\varepsilon=(S^{\theta_\varepsilon}-S)/\varepsilon\)。
沿 \((\theta_0,S_t)\) 与 \((\theta_\varepsilon,S_t^{\theta_\varepsilon})\) 的直线段使用基本微积分定理，得到
\[
\frac{b^{\theta_\varepsilon}(t,S_t^{\theta_\varepsilon})-b(t,S_t)}
     {\varepsilon}
=\bar b_s^\varepsilon\,\delta S_t^\varepsilon
 +\overline{\partial_\theta b}^{\,\varepsilon}h ,
\tag{10}
\]
其中横线表示沿该线段积分的偏导；扩散同理。原方程稳定性先给出
\(S^{\theta_\varepsilon}\to S\) 及差商的局部统一八阶估计。
减去 \(X\) 方程，误差满足一个线性 SDE，其强迫项为平均偏导与基点偏导之差乘 \(X\)，以及参数偏导之差。
连续偏导、式 (5)–(7) 和统一可积性使强迫项在所需四阶积分范数趋零。
SDE 稳定性因此给出
\[
\|\delta S^\varepsilon-X\|_{\mathcal S^4}\longrightarrow0.
\tag{11}
\]

**第三步：反向差商的精确方程。** 定义
\(\delta U^\varepsilon=(U^{\theta_\varepsilon}-U)/\varepsilon\)、
\(\delta Z^\varepsilon=(Z^{\theta_\varepsilon}-Z)/\varepsilon\)。
沿完整四元组 \((\theta,S,U,Z)\) 的线段积分，得到
\[
d\delta U^\varepsilon
=-\left(
 \overline{\partial_\theta f}^{\,\varepsilon}h+
 \bar f_s^\varepsilon\delta S^\varepsilon+
 \bar f_u^\varepsilon\delta U^\varepsilon+
 (\bar f_z^\varepsilon)^\top\delta Z^\varepsilon
 \right)dt
 +(\delta Z^\varepsilon)^\top dW .
\tag{12}
\]
终端差商为
\(\overline{\partial_\theta G}^{\,\varepsilon}h+
\bar G_s^\varepsilon\delta S_T^\varepsilon\)。
同一八阶估计给出原 BSDE 解连续且其差商局部一致有界。

减去式 (8)，将线性系数取为 \(\bar f_u^\varepsilon,\bar f_z^\varepsilon\)。
除终端余项外，剩余强迫项恰为
\[
\begin{aligned}
R_t^\varepsilon={}&
 (\overline{\partial_\theta f}^{\,\varepsilon}-\partial_\theta f)h
 +(\bar f_s^\varepsilon-f_s)X_t
 +\bar f_s^\varepsilon(\delta S_t^\varepsilon-X_t)\\
 &+(\bar f_u^\varepsilon-f_u)V_t
 +(\bar f_z^\varepsilon-f_z)^\top Q_t .
\end{aligned}
\tag{13}
\]

含 \(Z,Q\) 的项也满足所需收敛。有界系数与 Cauchy–Schwarz 给出
\[
\left(\int_0^T
 |(\bar f_z^\varepsilon-f_z)^\top Q_t|dt\right)^4
\le T^2
\left(\int_0^T
 |\bar f_z^\varepsilon-f_z|^2|Q_t|^2dt\right)^2 .
\tag{14}
\]
系数连续性带来乘积时间测度下的概率收敛；右侧由常数乘
\((\int|Q|^2dt)^2\) 控制。取几乎处处收敛子列并用支配收敛，得到该项趋零。
对允许线性增长的参数偏导，先用解的 \(\mathcal S^2/\mathcal H^2\) 收敛和连续性得到积分余项的概率收敛，再用局部统一八阶矩保证其四阶幂统一可积。其余项由式 (11) 与有界状态偏导处理。因此
\[
\mathbb E|R_T^\varepsilon|^4+
\mathbb E\left(\int_0^T|R_t^\varepsilon|dt\right)^4
\longrightarrow0,
\tag{15}
\]
其中 \(R_T^\varepsilon\) 表示前述终端余项。

**第四步：BSDE 稳定性完成极限。** 对共同 Lipschitz 常数下的线性 BSDE，Itô、BDG 和吸收不等式给出 \(C=C(K,T)\)，使
\[
\begin{aligned}
&\|\delta U^\varepsilon-V\|_{\mathcal S^4}^4
 +\|\delta Z^\varepsilon-Q\|_{\mathcal H^4}^4\\
&\qquad\le C\left[
 \mathbb E|R_T^\varepsilon|^4+
 \mathbb E\left(\int_0^T|R_t^\varepsilon|dt\right)^4
 \right]\longrightarrow0 .
\end{aligned}
\tag{16}
\]
这先证明每个固定方向的导数等于式 (8)。还需说明为什么结论强于仅有 Gâteaux 方向导数。

令
\(\mathcal B=\mathcal S^4(\mathbb R^n)\times\mathcal S^4(\mathbb R)\times\mathcal H^4(\mathbb R^m)\)，
\(\Phi(\theta)=(S^\theta,U^\theta,Z^\theta)\)。
线性切向方程及其估计首先保证
\(L_\theta:h\mapsto(X^h,V^h,Q^h)\)
是从 \(\mathbb R^p\) 到 \(\mathcal B\) 的有界线性算子。
对任意非零增量序列 \(k_j\to0\)，写
\(\varepsilon_j=|k_j|\)、\(h_j=k_j/|k_j|\)。
单位球面紧致，任意子列都能再取 \(h_j\to h_*\) 的子列。
同一基点下切向解对 \(h\) 线性连续，故
\((X^{h_j},V^{h_j},Q^{h_j})\to(X^{h_*},V^{h_*},Q^{h_*})\)
甚至在相应八阶空间中成立。
平均系数的基点仍收敛至同一个 \(\theta_0\) 和解，且所有余项估计对 \(|h_j|=1\) 有统一八阶控制。
在式 (13) 中将变化的切向解分解为极限方向解与其趋零差值，重复式 (14)–(16)，得到
\[
\frac{\|\Phi(\theta_0+k_j)-\Phi(\theta_0)-L_{\theta_0}k_j\|_{\mathcal B}}
     {|k_j|}\longrightarrow0 .
\tag{16a}
\]
若原序列不收敛于零，可取余项有正下界的子列，与上述再取子列结论矛盾。因此式 (16a) 对所有增量成立，确为 Fréchet 可微，而非仅沿固定方向可微。

再让基点参数变化，切向线性方程的系数连续、原始解连续，且仍有局部统一八阶矩；相同的稳定性与余项论证给出各坐标方向切向解在 \(\mathcal B\) 中连续。有限维参数只需检查有限个基向量，即得到 \(L_\theta\) 的算子范数连续性。因此参数映射是此四阶解空间中的 \(C^1\) 映射。八阶矩用于保证余项的四阶统一可积性，未把逐样本形式求导直接当成期望求导。□

## 5. 标量伴随与完整消项证明

### 命题 2：条件梯度表示

在同一条件下，令
\[
d\Lambda_t=a_t\Lambda_t\,dt+
 \Lambda_t c_t^\top dW_t,\qquad \Lambda_0=1.
\tag{17}
\]
其显式解为
\[
\Lambda_t=
\exp\!\left[
 \int_0^t\left(a_s-\tfrac12|c_s|^2\right)ds
 +\int_0^tc_s^\top dW_s
\right]>0 .
\tag{18}
\]
式 (1) 成立；更一般地，
\[
\Lambda_tV_t
=\mathbb E\!\left[
 \Lambda_TK_T+\int_t^T\Lambda_sH_s\,ds
 \,\middle|\,\mathcal F_t\right].
\tag{19}
\]

### 证明

由 \(a,c\) 有界和 \(T<\infty\)，随机指数满足所需指数可积条件，\(\Lambda\) 的上确界具有任意有限阶矩。对乘积使用 Itô 公式：
\[
\begin{aligned}
d(\Lambda_tV_t)
 &=\Lambda_t\,dV_t+V_t\,d\Lambda_t+d[\Lambda,V]_t,\\
\Lambda_t\,dV_t
 &=-\Lambda_t(H_t+a_tV_t+c_t^\top Q_t)dt
   +\Lambda_tQ_t^\top dW_t,\\
V_t\,d\Lambda_t
 &=\Lambda_ta_tV_tdt+\Lambda_tV_tc_t^\top dW_t,\\
d[\Lambda,V]_t&=\Lambda_tc_t^\top Q_tdt.
\end{aligned}
\]
因而
\[
d(\Lambda_tV_t)
=-\Lambda_tH_tdt+
 \Lambda_t(Q_t+V_tc_t)^\top dW_t.
\tag{20}
\]
这里两个正号不可改动：伴随漂移消去 \(-a_tV_t\)，Brownian 交叉变差消去 \(-c_t^\top Q_t\)。

积分项确为可取条件期望的 martingale。以 \(Q\) 项为例，
\[
\mathbb E\int_0^T\Lambda_t^2|Q_t|^2dt
\le
\left(\mathbb E\sup_{t\le T}\Lambda_t^4\right)^{1/2}
\left(\mathbb E\left(\int_0^T|Q_t|^2dt\right)^2\right)^{1/2}
<\infty .
\tag{21}
\]
\(V_tc_t\) 项用 \(c\) 有界、\(V\in\mathcal S^4\) 得到相同结论。
从 \(t\) 积分到 \(T\) 后取 \(\mathcal F_t\) 条件期望，即得式 (19)；
令 \(t=0,\Lambda_0=1\)，得到式 (1)。□

逐参数坐标应用后，记 \(J_t^S=\partial S_t/\partial\theta\in\mathbb R^{n\times p}\)，列向量形式为
\[
\nabla_\theta U_0
=\mathbb E\!\left[
 \Lambda_T\{\nabla_\theta G+(J_T^S)^\top\nabla_sG\}
 +\int_0^T\Lambda_t
   \{\nabla_\theta f+(J_t^S)^\top\nabla_sf\}\,dt
 \,\middle|\,\mathcal F_0\right].
\tag{22}
\]

\(\Lambda\) 是该线性 BSDE 的标量对偶过程。它不是完整状态控制问题的 Pontryagin 伴随，也未消除前向参数切向的计算和存储代价。一般 \(f_u\ne0\) 时，\(\Lambda\) 并非归一化概率密度；不能把它当成一组和为 1 的 portfolio 权重。

## 6. \(Z\)、参数梯度与 entropic 原型的区别

\(Z_t\) 是效用 martingale 的 Brownian 积分系数。若另有充分光滑的 Markov 表示 \(U_t=v^\theta(t,S_t)\)，Itô 公式给出
\[
Z_t=(\sigma^\theta(t,S_t))^\top\nabla_sv^\theta(t,S_t).
\]
这仍不是 \(\nabla_\theta U_0\)；状态维数、噪声维数与参数维数也不同。没有该 PDE 正则性时，应保留 BSDE 定义，而不是把拟合的 \(Z\) head 解释成未经证明的空间梯度。

本文的 Brownian 路径导数通过固定参考噪声耦合不同参数，前向 law 的变化已进入 \(X\)。在这些条件下，不需要再机械叠加一个轨迹 law score。若改用参数相关参考测度、离散动作概率或不可微事件，则必须重新推导 law/event 项；不能直接照搬
[R3](../../experiments/multimodal_output_portfolio/sampled_root_training_20261228/SAMPLE_TRAINING_ZH.md) 的指数矩公式。

一般 driver 没有可供普遍使用的单个指数矩 \(Z_{\rm partition}\)，也没有“优化 partition 即等价于优化一般 NDU”的结论。本文 \(Z_t\) 是 Brownian 积分系数，与 R3 的 partition 标量须在实现字段上区分。

本定理还允许真正非线性的 driver，例如满足其余条件的
\[
f^\theta(t,s,u,z)
=\ell^\theta(t,s)-\delta_\theta u+
 \kappa_\theta\tanh u+\sum_{j=1}^m\gamma_{\theta,j}\tanh z_j .
\]
有限参数邻域中的系数及其一阶导数有界，且 \(\ell^\theta\) 满足第 3 节的界时，它属于所述敏感度类。此例说明线性资格模型没有穷尽定理范围；特定 driver 是否满足所需偏好公理，仍由该效用 profile 单独定义和检查。

## 7. 跨原始输入的 root 必须另外定义

在第 2 节的信息结构下，可取可测代表使 \(U_0^\theta=u_\theta(R)\)。
这里 \(g_\theta\) 表示映射 \(\theta\mapsto u_\theta\in L^4(\mu)\) 的 Fréchet 导数的可测代表，\(g_\theta(R)\) 由式 (22) 给出。
第 3 节只要求初值映射在 \(L^8(\mu)\) 中 \(C^1\)，因此不能自动把 \(g_\theta(x)\) 解释为对 \(\mu\)-几乎处处固定 \(x\) 的逐点参数导数。
若要逐个固定输入求导，该输入下的初值、系数正则性及条件矩假设也须满足第 3 节的条件版本，再在该固定输入的 Brownian 空间中应用证明。
式 (22)–(25) 的联合空间及外层聚合结论使用的是 \(L^4(\mu)\) 导数，无需增加逐点可微性假设。

这是观察输入之后的递归价值。一般非线性递归效用不能仅凭一句“全局 NDU”，唯一确定输入尚未揭示之前的标量目标。

### 7.1 明确选择线性平均

若登记的外层目标就是
\[
\mathcal J_{\rm mean}(\theta)
=\int u_\theta(x)\,\mu(dx),
\]
则四阶可微性给出
\[
\nabla_\theta\mathcal J_{\rm mean}
=\int g_\theta(x)\,\mu(dx)
=\mathbb E_{\mu\otimes\mathbb P_W}\!\left[
 \Lambda_T\{\nabla_\theta G+(J_T^S)^\top\nabla_sG\}
 +\int_0^T\Lambda_t
   \{\nabla_\theta f+(J_t^S)^\top\nabla_sf\}\,dt
\right].
\tag{23}
\]
这是指定外层线性目标后的结果；它不是由一般 BSDE 自动推出的 entropic root。第 9 节的解析资格可以明确选用这个外层目标。

### 7.2 另一种已声明的可微聚合器

设固定的
\(\mathcal A_\mu:\mathcal O\subset L^4(\mu)\to\mathbb R\)
在包含当前 \(u_\theta\) 的开域中 Fréchet 可微，并且
\[
D\mathcal A_\mu[u_\theta](v)
=\int w_\theta(x)v(x)\,\mu(dx),\qquad
w_\theta\in L^{4/3}(\mu).
\]
\(L^4\) 连续线性泛函的对偶表示给出此权重形式，链式法则给出
\[
\nabla_\theta\mathcal J
=\int w_\theta(x)g_\theta(x)\,\mu(dx),
\qquad \mathcal J(\theta)=\mathcal A_\mu[u_\theta].
\tag{24}
\]
Hölder 不等式保证该积分有限。权重在当前 \(u_\theta\) 处取值；这一步不再额外对 \(w_\theta\) 求导，因为它已是聚合器的一阶微分，而目标不是另定义的 \(\int w_\theta u_\theta\,d\mu\)。

线性平均对应 \(w=1\)。若选择 \(\mathcal A_\mu(u)=\int\psi(u)\,d\mu\)，例如 \(\psi\) 连续可微且导数有界，则 \(w=\psi'(u)\)。若另选 entropic 聚合器，必须同时声明其风险参数、定义域和可积条件；不能从内部的一般 \(f\) 推出该选择。一般 \(w\) 也不必归一化；只有额外的平移等变等条件才提供相应归一化结论。

### 7.3 由输入揭示阶段定义前置 NDU

另一种有动态含义的选择是给定输入揭示阶段 \([-\tau,0]\)，声明其固定信息过程与标准 Brownian 表示 \(B\)，使 \(R\sim\mu\) 在该阶段结束时可知。此前置过程与生成阶段须有一致的联合 filtration，且与参数无关。然后单独登记
\[
d\bar U_t=-\bar f(t,\bar U_t,\bar Z_t)\,dt+
 \bar Z_t^\top dB_t,\qquad
\bar U_0=u_\theta(R),
\]
并以 \(\mathcal J(\theta)=\bar U_{-\tau}\) 为真正的 pre-input root。
若 \(\mathcal G_{-\tau}\) 平凡、固定 \(\bar f\) 满足同类条件，定义
\[
d\bar\Lambda_t
=\bar f_u\,\bar\Lambda_tdt+
 \bar\Lambda_t\bar f_z^\top dB_t,\qquad
\bar\Lambda_{-\tau}=1,
\]
则重复第 5 节证明得到
\[
\nabla_\theta\mathcal J
=\mathbb E[\bar\Lambda_0\,g_\theta(R)].
\tag{25}
\]
若前置 driver 或前置状态本身也依赖被求导参数，则还须加入相应强迫项，不能只保留式 (25) 的终端项。

这里输入揭示顺序、前置 driver 和输入 law 都是目标的一部分。它们不能由生成阶段的 \(f\) 或当前数据 loader 自动确定。如果多次请求共享预算、状态和资源决策，也不能仅用彼此独立的单请求 \(u_\theta(x)\) 代替整个联合控制过程。

## 8. 优化、事件与参数权限的边界

**固定反馈敏感度与最优值导数。** 式 (22) 给出 \(U_0^{\pi_\theta}\) 的梯度，可作为候选策略的局部更新方向。它不等于已经计算了
\(\nabla_\theta\sup_\pi U_0^{\theta,\pi}\)。
后者需要 envelope/Danskin 类条件；最优反馈不唯一、最优分支切换或可行域变化时，普通导数可能不存在。当前动作落在约束边界时，也须区分可行方向导数与无约束梯度。本文不建立最优解存在性、全局最优性或收敛率。

**跳跃、reset、离散 law。** 真正的跳跃 BSDE 需要额外积分系数和补偿测度；参数相关强度还带来补偿项的变化。边界触发 reset、硬 STOP、随机终点和离散 categorical 选择涉及事件时刻、支持或概率 law 的导数。其总导数不能由对选中分支直接 autodiff 替代，也不能把 entropic 的 score 公式当作一般 driver 的通用修补。

**非光滑与全耦合情况。** ReLU 拐点、clip、量化、预算投影、状态/动作 registry 切换不满足这里的全域 \(C^1\) 前提。适当的弱导数或分段模型可能可行，但需要单独论证交换极限与事件贡献。向量 NDU、全耦合 FBSDE 和不具 Brownian 表示的 filtration 也不自动继承本文的标量正伴随。

**参数敏感度不等于可训练或可采用权限。** 数学资格可以对 driver 的 \(\alpha,\beta,r\) 和终端评分尺度 \(g\) 求导，以核验显式参数项。实际最大化固定 \(J\) 时，不能通过任意改变 driver、偏好规则或终端评分尺度自抬效用。objective owner 登记的参数 mask 决定可优化变量；效用/结果估计器应拟合固定外部观测，并通过独立准入。数学可微性没有把这些变量变成可自由最大化的模型参数。

**精确方程与数值梯度。** 式 (22) 的等式针对真实的 \(S,U,Z,X,\Lambda\)。使用学习 critic、离散 BSDE、有限回归或截断伴随会引入相应偏差；一般不能把其样本梯度称为真实一般 NDU 梯度的无偏估计。对离散实现求导得到的是该离散目标的导数，连续敏感度极限还要另验。

## 9. 七参数非 entropic 解析核验目标

以下给出一个能同时检查 encoder 初值、漂移、扩散、driver 参数和终端参数的精确数学对照。本文推导该对照，不在本文中报告新的实验执行。

固定原始标量输入 \(x\)，取
\[
\theta=(w,b,\sigma,\alpha,\beta,r,g),\qquad
S_t=wx+bt+\sigma W_t,
\]
\[
f^\theta(t,s,u,z)=r+\alpha u+\beta z,\qquad
G^\theta(s)=g\cos s.
\tag{26}
\]
取局部有界参数邻域，且输入具有八阶矩时，第 3 节条件成立。\(\sigma=0\) 不造成数学不可解；若实现另将 \(\sigma\) 约束为非负，则其零点的可行方向问题仍按第 8 节区分。

记
\[
\tau=T-t,\quad \kappa=b+\sigma\beta,\quad
F(\alpha,\tau)=\int_0^\tau e^{\alpha s}\,ds
=\begin{cases}
(e^{\alpha\tau}-1)/\alpha,&\alpha\ne0,\\
\tau,&\alpha=0.
\end{cases}
\]
适应解为
\[
\begin{aligned}
U_t&=g\,e^{(\alpha-\sigma^2/2)\tau}
       \cos(S_t+\kappa\tau)+rF(\alpha,\tau),\\
Z_t&=-g\sigma\,e^{(\alpha-\sigma^2/2)\tau}
       \sin(S_t+\kappa\tau),\\
\Lambda_t&=\exp\{(\alpha-\beta^2/2)t+\beta W_t\}.
\end{aligned}
\tag{27}
\]
把前两式代入 Itô 公式即可核验漂移为 \(-r-\alpha U_t-\beta Z_t\)，终端为 \(g\cos S_T\)，第三式满足 \(d\Lambda=\alpha\Lambda dt+\beta\Lambda dW\)。

### 9.1 初值与七坐标闭式导数

令 \(A=e^{(\alpha-\sigma^2/2)T}\)、\(m=wx+(b+\sigma\beta)T\)。
初值为 \(U_0=gA\cos m+rF(\alpha,T)\)，其梯度依上述参数顺序为
\[
\nabla_\theta U_0=
\begin{pmatrix}
-gAx\sin m\\
-gAT\sin m\\
-gAT(\sigma\cos m+\beta\sin m)\\
gTA\cos m+r\,\partial_\alpha F(\alpha,T)\\
-gA\sigma T\sin m\\
F(\alpha,T)\\
A\cos m
\end{pmatrix},
\qquad
\partial_\alpha F(\alpha,T)=\int_0^T s e^{\alpha s}ds .
\tag{28}
\]
在 \(\alpha=0\) 时 \(\partial_\alpha F=T^2/2\)，故式 (28) 没有真正的零分母奇点。特别地，扩散参数的导数同时包含方差项 \(-gAT\sigma\cos m\) 和 driver 噪声敏感度带来的 \(-gAT\beta\sin m\)。

### 9.2 与伴随积分逐项匹配

固定同一 Brownian 样本，前向切向为
\[
\partial_\theta S_t=(x,t,W_t,0,0,0,0).
\]
在固定状态、\(u,z\) 下，
\[
\partial_\theta f=(0,0,0,U,Z,1,0),\qquad
f_s=0,\quad f_u=\alpha,\quad f_z=\beta .
\]
沿样本路径的终端全导数为
\[
D_\theta G(S_T)
=(-gx\sin S_T,-gT\sin S_T,-gW_T\sin S_T,
  0,0,0,\cos S_T).
\tag{29}
\]
因此伴随式的七个分量由终端式 (29) 乘 \(\Lambda_T\)，以及时间积分
\(\int_0^T\Lambda_t(0,0,0,U_t,Z_t,1,0)dt\) 的期望组成。

完整高斯权重给出
\[
\mathbb E[\Lambda_T e^{iS_T}]
=e^{(\alpha-\sigma^2/2)T}
 e^{i\{wx+(b+\sigma\beta)T\}}
=A e^{im}.
\tag{30}
\]
取实部、虚部及其对 \(\sigma\) 的导数，即核验 \(w,b,\sigma,g\) 四个终端分量。
其余分量使用
\[
\begin{aligned}
\mathbb E[\Lambda_tU_t]
 &=gA\cos m+r\,e^{\alpha t}F(\alpha,T-t),\\
\mathbb E[\Lambda_tZ_t]&=-g\sigma A\sin m,\qquad
\mathbb E[\Lambda_t]=e^{\alpha t},\\
\int_0^T e^{\alpha t}F(\alpha,T-t)dt
 &=\int_0^T s e^{\alpha s}ds
\end{aligned}
\]
即可逐项还原式 (28)。

若错误地删除 \(\Lambda\) 中的随机指数部分，只保留 \(e^{\alpha t}\)，式 (30) 的相位将失去 \(\sigma\beta T\)。例如 \(\sigma=0\) 处，正确的扩散导数仍可含 \(-gAT\beta\sin m\)，错误权重会丢掉该项。因此只检验 \(f_z=0\) 的特例不足以检验一般伴随公式。

资格模型把 \(\alpha,\beta,r,g\) 作为微分坐标，是为了检验 driver 显式导数和终端显式导数；可训练参数仍由 objective owner 的固定参数 mask 规定。外层若使用若干固定输入的固定概率加权平均，应明确按式 (23) 汇总。

## 10. 对 Hepta 训练和推理接线的直接要求

这份推导确定了一套可实现接口的数学含义：

1. 固定原始输入 law、目标 \(J\)、前置聚合规则、单次时域、状态字段、噪声坐标、合法参数 mask 和系数版本。
2. 在相同 Brownian 参考样本上提供闭环 \(b,\sigma,f,G\) 及其状态/参数 JVP，包含 encoder 初值和持续条件。方向 \(h\) 的 JVP 可以先验证，不必先存储完整 \(n\times p\) Jacobian。
3. 对基准轨迹求适应的 \(U,Z\)，再分别形成线性化 \(V,Q\) 或伴随 \(\Lambda\)。伴随消去最终表达式中的 \(V,Q\)，但仍依赖可信的基准 \(U,Z\) 和前向切向。
4. 以第 9 节的闭式解对照终端项、driver 项、总梯度及去掉 \(f_z\) 随机伴随项的错误版本；数值误差和计算成本按实际执行另记。
5. 将模型梯度、候选参数更新和生产采用区分开。旧条件 law 下的统计保证不会仅因获得一个梯度公式就自动覆盖新模型。

HCSN 的光滑局部状态更新、初值 adapter 和反馈 rates 可以提供其中的状态及 JVP 部件。但当前 categorical 模态选择、真实 STOP、工具执行和 reset 必须按实际事件模型补齐；本文没有把它们连续化后宣称原执行已满足条件。

本文件交付的是标量连续候选的条件性敏感度定理、完整链式/伴随证明、前置聚合定义和解析对照。它为 T1 提供了此前 entropic 原型之外的具体数学出口；一般数值 BSDE、真实混合事件和自然多模态 decoder 的训练闭环仍需各自实现与资格。

## 11. 传统结果的归属与本文件的证据范围

线性 BSDE 的标量伴随表示及参数敏感度已有传统理论基础。El Karoui、Peng、Quenez 的原论文中，Proposition 2.2 给出线性 BSDE 的伴随表示，Proposition 2.4 讨论参数依赖，§4.1 将前向状态变化与反向方程联系。本文的符号、原始输入 law、反馈链式项、参数增长/矩条件和前置聚合规则在上文逐项给出，证明按本文件条件独立展开。

- N. El Karoui, S. Peng, M. C. Quenez, “Backward Stochastic Differential Equations in Finance”, Mathematical Finance 7(1), 1–71, 1997。
  [出版者与 DOI](https://doi.org/10.1111/1467-9965.00022)；
  [原论文全文](https://idengyf.github.io/teaching/KPQ.pdf)。
  相关位置为期刊页 22 的 Proposition 2.2、页 26–27 的 Proposition 2.4，以及页 43–44 的前向—反向状态敏感度讨论。

本文件没有运行新实验，也没有把数值或生产能力归给该文献。代码、运行环境、实际数值和任何采用决定，应由对应的源码冻结记录与执行回执独立支撑。
