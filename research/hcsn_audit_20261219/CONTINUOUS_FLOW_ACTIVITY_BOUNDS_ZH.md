# 输入驱动的连续边界网络：持续发放的充分条件

## 1. 从常系数结果到有输入的网络

平稳 QVI 的正 gap 模型只有在漂移为负时才有严格正长期发放率。真实网络的输入、跨 cell 反馈和边界会随时间变化，不能直接把各时刻的常系数公式拼成一个全局最优随机控制解。本稿解决一个较具体的问题：在非独立、非平稳且可依赖过去事件的反馈下，怎样保证不会永久停止发放，并给出长期活动量的上下界。

以下给出充分条件和证明，没有执行模拟、求根或新训练；也不宣称这些条件为必要条件。

## 2. 精确模型与假设

设所有过程适应同一满足通常条件的过滤，W 为该过滤下的 Brownian 运动。考虑一个 cell 的连续边界 b(t)。在主动期，其状态 X 与边界的 margin S=X−b 满足

\[
dS_t=m_t\,dt+\sigma_t\,dW_t,\qquad S_t>0.
\]

这里 b 在主动期绝对连续，若 X 的漂移为 α，则 m=α−ḃ。m、σ 为逐步可测过程，可依赖过去输入、其他 cell 的历史和自身状态；要求已有适定的因果过程，且主动期几乎处处满足确定常数界

\[
-M\le m_t\le-\delta<0,\qquad |\sigma_t|\le\bar\sigma,
\quad 0<\delta\le M<\infty,\quad0<\bar\sigma<\infty.
\tag{1}
\]

在 S 首次到达 0 时记一次事件。第 k 次事件时刻为 T_k；随后等待不应期 r_k，再把 margin 重置为 L_k。设 r_k 在 T_k 已确定，重置时刻 A_k=T_k+r_k 为停止时刻，L_k 在 A_k 可观测，并有

\[
0<r_{\min}\le r_k\le r_{\max}<\infty,\qquad
0<\ell_{\min}\le L_k\le\ell_{\max}<\infty.
\tag{2}
\]

不应期内不重复记事件。记从 A_k 到下一次命中的主动时间为 τ_k，则 T_{k+1}−T_k=r_k+τ_k。条件 (1) 作用于 margin 漂移，不只是 X 的漂移；不能忽略快速移动边界的贡献。这里不允许主动期边界发生未建模的跳跃。

初始化须明确：本定理从一个几乎必然有限的初始事件停止时刻 \(T_0\) 开始。该有限初始时间不要求有有限期望。例如，若先从一个几乎必然有限的主动起点、可在起点观测且有确定有限上界的正 margin 开始，并使式 (1) 在该初始主动期成立，则第 3 节的条件均值论证先保证首次事件 \(T_0\) 有限。仅约束事件之后的 reset/refractory，并不能单独保证系统已经启动。

本稿首先条件于一个主动期的起点 A，令其初始 margin 为 L。未来系数可以持续依赖过去，因此后文不使用周期独立或同分布假设。

## 3. 首达均值的条件界

令 τ=inf{t≥0:S_{A+t}=0}。在移位过滤 \(\mathcal G_t=\mathcal F_{A+t}\) 下，A 为有限停止时刻，停止随机积分的二次变差在每个有限 t 不超过 \(\bar\sigma^2t\)，因此它是平方可积 martingale，且在 \(\mathcal F_A\) 下的条件均值为零。对 τ∧t 停止，连续路径与首次命中的定义使停止后的 S 非负，故

\[
0\le\mathbb E[S_{A+(\tau\wedge t)}\mid\mathcal F_A]
=L+\mathbb E\!\left[\int_0^{\tau\wedge t}m_{A+s}\,ds\mid\mathcal F_A\right]
\le L-\delta\mathbb E[\tau\wedge t\mid\mathcal F_A].
\]

单调收敛给出 E[τ|F_A]≤L/δ，所以 τ 几乎必然有限。由于噪声有界且 Eτ 有限，停止后的随机积分在 L² 收敛；漂移积分由 Mτ 控制，在 L¹ 收敛。于是可以在完整首达时刻取条件期望，得到

\[
L=-\mathbb E\!\left[\int_0^\tau m_{A+s}\,ds\mid\mathcal F_A\right],
\qquad
\boxed{\frac L M\le\mathbb E[\tau\mid\mathcal F_A]\le\frac L\delta.}
\tag{3}
\]

这个等式所需的停止积分可积性已由前一步建立，并非直接对未知均值的首达时刻套用可选停止。

## 4. 统一尾部和二阶矩

设停止 martingale 为 Z_t=∫_0^{t∧τ}σ_{A+s}dW_{A+s}，其二次变差不超过 σ̄²t。在事件 {τ>t} 上，0<S_{A+t}≤L−δt+Z_t。因此当 t>ℓ_max/δ 时，指数 martingale 界给出

\[
\mathbb P(\tau>t\mid\mathcal F_A)
\le\exp\left[-\frac{(\delta t-\ell_{\max})^2}{2\bar\sigma^2t}\right].
\tag{4}
\]

