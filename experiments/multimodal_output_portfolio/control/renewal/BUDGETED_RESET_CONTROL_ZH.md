# 首次到达 reset、付费决策与有限预算控制的连续边界桥

本文新增一个条件明确的控制接口：正调用费用的有限预算 Bellman，内接首次到达/时钟停止的扩散边界问题，再把可验证的核上下界传给现有 partition gate。本文没有运行 oracle、模型、HIA 或训练；没有为任意神经网络证明全局最优。

## 1. 已有结果与这次新增的范围

直接核对的固定来源如下。源版本用于区分模型，不以文档标题推断运行能力。

| 来源 / Git blob | 已有内容；本次不重复证明 |
| --- | --- |
| [SIGNED_JOINT_NDU_ZH.md](SIGNED_JOINT_NDU_ZH.md)，9af65b44520ddf7ac27b8a13da3da1bfc1a21e32 | 一维常系数 reset 的联合 law、固定 eta 半群、风险 PDE 及非局部边界 |
| [CORE_LAW_BRIDGE_ZH.md](CORE_LAW_BRIDGE_ZH.md)，f4e2df96fe7ecec3acd147bd9a0169f9c39748f8 | 原 end-reset 均值、冻结随机核、连续刷新模型的区别；有条件 Girsanov 冻结误差 |
| [THEORY_ZH.md](../THEORY_ZH.md)，7d1a6b1e7266082ad616340e5e96b0fab1dcaab0 | 一般受控生成状态、预算、NDU HJB/STOP 的条件性框架 |
| [NDU_SCOPE_AND_BACKUP_ZH.md](../global_ndu_20261216/finish_hazard_reference/NDU_SCOPE_AND_BACKUP_ZH.md)，da7f8776dbcb2ce75bbb576e074f0286c6e9e048 | 原递归定义、entropic 子类、动作风险位置与一般 backward 接口 |
| native hcsn_qvi.rs，2494aed61430e9b3b712dd669d8b1e8de253cc67 | 166 参数 CPU inference；active 40 / age 8 / escape、移动边界、Euler/FIFO；不是任意 HJB/QVI 的优化求解器 |

最后一项的 law_step 明确保留 active 分布、refractory age 队列和 escape 账本。它与本页用于显式公式的一维即时 reset-to-zero 不是同一动态；本页不把新公式宣布为该 native profile 的精确解。

以下固定 encoder / core / decoder 参数 theta、外部质量、费用、风险和信息结构。状态 x 必须包含控制所需的物理与生成状态；若隐藏偏好需要 belief，不能用真实 hidden target 替代可观察状态。四模态共享噪声的交叉协方差属于整个 Sigma Sigma^T，不能逐模态独立相加。

## 2. 一个与正调用费相容的有限预算 profile

先扣初始化资源，并隔离最终 emission 的资源 reserve k_E。B 是其余可花余额；reserve 只保证容量，终端收益仍须支付效用费用：
\[
g_E(t,x)=Q(t,x)-f_E(t,x).
\]
初始化费用是根处已支付项；每条路径 emission 恰支付一次。这里 k 表示资源单位，f/r/j/g 表示固定 cardinal reward 单位，两者没有默认相等关系。

声明下面这个最小 profile：

- 决策前用已付费信息检查可行性。没有可负担 continuation 或 t=T 时，直接强制 emission，不调用 policy、不收 policy 费。
- 否则先支付资源 k_p>=k_min>0 和效用费 f_p，再从 STOP 与有限个合法 (a,h) 中选择。learned STOP 也已经支付这次 policy 费。
- 选择 (a,h) 再支付 k_a>=0、f_a；在该段内持有 mode a，到首次 hit、时钟 h 或 T 为止。段内没有免费重新调用网络。
- 运行资源率 c_a>=0 有已证明的上界；hit 资源 k_H>=0 也有上界。准入预留 k_p+k_a+bar c_a*h+bar k_H<=B。没有发生 hit 时，不虚扣其 reserve。
- 段内的净收益率 r_a、hit 净收益 j_a、终端 g_E 及每次 entry 效用费均有界；hit 后按声明映射 R_a 重置到严格内部。多 face 同时命中须规定 joint reset / priority，不能对退化或相关噪声默认概率为零。
- 本 profile 在 t=T 先 emission；在 t<T，hit 先于同刻时钟。STOP 只在决策点可选，hit 时先做既定 reset，再进入下个决策点。若要在 hit 前 emission，须另登记第 5 节的边界选择。

