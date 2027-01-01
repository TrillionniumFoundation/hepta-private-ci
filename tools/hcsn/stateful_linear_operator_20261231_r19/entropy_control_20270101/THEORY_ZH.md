# 保留首达与确定不应期的解析漂移控制 HCSN

日期：2027-01-01。状态：理论与数值合同准备；尚未执行本子模型的科学资格。

## 1. 目的与已知方法

本文构造一个可以直接复用 R19 首达计数公式的控制子族，并写出它的耦合反向方程。线性可解随机控制、指数变换和相对熵最优化是既有方法，见 Kappen, Physical Review Letters 95, 200201 (2005), [DOI](https://doi.org/10.1103/PhysRevLett.95.200201)，以及 Todorov, NIPS 2006, [Linearly-solvable Markov decision problems](https://proceedings.neurips.cc/paper/2006/file/d806ca13ca3449af72a1ea5aedbed26a-Paper.pdf)。这里具体处理 HCSN 的可预测首达事件、确定物理不应年龄、有限计数分布与原始状态输入。

这是具有特定控制机制和费用匹配的子族。它增加了活动漂移控制动作；比较其最优值与无控制基线时，后者是同一控制问题中的可行零动作，不是声称改写一个已经精确求优的原问题可以改变其最优值。

## 2. 前向状态、可行控制与目标

固定 D,a,h,λ>0，β,κ,g∈R，有限剩余时长 T≥0。活动段在控制律 Q 下满足

\[
dX_t=(-\beta+u_t)dt+\sqrt{2D}\,dW_t^Q,\qquad X_t>0.
\]

首达零点时累计一次新事件，进入不应年龄 z=0；年龄按 dz=dt 走到 h，确定地释放至 a。年龄段不施加漂移控制。已有年龄是完整初态的一部分，初始已发生的触发不重新计数。N_T 只计新窗口内的触发。

目标为

\[
J(u)=g+\mathbb E_Q\!\left[\kappa N_T+
 \int_0^T\mathbf 1_{\{S_t\in A\}}\frac{\lambda u_t^2}{4D}\,dt\right].
\]

终值 g 为活动、年龄两种状态共同的常数。κ 可以为负，表示鼓励触发；h>0 使 N_T 有确定有限上界，因而不会因无穷次触发获得无界回报。

初态固定，使用通常增广的自然 Brownian 滤过，具有 Brownian 鞅表示性质。采用弱形式的有限能量控制：相对于无控制参考律 P，控制律由活动段的 Girsanov 密度产生，密度是可接受的真鞅，且上述期望有限。不将任意不满足这些条件的形式漂移自动纳入可行集合。后文构造的最优律具有上下均有正界的密度，因而实际属于该集合。

## 3. 有限计数分布与解析值

令无控制活动过程为 dX=−βdt+√(2D)dW，G_d(s) 为从正距离 d 首达零点的 CDF，s≤0 时定义为零。对活动初态 x>0，R19 给出

\[
F_0=1,\qquad F_n(T,x)=\Pr_P(N_T\ge n)
 =G_{x+(n-1)a}(T-(n-1)h),\quad n\ge1.
\]

可取完整上界 K=1+⌊T/h⌋，F_{K+1}=0；T=0 单独采用 N=0 的原子。于是

\[
p_n=\Pr_P(N_T=n)=F_n-F_{n+1},\quad n=0,\ldots,K.
\]

对于已有年龄 z∈[0,h)，若 T≤h−z，窗口内 N=0；在精确释放时刻状态是活动原子 a，但仍未产生新触发。若 T>h−z，则使用剩余活动时长 T−(h−z) 和位置 a 的同一公式。年龄不能提前清零，也不能把原触发算进新窗口。

记 q=exp(−κ/λ)>0，定义

\[
\psi(T,S)=\mathbb E_P[q^{N_T}]
 =\sum_{n=0}^Kq^np_n,\qquad
V(T,S)=g-\lambda\log\psi(T,S).
\]

这是有限个正项的求和。由于 N_T≤K，ψ 在 min(1,q^K) 与 max(1,q^K) 之间，严格为正。数学表达只使用有限个 Gaussian CDF/指数/对数；实际二进制浮点误差仍须独立检验，不能从解析性推出全参数精度。

另一个适合求导的等价式为

\[
\psi=1+(q-1)\sum_{n=1}^Kq^{n-1}F_n.
\]

数值求值优先使用非负 p_n 的加权和；接近 κ=0 时导数系数用 expm1(−κ/λ) 避免 q−1 相消。不能把负的数值 p_n 截为零再重新归一化。

## 4. 全局最优性及控制律的可达性

对活动段 Girsanov 控制，路径相对熵满足

\[
\operatorname{KL}(Q\Vert P)
 =\mathbb E_Q\int_0^T\mathbf1_A\frac{u_t^2}{4D}\,dt.
\]

先对有限能量局部化应用 Girsanov 和对数密度公式，再在真鞅与有限能量条件下取极限即可得到该式。以

\[
\frac{dQ^*}{dP}=\frac{q^{N_T}}{\psi(T,S_0)}
\]

定义 Gibbs 律。对任意可行 Q，直接展开对数密度得到

\[
J(u)=g-\lambda\log\psi(T,S_0)
 +\lambda\operatorname{KL}(Q\Vert Q^*)\ge V(T,S_0).
\]

因 N_T 有界，Q* 密度及其倒数在固定有限时长上有正有限界。还须核实该 Gibbs 律可以仅通过许可的活动漂移实现；这个步骤不能由抽象熵下界省略。

设剩余价值因子在完整活动/年龄状态上为 ψ(T−t,S_t)。其密度过程是

\[
L_t=\frac{q^{N_t}\psi(T-t,S_t)}{\psi(T,S_0)}.
\]

边界粘合为

\[
\psi_A(s,0)=q\psi_R(s,0),\qquad
\psi_R(s,h-)=\psi_A(s,a),\qquad s>0.
\]

共同常数终值避免了两种终端相位效用不相容所产生的释放角点。触发时 q^{N_t} 增加一个 q 因子，ψ 的事后值相应除以 q，所以 L 没有跳跃；释放处 L 也连续。年龄段在确定性特征线上为常数。活动内部应用 Itô 公式得到

\[
\frac{dL_t}{L_t}=\mathbf1_A\sqrt{2D}\,
 \partial_x\log\psi(T-t,X_t)\,dW_t.
\]

这里可先在正距离、正剩余时间的紧域局部化，再取极限。L 是已由有界条件期望定义的平方可积真鞅。由 Brownian 表示 dL=ηdW，有 E_P∫η²dt<∞；因为 L≥m>0，θ=η/L 满足有限 P 能量。Q* 的终端密度还有有限上界，故 E_{Q*}∫θ²dt<∞。这先证明了可行能量条件，再用 Girsanov 的对数公式得到 KL 等式，不循环依赖 KL 等式来假设能量有限。因此 Q* 属于许可控制族，并由

\[
u^*(t,S_t)=\mathbf1_A\,2D\partial_x\log\psi(T-t,X_t)
\]

实现。相对熵严格性给出最优路径律 Q* 的唯一性。这是最优弱律及其规范反馈表示的构造，不额外宣称所有无约束二次 BSDE 解或任意强解类别的唯一性。

## 5. HJB 与真正耦合的反向方程

以日历时间 t 的剩余价值记为 v(t,S)=V(T−t,S)。活动内部的 HJB 为

\[
\partial_tv-\beta\partial_xv+D\partial_{xx}v
 -\frac{D}{\lambda}(\partial_xv)^2=0,
\]

年龄内部为 ∂_tv+∂_zv=0，边界为 v_A(t,0)=κ+v_R(t,0)、v_R(t,h−)=v_A(t,a)。终值为 g。代入 v=g−λlogψ 后，活动方程变成线性后向热方程，年龄方程仍是输运方程，边界变成上一节的乘法粘合。

在最优律 Q* 下，定义 Y_t=v(t,S_t)，活动段 Z_t=√(2D)∂_xv，年龄段 Z_t=0。则活动前向方程与反向方程耦合为

\[
dX_t=\left(-\beta-\frac{\sqrt{2D}}{\lambda}Z_t\right)dt
 +\sqrt{2D}\,dW_t^*,
\]

\[
dY_t=-\frac{Z_t^2}{2\lambda}dt+Z_t\,dW_t^*-\kappa\,dN_t,
\qquad Y_T=g.
\]

前向式仅用于活动段；年龄/释放继续采用完整混合状态规则。每次触发 Y 下降 κ，正好反映支付的事件费用。反向积分形式为

\[
Y_t=g+\int_t^T\frac{Z_s^2}{2\lambda}ds
 +\kappa(N_T-N_t)-\int_t^TZ_s\,dW_s^*.
\]

这给出一个具有有限 Gaussian 和式解耦场的真实耦合子模型。它的适定构造来自正的显式 ψ 与受控测度，并非仅凭系数 Lipschitz。κ≠0 时仍存在触发边界与终端相遇的角点 (s,x)=(0,0)，所以经典活动 HJB 和导数公式用于 s>0、x>0；初始活动点严格正，终端边界通过局部化和事后支付约定处理，不声称全闭域处处经典光滑。

若改在无控制参考律 P 下写同一个 v(t,S_t)，则二次驱动项的符号相反：

\[
dY_t=+\frac{Z_t^2}{2\lambda}dt+Z_tdW_t-\kappa dN_t.
\]

因此必须声明方程所在的路径律；混用 P 下反向方程和 Q* 下前向漂移会得到错误控制目标。

## 6. 解析导数与可检验恒等式

对 s>0，记 σ=√(2Ds)、z=(βs−d)/σ，φ 为标准正态密度，并令

\[
R(d,s)=e^{\beta d/D}\Phi\!\left(-\frac{\beta s+d}{\sigma}\right).
\]

则

\[
\partial_dG_d(s)=\frac{\beta}{D}R(d,s)-\frac{2\phi(z)}{\sigma},
\]

\[
\partial_{dd}G_d(s)=\left(\frac{\beta}{D}\right)^2R(d,s)
 -\frac{\beta\phi(z)}{D\sigma}-\frac{2z\phi(z)}{\sigma^2},
\qquad \partial_sG_d(s)=f_d(s).
\]

证明是直接求导 CDF，使用 \(e^{\beta d/D}\phi(-(\beta s+d)/\sigma)=\phi(z)\)。对 s≤0，涉及正 d 的上述贡献取零。将各导数代入有限尾和即可得 ψ_x、ψ_xx、ψ_T 和 u*。内部恒等式为

\[
\psi_T=-\beta\psi_x+D\psi_{xx},\quad
V_T=-\beta V_x+DV_{xx}-\frac{D}{\lambda}V_x^2,
\quad u^*=-\frac{\sqrt{2D}}{\lambda}Z.
\]

既有年龄段无需伪造 x 导数。释放前剩余时长未超过剩余不应期时，ψ=1、V=g、Z=u*=0；释放后值由位置 a 的剩余活动时间决定。对既有年龄状态，u=0 直到实际释放，不能将释放后的反馈提前施加。

最优计数分布及能量还可直接读出：

\[
\Pr_{Q^*}(N_T=n)=\frac{q^np_n}{\psi},\qquad
\lambda\operatorname{KL}(Q^*\Vert P)
 =-\kappa\mathbb E_{Q^*}N_T-\lambda\log\psi\ge0.
\]

所以 V=g+κE_{Q*}N_T+λKL(Q*||P)。J(0)=g+κE_PN_T，且由 Jensen 不等式 V≤J(0)。这不是免费改变概率：减少或增加触发所需的漂移能量已经计入同一目标。

## 7. 资格与实施边界

资格应固定正/负/零 β 和 κ、多种 λ、活动/已有年龄/精确释放、多个事件层数，再独立检查概率、倾斜分布、解析导数、HJB 残差、熵能量恒等式与零控制同目标基线。常数终值跨相位一致，是当前明确合同。非一致相位终值、状态运行费用、时钟控制、控制幅度约束、未知观测律和多 cell 交互均不能未经证明继承本解。

D 与控制二次系数之间的匹配有实质作用。换成任意实际费用、有限离散动作或独立控制扩散，指数变换通常不再消去非线性。应用接入必须先验证这些语义是否描述了真实任务；不得为了获得闭式而静默改变实际 NDU 目标。

本子族可以作为解析控制算子、可验证权重编辑的局部对象和独立参考。它提供比只写一个线性 LQ 示例更贴近 HCSN 首达/reset/年龄机制的构造；端到端能力提升仍需独立任务和实际 owner 的执行证据。
