# 连续 latent 的有限抽象：完成时刻 Riccati-NDU 的耦合误差、reset 边界与策略范围

## 1. 本件补充什么

本件针对一个具体缺口：自然连续、无原子的 conditional latent law 与有限经验分布的 total variation 距离恒为 1，不能把已有 TV 误差公式直接解释成“样本增加便变小”。需要先说明有限抽象如何耦合原 law，并把连续区域内的距离误差、跨越 discontinuity 的概率、以及遗漏完整控制状态造成的误差分开。

这是已有局部 Lipschitz、耦合、边界质量和动态规划稳定性工具在本项目事件时钟算子上的具体接合，不声称一般统计理论原创。旧 ENCODER_CONTROL_SUFFICIENCY_ZH.md（blob 414c4c19b306e82a68c22fbbbccac34177900951，33,606 B）已有一般控制充分性、局部误差与风险预算夹界。本件沿用已接受的有限 DAG 传递规则（完整包 87191e477cc64b4e3bb581422b12e60e0ef923e4），不重做另一套 Bellman 框架。

原算子来自 common_clock_reference.py（blob bf34e57af52475651c9aeaa2fc2d869c0c061fd4，18,142 B / SHA256 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed）：
Q=2^32，a=(4Q−P_L−P_R)/(256Q)，E=exp(4ad)，
F_E(y)=4Ey/[4+(1−E)y]，y∈[−4,0]。

本件固定的新五组数学参考只用 P=(0,0)、(Q,Q)、(−Q,−Q)，d=1，因此指数分别为 1/16、1/32、3/32。没有更换原 mean-before-flow、没有训练或读取新模型输出，也没有把数学 latent 曲线当成真实 decoder 或硬件测量。

## 2. Filtration 与完整状态前件

每个 service 开始时 held P、服务时长 d 和合法动作已知；在该服务原子内部没有新的可见信息，completion 才产生新的 observation、reset 标记及条件状态。因此 backup 是 F_E(E[child value | 当前公开 history,action])。

若 first-passage/reset 在服务中途就公开，或它会在中途改变 P、费用率、服务时长、停止条件，应按真实中断/完成事件重新切分原子，或使用能表示该信息变化的原递归模型。不能继续把整个区间当成一个 common E，也不能无条件当作持续可观察 Brownian BSDE。下面的 path reset 反例把 hitting outcome 只在 completion 揭示；held P/d 在该段内保持。

状态必须保留或者可唯一恢复：公开 history/合法 belief、held P、elapsed/remaining clock、pending/完成/失败状态、累计费用 C、已付服务/动作菜单，以及决定 terminal assessment 的公开信息。隐藏 atom 或世界审计 ID 只给积分和 evaluator，不能给 actor 额外信息。保留一个最终 embedding 的距离，不自动保留这些状态。

费用依旧放在完整终值 R−C。错误抽象的 C 必须进入 terminal error，不得因为“过去已经支付”就从非线性递归中消去。切勿改为 flow 后另减同一费用。

## 3. 为什么原始 TV 无用，以及有限 bins 的正确位置

令 μ 无原子，经验分布 ν_N 的支撑 S_N 有限。μ(S_N)=0，ν_N(S_N)=1，所以 TV(μ,ν_N)=1。这里 TV=半 L1；这是 measure-level 结论，不是计算器把浮点数比较错了。

可以固定公开可实现的 quantizer T，并用同一个 X∼μ 构造 (X,T(X))。此时距离误差 E d(X,T(X)) 有意义；ν=T_#μ 是数学上定义的有限抽象。再用样本估计有限 bins 的质量时，是另一个 finite-alphabet law estimation 问题。最终误差至少分成：连续到 bins 的抽象误差，以及真实 bin probabilities 到估计 probabilities 的误差。

本件不提供真实模型的 Wasserstein 置信界、条件 kernel 样本覆盖或真实 L/J/边界质量估计。若后续还要用同一批样本选择策略，相关界必须对实际被选择的整个有限程序类同时有效，或采用明确独立的评估机制；不能把一个固定策略的 pointwise bound 当成优化后的 uniform guarantee。

## 4. 局部 continuation 耦合定理

固定一个可匹配的动作 a、两套完整 conditional history/state 以及一个具体 coupling Π，其 marginals 是原 completion law 和抽象 completion law。以 Y 表示抽象 child，rep(Y) 是与它对应的原状态代表。令 e(Y) 上界 |v(rep(Y))−v_hat(Y)|。所有 continuation values 在 [−4,0]。