a 是生成/算力控制；theta 在此固定。h 是计算动态的持有时间，不是媒体时间戳。固定廉价 static STOP 若跳过 policy 调用，属于另一个费用合同，不能替它虚扣 k_p、f_p。

令 D 为活动域，段内
\[
dX_s=b_a(s,X_s)\,ds+\Sigma_a(s,X_s)\,dW_s,\qquad
dB_s=-c_a(s,X_s)\,ds.
\]
假定逐段强解存在、唯一、到停止点不爆炸，reset / 成本 / kernel 可测，有限动作图可测且可按后继状态拼接策略。连续状态不因 encoder 命名而自动满足这些条件。

风险 eta>0 固定。全部 r,j,g,f 采用同一个根 reward 单位；本页默认不折扣。若有预定折扣 gamma(t)，先把每项实际支付乘其 gamma，仍用根 eta；改用当前时间单位则必须同步风险日程和时间项，不能直接保留下面的常 eta 方程。

## 3. 有限预算 Bellman：联合 duration、event、state、cost

令 sigma=min(h,tau_hit,T-t)，I 表示本段是否在终端前发生 hit，A_sigma=int_0^sigma r_a ds+I*j_a。X_sigma^+ 是依上述优先级处理后的状态，B_sigma^+ 是实际扣费后的余额。对非负 continuation phi，在其加权期望有限时定义
\[
(\mathcal H_{a,h}\phi)(t,x,\bar B)
=E_{t,x}^{a}\!\left[e^{-\eta A_\sigma}
 \phi(t+\sigma,X_\sigma^+,B_\sigma^+)\right].
\tag{1}
\]
bar B 已扣当前 k_p+k_a。式(1)保持 duration、hit、终态、费用的联合 law；分别采样这些边缘量一般会改目标。

写 Z_E=exp(-eta g_E)，Z_D 为该费用/决策类的最小 partition。若 A(t,x,B) 非空，
\[
Z_D(t,x,B)=e^{\eta f_p}
\min\left\{Z_E(t,x),\
\min_{(a,h)\in A(t,x,B)}
 e^{\eta f_a}\mathcal H_{a,h}Z_D(t,x,B-k_p-k_a)\right\}.
\tag{2}
\]
A 为空或 t=T 时 Z_D=Z_E；价值 V_D=-log Z_D/eta。若实际 emission 仍随机，Z_E 必须是同一信息态下真实终端指数 payoff 的条件期望，不能把内部平均评分直接指数化。

**命题 1。** 在上述合同下，(2)由有限预算归纳精确定义该策略类的最优值，并存在可测有限动作 selector。

**证明。** 每次非强制决策至少扣 k_min，其所有后继余额不超过 B-k_min，因此 rank=floor(B/k_min) 严格下降。最多 floor(B_initial/k_min) 次付费决策，每段至多一个 hit，所以 reset/决策不会 Zeno。终端费用已预留。有限时域、有界 reward 和有限事件数使 partition 有限且严格正。先在最低 rank 取终端值，再对每个合法动作使用强 Markov 性和条件期望，得到(1)；已知费用从指数中提出，得到(2)。有限最小值可取到，固定 tie-break 给可测选择。随机混合的 partition 是各动作 partition 的凸组合，不改善完整确定 selector 类的最小值。该结论不表示共享神经子类能表示这个 selector。证毕。

即使 h 可很小，正 k_min 仍界定总调用数。反之，若保持每次 k_p>0 却以 h->0 在整个 T 内不停更新 policy，所需调用资源至少约 k_p*T/h，固定预算下不可行。把其极限写成每瞬时免费的 sup_a HJB 会更换控制类。

## 4. 真正可复用的 first-passage 核与 PDE

