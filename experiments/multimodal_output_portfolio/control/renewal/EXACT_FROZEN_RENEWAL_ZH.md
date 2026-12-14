# 冻结系数下的即时 reset：精确子问题与均值闭合的边界

本节解决一个明确而有限的 Hepta Neuron 子问题。现有训练模型保持原样；新参考不代表重新训练成功，也不把一维常系数结果推广到状态依赖漂移、双边触发、连续适应或全模态生成。

## 当前 Core 实际做了什么

[run_neural_portfolio.py](../neural/run_neural_portfolio.py) 使用 frozen-interval first passage，并在区间末对已经触发的分支置零。设初始电位 v、上阈值 b>v、时间 t、漂移 μ、波动 σ>0，记 d=b−v、s=σ√t。

\[
H(d,t)=\Phi((\mu t-d)/s)+e^{2\mu d/\sigma^2}\Phi((-\mu t-d)/s),
\quad I(d,t)=e^{2\mu d/\sigma^2}\Phi((-\mu t-d)/s).
\]

其 event=H、survive=1−H，电位更新为

\[
v_{\rm end-reset}=(v+\mu t)(1-H)-2dI.
\]

这是吸收边界下未触发分支的无条件终值一阶矩，加上已触发分支在区间末取零。它不是在首次到达时立即 reset 后继续演化到 t 的一阶矩。区分这两种模型不等于宣布现有确定性神经模块在预测任务上无效；后一问题需要配对训练和任务评估。

## 1. 一个可精确处理的 renewal 模型

固定整个区间的 μ、σ、b，令 X_t=v+μt+σW_t，其中 v<b、b>0。每次电位到达 b 即跳到零，之后沿同一 Brownian 增量继续，系数不变。记累计触发数 N_t、重置后电位 V_t。路径上有

\[
V_t=X_t-bN_t,\qquad
\{N_t\ge n\}=\{\sup_{0\le u\le t}(\mu u+\sigma W_u)\ge d+(n-1)b\}.
\]

证明：第一个触发对应 X 首达 b；减去 b 后，下一触发对应 X 首达 2b，依此归纳。有限 t 上连续 Brownian 路径的最大值有限，所以触发数有限。强 Markov 性给出第一次等待时间的 distance=d，此后的独立等待时间 distance=b。负漂移时等待时间可以为无穷，不破坏上述对应。

对非负整数变量使用尾和恒等式，得到

\[
\boxed{\mathbb E N_t=\sum_{n=1}^{\infty}H(d+(n-1)b,t)},\qquad
\boxed{\mathbb E V_t=v+\mu t-b\,\mathbb E N_t.}
\]

第二式只对确定终止时刻取期望，不把随机触发时刻的 Brownian 值当成均值零。下节的尾界保证 N_t 可积。这保留区间内多次触发及触发后剩余时间；一般不能用单个 H(d,t) 代替 E N_t。

## 2. 可计算的级数尾界

保留前 K 项，首个遗漏距离 x=d+Kb。令 a=max(μ,0)t、r=x−a。只要 r>0，

\[
\sup_{u\le t}(\mu u+\sigma W_u)\le a+\sigma\sup_{u\le t}W_u.
\]

Brownian reflection 和 Gaussian Chernoff 界给出

\[
H(x+jb,t)\le 2\exp[-(r+jb)^2/(2\sigma^2t)].
\]

相邻右侧项之比最多为 q=exp[−br/(σ²t)−b²/(2σ²t)]<1，因此

\[
0\le R_K=\sum_{n>K}H(d+(n-1)b,t)
\le B_K:=\frac{2e^{-r^2/(2\sigma^2t)}}{1-q}.
\]

E N 的截断值低估真实值，E V 的截断值高估真实值，电位绝对误差至多 b B_K。选择 K 只需已知参数上界，不需要看 Monte Carlo。实现保留 log B_K，避免把浮点下溢误说成数学零。当前 F64 实现控制解析截断误差；没有为所有特殊函数构造外向舍入区间，不声称机器算术形式证书。

## 3. 独立的 Laplace 关系

对 discount s>0，Brownian first-passage transform 为

\[
\varphi_x(s)=\mathbb E[e^{-s\tau_x};\tau_x<\infty]
=\exp\left[\frac{\mu-\sqrt{\mu^2+2\sigma^2s}}{\sigma^2}x\right].
\]

它可由边界常微分方程 (σ²/2)f''+μf'=sf，取负无穷端有界解和目标边界值 1 得到。非负 Fubini 和独立等待时间进一步给出

\[
\boxed{\int_0^{\infty}e^{-st}\mathbb E N_t\,dt
=\frac{\varphi_d(s)}{s[1-\varphi_b(s)]}.}
\]

这与逐时刻 CDF 级数是不同计算路线。实现使用有理化表达避免 μ−√(μ²+2σ²s) 的消去误差。

## 4. NDU 必须保留所使用收益的 law

若每次事件收益 R≥0、风险参数 η≥0，则对 z=e^{−ηR}∈[0,1]，

\[
\mathbb E z^{N_t}=1-(1-z)\sum_{n\ge1}z^{n-1}H(d+(n-1)b,t).
\]

由 P(N=n)=P(N≥n)−P(N≥n+1) 直接 telescoping 即得。取 −log/η 得到这个事件收益的 entropic CE。η→0 时恢复 R E N。前 K 项 PGF 遗漏量至多 (1−z)z^K B_K；PGF 下界为正时可把截断界传到 CE。

这里的 R 不是语义正确率、跨模态一致性或人类效用。若 payoff 依赖终值 V、触发时间及其他状态，仍须它们的联合 law。电位均值或平均触发数的 CE 不能代替随机终值的 CE。

## 5. 区间算子精确不等于均值递归闭合

取 μ=0。起点 v<b 时，下一段触发概率

\[
p(v)=2\Phi((v-b)/(\sigma\sqrt t)),\qquad
p''(v)=\frac{2(b-v)}{(\sigma\sqrt t)^3}\phi((v-b)/(\sigma\sqrt t))>0.
\]

所以非退化初始电位分布与位于其均值的点质量，即使 E V 相同，下一段触发概率也不同：Jensen 给出 E p(V)>p(E V)。例如 v=±1/2 等概率与 v=0，在 b=σ=t=1 时满足条件。这个反例不需要拟合。

新的 renewal 一阶矩也不能使只存均值的跨段状态自动成为精确 Markov sufficient statistic。完整物理过程需要分布、足够统计量（若存在）、有误差控制的滤波近似或实际事件路径。若 drift/gate/adaptation 随状态或事件改变，固定系数的独立同分布等待时间推导失去适用条件。

## 实现边界

[renewal_reference.py](renewal_reference.py) 提供冻结参数的 first-passage、renewal mean、Laplace transform、精确等待时间计数采样和事件收益 CE。负漂移采样先以 exp(2μd/σ²) 判断最终是否到达，条件于到达时使用正漂移 |μ| 的 inverse-Gaussian law；零漂移使用 d²/(σ²Z²)，Z 为标准正态。

先验证这些窄模型恒等式和尾界，再量化原 checkpoint 所进入的冻结区间参数。即便区间差异较大，也只能证明两种动力学不同；能否提高任务质量，仍需另行冻结的配对训练与评价。视频、自然媒体生成、全局控制以及 Hepta 连续适应的证明没有由本节替代。