以下两类条件须任选一种明确证明：

A. 存在 L≥0、真实 jump budget J≥0 和 crossing event B，使
|v(X)−v(rep(Y))| ≤ L d(X,rep(Y)) + J 1_B。
例如 piecewise Lipschitz continuation，沿该 coupling 的连接路径跨越有限个界面时，J 必须上界所有实际 jump 的总和。只取其中一个最大的 jump 通常不够。这里的 d 还必须控制连接路径长度；点态导数界或“同一非凸 cell”标签本身不保证这个两点不等式。

B. 只在 good event B^c 证明局部 Lipschitz；在 B 上用 continuation 的真实 oscillation Ω。此时
|v(X)−v(rep(Y))| ≤ L d(X,rep(Y))1_(B^c)+Ω1_B，
且本盒中 Ω≤4。这个保守版本不需要假装已有全局 Lipschitz。不能把即刻 payoff 的 jump 直接当成多层 continuation 的 jump，除非它已按后续图证明运输。

记 ε=E_Π d、β=Π(B)。条件 A 给
|E v(X)−E v_hat(Y)| ≤ E_Π e(Y)+Lε+Jβ。
条件 B 给类似的 L E[d 1_good]+Ωβ，进一步可放宽为 Lε+Ωβ。

距离误差和 crossing probability 必须来自同一个 coupling；不能分别取两个不相容 coupling 的最小 ε 和最小 β，再拼成一个不存在的证据。

## 5. 接到原 Riccati service

在 E,Ê≥1、两边 mean 都在 [−4,0] 时：
0≤∂F_E/∂y≤E，|∂F_E/∂E|≤1/E≤1。

令 κ≥max(E,Ê)，ε_E≥|E−Ê|，η_pre 为进入 flow 前的 mean 数值误差，η_post 为 backup 后数值外包误差。则一个合法的局部上界为

e_service ≤ κ·(E_Π e_child + Lε + Jβ + η_pre) + ε_E + η_post。

位置很重要：mean 或 terminal-cost 的误差在 flow 前，必须乘该层 κ；只有 backup 后的误差才直接相加。若 P/d 有误差，可以在已证明 u,û 的共同上界下用 |exp(u)−exp(û)|≤exp(u_max)|u−û|，u=4ad；没有 P/clock 的误差证据时，不能仅用 latent 距离替代 ε_E。

参考模块 coupledBackupError 精确计算上述有理上界；它只校验数值范围，并不替调用者证明 L、J、β 或耦合的真实性。缺这些前件应返回“没有已证明的界”，不能填 0。

## 6. Boundary strip 与 Wasserstein：能用的模量

若 crossing event 满足 B⊂{dist(X,Σ)≤d(X,rep(Y))}，对任意预先选定 r>0，

β ≤ P(dist(X,Σ)≤r) + P(d>r)
  ≤ α(r)+ε/r，

再与 1 取 min。这里 α(r) 是同一真实 conditional law 的 boundary-strip mass 上界，不能仅凭 latent 无原子就假设它很小。

若用了一个实际 transport-cost 上界 ε≥W1，仍需选出同一 coupling 及 crossing 包含关系；W1 的数字本身不编码 reset 行为。在已证明 α(r)≤K r^s 的区域，可选择 r 平衡 K r^s 与 ε/r，得到 ε^(s/(s+1)) 量级。常数、适用半径和 state/action uniformity 都需要真实模型的独立证据。对 W_p 可相应使用 E d^p/r^p；不把这种一般事实列作新的项目实验结果。

若边界有原子质量，或一族 law 越来越集中于边界，α 可能不随 r 一致下降。此时网格变细、Wasserstein 很小仍不足以给所需全局精度；必须改进边界/事件表示、实际条件 law 或返回未决。

## 7. First-passage 需要路径和 reset 语义

只比较 completion 的 latent endpoint 不够。一个路径可中途越界后返回，另一个路径从未越界，两者最终点可以完全相同。对 hitting indicator，需要 coupling 整段潜在路径或一个已证明充分的 hitting statistic。

例如 ψ(ω)=min_t h(ω_t)。若 h 的 Lipschitz 常数为 L_h，则在 sup-path metric 下 ψ 是 L_h-Lipschitz；hit/no-hit 分类改变意味着 |ψ(ω)|≤L_h d_sup(ω,ω_hat)，相应 strip 质量必须针对 ψ 的 law。即使 latent law 连续，ψ 也可能在 grazing/reset/saturation 边界有质量，不能自动断言 strip 界。

