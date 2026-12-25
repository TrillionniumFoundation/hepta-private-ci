# 平滑 Risk 通道的首达含义与双通道方程

本补充为已有 Call/Risk 核给出一个精确随机解释。它采用本仓新建的固定边界扩散模型；不把结果归给 He–Xiong 原文，也不把平滑 Risk 当作未经修改的金融 put。[He–Xiong 的正式论文](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)提供自由边界和价值匹配的方法，神经元的 reset、等待和下面的收益泛函由本研究另行定义。

## 1. 折现首达变换

活动状态的正 margin 从 s>0 出发，满足

\[
dS_t=\mu\,dt+\sqrt{2D}\,dW_t,\qquad
\tau=\inf\{t\ge0:S_t=0\},\qquad D>0,\quad\rho>0.
\]

当 μ>0 时，τ 可以为无穷；以下期望都在 τ<∞ 上取值。记

\[
\Delta=\sqrt{\mu^2+4D\rho},\qquad
\lambda=\frac{\mu+\Delta}{2D}>0,
\qquad D\lambda^2-\mu\lambda=\rho.
\]

吸收半线的生成元为 \(\mathcal L=D\partial_{ss}+\mu\partial_s\)。有界解满足

\[
(\mathcal L-\rho)\psi=0,\qquad\psi(0)=1,
\qquad\psi(\infty)=0,
\]

因此

\[
\psi_\rho(s)=\mathbb E_s[e^{-\rho\tau};\tau<\infty]
=e^{-\lambda s}.
\tag{1}
\]

这是固定边界的真实折现首达量。它的右导数为 −λ，因此如果在 s≤0 取立即事件值1，接缝只有连续性，不能声称 C¹。

## 2. Risk 是首达值与折现敏感度的精确组合

固定 μ、D，对ρ求导。因为在任意正ρ的邻域内，\(t e^{-\rho t}\) 有共同可积的常数上界，可以在期望内求导，即使未折现的平均首达时间不存在：

\[
-\partial_\rho\psi_\rho(s)
=\mathbb E_s[\tau e^{-\rho\tau};\tau<\infty]
=\frac{s}{\Delta}e^{-\lambda s},
\qquad \partial_\rho\lambda=\Delta^{-1}.
\tag{2}
\]

定义已有平滑核

\[
\boxed{
P_\rho(s)=\psi_\rho(s)-\lambda\Delta\,\partial_\rho\psi_\rho(s)
=\mathbb E_s[(1+\lambda\Delta\tau)e^{-\rho\tau};\tau<\infty]
=(1+\lambda s)e^{-\lambda s}.}
\tag{3}
\]

式(3)是精确等式，不需要将风险信号当成任意 sigmoid。它同时保留首达折现值和对折现的暴露；系数 λΔ 在该定义中由同一固定生成元与ρ决定。它没有把普通违约概率、普通 put 或更新后多次事件的计数改称为同一个量。

P 的一个路径收益可能超过1，因为 λΔ=ρ+Dλ²>ρ；因此不能从路径收益逐点上界来证明 P≤1。其期望的闭式表达给出

\[
0<P_\rho(s)\le1,\qquad
P_\rho'(s)=-\lambda^2s e^{-\lambda s}\le0,
\quad P_\rho(0)=1,\quad P_\rho'(0+)=0.
\]

在 s≤0 延拓为1后，P 在实轴为 C¹、一般不是 C²；右二阶导数在0为−λ²，左侧为0。零斜率源于首达值与其敏感度的特定组合，并非原首达概率已自动光滑。

## 3. 等价的带源项价值方程

直接代入或对(1)的方程求ρ导数，得

\[
\boxed{(\mathcal L-\rho)P_\rho(s)
=-\lambda\Delta e^{-\lambda s},\qquad s>0.}
\tag{4}
\]

因此还可以写成

\[
P_\rho(s)=\mathbb E_s\left[
e^{-\rho\tau}\mathbf1_{\{\tau<\infty\}}
 +
\int_0^\tau e^{-\rho t}\lambda\Delta e^{-\lambda S_t}\,dt
\right].
\tag{5}
\]

对τ=∞的路径，终端项为0而积分延续至无穷。运行项有界且ρ>0；停时截断后的折现终端项有界趋于0，保证 Feynman–Kac 表达合法。其有界解由吸收边界和无穷处的条件唯一确定。式(5)给出了一个明确的“首达支付＋接近边界的折现占据奖励”解释。

不要把零斜率作为额外独立边界条件去任意求解一个已经指定收益的二阶 ODE：这里收益、闭式解与零斜率是共同构造后相容的。改变运行奖励时，零斜率通常不再成立。

## 4. Call surplus 与风险核共享同一生成元

令 g=a/ρ>0，已有 Call surplus 为

\[
C_\rho(s)=\frac g\lambda[\lambda s+e^{-\lambda s}-1],
\qquad s>0;
\quad C_\rho(s)=0\ (s\le0).
\]

它满足

\[
C_\rho(0)=C_\rho'(0+)=0,\qquad
C_\rho'(s)=g(1-e^{-\lambda s}),\qquad
C_\rho''(s)=g\lambda e^{-\lambda s}>0,
\]

以及

\[
(\mathcal L-\rho)C_\rho
=g\mu+\frac{g\rho}{\lambda}-g\rho s.
\tag{6}
\]

所以两个通道确实具有同源解析微分结构，但代表不同的收益泛函。Call 的常数项和原始收益中心、自由边界及干预值之间的关系，仍须由完整 stationary reset-QVI 的 value matching 确定；单有 C(s) 的形状无法确定最优 b。

对任意标量读出

\[
z=w_CC_\rho(s)+w_PP_\rho(s),
\]

固定物理参数时，精确状态导数就是

\[
\partial_s z=w_Cg(1-e^{-\lambda s})-w_P\lambda^2s e^{-\lambda s}
\quad(s>0),
\]

在阈值为0。若传播的是 b 或 margin s=x−b，还必须继续传播 b 的导数。对真正的事件率、时间延迟、reset 源和不应期状态，也要使用相应过程的梯度；双通道 C¹ 性不能替代这些项。

## 5. 移动边界和群体模型中的使用范围

式(1)–(5)的τ是**保持当前边界为常数**的首达时间。对随输入和网络历史变化的 b(t)，把 P(x−b(t)) 作为当前状态观测量是一个清楚的模型定义，但它一般不等于未来移动边界首达时间的同一收益泛函。后者依赖整条未来边界路径。

群体控制器使用的是 \(\int P(x-b(t))p(x,t)dx\)，并在不应期令两个通道为0。其风险均值还乘了活动概率：固定负漂移时，真实稳态总体 Risk 随 reset gap 呈单峰；这与单个活动状态的 P 单调递减不矛盾。稳态均值和完整频域响应见 [稳态奖励](qvi_stationary_population_v1/STATIONARY_REWARD_ZH.md) 与 [小信号解析解](qvi_stationary_population_v1/SMALL_SIGNAL_ZH.md)。

本补充把风险核的语义、方程和接缝条件联系起来，没有增加一般非平稳 QVI 已解、全模态训练已完成或免 BP 泛化的结论。
