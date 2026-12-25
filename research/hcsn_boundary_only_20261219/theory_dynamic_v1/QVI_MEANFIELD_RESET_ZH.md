# 固定绝对 reset 与真实 QVI 边界的连续群体网络

日期：2026-12-19。本稿新增的是：将已有确定性 first-passage/renewal 理论改为**固定绝对 reset H、边界 b=𝓑(c)、本地精确 Call/Risk 群体读出、只传边界的跨 cell 反馈**，并在明确的正 reset-gap 有限时域内证明适定性和控制权重的 C¹ 依赖。原仓固定相对 reset gap 的 [FIRST_PASSAGE_ZH.md](../../hcsn_continuation_20261218/causal_network/feedback_continuum/FIRST_PASSAGE_ZH.md)、[FEEDBACK_THEORY_ZH.md](../../hcsn_continuation_20261218/causal_network/feedback_continuum/FEEDBACK_THEORY_ZH.md) 和 [GAUSSIAN_HISTORY_ZH.md](../../hcsn_continuation_20261218/causal_network/feedback_continuum/GAUSSIAN_HISTORY_ZH.md) 是继承起点；其已有结论不重复计作新发现。

本连续模型与 [`qvi_dynamic.py`](../qvi_dynamic_v1/qvi_dynamic.py) 的固定 margin 网格模型分别定义。后者的设计漂移与相对 reset 不能借本证明变成固定 μ、σ、H 的一致离散化。

## 1. 模型、状态与正间距域

有限 m 个 cell。每个 cell 的 μ∈R、σ>0、a>0、ρ>0、K≥0、r>0、H 固定；𝓑 是同一 stationary reset-QVI 的两 regime 边界函数，ε=1−exp(−ρr)，λ>0 沿用单元解。冷启动位置 Y₀>𝓑(c₀)，初始全部 active。活动时

\[
dX=\mu\,dt+\sigma\,dW.
\]

达到确定性边界 b(t) 即记事件，等待固定 r 后从**固定绝对位置 H** 释放；期间不重复记事件。c 是群体控制状态，在所有个体 reset/release 时保持连续。定义

\[
b_i(t)=\mathcal B_i(c_i(t)),\qquad
\dot c_i=L_i\tanh\!\left[\beta_i-w_{C,i}\mathsf C_i(t)
+w_{P,i}\mathsf P_i(t)+\sum_jW_{ij}b_j(t)+(Uu(t))_i\right],
\tag{1}
\]

其中 L_i>0 固定，u 为确定性连续输入，所有权重有限，w_C,w_P≥0 可表达恢复/触发的方向。𝘊、𝘗 只读取本 cell 的 active 概率律；跨 cell 只使用 b_j。它们不是独立的闭合状态，而是下面完整历史确定的函数。

给定有限 T，要求有 δ_i>0 满足

\[
\boxed{H_i-\mathcal B_i(c_{i,0}+L_iT)\ge\delta_i.}
\tag{2}
\]

因为 |ċ_i|≤L_i、𝓑_i 单调且 1-Lipschitz，任意候选中心速度 |v_i|≤L_i 都使 c_i∈[c_i0−L_iT,c_i0+L_iT]，且 reset gap H_i−b_i(t)∈[δ_i,h_i^max]。该条件对整个候选空间成立，不能只沿一次成功轨迹检查。可换成任何独立证明的不变正间距区间；本稿不靠修改观测数据或 clipping 维持 (2)。

在此域中 b<H，𝓑 处于正 gap 分支且光滑，并有

\[
0<\varepsilon\le\mathcal B'(c)\le1,\qquad
0\le\mathcal B''(c)\le K_B:=\lambda q/\varepsilon,\quad q=e^{-\rho r}.
\tag{3}
\]

正间距也避免释放时即位于触发区而产生原子事件源。两 regime 全域 𝓑 只有 C¹；本稿没有跨越二阶接缝建立速度空间中的 C¹ 参数定理。

## 2. 固定 H 下的首达与 renewal 闭合

省略 cell 下标，令

\[
q_\sigma(t,z)=\frac{e^{-z^2/(2\sigma^2t)}}{\sigma\sqrt{2\pi t}},\quad
d(t,s)=b(t)-b(s)-\mu(t-s),\quad
K_b(t,s)=\frac{d(t,s)}{t-s}q_\sigma(t-s,d(t,s)).
\tag{4}
\]

在 u 时刻从绝对 y>b(u) 出生的 cohort，初始 gap 为 x=y−b(u)。其 first-passage 方程的非积分项为