同属“已 hit”也不一定足够：若 reset 时间进入 clock/C/P，hitting-time 的变化本身还可能不连续。设 h 在两条路径范围内为 L_h-Lipschitz，ε=d_sup(ω,ω_hat)，v>0 是 h∘ω 的横截速度下界（单位是 barrier value / time，不是 state / time）。在共同时间域 [0,T] 内取 crossing window [τ−r,τ+r]（0≤τ−r、τ+r≤T），并将 τ_hat 定义为该域内第一次 h(ω_hat_t)≤0 的时刻；在 0≤s≤r 上要求 h(ω_(τ−s))≥vs、h(ω_(τ+s))≤−vs。还须证明该窗口以前不存在近边界接触，例如 h(ω_t)≥m>0 对全部 t<τ−r 成立，并要求 L_h ε<m；窗口条件要求 L_h ε/v≤r。对 hit 定义为 h≤0，外窗 margin 的等号不能默认安全，因为扰动后恰好触零也算提前 hit；若另有严格 no-hit 证据才可放宽该条件。

在这些前件下，h 的扰动至多 L_h ε，故 τ_hat 不会早于 τ−L_h ε/v，并且最迟在 τ+L_h ε/v 已 hit。因此 |τ−τ_hat|≤L_h d_sup/v。接着才把 reset-map、clock 与费用的误差传播。反例 h(x)=2x、ω(t)=1/2−t、ω_hat=ω+ε 中，L_h=2、v=2、真实时间差 ε；旧写法 d_sup/v=ε/2 不成立。五个固定参考均用 h=id，不受这一文字修正影响。没有横截/窗口/外窗 margin 条件时，尤其不能把一般随机粗糙路径假装具有非零横截速度；应扩大 bad event，或使用另一个已证明的条件模量。

## 8. 完整图传递、共享 child 与合法动作

对固定可执行 policy，沿与 Π 相同的条件 child probabilities 传播 error。每条 service edge 的权重是实际 conditional probability 乘 κ，所有进入同一个 child 的 incoming weights 必须相加。根误差等于或小于所有局部 defect 按这些权重的总和；跨多个路径复用同一子节点不能只保留最后一个 incoming。

同一有限菜单、同一物理动作/费用/clock 语义时，choice max 的误差上界是各动作误差上界的 max。菜单不同则不能据此比较两个最优值：只有公共动作的可行下界仍可能成立，完整最优性的上界需要额外动作覆盖证明。原菜单可以有 5 个或更多动作，不继承旧四 slot 数值 helper 的上限。固定参考的 selected 索引只指各记录显式 value_action_order，不冒充原 owner 的 native slot 编号。

共享公开 key 的静态表/共享参数 policy 仍须全局一致。本文不让每个 hidden world 独立选动作，也不以“路径上记住已见 binding”假装解决互斥 sibling 的全局兼容。Nodewise relaxed Bellman 值可以继续作上界；可行策略下界必须来自实际同一 policy。

严格选择应比较已扩张的真值区间：
candidate lower = abstract lower − 已证明 error；
others upper = abstract upper + 各自已证明 error。
只有候选 lower 严格大于全部 others upper 才得到 robust winner。区间重叠是 ambiguity，不是等价、最优或免费失败。返回未决不提交未执行任务动作，但已经发生的求解/检查成本仍须保留在费用账。

## 9. Encoder 充分性、策略 regret 与两类风险

精确抽象的充分条件是：同一个抽象公开状态内，合法菜单、held clock/P、费用语义和 terminal assessment 一致，且每个动作的 completion pushforward kernel 一致，策略可用信息也一致。这是受控充分性，不是 embedding 重构误差小的同义词。

若 φ 省掉公共历史随机化或限制原 history-dependent policy，哪怕某种 Markov kernel 相同，也未必保留原风险约束策略类。需明确匹配的 class，以及公共种子是一次抽完整静态表还是每次行为抽样。

若两个 class 双向匹配，且对每个匹配的完整 policy 都有 |J−J_hat|≤Δ，则抽象 ε_opt 最优策略在真实匹配 class 内的 regret≤2Δ+ε_opt。只有单向可提升时，不能把这个结论扩大到全体真实 history policies；额外表示损失应单列为未知或已证项。

