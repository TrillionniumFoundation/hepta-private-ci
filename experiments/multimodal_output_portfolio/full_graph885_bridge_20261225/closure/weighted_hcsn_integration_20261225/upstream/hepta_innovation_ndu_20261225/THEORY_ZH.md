# 真实 QVI 中间创新与固定非 entropic 递归：有限资格切片

本切片复用 `47f47a91152ccacad4de113a776370326c1e2c13` 的真实 HCSN/QVI forward、400 坐标 carry、ResetDeposit 初态和完整离散 adjoint。原项目的 fixed-grid 不变性、可微性及连续比较论证不是本轮新增。已有 `c11481263abbf48c01b4b5ae5c928df5b2810f0b` 的二点 `m/z` 隐式 NDU 与 VJP 也不是新发明。新增工作是：把真实中间创新、固定外部非 entropic driver、合法可见控制与全部共享路径反传接在同一真实 QVI 图上。

此处仅提供有限公开评分情景的合成资格。没有新 benchmark 训练、自然四模态效果、连续 FBSDE 收敛或全局控制最优性结论。`nonentropic_innovation_20261225/THEORY_AND_INTERFACE_ZH.md` 给出既有源码审计及一般接口限制。

## 1. 随机过程、可见信息与费用

初始 observed checkerboard 图像的 32 个缺失位置必须为零。64→5 encoder 与 input-conditioned ResetDeposit 只调用一次。状态为原 `boundary[8] + active[8,40] + age[8,8] + escape[8]`，共 400 个 ambient 存储坐标；8 个质量约束使其不是 400 个独立自由度。所有后继都调用原 `q.rollout/q.pullback`，没有以通用 tanh body 代替物理算子。

动作是 Emit、A、B。至多两次 refine，每次 16 个原 QVI ticks。选择 A/B 后才发生独立等概率创新 ξ∈{−1,+1}，该段 held driver 为

\[
u_{a,\xi}=e_\theta(x)+\tfrac14\tanh(v_{a,\theta}+\xi\delta),
\qquad \delta=(.30,-.20,.15,-.25,.35).
\]

每个 driver 坐标仍在 (−1.25,1.25)。树有 1+4+16=21 个状态、20 条真实 QVI 段；全部离线枚举是训练/资格成本，不能算作单路径推理只执行 32 ticks。每 context 有 21 条可停止路径及 10 个真实 token 原子，共 210 个终端原子。

owner 的可见信息含原输入、固定参数、实际完整物理状态、已执行动作、clock/budget 及**事先公开的评分合同 J**。actor 受到更强的信息限制：只读当前 8 个规范化边界、5 维固定 encoded input、depth/2、remaining/38，共 15 个特征；它不读 J、未来创新或后继评分。`PublicGoal` 必须在 rollout 前构造，所有模型 forward 都忽略它，评分器绑定同一树的 J。

公开 J 是资格前提，不是把真实未知标签塞进线上 filtration 的解决办法。若任务的 Y 未知，必须提供可见 filtration 下的条件目标分布、belief state 或明确终端揭示事件。自生成随机历史通常不带来新的 Y 信息；固定推理权重且生成噪声在给定输入后与 Y 条件独立时，I(Y;H_generated|X)=0。这个剩余项没有被本切片关闭。

对同一 parent/action，两创新的 owner-visible 完整后继状态若不同，结果类能区分 ξ，取 ΔM=ξ、h=1。若完整状态相同，则必须合并为一个结果类，要求两个 continuation value 完全相同，否则拒绝；合并时 z=0。比较包含同一原输入、J 和预算，不能把跨 context 的相同边界误合并。h=1 是本有限偏好事件时钟，不声称等于 16 个物理 ticks 的 Brownian 时间步。

物理费用为 abstract units：encoder 1，实际 actor 调用 1（包括最终强制 Emit），refine 16，双 head 2。动态终端费用为 4+17d，最大 38；静态绕过 actor 为 3+16d。单价固定 .0005，不是 MAC、FLOPs 或墙钟换算。

## 2. 固定外部 neural monotone driver

令 b 是当前 8 个规范化物理边界。冻结小网络

\[
(\rho,\kappa,A)=\ell+s\,\sigma(bW+c),
\quad \ell=(.05,.02,.10),\quad s=(.075,.0425,.15)
\]

的全部 W、c 在 `innovation_driver.py` 固定，**不属于生成器参数**。这是一份事先固定、定义在规范化物理坐标上的偏好合同；不是任意学习一个越来越大的 utility。固定网络仍依赖当前状态，其输入 VJP 必须保留。

对于已选 A/B 的两个下一节点值 v−、v+，定义