对一个持有段，固定 mu、sigma_0>0、barrier b>v，reset 为零，令 d=b-v。已有冻结 first-passage CDF 的密度和 killed endpoint 密度是
\[
f_d(s)=\frac{d}{\sigma_0\sqrt{2\pi s^3}}
 \exp\!\left[-\frac{(d-\mu s)^2}{2\sigma_0^2s}\right],
\quad
k_h(v,y)=\varphi(y;v+\mu h,\sigma_0^2h)
 \left[1-e^{2(b-v)(y-b)/(\sigma_0^2h)}\right]1_{y<b}.
\]
当 h<T-t、r,c,j,k_H 常数时，式(1)精确成为
\[
\begin{split}
\mathcal H_{a,h}\phi={}&
\int_0^h f_d(s)e^{-\eta(rs+j)}
 \phi(t+s,0,\bar B-cs-k_H)\,ds\\
&+e^{-\eta rh}\int_{y<b}k_h(v,y)
 \phi(t+h,y,\bar B-ch)\,dy .
\end{split}
\tag{3}
\]
这是先按首次 hit 与存活两件互斥事件分解，再应用强 Markov 性。两测度总质量为1；mu<0 的永久不命中质量留在有限时域 survival 内。h=T-t 时终点使用既定 terminal-first 合同。

式(3)中的零可替换为完整 reset 状态。它是刷新 mode/策略之前的一次 hit 核；现有固定时长 (N,U) sampler 不返回首次 hit 时间，不能仅凭它已验收就宣称(3)的真实采样接口已存在。另已实读 renewal_reference_v2.py（3dda28a95ec25d3a144a0fac9ca21b645e41ea56）的 sample_count：它内部已有 Wald/Levy/负漂移 defective waiting-time 抽样，但只返回 count。这些原语可以复用；新增缺口是保留首次 hit 时间及未命中时的正确 killed endpoint，并与资源/费用同一次 joint 输出，不能重称已有等待时间采样完全不存在。

引入剩余持有时钟 ell，固定 mode 的线性算子为
\[
\mathcal D_a F=
F_t+\mathcal L_aF-c_aF_B-F_\ell-\eta r_a F,\qquad
\mathcal L_aF=b_a\cdot\nabla_xF+
\tfrac12\operatorname{tr}(\Sigma_a\Sigma_a^\top\nabla^2_{xx}F).
\tag{4}
\]
在段内，Z_a 满足 D_a Z_a=0；ell=0 接 Z_D；t=T 接 Z_E；t<T 的 hit face 接
\[
Z_a(t,x_{\Gamma},B,\ell)=
e^{-\eta j_a}\,Z_D(t,R_a x_\Gamma,B-k_H).
\tag{5}
\]
这些是不同边界；交点按第2节的优先级解释。边界终值不兼容时，不能声称角点存在经典光滑解。

**命题 2（条件性 verification 与核界）。** 若候选 F 足够光滑、在段内满足 D_a F=0、满足各边界，且停止后的 Itô 局部鞅为真鞅，则 F=H phi。充分的一个使用范围是有界 F/r 和适用的梯度可积条件。证明对
exp(-eta int_0^s r du) F(t+s,X_s,B_s,ell-s)
应用 stopped Itô 并取期望。

进一步，若 F_L 的所有停止边界不超过真实边界值且 D_a F_L>=0，则 F_L<=H phi；若 F_U 边界不小于真实值且 D_a F_U<=0，则 F_U>=H phi。同一证明给出方向。无需先得到精确 PDE 解。

若只有统一边界误差 delta 和统一残差 |D_a F|<=epsilon，且 r>=-r_minus、sigma<=h，则
\[
|\mathcal H\phi-F|\le e^{\eta r_{\rm minus}h}
(\delta+h\epsilon).
\tag{6}
\]
边界误差须含 e^{-eta j} 放大的 child 误差；不能只比较 reset 前的坐标。有限网格上小残差不等于全域 residual bound；负电位无界时，截断域还须有合法外侧边界/退出误差。这里没有证明任意神经 critic 具有这些界或 PDE 数值方案已收敛。

## 5. 哪一种连续 HJB/QVI 才对应所选费用

仅在另行允许连续调整 a、其全部运行费用已由 rate c/r 表达的 profile，固定根 eta 的 smooth continuation Hamiltonian 才是
\[
\max\left\{g_E-V,\ 
V_t+\sup_a\left[
\mathcal L_aV-c_aV_B+r_a
-\tfrac{\eta}{2}\|\Sigma_a^\top\nabla_xV\|^2\right]\right\}=0.
\tag{7}
\]
负二次风险项由 Z=exp(-eta V) 对应的线性 partition 方程直接推出；不能写成风险奖励正号。共享噪声仍通过完整 Sigma 进入。

