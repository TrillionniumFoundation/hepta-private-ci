# 递归生成梯度、精确 TV 模数与 Emit 接线条件

日期：2026-12-24，America/New_York。主干审查基线：`fd736034772fe27e3b7717aca8883909eea30843`。

本补充把已存在的正风险递归梯度落实为可执行 NumPy 原语，并补充可用于动作区间的精确范围模数。原始目标仍是 encoder 初值、Hepta 微观动力学和多模态 decoder 的共同训练与反馈推理。当前交付关闭的是梯度原语及数值核验子项；自然四模态训练、真实联合律校准和生产采用需要另外的执行证据。

## 1. 已核对的模型与增量

以下来源均按固定版本读取，而非根据旧的研究摘要推定：

| 来源 | 既有内容 | 本次使用范围 |
|---|---|---|
| [NDU 原文][NDU] | 偏好形成状态与控制、资源费用、递归效用；另有有界数据下二次 Z 风险扩展 | 生成 latent 与偏好状态分开；一般 NDU 与本固定 eta 特例分开 |
| [主干理论][T] | 完整状态、BSDE/HJB 条件、Merton 类比、联合律、冻结 continuation 误差 | 保留这些条件与 profile，不改写既有接口的含义 |
| [分阶段数据证明][F] | 在本层独立于随机 continuation 的条件下，同时动作残差及两条归纳 | 本次未发现代数反例；阶段独立与全动作覆盖仍需实际采样机制 |
| [生成器梯度][G] | payoff、概率、prior 与连续状态 VJP；共享参数、停止、支持和 envelope 条件 | 式 (1)–(14) 转成可调用原语，并独立差分核验 |
| [原生接线说明][I] | MP1 owner、完整状态与动作映射、Emit 外部终值、decoder reserve | 强化 Emit 的效用 profile 条件与数值误差边界 |

原文中控制 preference formation 的参数，与训练共享网络权重的参数，属于不同层次的变量。使用一个神经 utility head 不会自动实现原文的内生形成机制。Merton 提供动态控制组织方式；一般多模态生成的非凸控制与训练不因此获得逆协方差闭式或全局参数最优保证。[NDU][T]

## 2. 本次实现的递归与导数

固定合法动作集合、正概率有限事件支持、正风险参数 eta 和正温度 tau。动作 a 的事件 j 保留即时 outcome、折扣与真实后继的联合配对：

\[
F_{aj}=r_{aj}+\beta_{aj}V_{aj},\quad
p_{aj}=\operatorname{softmax}(\ell_a)_j,\quad
Q_a=-\eta^{-1}\log\sum_jp_{aj}e^{-\eta F_{aj}}.
\]

beta 可由声明的随机时长 profile 得到，例如 exp(-rho duration)。此式定义的是逐节点递归；一般不能把它解释为同一 eta 对折扣总回报的一次终局 CE，也不能把 beta 移到 CE 外面。[G]

令风险信用权重

\[
w_{aj}=\frac{p_{aj}e^{-\eta F_{aj}}}{\sum_kp_{ak}e^{-\eta F_{ak}}}.
\]

对固定支持求导，得到

\[
\frac{\partial Q_a}{\partial F_{aj}}=w_{aj},\qquad
\frac{\partial Q_a}{\partial\ell_{aj}}=\frac{p_{aj}-w_{aj}}{\eta}.
\]

第一项传播连续 payoff 路径；第二项处理真实事件分布随权重变化。两条路径可以共享 encoder/body 参数，应按链式法则相加。仅对 frozen-law continuation 求导会漏掉第二项。w 是信用权重，生成器仍使用 p 抽样；改用 w 抽样会改变物理模型。

在已明确采用 CE 内路径费用 tau log(pi/pi0)、且每个节点能自由优化动作概率的特例下：

\[
V=\tau\log\sum_a\pi_{0a}e^{Q_a/\tau},\quad
q_a=\pi_{0a}e^{(Q_a-V)/\tau},\quad
\frac{\partial V}{\partial Q_a}=q_a.
\]

prior 来自 logits b 时，固定 Q 的通道为
\(\partial V/\partial b_a=\tau(q_a-\pi_{0a})\)。结合前式，程序分别返回 reward、continuation、discount、event logits 和 prior logits 的 cotangent：

\[
q_aw_{aj},\quad q_aw_{aj}\beta_{aj},\quad q_aw_{aj}V_{aj},\quad
q_a(p_{aj}-w_{aj})/\eta,\quad \tau(q_a-\pi_{0a}).
\]