\[
m=(v_-+v_+)/2,\qquad z=(v_+-v_-)/2,
\]

\[
g(b,y,z)=-\rho(b)y-\kappa(b)y^3-A(b)\tanh^2z,
\quad y=m+g(b,y,z).
\]

因此隐式方程为

\[
(1+\rho)y+\kappa y^3=m-A\tanh^2z.
\tag{1}
\]

两点可见情形下正交残差为零。一般结果空间中须用 zΣ=B 并保留正交残差；本实现没有把二点完整性推广到任意多模态噪声。

**唯一性。** (1) 左侧对 y 的导数 D=1+ρ+3κy²≥1.05，严格递增且满射实数，所以任何有限 rhs 有唯一实根。实现用固定 64 次有界二分并检查方程残差；以下导数属于实数隐式方程，不是对浮点分支算法求导，也不是完整 IEEE 误差证明。

**单调比较。** g_z=−2A tanh(z)sech²(z)，且

\[
|g_z|\le\frac{4A}{3\sqrt3}\le\frac1{3\sqrt3}<1.
\]

因此在当前物理状态 b 固定时，

\[
\frac{\partial y}{\partial v_-}=\frac{1-g_z}{2D}>0,
\qquad
\frac{\partial y}{\partial v_+}=\frac{1+g_z}{2D}>0,
\quad
\sum\partial y/\partial v_\pm=1/D\le1/1.05.
\tag{2}
\]

比较和 sup-norm 收缩适用于固定当前 b 与偏好网络的 continuation 值变化；不是声称任意状态变化都会提高 utility。

**非 entropic。** 即便固定 b，ρ>0 和 κ>0 使算子不具有现金平移不变性：一般 B(v+c)≠B(v)+c。单一终端 entropic CE 具有该性质，因此这份递归不可能一般展平成同一物理终端 payoff 的一个 CE。两子值相同平均而不同离散 z 时，A tanh²z 也区分中间风险。即使动作完全确定，± 的真实物理随机性仍在；这与原确定推进、只有 softmax 动作彩票的 κ 分阶段例子不同。

## 3. 递归组合与扣费时点

每叶先把真实 categorical token 的正确/错误原子与 image 质量合成。令 p_y 为正确 token 概率、MSE 为全 64 像素误差，32 visible 像素硬复制原输入，另 32 由 sigmoid head 生成。终端 gross utility 为

\[
T=.5(1-\mathrm{MSE})-\tfrac14\log[(1-p_y)+e^{-2}p_y].
\]

动作值是 Q_Emit=T−3p，Q_A=B(v_A−,v_A+)−17p，Q_B 同理，p=.0005。节点动作 CE 的 η 固定 4；根是全部固定 context 等权的 CE_4(V_root−p)。当前边费用在本节点隐式算子外扣除；子节点已包含其未来局部费用，不能再把完整路径费放进 T 重扣。

这份非现金平移 driver 对未来净 continuation 的风险/衰减作用是偏好合同的一部分。不能把所有费用挪到终端后宣称目标不变。另报**物理 flat root CE_4**，它从真实 210 原子联合律与终端总物理费用 4+17d 直接计算；该诊断与新 recursive utility 数值不同，不可按二者大小宣布方法效果。

动作概率为 π_a=1/16+(13/16)softmax(ℓ)_a，三项合计一。depth2 强制 Emit，仍实际计一次 actor；该处 action 温度不产生混合风险。未加熵奖励的自由 finite-action CE 最大值可由 Q 最大的确定动作取得。带 floor 的 simplex 约束最优把超出 floor 的全部质量给一个最大 Q 动作；严格共享 softmax 通常只能逼近该顶点。这个事实不消除跨 state 适应价值，也不消除真实物理创新风险，更不等于连续 exposure 配置的 Merton 闭式。

## 4. 全部 VJP 与可审查负对照

隐式局部导数除 (2) 外还有

\[
\partial_\rho y=-y/D,\quad
\partial_\kappa y=-y^3/D,\quad
\partial_A y=-\tanh^2z/D.
\]

这些 credit 乘以固定系数网络的输入导数，回到当前 8 个物理边界。固定 W,c 不更新不等于 detach b。

节点 CE posterior 记 r_a=π_a exp(−4Q_a)/Σπ exp(−4Q)。动作值导数为 r_a，floor actor 的正确 logit 导数是

\[
\partial_{\ell_j}V
=\frac{13}{64}s_j\left(\sum_a s_a r_a/\pi_a-r_j/\pi_j\right),
\quad s=\operatorname{softmax}(\ell).
\]

