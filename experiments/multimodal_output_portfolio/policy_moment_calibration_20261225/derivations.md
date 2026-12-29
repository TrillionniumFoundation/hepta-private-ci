# 有限策略指数矩校准：从真实联合净回报到可审查的策略采纳

日期：2026-12-25。科学范围是固定有限策略类的独立统计评价及一类固定可见门控的平均误差。没有新的自然媒体训练、posterior 学习、生产采纳或全局参数最优性结果。

## 1. 与现有 Hepta 研究的关系

本轮复读的固定主线为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`，研究快照为 `887c7e8139cacac1f154e58485311b3a47608164`。原 conditional-target 模块已经实现：有限 `(label,image)` 联合目标律、先在终端积分未知目标再进入中间非 entropic 递归、完整物理/actor/target-law VJP、singleton 退化、112 次差分与 17 项非法调用拒绝。原模块也已证明共同 joint support 下的 TV 风险半径和 root 传播界。这些均不是本次新贡献。

当前 `VisibleMomentCritic` 已拟合可见状态到每个行动的指数矩，推理入口不收真实标签；它明确指出 clipping 只限制值域，不能给出预测误差。新模块直接接续这个缺口：无需先恢复连续媒体的完整条件分布，可以独立评价有限个实际部署策略所对应的指数矩，并给出候选选择和固定门控的统计误差界。

在严格连续的目标模型下，有限经验原子分布与无原子的真实分布可互相奇异，从而 TV 为 1；用有限数据估计一个完整高维 posterior 后强求有用 TV 界往往过强。实际 uint8 媒体处于有限域，不能据此断言其 TV 必为 1，但有限支持覆盖不足仍可能使 TV 界无信息。这里改为控制任务实际需要的有界矩，既不证明完整 posterior 正确，也不伪称模型校准已经完成。

## 2. 固定什么，采集什么

在看评价数据前固定：

1. 有限候选集合 `π_0,…,π_(K−1)`，包括真实可执行的静态 bypass；候选可以包含已冻结的 encoder、Hepta、decoder、critic 和动态停止政策。
2. 联合外部评分与费用合同、所有必需输出、合法行动/预算、风险参数 `η>0`、完整净回报的总体界 `[L,U]`。
3. 评价分布、独立请求/目标的抽样方式、检查样本数 `n_1<…<n_M`、总失败概率 `α`，以及 Hoeffding 或 empirical Bernstein 中的一种。

对独立请求 `D_i`，完整执行策略 `π_k` 后得到

\[
R_{ik}=G(Y_i,\mathrm{all\ actual\ outputs}_{ik})-C_{ik},\quad L\le R_{ik}\le U.
\]

`C_ik` 必须包括部署合同规定的 encoder、控制、refinement、解码、在线评价及其他实际费用。离线训练和独立评测的总成本另列，不能默默当作每次部署推理都发生。硬预算仍由执行器维护；此处的 utility cost 不是抽象 MAC 到真实延迟的自动换算。所有成本先按原发生语义进入完整净回报，再取指数。不同策略使用同一请求，可以采用共同随机数；同一行的候选列相关不影响以下结论，**不同请求行必须满足独立同分布假设**。

定义

\[
a=e^{-\eta(U-L)},\quad W=1-a,\qquad
X_{ik}=e^{-\eta(R_{ik}-L)}\in[a,1],
\]

\[
\mu_k=E[X_{ik}],\qquad J_k=L-\eta^{-1}\log\mu_k.
\]

可以用给定独立请求与目标后的、对该策略**实际物理随机律**精确积分得到的条件矩作为一行观察量，迭代期望确保其均值仍为 `μ_k`。这里应积分 `exp(−ηR)`，而不是对平均回报取指数；拟合 critic 自己输出的预测不能冒充真实观察量。

同一个请求的多个输出、像素、模态或重复 rollout 不是独立请求。若要复用它们，应先按完整真实随机律组成一个请求级有界矩，不能把 64 个像素或 21 条共享树路径当作 64 或 21 个独立数据行。

## 3. 同时值区间

第 `r` 个预声明检查分配 `α_r=α/M`。值区间使用本次失败预算的一半；每个候选每一侧分配

\[
\delta_v=\frac{\alpha_r}{4K}.
\]

记样本均值为 `\bar X_k`，无偏样本方差为

\[
s_k^2=\frac1{n-1}\sum_i(X_{ik}-\bar X_k)^2.
\]

Hoeffding 半径为

\[
r_k^{H}=W\sqrt{\frac{\log(1/\delta_v)}{2n}}.
\]

另一种事先固定的选择使用 Maurer–Pontil（COLT 2009）Theorem 4 经仿射缩放后的半径：

\[
r_k^{EB}=\sqrt{\frac{2s_k^2\log(2/\delta_v)}n}
  +\frac{7W\log(2/\delta_v)}{3(n-1)}.
\]

实现保留 Theorem 4 的 `log(2/δ)` 因子，然后自行作 union bound，未利用转录中可能省略常数的摘要。`n≥2` 是接口条件。将区间截到已声明真实值域：

\[
\ell_k=\max\{a,\bar X_k-r_k\},\qquad
u_k=\min\{1,\bar X_k+r_k\}.
\]

同一次检查上，以至少 `1−α_r/2` 的概率，所有 `μ_k∈[ℓ_k,u_k]` 同时成立。因为负 log 递减，CE 区间的端点顺序为

\[
J_k\in[L-\eta^{-1}\log u_k,\;L-\eta^{-1}\log\ell_k].
\]

这个同步事件允许之后从这 `K` 个冻结策略中选择，包含按样本自适应选赢家。它不允许看评价数据后新造候选、改变评分、删掉失败种子，或在两种界之间事后选更小者而不给额外 union budget。

## 4. 配对净改善，保留真实 baseline

基线记作 `b`，令

\[
D_{ik}=X_{ik}-X_{ib}\in[-W,W],\quad d_k=E D_{ik}=\mu_k-\mu_b.
\]

配对保留同一请求下的难度相关性。对 `K−1` 个非基线候选，每个单侧上界分配

\[
\delta_p=\frac{\alpha_r}{2(K-1)}.
\]

将上一节的单侧半径作用于范围宽度 `2W` 的 `D_ik`；empirical Bernstein 使用其**配对差值方差**，而不是两个样本方差相加。得到 `d_k≤\bar D_k+r_k^D`。

若 `\bar D_k+r_k^D<0`，则在对应事件上 `μ_k<μ_b`，所以 `J_k>J_b`。实现从全部满足该条件的冻结候选中，按 `u_k` 最小、再按冻结顺序选择；若没有候选通过，就保留基线。费用已经进入 `R_ik`，此处不得再次扣同一控制费。

值区间与配对事件的总失败概率至多 `α_r`。再对预声明的 `M` 次检查作 union bound，总失败概率至多 `α`。因此可以在这些检查点任意停止；它不是任意时刻都有效的无限时间置信序列。`EvaluationSession` 防止重复 ID、缺列、额外检查和修改历史行等常见错误，但 ID 不证明 iid，进程对象也不认证数据隔离。

## 5. 任意选中候选的类内 regret

在同步值事件上，对任何数据选择的候选 `s`，有

\[
\max_k J_k-J_s
=\eta^{-1}\log\frac{\mu_s}{\min_k\mu_k}
\le\eta^{-1}\log\frac{u_s}{\min_k\ell_k}.
\]

这也是接口输出的 `selected_class_regret_upper`。它比较冻结有限策略类，不能推成所有神经参数或任意文本/音频输出的全局最优。区间宽时结果可以无信息；保留 baseline 不等于 baseline 已是全类最优。

## 6. 固定 critic 的平均误差也可控制可见门控

还可以针对一个更明确的部署结构给出独立的平均误差界。设每个候选都是完整可执行的固定策略，部署仅在开始时依据可见输入 `x` 选择一个候选，之后执行它。所有候选在所有被评价输入上均合法，菜单相同；门控成本已包括在候选净回报中。令

\[
m_k(x)=E[X_k\mid x],\qquad
g(x)\in\arg\min_k\widehat m_k(x),\qquad
k^*(x)\in\arg\min_k m_k(x).
\]

`\widehat m` 是校准前固定的、只读取可见输入的函数。逐点有

\[
m_{g(x)}(x)-m_{k^*(x)}(x)
\le |m_g-\widehat m_g|+|\widehat m_{k^*}-m_{k^*}|
\le2\sqrt{\sum_k(\widehat m_k-m_k)^2}.
\]

第一步来自 `\widehat m_g≤\widehat m_(k*)`，第二步来自最大坐标误差不超过二范数。对 `x` 求期望，再用 Jensen/Cauchy–Schwarz：

\[
\mu_g-\mu_{k^*}\le
2\sqrt{E_x\sum_k(\widehat m_k(x)-m_k(x))^2}.
\]

独立校准时观察实际有界矩 `X_ik`，计算

\[
Z_i=\sum_k(\widehat m_k(x_i)-X_{ik})^2\in[0,KW^2].
\]

预测与真实条件均值之间的平方偏差满足

\[
E[(\widehat m_k-X_k)^2\mid x]
=(\widehat m_k-m_k)^2+\operatorname{Var}(X_k\mid x).
\]

因此对总体 `E Z_i` 的任一有效上界 `S`，同时是总体条件平方偏差之和的上界。用相同的单侧 Hoeffding 或 empirical Bernstein，范围宽度改为 `KW²`，即可得到

\[
\mu_g-\mu_{k^*}\le B:=\min\{W,2\sqrt S\},\quad
J_{k^*}-J_g\le\min\{U-L,\eta^{-1}\log(1+B/a)\}.
\]

`calibrate_frozen_critic` 实现这一界，使用**另行明确给出的失败概率预算**；若与策略采纳界一起使用，总失败概率应再相加。该界允许 critic 在某些输入上误差较大；它不提供逐输入置信区间。条件噪声方差使界保守，不能通过删掉坏目标或平均掉真实目标风险来改善它。

这项证明只覆盖 root 门控完整策略，或已明确冻结后续执行政策的一次 action。多步动态 critic 会改变状态访问分布，并引入各阶段 continuation 误差；不能把上述一次菜单界直接贴到整个一般非 entropic NDU。

## 7. 一般递归 NDU 与 terminal CE 的边界

真实终端净回报的指数矩对应 terminal entropic CE。原 Hepta 的非现金平移隐式 driver 不能一般展平为这个量。代码因此显式区分：

- `joint_net_return`：独立实际完整净回报，或其真实条件指数矩。
- `exact_conditional_recursive_value`：如果外部已针对固定真实条件律**精确**求得每个 context 的递归值 `V_k(x)`，且其范围已知，才可将这些独立 context 值用于最外层的 root CE 校准。

第二类并不说明 sampled terminal payoff 是 `V_k(x)` 的无偏估计。拟合 posterior、近似 Bellman、有限内层 Monte Carlo 的偏差都需要另行控制。若外部有可证明且对所有候选/输入统一成立的 `|V−Vhat|≤ε`，可以用 CE 的 sup-norm 1-Lipschitz 性将区间各扩展 `ε`；现接口不虚构这个 `ε`。

非 entropic 递归的未来成本仍应按原发生节点进入 backup，不能全部从根统一后扣。`net_return` 只适用于第一类完整终端净回报合同；第二类值应由原递归求解器自行按合同结算。

## 8. 三个必要的反例

**总体校准不等于有用的条件 critic。** 两种等概率输入下，真实矩分别为 `(0.2,0.8)` 和 `(0.8,0.2)`，预测恰好交换。每个 action 的总体平均误差为零，但贪心选择每次都取到真实矩 `0.8`，可见最优每次取 `0.2`。`η=4` 下 CE regret 为 `log(4)/4≈0.34657359`。新平均平方误差接口能保留这一条件误差，普通平均残差不能。

**平均费用后移会反转排序。** 某候选 gross reward 固定 `0.83`，实际费用等概率为 `0` 或 `0.4`。真实 CE 为约 `0.55731161`，低于固定净回报 `0.6` 的基线。把平均费用 `0.2` 放到风险运算之后会算成 `0.63`，错误地把该候选排在基线上方。

**哈希与接口不能恢复数据独立性。** 看完评价 ID 后构造“只在这批 ID 上得满分”的候选，会有极好的经验矩和很差的总体矩。资格用一个有限域反例明确展示：错误地把这种候选当固定策略送入 API，数值界可以错误支持它；输出始终标明 `assumptions_checked_by_api=false`。正确做法是先固定候选，再取得独立评价数据。

## 9. 资格和后续接线

本地资格不读取任何 benchmark 或自然媒体。它完整枚举两种置信公式、5 个样本数、5 个 Bernoulli 参数的 50 个有限分布配置，共 6,870 个 Binomial 计数结果；同一计数代表所有等价序列，因此不是少量 Monte Carlo 估计覆盖率。独立概率求和验证同步事件及选择后 regret，并保留错误采纳概率。另检查固定 critic 平均误差、费用与数据泄漏反例和非法 API。

实际接线宜将生成器/critic/输出合同冻结为完整候选，对新的独立请求采集完整实际联合结果。已有反复查看的 validation 可以继续用于开发诊断，但不应改称新独立确认数据。这个模块提供采纳依据与保守回退；只有接入真实输出并取得符合前提的数据，才可能给出自然多模态净收益结论。

上述概率定理在实数中成立。实现使用 Python binary64 与 `math.fsum` 求值，没有向外舍入或全域浮点误差证明；资格覆盖的是列出的有限配置。代码把实际允许输入的 `[computed_floor,1]` 数值区间作为必须覆盖的范围，其 width 取稳定 `expm1` 估计与 `1−computed_floor` 的较大者；独审发现 `η(U−L)=6e−17` 时只用前者会把实际允许区间宽度低估为约54%，现已修复并加入端点回归。`floor` 舍入为1的情形直接拒绝。这些措施不证明近零风险下 CE 反变换的精确性；理想实数效用与二进制观测效用的差异仍需数值误差控制。不得将计算出来的近零边界称为机器形式化保证。

## 参考来源

- Andreas Maurer and Massimiliano Pontil. *Empirical Bernstein Bounds and Sample Variance Penalization*. COLT 2009，Theorem 4 与有限类 union bound：[正式会议原文](https://www.learningtheory.org/colt2009/papers/012.pdf)。本模块采用其单侧不等式，经范围缩放并单独分配尾概率；没有声称新发明该不等式。
- Darrell Duffie and Larry G. Epstein. *Stochastic Differential Utility*. Econometrica 60(2), 353–394, 1992：[作者原文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。用于区分递归偏好与单一终端 CE，具体有限代码正确性来自本模块的推导与资格。
- Nicole Bäuerle and Ulrich Rieder. *Partially Observable Risk-Sensitive Markov Decision Processes*. Mathematics of Operations Research 42(4), 1180–1196, 2017：[正式 DOI](https://doi.org/10.1287/moor.2016.0844)，[作者公开版本](https://arxiv.org/abs/1504.03530)。隐藏状态下的风险敏感充分状态一般需包含累计成本信息，不能把普通 posterior 自动当成所有递归偏好的完整状态。