同一 successor 被多个原子共享时，continuation 的 cotangent 必须求和。有限树中重复应用这些导数可把信用传至 encoder 初态。它不允许忽略支持变化、预算菜单改变、硬停止或 first-passage/reset 的事件敏感度；也不为受限共享 actor 提供逐节点最优 envelope。[G]

### 小 eta 的稳定实现

直接相减 p-w 再除以 eta 会丢失有效数字。取 c=min F、d_j=expm1(-eta(F_j-c))、m=sum p_j d_j，在 eta 的 payoff 范围不超过 0.5 时使用：

\[
Q=c-\frac{\log(1+m)}\eta,\quad
w_j=\frac{p_j(1+d_j)}{1+m},\quad
\frac{\partial Q}{\partial\ell_j}
=\frac{p_j(m-d_j)}{\eta(1+m)}.
\]

该分支使用 log1p/expm1；其他范围使用移位 log-sum-exp。eta 始终严格为正，不静默转换风险 profile。极端输入导致有限支持、非零 risk-scaled offset、加权矩增量或结果不可表示时明确拒绝。例如 eta=1e-100、payoff=[0,1e-300] 的真实 CE 接近 5e-301，但 eta times span 在 F64 下为零；直接返回 anchor=0 会丢掉整个值。本实现拒绝这种中间量不可表示的输入，即使最终真实值本来可表示。TV 模数也检查 scaled range、正矩增量和最终正半径的下溢。浮点试验误差不充当生产数值界。

## 3. 新增：范围约束下精确的 TV 模数

设两个概率律 P、Q 对同一效用 payoff X 取值于已知总体范围 [L,U]，eta>0。令 D=U-L，delta=TV(P,Q)，TV 定义为最大事件概率差，即有密度时 l1 距离的一半。则

\[
\boxed{\quad
|C_\eta(P)-C_\eta(Q)|\le
\omega_\eta(D,\delta):=
\frac{\log\{1+\delta(e^{\eta D}-1)\}}{\eta}.
\quad}
\]

这将旧的线性半径 delta(expm1(eta D))/eta 收紧为 log1p 形式，同时不超过 D。它是直接的范围与 TV 推导，不作数学首创声明，也不是从数据自动取得 delta 的方法。

**证明。** 记 A=exp(-eta U)、B=exp(-eta L)，两个指数矩 mP、mQ 均在 [A,B]。有界函数的 TV 不等式给出 |mP-mQ|<=delta(B-A)。不妨 mP>=mQ，则 mP/mQ<=1+delta(B-A)/A。取对数并除以 eta 即得结论。

**精确性。** 取 P 的 X 恒为 U，Q 以 delta 概率取 L、其余取 U。这两律的 TV 恰为 delta，CE 差恰等于上述右端。该端点例允许零质量；不把零质量传入要求正支持的梯度 API。

若在共同 outcome 坐标上还具有逐点 payoff 误差 |F-Fhat|<=epsilon，单调性及常数平移性给出额外的 epsilon。因此，已知两真实 payoff 律的 TV 误差及总范围时，可使用

\[
|C_\eta(P,F)-C_\eta(\widehat P,\widehat F)|
\le\epsilon+\omega_\eta(D,\delta).
\]

若 beta 固定于 [0,1]，则 epsilon 可由 epsilon_reward+beta_max epsilon_continuation 控制。若 beta 也估计，另加 epsilon_beta times 已知 continuation 绝对上界，并核对奖励、时长与后继的联合分布。没有这些界时程序不输出有限的总体保证。

### 由当前矩得到非对称区间

当已知同一精确 payoff、估计指数矩 mhat 和上述 delta 时，真实矩属于

\[
[\max\{A,\widehat m-\delta(B-A)\},\;
  \min\{B,\widehat m+\delta(B-A)\}].
\]

由于负 log 递减，相应 CE 区间端点的顺序要交换。再把 payoff 误差 epsilon 及已证明的算术误差加入两端。这能保留不同动作的不同区间宽度。若 delta 来自置信事件，所有候选与 Emit 必须在同一同时事件中被覆盖；只给选中动作建立事后区间不足够。采用独立分阶段采样时，可接续 [F] 的条件化方式；当前参考核没有采集这些数据或认证这些前提。

## 4. 异质动作误差、近似 argmax 与安全改进

固定同一状态、合法动作表、目标及 continuation。假设每个动作有真实值 Qa 和同时成立的 |Qhat_a-Qa|<=epsilon_a。若数值选择器返回 c 并满足 Qhat_c>=max Qhat-zeta，则真实最优动作 a* 满足

\[
0\le Q_{a^*}-Q_c\le\epsilon_{a^*}+\epsilon_c+\zeta.
\]