不可把普通 softmax 的 (π−r)/4 套在 floor actor 上。loss=−root utility，先由 context CE 给根负 credit，再经 action posterior、隐式两点导数分配到全部 21 个终端。

终端 credit 总和通常**小于 1**，因为每个非 entropic continuation 的 D>1；它不是概率分布。visible-copy 输入梯度按各 context 的终端 credit 总和乘 visible error/64，不能误用原 flat CE 的单位总质量。

每节点同时收集 head→边界、actor score、actor input→边界/固定 encoded input、固定偏好网络→边界四条链。每个 child 的全部 boundary/active/age/escape cotangent 交给原 q.pullback；20 段的共享 body 和 held-input credit 相加，再把 child carry 加回 parent。每个 innovation driver 的 raw VJP 为 .25 sech²(v_a+ξδ)，两符号与所有使用该 action 的节点都要累加。根初态 `initial_pullback` 仅一次，encoder 同时接住 actor 输入、每段 held input、ResetDeposit 三条链。

资格固定比较完整 gradient 与方向差分，并故意分别去掉 score、actor-state、preference-state、child carry，另用错误的 unfloored score。它们是应当失败的负对照，不是候选训练方法。乘法守卫只覆盖代码中显式使用的 credit product，不宣称完整浮点 reverse-mode 正确舍入。

## 5. 静态包含与研究边界

完整树同时可评价 Emit、A、B、AA、AB、BA、BB 七个固定路线。每条路线仍保留 ± 物理创新，静态递归费用为 encoder1、每段16、head2，零 actor。候选对全 context 固定，不利用每行 J 挑路线。未来训练/validation 必须把这些可执行绕过方案与动态类联合比较；此资格只报告候选，不选择、训练或开启确认集。

本次公开 J 资格证明的是有限图上的目标、信息边界和链式法则实现。未知目标的条件律、独立数据上的收益、实际在线采样执行、原生部署、新 driver 的偏好标定以及一般连续模型近似仍是不同工作。它不替代已有自然媒体研究，也不把新增物理创新包装成自然四模态大模型的效果证据。

## 6. 可见 critic 的误差与控制费用：条件命题

若当前状态和冻结偏好不变，且下一节点真实条件值的 sup 误差≤ε，则由 (2) 的单调积分界，隐式 continuation 误差≤λε，λ=1/1.05。动作 CE 与 context CE 都对值向量单调且在 sup 范数下 1-Lipschitz，故误差沿实际 continuation 层至多乘 λ；终端即时 Emit 分支则不乘这个系数。这里需要对全部可达公开状态的统一界，经验训练 MSE 不能直接充当 ε。

若各动作的**净** Q 估计相对于同一有限 horizon 最优 continuation 所定义的 Q* 统一误差≤δ，且允许从有限纯动作中贪心选择，则某节点相对真实最佳纯动作的局部 Bellman 损失≤2δ。只有 depth0、depth1 两个可自由选择的决策，后者的执行损失经父 continuation 收缩时，有限两层上界为 2δ(1+λ)。该命题针对同一完整状态信息类和同一费用合同；共享 15-feature actor 的表示误差、训练误差以及额外 floor 约束不在 δ 中自动消失。

比较需要付一次额外控制费 c 的新当前动作与零控制费的已有候选时，若估计比较采用未扣这次费用的 gross Q、两者误差分别≤δ_a、δ_b，则保守正增益条件是 estimated advantage > c+δ_a+δ_b。若 Q 已包含这笔费用，不得再扣一次。未来费用已嵌入子值，不能利用非现金平移 driver 任意后移。基线必须作为真实可执行的候选保存，不能用看见 J 后逐样本挑优的 oracle 代替。

## 源与理论出处

- [已冻结 all8 真实控制图](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47f47a91152ccacad4de113a776370326c1e2c13/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225)：本目录逐 SHA 复用其 qvi physics、initial VJP、固定参数布局及既有 synthetic receipt。
- [主仓 fixed-grid/连续可训练性条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md)：新有限树组装不重写或扩大这些原有条件。
- [既有二点非线性隐式 m/z 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/conditional_bridge_20261219/discrete_recursive_20261220/finite_ndu.py)：存在性、比较和参数 VJP 需要分开审查；本次选择更易给出全局二点单调界的固定耗散 driver。
- Cohen–Elliott，[有限状态后向随机差分方程](https://doi.org/10.1016/j.spa.2010.01.004)，SPA 120 (2010), 442–466；[一般概率空间上的 BSDE](https://doi.org/10.1214/11-AOP679)，Annals of Probability 40 (2012), 2264–2297。这里只引用有限信息与正交残差的理论背景，不将两篇论文当成本特定数值器的资格结果。