\[
g_y^u(t)=\frac{y-b(t)+\mu(t-u)}{t-u}
q_\sigma(t-u,y-b(t)+\mu(t-u)),\quad t>u.
\tag{5}
\]

这是 x−[b(t)−b(u)−μ(t−u)] 的代数消去。**固定 H reset 中 b(u) 已经消去**；将旧相对 gap 程序的 b(u)+x_r 继续代入，会改变物理 reset 位置。

沿用已有有界速度首达推导，

\[
f_y^u(t)=g_y^u(t)+\int_u^tK_b(t,s)f_y^u(s)\,ds.
\tag{6}
\]

它是实际 hitting-time 密度的连续版本；单独 g 或 K 可以为负。因 |ḃ|≤L，核满足 |K_b(t,s)|≤M c_σ(t−s)^−1/2，其中 M=|μ|+L、c_σ=1/(σ√(2π))。原 Volterra resolvent 界在初始 gap x₀=Y₀−b₀ 和 reset gap 的紧区间 [δ,h_max] 上一致有限。记相应密度上界为 F₀、F_H。

总事件强度满足

\[
J(t)=f_{Y_0}^0(t)+\int_0^{(t-r)_+}J(s)f_H^{s+r}(t)\,ds.
\tag{7}
\]

每次事件后至少等待 r，因此有限时域的每条路径事件数至多 n_T=1+⌊T/r⌋。延迟 renewal 算子在 [0,T] 上幂零，实际 J 是有限 Neumann 和，唯一、连续、非负，且

\[
\int_0^TJ(s)ds\le n_T,\qquad
0\le J(t)\le \bar J:=F_0+n_TF_H.
\tag{8}
\]

出生 gap 取决于 b，但正间距域使常数统一。把 (6) 代回 (7)，由共同日历核得到新的固定绝对 reset 历史式

\[
\boxed{J(t)=g_{Y_0}^0(t)+\int_0^tK_b(t,s)J(s)ds
+\int_0^{(t-r)_+}J(s)g_H^{s+r}(t)ds.}
\tag{9}
\]

这里保留完整 J、b 历史；它没有成为仅由当前 b、C、P 组成的有限维 Markov 系统。

## 3. 精确 Call/Risk 的 Gaussian 弱观测

活动密度的自由 Gaussian 分解为，对于 y>b(t)，

\[
\begin{aligned}
p(t,y)={}&q_\sigma(t,y-Y_0-\mu t)\\
&-\int_0^tJ(s)q_\sigma(t-s,y-b(s)-\mu(t-s))ds\\
&+\int_0^{(t-r)_+}J(s)q_\sigma(t-s-r,y-H-\mu(t-s-r))ds.
\end{aligned}
\tag{10}
\]

由对各 cohort 的强 Markov 分解再求和得到；绝对 reset 源是 H，与 b(s+r) 无关。各项相消后才是非负密度。空间导数与边界极限不能直接交换来删除 jump 项。

定义 active 区的两个观测函数

\[
C(s)=\frac{g}{\lambda}(e^{-\lambda s}-1+\lambda s),\quad
P(s)=(1+\lambda s)e^{-\lambda s},\quad s>0,\quad g=a/\rho.
\]

对 Z∼N(m,v²)、v>0，令 α=m/v、Φ/φ 为标准正态 CDF/density，并记

\[
A_0=\Phi(\alpha),\quad A_1=m\Phi(\alpha)+v\phi(\alpha),
\]
\[
E_\lambda=e^{-\lambda m+\lambda^2v^2/2}\Phi(\alpha-\lambda v),
\quad B_\lambda=(m-\lambda v^2)E_\lambda+v\phi(\alpha).
\tag{11}
\]

配方积分给出 E_λ=E[e^−λZ 1_(Z>0)]、B_λ=E[Z e^−λZ 1_(Z>0)]。于是

\[
\boxed{\Psi_C(m,v)=\frac g\lambda(E_\lambda-A_0+\lambda A_1),
\qquad \Psi_P(m,v)=E_\lambda+\lambda B_\lambda.}
\tag{12}
\]

它们是截断后的 Gaussian 期望，不将负 margin 当作 active。恒等式
\(e^{-\lambda m+\lambda^2v^2/2}\phi(\alpha-\lambda v)=\phi(\alpha)\)
避免了 B_λ 中一项多余指数。它没有消除所有相消或尾部问题；极端参数的数值实现仍需独立稳定算法。