证明只需在 Q_a*、Qhat_a*、Qhat_c、Q_c 之间加减；不能把 owner 的固定比较容差直接当作 epsilon_a。实际 comparator 是否具有给定 zeta 的全表近似 argmax 性质，要依其扫描和 tie 规则单独核对。

若基线动作 b 和候选 c 有区间 [La,Ua]，并且 Lc>=Ub+m，则 Qc-Qb>=m。重叠区间不足以证明改进；保留 b 是合法研究决策，不能把重叠区间中间值的胜出解释为独立收益。

**从一步到全轨迹还缺一个条件。** 若区间针对的是基线的真实 continuation \(Q_t^{\pi_b}(s,a)=T_t^aV_{t+1}^{\pi_b}(s)\)，并且新策略在每个相关状态都不降低这一步值，有限时域的单调递归可由后向归纳得到 \(V^{\pi_{new}}\ge V^{\pi_b}\)。归纳使用 \(T^aV_{next}^{new}\ge T^aV_{next}^{base}\ge V^{base}\)。任意拟合 target 的区间只证明相对那个 target 的排序，不能替代基线 continuation，也不能证明整条实际策略改进。风险信用与真实占用不同，局部 margin 不能直接按物理访问次数相加。[T][G]

## 5. Emit 值必须使用相同风险与输出合同

Emit 在 MP1 中是停止 refinement 并实际执行 decoder，不代表所有输出已经确定。若仍有 decoder 随机性或终端 outcome 不确定，外部标量必须是同一 profile 的条件值 \(C_\eta(G-\text{remaining utility cost}\mid S)\)。确定性的实际终端 payoff 才可直接填写 G。未来 decoder 的物理费用仍由 owner 保留；已计入净效用的费用不得重复扣除。

反例：eta=1，Emit 以 0.75 概率得到 +1、以 0.25 概率得到 -1。其均值为 0.5，但 CE 为 0.0455414072。若 Refine 的同 profile 值为确定的 0.1，正确选择是 Refine；用 Emit 均值填表会选 Emit。单纯检查有限浮点值、digest 或来源字符串不能排除这个语义错误。

一个可核查的接线记录应绑定当前完整执行状态、可复用模型 state、合法动作映射、目标和单位、eta、reward-cost profile、continuation、decoder/终端估计来源、必需输出、保留预算以及未实现误差界的显式状态。来源身份绑定支持追溯；终端评价真实性与校准仍需评价器和数据 owner 的证据。[I]

## 6. 本次运行的可复现结果

执行：`python experiments/multimodal_output_portfolio/recursive_training_20261224/verify_derivatives.py --output experiments/multimodal_output_portfolio/recursive_training_20261224/verification.json`。

144 个正风险标量场景使用独立 65 位 Decimal 定义与方向差分，eta 范围包含 1e-12；最大值误差 6.66e-16，最大方向导数误差 4.44e-16。五类 node cotangent 的最大坐标差分误差不超过 1.89e-11；同一 successor 的多事件梯度聚合通过。

24 个两阶段共享参数有限树、120 个参数坐标的最大差分误差为 5.13e-11。故意删除概率变化项时最大误差为 0.1644。一个仅改变事件概率的反例中，正确导数为 0.380797，frozen-law 导数为零；按正确导数的小步将已知 CE 从 -0.433781 提高到 -0.419176。此处是导数核验例，不计作实际模型训练收益。

另核验 1,000 对有限分布的 TV 上界，以及 20 个达到界的端点构造；未观察到界违反，端点等式最大数值差 2.22e-16。父级代码审查发现中间量下溢缺口后，本次修复并加入六个精确反例；payoff scaled offset、weighted moment、TV scaled range、TV moment以及最终TV半径下溢均拒绝。保留修复前的 `verification_initial.json`，修复后的完整运行环境、种子、源码摘要和原始统计保存在 `verification.json`。独立数学证明给出范围内的一般结论，有限数值检查只检查实现。

[NDU]: https://github.com/TrillionniumFoundation/NDU/blob/78621c69f702591914979f36b021ac69edecf797/papers/Neural_foundations__ECTA_/source/ECTA.tex
[T]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd736034772fe27e3b7717aca8883909eea30843/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md
[F]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd736034772fe27e3b7717aca8883909eea30843/experiments/multimodal_output_portfolio/native_joint_20261223/FINITE_HORIZON_SPLIT_ZH.md
[G]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/NDU_GENERATOR_GRADIENT_ZH.md
[I]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd736034772fe27e3b7717aca8883909eea30843/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md