若 mode 只能经付费切换，则应保留 mode 和非局部干预算子
\[
\mathcal M V_m=\sup_a\{-f_{m,a}+V_a(t,x,B-k_{m,a})\},
\]
相应 smooth 区域是
max{g_E-V_m, M V_m-V_m, (4)的value版固定mode项}=0，
而不是删掉 M 的免费 sup_a。正切换成本或其他非 Zeno 条件仍必须存在；实际采用(2)只在其付费决策点求值，不需先实现这个连续干预问题。

强制 hit 的 value 边界为 j+V(reset)。若允许在 hit 前发出输出，边界为 max{g_E,j+V(reset)}；随机 reset/reward 则需整个 joint kernel 的 CE，不能改成 E j+CE(V)。如果强制 event-first 却允许从内部任意提前 STOP，连续边界值还需兼容这种极限，不可无条件同时施加矛盾边界。

B=0不总意味着应强制STOP：若合同仍允许零资源 continuation，应继续保留它。第2节之所以能强制结束，是每个新决策有严格正资源成本。对允许多次自动 hit 的连续 profile，另需正 event 成本、正 refractory 下界或直接非爆炸证明；旧固定 b 的 Brownian maximum 论证不自动覆盖任意可动 barrier。

## 6. Age/hazard 是另一种信息表示，不是常强度替代

对完整可观察电位路径，连续扩散的首次 hit 可由逐级接近阈值的 stopping times 预告。它是边界事件，不能在同一完整 filtration 中换成有有限 dt 强度的 Poisson 跳跃。

若仅观察 spike/age，且每个 cycle 的参数和起始 gap g 在 cycle 内冻结，正确 hazard 是
\[
\lambda_a(s;g)=
\frac{f_g^a(s)}{1-H_g^a(s)},\qquad s>0.
\tag{8}
\]
首个 cycle 的 gap 是 b-v，之后是 reset 后的实际 gap；age、mode、初始 gap 都须保留。固定 g>0 时 lambda(s)->0 as s->0，而 first-passage 的有限时间命中概率严格正；任何正的常强度都会给不同小时间 law。mu=0 时 E tau=infinity，但 P(tau<=t)>0，故用 1/E tau=0 更会把真实 hit 删除。

在只保留事件信息的冻结 cycle profile，age jump 的 partition 方程含
\[
\lambda(s)\,[e^{-\eta j}Z_{\rm reset}-Z],
\]
其 value 项为
\[
\frac{\lambda(s)}{\eta}
[1-e^{-\eta(j+V_{\rm reset}-V)}].
\tag{9}
\]
这是精确 jump 风险项；不能换成 Brownian 的二次风险项。eta=0 的独立极限为 lambda*(j+V_reset-V)。

当控制在等待中更换 drift、barrier 或输入，age 与当前 mode 通常不足以决定下一次命中。必须保留正确 conditional survival density / action history，或直接保留充分物理状态。若 decoder 读取电位而非仅 count，单一 age/count law 也不够；需要给定存活的电位条件分布。这样的信息压缩不能自动保持原 full-state 可行策略类。

已有 age/FP 对应研究正是通过 survival density 的积分变换，非自治版本还保留联合 age-potential 密度；这支持上述接口选择，不证明任意受控 Hepta 都有一个闭式 scalar hazard。[1][2]

## 7. 一般 NDU 及目前 gate 的最短接线

一般标量递归 driver F(t,x,a,y,z) 的 held-mode equation 应另写为
\[
V_t+\mathcal L_aV-c_aV_B-V_\ell+
F(t,x,a,V,\Sigma_a^\top\nabla_xV)=0.
\tag{10}
\]
它需要相应随机终止 BSDE 的存在/唯一性、比较原理和表示条件；event/entry 的递归映射也必须登记。本页 entropic profile 满足现金可加的 j+y、-f+y 边界；其他递归 profile 若也具有相应 cash-additivity，同样可用这些边界，但须独立证明该性质。使(4)及(1)成为线性 partition 算子的指数变换，则来自本页特定 entropic 结构；一般非线性 driver 不自动继承 root flatten 或现有整数 gate 的同一上下界语义。