记 Ψ 为 Ψ_C 或 Ψ_P，则精确 active 群体读出为

\[
\begin{aligned}
\mathsf M_\Psi(t)={}&\Psi(Y_0-b(t)+\mu t,\sigma\sqrt t)\\
&-\int_0^tJ(s)\Psi(-d(t,s),\sigma\sqrt{t-s})ds\\
&+\int_0^{(t-r)_+}J(s)\Psi(H-b(t)+\mu(t-s-r),
\sigma\sqrt{t-s-r})ds.
\end{aligned}
\tag{13}
\]

取对应 Ψ 得到 (1) 的 𝘊、𝘗。这把双通道准确纳入完整概率律，而不是假定两个均值闭合所有未来 dynamics。普通 active 质量可用 Ψ₀(m,v)=Φ(m/v) 取得，并满足

\[
\mathsf M_0(t)+\int_{(t-r)_+}^tJ(s)ds=1.
\tag{14}
\]

在吸收源对角线上，−d(t,s)=O(t−s)，故 Ψ_P→1/2、Ψ_C→0。reset 源端点则趋于 P(H−b(t))、C(H−b(t))，不是 1/2。积分对单点赋值不敏感，离散求积对这些端点规则敏感。

### 与 moving-boundary 概率守恒方程的关系

在 margin 坐标 s=y−b(t) 中，令 \(\varrho(t,s)=p(t,b(t)+s)\)。同一过程的前向方程在弱/分布意义为

\[
\partial_t\varrho
=-\partial_s[(\mu-\dot b)\varrho]
+\frac{\sigma^2}{2}\partial_{ss}\varrho
+J(t-r)\mathbf1_{t\ge r}\,\delta_{H-b(t)}(s),
\qquad \varrho(t,0)=0.
\tag{14a}
\]

边界通量具有相应 trace 时为 \(J(t)=(\sigma^2/2)\partial_s\varrho(t,0+)\)。不应期的 age 密度满足 \(\partial_t z+\partial_a z=0\)、\(z(t,0)=J(t)\)、\(0<a<r\)，冷启动给 \(z(t,a)=J(t-a)\mathbf1_{a<t}\)。对两个状态积分分别得到 active 质量导数 −J(t)+J(t−r) 和 refractory 质量导数 J(t)−J(t−r)，恢复 (14)。

这里的 margin 漂移必须是 μ−ḃ，reset 点必须是 H−b(t)。如果使用 μ 而遗漏 −ḃ，或保持一个固定 margin reset 格点，便已经改变了固定绝对动力学。源点对参数的变化还会产生分布导数项；历史式 (25) 将这些几何效应包含在正确的 Gaussian 均值导数中。

## 4. 观测导数与最近时间段扰动

对 Gaussian 平均的 m 求导，

\[
\partial_m\Psi_C=g(A_0-E_\lambda),\qquad
\partial_m\Psi_P=\phi(m/v)/v-\lambda^2B_\lambda.
\tag{15}
\]

第二式中的 Gaussian 密度项来自 P(s)1_(s>0) 在 0 处的跳跃；删去它会给错误的 boundary 梯度。由 (15)，

\[
0\le\partial_m\Psi_C\le g,\qquad
|\partial_m\Psi_P|\le c_\sigma\tau^{-1/2}+\lambda/e
\quad(v=\sigma\sqrt\tau).
\tag{16}
\]

考虑两组候选中心速度 v=ċ，在 [0,t₀] 相同、其后 δ 时间内差至多 D。由 (3)，

\[
|\Delta c|\le\delta D,\quad |\Delta b|\le\delta D,\quad
|\Delta\dot b|\le A_\delta D,
\quad A_\delta=1+LK_B\delta.
\tag{17}
\]

若 t−s=τ，则增量之差至多 min(τ,δ)A_δD。对固定绝对出生 y，(5) 的变化仅含 −Δb(t)，其距离导数在统一正出生 gap 域有有限上界 G_y'。继承首达 resolvent 的局部扰动估计因此变为