物理 risk 的传播用真实 probability，不乘 utility κ。对 [0,1] 的风险指标，局部 Lipschitz/crossing 的同类式用真实风险 jump（保守至多 1）。若每风险坐标统一误差为 ρ，收紧抽象预算 b−ρ 的可行 policy 才能直接保证真实预算 b；真实最优上界通常对应抽象 b+ρ。预算前沿代价不能省略，也不由效用 bound 自动消失。本固定五组验证不产生真实模型风险结果。

## 10. 固定新数学验证合同

本件预先固定五组、15 个原-profile service flow。core 复用已接受的 exact arithmetic / 48 项 Taylor / Q96 outward 算子原字，仅作为数值库，不调用任何旧 fixture 入口。独立 checker 不调用 core、core selector/coupling helper 或旧 flow；它用 64 项 power/factorial Taylor、自己的 Mobius、未舍入 conditional mean 和 Q96 grid 逐段复核。

1. Continuous reset：X∼Uniform[−ε,0]，抽象为 Dirac(0)，ε=2^-20。W1=ε/2，TV=1；真实 completion payoff 为 0，边界抽象 payoff 为 −4。它们都是 Riccati 固定点，根差恰为 4；与同服务 safe payoff −2 的排序反转。这里 bare L=1 距离式连 conditional mean 都不成立。
2. First-passage：真路径 [ε,−ε,ε]，抽象路径 [ε,ε,ε]，共同 knots 0,1/2,1。最终距离 0、sup-path 距离 2ε，hitting outcome 和 safe/risky 排序反转。观察只在 completion。
3. Public state alias：同 latent 编码下，P=(Q,Q) 与 (−Q,−Q) 使 delayed gross −1 和 immediate −17/16 排序相反。另 P=0 时累计 C=0/1 使 delayed gross −1 与 immediate gross −19/18 排序反转。E=exp(1/16) 同时满足 E<57/53 与 E>37/35。clock 已过期且删除 delay 的菜单返回 incompatible_actions，不造最优比较。
4. Positive shared-child DAG：X∼Uniform[1/4,3/4]，两等宽 midpoint centers 为 3/8、5/8，v(x)=−1−x²。TV=1，W1=1/16，L=3/2，crossing=0；精确 mean 是 −61/48 和 −81/64，差 1/192。root 以 1/3、2/3 经两个不同 held-P service 指向同一个 terminal assessment。该节点保存最后 completion 条件核的终值积分，不是把 latent 均值代入 payoff；其后没有新决策，解析积分仍位于每个父 service 的 flow 输入之前。检查所有 incoming 的误差运输、数值包围与 5 动作的 robust strict winner。错误覆盖 shared weight 会在这个例子中给出过小的误差上界。
5. Boundary-strip 正例：Uniform[−1,1] 的 512 个等宽 midpoint bins，W1=1/1024；预定 r=1/32，α(r)=1/32，Markov 项=1/32，总 crossing 上界 1/16。对左 −3+x、右 −1−x，L=1、真实 jump=2，界为 129/1024。此网格实际不跨 0，分段仿射 mean 恰好保持；不把保守 strip 界当成实际 crossing 估计。

core/checker 各保持已有 500k 有理结果、20M GCD、8192 reduced / 16386 intermediate bit 帽；core 固定 15 flow，3 个指数共 144 Taylor 项，checker 15 独立 flow、3×64 项，语义检查≤5000。无随机采样、H、Rust、Reader、模型、owner、新参数或旧入口。source 与 actual 分别 immutable 封存并全文回读，首次失败与完成前缀保留。

## 11. 已证明、待估计、尚未接入的边界

已证明的是 conditional coupling 公式、真实 jump 的作用、事件时钟图上的误差运输、可行动作一致性的必要性，以及上述声明数学 laws 的有限检查。已接受的数学 Q48 / DAG 参考不因此自动获得新的真实模型 law 证据。Rust 新 profile 的正常门仍在推进，本件不声称其已完成生产准入。

待真实模型估计或证明的项包括：在实际公开 history / action 下的路径或状态 coupling、conditional transport cost、boundary-strip mass、局部 continuation regularity、reset-time/clock/P/C 的误差、policy-class 覆盖，以及同时置信水平。任何一项缺失都应显式未决。

尚未接入的是生产抽象器、conditional-law estimator、可见 reset protocol、Rust coupling-bound 数据接线和真实跨模态 decoder 评估。本件没有改变已冻结 owner 或训练行为，也不把源级证明写成新模型全局最优结论。