具体而言，对任意 θ>0，条件指数矩不超过 exp(θ²σ̄²t/2)；在 θ=(δt−ℓ_max)/(σ̄²t) 处取得式 (4)。有界的二次变差保证此有限时间指数矩论证成立，即使系数依赖其他 cell 的过去也不需要独立性。

取 t0=2ℓ_max/δ、a0=δ²/(8σ̄²)，则 t≥t0 时尾概率不超过 exp(−a0t)。因此

\[
\mathbb E[\tau^2\mid\mathcal F_A]
\le t_0^2+2e^{-a_0t_0}\left(\frac{t_0}{a_0}+\frac1{a_0^2}\right)=:C_2<\infty.
\tag{5}
\]

上式只是方便使用的统一充分界，未声称最优。由于停止时刻满足
\(\mathcal F_{T_k}\subseteq\mathcal F_{A_k}\subseteq\mathcal F_{T_{k+1}}\)，
对 \(D_k=r_k+\tau_k\) 使用平方不等式和条件期望的塔式法则可得
\[
\mathbb E[D_k^2\mid\mathcal F_{T_k}]
\le2r_{\max}^2+2C_2=:C_D<\infty.
\]
这是下文 martingale 差分所需的统一条件二阶矩界。

## 5. 无独立周期假设的长期活动界

令 F_k=\mathcal F_{T_k}、a_k=E[D_k|F_k]。对主动期起点先用式 (3)，再对 F_k 取条件期望，得到

\[
d_-:=r_{\min}+\ell_{\min}/M
\le a_k\le
d_+:=r_{\max}+\ell_{\max}/\delta.
\tag{6}
\]

\(D_k\) 是 \(F_{k+1}\) 可测的，而 \(a_k\) 是 \(F_k\) 可测的。
因此 \(\Delta_k=D_k-a_k\) 满足
\(\mathbb E[\Delta_k\mid F_k]=0\)，是相对于事件时刻过滤的 martingale difference。
由 \(\mathbb E[\Delta_k^2]\le C_D\)，有
\(\sum_k\mathbb E[\Delta_k^2]/(k+1)^2<\infty\)。
于是部分和 \(\sum_{k=0}^{n-1}\Delta_k/(k+1)\) 是一致平方可积的 martingale，
几乎必然收敛；Kronecker 引理给出

\[
\frac1n\sum_{k=0}^{n-1}(D_k-a_k)\longrightarrow0
\quad\text{a.s.}
\]

所以 d_-≤liminf T_n/n≤limsup T_n/n≤d_+，有限初始时间不影响极限。各 τ_k 几乎必然有限，且 r_min>0 排除有限时间内事件无限累积，因此事件序列永久延续并有 T_n→∞。

以 N(t) 表示截至 t 的事件计数，在 T_n≤t<T_{n+1} 间夹逼并取倒数，得到

\[
\boxed{
\frac1{r_{\max}+\ell_{\max}/\delta}
\le\liminf_{t\to\infty}\frac{N(t)}t
\le\limsup_{t\to\infty}\frac{N(t)}t
\le\frac1{r_{\min}+\ell_{\min}/M}}
\quad\text{a.s.}
\tag{7}
\]

这个结论保证严格正的持续活动，并控制最高长期活动量。它没有假设平均条件周期长度收敛，因此不能把 liminf/limsup 擅自改成一个唯一极限。若进一步有 n^−1∑a_k→d，则 N(t)/t→1/d。

对于常系数 µ<0、固定 gap ℓ 和不应期 r，取 δ=M=−µ，所有上下界合并为 ν=[r+ℓ/(−µ)]^−1，恢复此前解析公式。这只是符号一致性核对，没有新增数值运行。

## 6. 对 Hepta 连续边界接口的用途

一个明确的运行时约束是用有界因果控制器参数化 margin 漂移，例如 m=−δ−(M−δ)sigmoid(g)，并把 reset gap 与不应期限制在式 (2) 的区间。若 X 的漂移单独参数化，则应同时控制 α−ḃ；只约束 α 不足以保证式 (7)。来自其他 cell 的边界信号需要符合本稿连续、绝对连续及适定性前提，突跳和即时代数回路不能直接纳入。

这些约束可以支持带输入和历史反馈的持续发放，而无需把每个周期假定成独立同分布。代价是它们限制了控制器可选择的动力学；此模型也不适合未经修改地描述需要永久静默的 cell。

常系数 Call/Risk 可以继续作为局部读出或受控特征，但在上述自适应动力学下，旧常系数表达式一般不再是实际首达变换或全局最优价值。若需要这些物理语义，仍须求解对应时变/扩展状态问题。式 (7) 同样没有证明跨 cell 群体密度由两个均值闭合、BP 在每个事件交界可微、任务损失下降或硬件能耗下降。

本稿把“时间齐次解析值存在”和“受输入驱动的网络持续发放”分成两个可核查问题，并给出后者的一组具体充分条件。数值接口、耦合动态实验和任务比较尚需各自验证。