\[
\|\Delta f_y^u\|_\infty\le L_y(\delta)D,
\quad L_y(\delta)=
\frac{G_y'\delta+4c_\sigma F_y\sqrt\delta A_\delta}
{1-2Mc_\sigma\sqrt\delta}\longrightarrow0.
\tag{18}
\]

要求分母为正。reset cohort 的 G_H'、F_H 在 [δ_gap,h_max] 上取统一常数。取 δ<r，(7) 的源 J(s) 全部处于旧时间段，相同而不需另估其变化；因此

\[
\|\Delta J\|_\infty\le L_J(\delta)D,
\quad L_J=L_{Y_0}+n_TL_H\longrightarrow0.
\tag{19}
\]

再考虑 (13)。初始和 reset Gaussian 的 m 导数有统一有限上界 A_(0,Ψ)、A_(H,Ψ)：Call 可直接取 g；Risk 在小 τ 时由正出生 gap 的 Gaussian 指数抑制，在其余紧时间段由 (16) 控制。吸收项的 Ψ 值可分别用

\[
K_C=g(MT+\sigma\sqrt T),\qquad K_P=1
\]

控制。利用 ΔJ 只在最新 δ 段非零，以及
\(\int_0^T\min(\tau,\delta)\tau^{-1/2}d\tau\le2\delta\sqrt T\)，得到

\[
\|\Delta\mathsf M_\Psi\|_\infty\le\Lambda_\Psi(\delta)D,
\]
\[
\Lambda_\Psi=(A_{0,\Psi}+n_TA_{H,\Psi})\delta
+K_\Psi\delta L_J(\delta)+\bar J Q_\Psi(\delta)A_\delta,
\tag{20}
\]
\[
Q_C=g\delta T,\qquad
Q_P=2c_\sigma\delta\sqrt T+(\lambda/e)\delta T.
\]

所有常数对候选速度统一，Λ_C、Λ_P→0。reset 源中没有 b(s+r) 的导数项；若复制相对 reset 公式加上该项，会破坏固定 H 的模型语义。

## 5. 真 QVI 群体反馈的存在唯一性

在新的短时间段上，将候选中心速度 v∈L∞、|v_i|≤L_i 积分成 c，以 b=𝓑(c) 求得 J、𝘊、𝘗，再代入 (1) 定义速度映射 T(v)。它保持完整速度盒。由 (17)、(20) 及 tanh 的 1-Lipschitz 性，

\[
\|T(v)-T(\widetilde v)\|_\infty\le q_\delta\|v-\widetilde v\|_\infty,
\]
\[
q_\delta=\max_i L_i\left[
\delta\sum_j|W_{ij}|+|w_{C,i}|\Lambda_{C,i}(\delta)
+|w_{P,i}|\Lambda_{P,i}(\delta)\right]\longrightarrow0.
\tag{21}
\]

取 δ<min r_i，令 (18) 各分母正且 q_δ<1。有限 T、有限权重、正 gap 使统一正 δ 存在。Banach 定理在 L∞ 闭盒上给唯一固定点；实际输出由连续的 b、J、弱观测与 u 组成，所以速度有连续版本，c、b 为 C¹。拼接端点由相同旧历史和 u 唯一决定。

同一组有限常数可覆盖 [0,T]，有限次延拓即证明：**在 (2) 的正 reset-gap 域内，(1)、(7)、(13) 有唯一确定性解；概率质量保持，事件计数满足 (8)，边界速度有界。** 连接图可以有环；不存在必须全局小权重的假设，但充分的延拓 δ 可能很小。该结论不提供经济可用的求解步数、长时稳定性或训练收敛。

群体 law 是确定性的自洽反馈。若给定独立 Brownian 噪声和初始个体，这个确定性共同控制可以定义独立的受控个体复制；它不等于由有限个体瞬时 spike 驱动的随机相互作用网络。后者还需要联合分布或单独的 mean-field 极限论证。

## 6. 控制权重的 C¹ 与完整历史梯度

令 θ 收集 β、w_C、w_P、W、U；初始 c₀、Y₀、物理量、L、r 和 u 固定。在权重的局部有限邻域，(2) 不变，正 gap 分支的 𝓑 有统一有界导数。映射 v↦b 在 W^(1,∞) 上 C¹；(6) 的共同 Volterra 核和固定绝对出生 g 在相同空间上 C¹，统一正出生 gap 控制其近对角余项。

对弱观测，Call 的 m 二阶导数是 gλE_λ，故有界；Risk 的 m 二阶导数可用 C/τ+C' 控制。吸收增量 δm 具有 τ 因子，其二阶 Taylor 积分余项受 Cτ‖δḃ‖² 控制，仍可积。初始/reset 的正 gap 控制其余端点。因此 v↦(J,𝘊,𝘗) 是局部 C¹，不只是逐点形式微分。

在每个短区间，\(\|D_vT\|\le q_\delta<1\)。使用 Banach 空间隐函数定理并携带之前区间的全部参数历史，

\[
D_\theta v=(I-D_vT)^{-1}\partial_\theta T.
\tag{22}
\]

有限区间拼接给 θ↦(c,b,J,𝘊,𝘗) 的局部 C¹。它是固定 r、固定初态和正 gap 域的结论；没有给整数 queue 长度求普通导数。w_C/w_P 位于非负约束边界时，优化方向仍须尊重对应参数约束。

为防止遗漏历史项，具体一阶关系为

\[
\delta b=\mathcal B'(c)\delta c,\quad \delta c(t)=\int_0^t\delta v(s)ds,
\]
\[
\delta K_b(t,s)=\partial_d\!\left[\frac d\tau q_\sigma(\tau,d)\right]
[\delta b(t)-\delta b(s)],\qquad
\delta g_y^u(t)=-\partial_z\!\left[\frac z\tau q_\sigma(\tau,z)\right]\delta b(t).
\tag{23}
\]

定义 \((Rq)(t)=\int_0^{(t-r)_+}q(s)g_H^{s+r}(t)ds\)，则

\[
(I-K_b-R)\delta J=\delta g_0+(\delta K_b)J+(\delta R)J.
\tag{24}
\]

弱观测的导数是

\[
\begin{aligned}
\delta\mathsf M_\Psi(t)={}&-\Psi_{m,0}\delta b(t)\\
&-\int_0^t[\delta J(s)\Psi_A+J(s)\Psi_{m,A}(\delta b(s)-\delta b(t))]ds\\
&+\int_0^{(t-r)_+}[\delta J(s)\Psi_H-J(s)\Psi_{m,H}\delta b(t)]ds.
\end{aligned}
\tag{25}
\]

Ψ 的三个下标对应 (13) 三项参数；物理量固定时没有额外 λ/g 导数。对 (1) 还应使用

\[
\delta v_i=L_i\operatorname{sech}^2(z_i)
[\delta\beta_i-\mathsf C_i\delta w_{C,i}-w_{C,i}\delta\mathsf C_i
+\mathsf P_i\delta w_{P,i}+w_{P,i}\delta\mathsf P_i
+(\delta W\,b+W\delta b+\delta U\,u)_i].
\tag{26}
\]

式 (23)–(26) 明确包含全部出生后边界历史。它们不能由只在当前 b/J 上求一个局部偏导替代。若用时间积分内积，(24) 的伴随核向后作用为
\(K_b^*z(s)=\int_s^TK_b(t,s)z(t)dt\)、
\(R^*z(s)=\int_{s+r}^Tg_H^{s+r}(t)z(t)dt\)。连同 (25)、(26) 的转置给连续反向敏感性对象；尚未实现这份完整数值伴随。

## 7. 对值、梯度和最优性声明的准入

本定理补足固定 H、真实 b=𝓑(c) 的一个非平稳群体反馈子类的适定性。每一时刻冻结 c 的单元 QVI 是原问题的解；网络的非平稳最优性仍不能逐时拼接得出。已有慢变性能界可以继续作为候选分析，但完整比较类还要求所有参与比较的控制策略在同一反馈模型下适定；本稿只证明所定义 QVI 阈值策略的自洽解。

对离散 solver，候选 v_h 位于同一速度盒、采用同一已解历史，短段残差为 r_h=v_h−T(v_h) 时，q_δ<1 给
\(\|v_h-v\|\le\|r_h\|/(1-q_\delta)\)，前提是这里使用真实 T 的残差并控制历史误差。若另证明离散导数 A_h、B_h 逼近 A=D_vT、B=∂_θT，且逆算子统一有界，则

\[
\|D_\theta v_h-D_\theta v\|
\le\frac{\|B_h-B\|+\|A_h-A\|\,\|D_\theta v\|}{1-\bar q}
\quad(\|A_h\|\le\bar q<1).
\tag{27}
\]

这是清晰的梯度收敛验收条件，不是现有任意网格已满足的误差阶。特别是固定 margin sigmoid 有限核没有离散这里的固定 μ、H 方程，不能用它的 FD 一致性填充 (27)。

本稿的 Gaussian 弱读出避免了空间网格，但保留完整历史，一般直接实现仍有二次时间历史工作量。端点、特殊函数相消、正性/质量误差、历史截断以及 HIA/GPU 的算术支持都需要具体实现和同精度成本验证。新的代数验证脚本仅验证 (11)–(15) 及常边界历史恒等式，不把它记为反馈网络训练、非仿射连续 solver 或数值伴随资格。