对本页有限付费类，在低预算已知 Z_L<=Z_D<=Z_U 后，用(4)-(6)或有证明的 joint quadrature 区间获得每个 action 的 H_L^a、H_U^a。非负 kernel 保序，(2)的有限 min 保序，故按 budget rank 传播出下一级的有效上下界。若一个已证明的 lower 为负，可取 max(0,lower) 而仍保守；传入(1)的 child lower 也如此处理。upper 必须有限且不小于真实严格正的 partition。真实 STOP partition>0，浮点下溢为0不能作为有效 upper 或据此获准入。未覆盖动作必须另有统一 lower envelope；有限已算子集的 min 只能给最优 partition 的上界，不能冒充全部 continuation 下界。

在当前 policy/bound-query 等共同费用已真实支付、余额已更新的节点，取
\[
U_{\rm stop}=Z_{E,U},\qquad
L_{\rm continue}=\min_{\text{全部合法 }(a,h)}
 e^{\eta f_a}H_L^{a,h}.
\tag{11}
\]
若 U_stop<=L_continue，STOP 对这个已付费节点的全部合法 continuation 不劣。共同正尺度可以同时乘两界；不允许仅缩放一边或跨 prompt 偷换训练目标。查询 future kernel / critic / PDE 的实际开销须先付费、重算 support；此节点支配不等于运行 producer 的端到端算法优于无 producer 的廉价 STOP。

现有 HIA gate 可消费(11)经外向量化后的两个数，但 bounds_valid 需要独立确认完整 action coverage、joint law、残差/边界/数值误差、成本和 source identity。计算两个正数本身不建立这些前提。

建议下一实现仅新增以下明确接口，不改已冻结的 law/VJP：

| 接口 | 必须返回/保证 |
| --- | --- |
| one_hit_or_clock_kernel | 联合 duration、hit mark、完整 pre/post reset 状态、运行/事件资源与效用，终端优先级 |
| paid_decision_admission | 已扣 policy/action fee、未动 emission reserve、所有合法 actions 与不可行原因 |
| held_mode_partition_enclosure | 对指定 child 区间的有效 kernel 区间；quadrature/PDE residual、边界/退出/舍入误差分列 |
| budget_bellman_enclosure | 全动作 min 与严格降低的 budget rank；STOP 与 continuation 同节点费用 |
| deployment_record | 实际 policy/feature/kernel/decoder 调用与费用，不以离线全树工作充当免费部署 |

本页闭合的是一个可实现的数学接口与条件性 verification。完整 one-hit/clock 联合返回接口、PDE/积分 enclosure、全状态覆盖、自然质量和部署总成本仍须各自实现与验收。固定 theta 的最优控制也不证明训练 theta 的非凸全局最优；HIA 的整数执行证明不替代这些条件。

## 已实际读取的 primary 背景

[1] Dumont, Henry, Tarniceriu, “Noisy threshold in neuronal models: connections with the noisy leaky integrate-and-fire model”, Journal of Mathematical Biology 73, 1413–1436 (2016), DOI [10.1007/s00285-016-1002-8](https://doi.org/10.1007/s00285-016-1002-8)。实际读取作者[预印本](https://arxiv.org/pdf/1512.03785)的 survival/hazard 定义、Proposition 1 及 conditional-density 解释；本页只引用其连接结构。

[2] 同作者，“A theoretical connection between the noisy leaky integrate-and-fire and escape rate models: the non-autonomous case”，[作者稿](https://arxiv.org/pdf/1702.01391)，实际读取联合 age-potential 方程(16)-(19)和 Theorems 1–2 的边缘化/flux 推导；不将其形式推导升级为本页全部受控边界的唯一性定理。

[3] Takei et al., “Optimal Control with Budget Constraints and Resets”, SIAM Journal on Control and Optimization 53(2), 712–744 (2015), DOI [10.1137/110853182](https://doi.org/10.1137/110853182)，[作者版本](https://pi.math.cornell.edu/~vlad/papers/b_reset/b_reset_journal.pdf)。实际读取预算增广与 PDE 的引言/问题范围；该文的资源 replenishment 不是本页的 neuron reset。预算增广、DPP 和 stopped Itô 是经典工具，本页贡献限定在上述已审 Hepta law 与付费控制/判定接口的接合。
