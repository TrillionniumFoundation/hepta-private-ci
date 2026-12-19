# NDU 多模态 output portfolio：研究判断与实现决策

本页连接仓库审计、条件推导与实际实验。最新覆盖编码的决策充分性、实际F32/Cell接线、时钟和费用边界、原工程失败修复及输入恢复；见第20节。第11–19节保留各自时点的历史状态与全部失败、负结果及未知历史。当前状态见 [CURRENT_STATUS](../CURRENT_STATUS_20261214_ZH.md)，关闭条件见 [BLOCKER_ACCEPTANCE](BLOCKER_ACCEPTANCE_ZH.md)。

## 1. 判断

encoder 将输入变为受控 forward 的初始条件，再用递归 NDU 配置多个生成过程的动作、计算量、停止和最终输出，是可定义、可实现的方向。它适合形成训练目标、critic、生成器和推理控制器共同工作的架构。现有证据支持其数学可行性、局部接口和有限参考计算；还不足以推出真实四模态质量优势或共享神经参数的全局最优。

“Merton 型”最有用的部分是预算约束、随机动态、反馈决策和联合风险。全局任务质量通常没有金融资产的线性可加收益，因此只在已明确的局部二次子问题中使用 Merton 解析结构。通用部分应从递归控制问题本身导出。

固定主仓 main 8e49e8b6d8ce994d898e19e336b2aa9c6884374c 的全树/模块覆盖见 [workspace audit](workspace_module_inventory_8e49/)。已清点 12,592 路径、239 Cargo 文件及 190 workspace 成员；55 件完整源码/文档与明确局部范围的语义审阅不等于全树逐行证明。真实学习链、Hepta Cell 和原生执行部件已经存在，剩余工作集中在共同控制语义及端到端接线。该清点固定了来源；未审阅文件仍须按实际覆盖账本处理。

已完成 main 1c9bba2f4add855f5f47bde99d340bad3b7ab731 的四个 Rust 路径增量（两新增），该版本盘点 12,594 文件、1,536 Hepta Rust 路径，其余 Cargo/workspace 清点不变。新增累计 holdout 风险预算接到原 CAS/file-store/runner；ROOT 全文审阅两新文件及两完整修改片段，未重跑该增量 Rust 测试。[原增量审阅](LATEST_MAIN_AND_CONCURRENT_REVIEW_ZH.md)保留其范围。新观察 main 009f20254945e6a3b7220c9f43a22a0522d35940 又合并 provider-turn snapshot，正在单独审其窄差分；不能将旧盘点或阅读范围自动称为最新全仓逐行审计。

[生产接线增量审阅](PRODUCTION_WIRING_SOURCE_REVIEW_ZH.md)全文 19 件、局部 5 件，逐件去重关系保留。已有 Q32 动态 owner 证据/独立评价 proposal，以及真实 Decision/Outcome 派生的窄 terminal 训练、发布、载入、预测链。旧 world model 输出仅保留均值与 next-state 边际；新 14ef7d2/e8732f2 已补不可变 joint/count-N 模型及固定风险备份源，不应继续说任何联合接口都不存在。新源的实际 crate 测试、owner→joint 消费者、完整 critic、候选权重物化和 152 参数/自然多模态路径尚待各自验收。静态实现不等于本轮生产运行成功。

## 2. 精确定义对象

令输入 x 包含文字、声音、图像、视频及任务要求。编码上下文 c=Eθ(x)，初始生成状态 X0=Iθ(c,ξ)，其中 ξ 是记录分布和身份的生成噪声。把条件上下文保留为后续状态的一部分，避免只有一个初始向量却在后续失去任务条件。

控制状态至少包括：

- 每种输出模态的当前 latent、生成时钟与完成状态；
- 剩余计算预算、已发生费用、必要模态约束及可行动作 mask；
- 条件上下文、共享信息与有身份的已付费缓存；
- 如果仅 latent 不足以决定未来联合 law，则补充历史/信念状态。

状态充分性应针对收益、后继状态和终端完成的联合条件 law，而非只保证重构 MSE 小。非线性效用还可能依赖过去费用与未来风险的相关性；普通后验并非总是充分。条件与反例见 [encoder 信息状态证明](ENCODER_INFORMATION_STATE_NDU_ZH.md)及[交叉审阅](CROSS_MODEL_THEORY_REVIEW_ZH.md)的固定来源。

动作 a 可包含模态调用、各分支更新步数、精度、候选保留/丢弃、停止/完成及计算分配。动作组合必须真正可执行：同一时刻的 branch portfolio 不意味着可免费看到每个候选完成后的质量。

用 Pθ(ds',dr|s,a) 表示真实联合转移和即时收益/费用。终端 G 必须评价实际输出和跨模态一致性。若 STOP 之后还有 decoder、随机采样或费用，就将完成过程纳入 terminal kernel；不可把未生成的必需模态视为已完成。

## 3. 一般 NDU 的控制形式

随机微分递归效用的存在、时间一致性及Markov下的HJB联系已有经典框架，参见 [Duffie–Epstein (1992)](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本项目仍须验证自己的driver条件。一般连续形式为：

\[
Y_t=G(S_T)+\int_t^T g(u,S_u,Y_u,Z_u,a_u)\,du
      -\int_t^T Z_u^\top dW_u,
\qquad \sup_a Y_0.
\]

这里 Z 是 BSDE 的噪声积分系数，不能混同 encoder latent、梯度或正 partition。g 的单调性、增长条件、可积性与控制可行性决定方程是否良定。仅写出这条方程并不解决这些条件，也不自动获得求解效率。

若受控状态为扩散且值函数足够光滑，相应 HJB 为：

\[
\partial_t V+\sup_{a\in A(s)}
\left\{b_\theta(s,a)^\top\nabla V+
\tfrac12\operatorname{tr}(\sigma_\theta\sigma_\theta^\top D^2V)+
g(t,s,V,\sigma_\theta^\top\nabla V,a)\right\}=0.
\]

真实生成器还可以有离散 token、调用、reset 和跳变；此时用其实际转移核或混合生成元。没有必要为了类比金融模型而把所有模态伪装成同一连续扩散。

固定 η>0 的 exponential certainty equivalent 是一个可处理的子类。有限时域、无额外不一致折扣时，设正 partition U：

\[
U_H(s)=e^{-\eta G(s)},\qquad
U_k(s)=\inf_{a\in A(s)}
\mathbb E[e^{-\eta r_k}U_{k+1}(S_{k+1})\mid s,a],
\qquad V_k=-\eta^{-1}\log U_k.
\]

这仍是对真实联合 law 的备份。把 E[r] 和 P(S') 分别存储，一般不能恢复 E[e^{-ηr}U(S')]。本轮 [JointAtom 参考接口与实际结果](joint_observation_reference/results/mac_20261217_v1/)用精确经验联合原子展示了同边际、不同配对引起排序反转，并保留旧风险中性摘要兼容性。

一般 driver 依赖 y/z 时，必须使用相应递归算子。不能直接把 exponential 子类的备份当作全部 NDU。项目原理论与该子类的对应、符号和范围见 [跨文档审阅](CROSS_MODEL_THEORY_REVIEW_ZH.md)及其来源索引。

### 3.1 从局部计算到根 NDU 的误差界

[一般离散NDU误差预算](NDU_CLOSED_LOOP_ERROR_BUDGET_ZH.md)补齐一个关键条件链。对明确的implicit节点，令X_i=r_i+C_next(s_i)、z=E[Xw]/Delta、y=E[X]+Delta*g(y,z)，并要求创新条件均值0、协方差Delta*I、根存在及kappa=inf(1−Delta*g_y)>0。只有同时满足1+g_z·w_i>=0，才得到所用离散节点的比较性；连续BSDE比较定理不能自动移植到任意Gaussian Euler离散步。

在有效共同域内L<=1/kappa。对已经冻结的critic，记算子误差epsilon、Bellman拟合残差b及真实部署actor的近似最优gap tau，则

\[
E_H=e_H,\quad E_k=L_kE_{k+1}+\epsilon_k+b_k,\qquad
V_0^*-V_0^\pi\le2E_0+
\sum_{k=0}^{H-1}\left(\prod_{j<k}L_j\right)\tau_k.
\]

需要的联合law一般是(r,S',创新,时钟,reset,费用)，仅保存(r,S')也未必足够。z的误差可按1/sqrt(Delta)放大，均值误差为0不保证z误差为0。该界使用实际actor的tau，不把不可实现的逐态oracle代替共享网络。它也没有证明非凸训练达到全局最优。

对两份完整候选分别做policy evaluation，真实改善的接受下界为Delta_C_lower−E_eval,1−E_eval,0；只有严格为正才接受。外部目标、共同输入、完成要求及统计事件必须一致。新的账本模板保留未测量常数为null，没有用有限机制门虚构自然任务误差界。

### 3.2 保持正权的离散算子与实际经验求值

[正倾斜方案及证明](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/456c9b00836c70911b003f597ddc858023c751e2)从 driver 对 z 的凸共轭入手，使用真正正的倾斜密度而不是可能带负权的 Euler 权重。有限 facet 分支具有明确的正分母、隐式 y 条件和比较界；对连续控制域的 facet 近似误差、Gaussian law 的指数矩与时间离散一致性仍须单列。固定 η 的 entropic 分支属于另一个明确的 concave quadratic driver 子类，不能不经验证套同一个凸共轭定理。

[Python 有限参考及实际原件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b451a9adf7e1eebbb81626a421815dee7c0ad61d)已完成 6 组、18 次成功求值、43 次预期拒绝。正权经验原子给有限分布上的单调性；不能据此宣称经验 law 已近似任意高维总体或连续 BSDE 已收敛。

研究分支 [14ef7d2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/14ef7d2238cf9cd394f8ab4e489a47ceb7e0bcd9)将原成对样本保存在不可变 JointWorldModelV1 中：只合并相同 next-state 与相同 reward raw word，整数计数和 sample/evidence 来源保留。Q32 概率投影是另一个有明确舍入误差的视图，不替代精确 count/N。

[e8732f2 的固定风险备份](joint_entropic_rust/)通过模型内部查询联合原子，要求冻结 target 给全部预测后继提供 continuation；不接受 caller 临时造出的公开 prediction 作为不可变模型。其明确的实数目标为

\[
\widehat B C=-\eta^{-1}\log\!\left[
  \frac1N\sum_i c_i e^{-\eta(r_i+C(s_i'))}
\right].
\]

实现以最小 payoff 中心化、补偿求和和 log1p/expm1 稳定化，拒绝非法输入、缺失后继、非有限中间量和正权数值消失。稳定计算不是严格舍入界；numerical_error_bound 与 population_error_bound 保持 None。状态、费用、终端、时钟和 reset 由外部明确合同给出，当前 API 没有凭空补造它们。实际 Rust 工程门见第 10 节。

### 3.3 经验 law 到真实 NDU：可用保证与确定反例

[总体联合 entropic 推导](population_joint_entropic/POPULATION_JOINT_ENTROPIC_ZH.md)已经完整独审。对连续无原子总体，任何有限经验表的 raw TV 都等于 1；因此“更多经验原子”本身不能提供小 TV 误差。另一方面，固定一个完整 payoff 的期望可以用独立校准直接控制，不必先估整个高维 law。

条件于训练信息，先冻结完整 continuation、η、节点语义、样本数和真实总体范围 \(l\le X=r+C(S')\le u\)，再取有效条件 IID 校准样本。记 \(D=u-l\)，同时控制 M 个冻结 payoff 时，

\[
t_N=\sqrt{\frac{\log(2M/\delta)}{2N}},\qquad
|B_PC-B_{Q_N}C|
\le \min\!\left\{D,\frac{\log[1+(e^{\eta D}-1)t_N]}{\eta}\right\}.
\]

文稿给出 MGF/Chernoff 和 log-ratio 的完整推导、data-dependent partition 区间、统一覆盖类和共同 metric 下的 Wasserstein 界。总体范围不能取样本 min/max；完整有限表不能默认覆盖未列后继。

一个完全落在当前容量内的反例是：16,384 个均匀后继、1,024 个 IID 样本，看到样本后令已见 continuation=1、未见=0。经验 CE=1，而总体 CE<1/15，所以每次实现误差都大于 14/15；错误地套一个事前固定 target 的界却会声称小于 1/8。immutable、digest 和真实 IID 原始行同时存在，仍不能取消 target 的事后选择偏差。

实际 [固定算术检查](population_joint_entropic/ACTUAL_RESULTS_ZH.md)唯一执行成功，CPU 0.25555 秒；未取样或调用模型。范围宽 1、M=1、δ=1/20、N=16,384 时，η=0.1/1/5 的公式半径点值约为 0.011153/0.018067/0.188320。它们是既定假设下的保守数值诊断，Decimal 两精度一致没有替代严格有向区间。

对固定 η 的共同状态/动作/完成合同，真实 backup 是 1-Lipschitz，因此统计、数值与表示误差可进入第 3.1 节的 \(L_k=1\) 递推。实际 actor 的逐节点差仍需测量或证明。更直接的验收是两份完整冻结策略的根评价：仅当 \(C_0^1-C_0^0-E_0^1-E_0^0>0\) 在有效联合事件上成立，才支持真实改善。一般 \(g_z\) 分支还需联合 \(XW/\Delta\)、全部坐标置信预算及正确范数，不能用当前 \((r,S')\) 表补造创新或时钟信息。

### 3.4 严格经验 CE 数值包络已经实际核验

[严格区间参考](empirical_entropic_interval/EXACT_EMPIRICAL_ENTROPIC_INTERVAL_ZH.md)直接接整数count、Q32 reward与continuation/eta的原F64位字，将输入解释为精确有理数。固定域为K≤1024、N≤16384、|raw|≤2^32、eta∈[2^-10,16]、|r+C|≤2^20、eta跨度≤32；不将F64的0.7位字换成7/10，也不先量化概率。

核心用2^-192网格逐步向外取整；exp采用degree40交错余项与最多六次平方，log采用96项atanh级数和显式尾界。min-payoff原子保证partition≥1/N，最后得到精确有理CE区间，成功返回须满足宽度≤2^-100。区间证明不依赖libm误差猜测或两个小数精度相合。

[首次实际原件](empirical_entropic_interval/ACTUAL_RESULT_ZH.md)已在314f189发布：8个固定成功调用、4个内含的独立Decimal200有向参照、26个指定拒绝全部通过，CPU0.190504秒、wall约0.216257秒、RSS13,893,632 bytes。全部数值验收使用原分子/分母，源前后SHA一致。没有模型、Rust、新样本或旧门重跑；1024-atom全域性能没有由这些少量病例推断。

对给定有限点p，若参考CE在[L,U]，则绝对误差严格在[max(0,L-p,p-U),max(|p-L|,|p-U|)]。本次p=0/1是固定检查输入；真正Rust输出需和同一immutable model/target/owner身份一起取回，再作比较。当前生产numerical_error_bound仍None，tilted_weights/weight_sum误差和总体law仍分别开放。

## 4. Merton 型子问题的正确位置

[Merton (1971)](https://www.sfu.ca/~kkasa/Merton_71.pdf)提供了随机动态下的消费与投资组合控制结构。如果某一步已经得到合法的条件增益 μ、协方差 Σ 及风险参数 γ，可形成局部目标：

\[
\max_{w\in\Delta,\ c^\top w\le b}
\left\{\mu^\top w-\frac\gamma2 w^\top\Sigma w\right\}.
\]

若 Σ 正定、仅有 sum(w)=1 且内点，解满足：

\[
w=\frac1\gamma\Sigma^{-1}(\mu-\lambda\mathbf1),\qquad
\lambda=\frac{\mathbf1^\top\Sigma^{-1}\mu-\gamma}
{\mathbf1^\top\Sigma^{-1}\mathbf1}.
\]

有非负、预算或模态覆盖约束时应解相应 KKT/active set。直接把无约束解逐项截断再归一化，一般不满足这些条件。若 Σ 奇异或条件增益不是二次近似可覆盖的范围，须使用不同求解器及误差合同。

这个 μ 必须已经包含有效 continuation，Σ 必须来自同一控制语义下的联合变化。即时得分、不同状态的 critic 或离线生成后的真值不能免费代替它们。该局部二次优化也不证明共享神经参数的全局最优。

已实现的 HIA 有界赔率选择器属于另一个明确冻结的有限动作子问题，173-op 原生/VM 已有真实算术验证。其严格赔率近似界和 oracle 不自动覆盖真实 critic、模型核或 F64 sampler 的误差；各层误差必须一次性、按正确单位接到总控制界中。

### 4.1 真实输出组合与策略随机化是两个变量

一次物理控制动作可包含多分支资源向量 w、输出集合和共同预算，改变同一个请求实际执行的联合生成过程。策略概率 p(a|s) 则表示在不同控制动作之间如何选择。两者要分别进入模型。

在上面的 entropic 子类，固定同一状态的动作值 U_a>0 后，仅优化随机选择概率会得到

\[
\min_{p\in\Delta}\sum_a p_a U_a=\min_a U_a.
\]

因此在有限完全观测动作问题中，没有额外约束时可以选择一个最优动作；单纯随机选择输出，不会自动产生 Merton 式内点分散配置。已有 bounded-odds/softmax 合同限制了 p，所以其内层解属于该受限概率类。该计算不能被解释为已经证明物理多模态组合的分散收益。

一个确切的区别是：令 Z 以相等概率取±1，Y_1=Z、Y_2=−Z。实际线性组合 (Y_1+Y_2)/2 恒为0，CE为0；在未观察Z时，使用独立于Z的固定随机选择，return仍为±1，CE=−log(cosh η)/η<0。先观察Z再选获胜分支改变了可用信息，属于另一控制问题。这个抽象例子仅区分共同实现的组合与随机混合，不假设真实语义质量可线性相加。真正的 output portfolio 必须把跨模态质量、共享噪声和成本写入联合动态与终端评分，才能讨论分散配置是否有效。

### 4.2 物理组合可解的充分条件

[物理output portfolio推导](MERTON_PHYSICAL_PORTFOLIO_NDU_ZH.md)进一步固定共同真实创新xi和实际组合return R(w,xi)。若微分/可积支配条件成立，令Q_w按exp(−eta*R)倾斜原law，则

\[
\nabla J=E_{Q_w}\nabla R,\qquad
\nabla^2J=E_{Q_w}\nabla^2R-\eta\,\operatorname{Cov}_{Q_w}(\nabla R).
\]

所以pathwise return关于真实资源向量w凹时，J也凹；紧凸可行域给最优值存在，严格方向条件可给唯一性。对联合Gaussian、线性质量R=w^T Y−c(w)，Merton型二次目标是精确式。真实质量不满足这些条件时，应使用真实非线性求解。

在简单形上若总体|Y_i|<=M，mean–variance近似的一致误差至多delta=4*eta^2*M^3/3。再加均值、协方差、费用估计误差e_stat，计算目标的全局epsilon_opt解满足真实regret<=2(delta+e_stat)+epsilon_opt。该界可能保守到无法判定，样本最大值不能替代总体支持界。动态时R必须包含真实continuation；只证明即时得分凹不够。真实生成law的w依赖也必须进入导数。

## 5. 训练分工

最小可研究架构应明确四组身份：

1. encoder/generator/decoder 参数 θ，决定真实输入表示、动态与终端输出；
2. critic 参数 ψ，拟合固定评价目标的 continuation；
3. controller 参数 φ，依据同一状态选择可行动作；
4. 外部评价 profile，定义质量、成本和跨模态一致性，不能由候选免费改写。

若 scorer 被允许无代价增加常数 c，entropic 报告值会增加 c，即使输出完全不变。因此评价准则必须固定，或有独立监督、校准和明确的可比较定义。合法的 preference 控制可以进入带成本的预定义 driver family，但不同目标的数值不能当作原目标改进。

先训练/接通固定生成器下的 controller 和 critic，再研究联合更新，是一种便于定位问题的实现顺序。联合训练也可直接定义，但验证必须覆盖模型变化，不能只沿旧模型的 Q 优化策略。

一般递归 NDU 的反向计算含 driver 对 y/z 的导数及递归伴随。两阶段参考验证了 g_y 链式因子；新增 [implicit_two_point_z](../global_ndu_20261216/implicit_two_point_z/) 的实际 Fraction 计算验证了一个非零 g_z 隐式两原子节点：同一步长下，正确方向收益提高 711/800000，遗漏 g_z 的方向降低 121/200000；另保留单调区间外反例。该有限结果没有验证一般连续 BSDE 求解。原相同学习率下遗漏 g_y 的 proposal 反而增益更大，这一观察保留；相同原概率 L2 位移的严格比较及一个共享参数反例说明，原学习率比较不能检验梯度公式是否正确。见 [实际等位移结果](../global_ndu_20261216/recursive_two_stage/matched_step/results/mac_20261217_v1/)。

[双层 encoder–portfolio 导数](BILEVEL_ENCODER_CONTROL_ENVELOPE_ZH.md)进一步把用户的训练问题写成内层 \(\inf_\pi Z(\theta,\pi)\)、外层 \(\sup_\theta[-\log Z^*(\theta)/\eta]\)。有限完整状态、固定可行域与严格最优动作间隔下，envelope 允许固定内层动作分支，但仍必须保留初值 \(dq\)、联合转移 \(dp\)、阶段收益 \(dr\)、终端 decoder \(dG\) 四类导数。共享策略只达到驻点时，结论只属于该驻点分支；有限步更新通常还需 hypergradient。并列动作、可学 mask/预算和步长的边界项均明确列出，不能以 stop-gradient 代替。

对同时更新 encoder、generator 和 policy 的候选，关键残差是新算子作用于旧值：T1 V0−V0。必须加上新 law、terminal、初始分布及可达域的变化。[联合模型/策略改进定理](JOINT_MODEL_POLICY_IMPROVEMENT_ZH.md)给出单调有限时域的条件展开；它没有消除新 law 的测量与误差估计要求。

### 5.1 共享策略的一个结构阻碍已经定位并给出有限修复

[四态表达证明](SHARED_85_TT_REPRESENTATION_ZH.md)从原actor与原TT action-value原件得到一个具体结论：冻结原62个非策略参数，在理想实数与有效q外包内，raw_TEXT−raw_STOP=A(x,g)+β tanh(n)，β对所有prompt共享。每组count比较使用同一个精确gap点及相同其余状态；同bin而不同gap并不足够。prompt00的count0→1要求T→STOP，prompt10的count0→2要求STOP→T；分别要求β<0与β>0，无法同时满足。原q外包进一步给任意85参数策略至少一态的normalized partition损失下界γ=19/48300。

新增一个可见特征χ=z0 tanh(n_T)，将policy扩为90参数，取解析指定的六个非零系数40、−40、−20、20、−40、−40，四态统一残差严格小于exp(−12)<1/160000<γ/4。该有限实数构造和独立复核已经发布4def777，无需为了这四态再搜索参数。新模块已完成固定CPU/F64机制验收；真实逐次调用费用、全1152态修复收益、自然任务与static STOP比较仍需各自验证。

在固定理想物理law、同费用和正密度合同下，报告另给包含forced-TT overlap M的root差距下界；M没有数值下界，所以不能把局部γ当实测root收益。该新结构是在读取既有heldout q后设计的，同状态机制检验不构成新的泛化评估。接下来应该检查交互特征的真实接线与代价，而不是继续仅靠收紧旧85候选的同一数值区间来解决表达问题。

### 5.2 Policy90 已完成真实 CPU/F64 机制验收

[完整原件与逐行/独立审阅](../global_ndu_20261216/policy_only_training/policy90_mechanism/results/desktop_20261218_v1/)已在ddb85c8发布，源版本1623d7d，原desktop作业1a287c7a4b0-774e-4702成功退出。16次encoder、1152次旧policy、1156次新policy；16 prompt × 9 gap × 8 count的全部1152态，旧16特征、5 logits、4合法log probabilities和4 probabilities四组各1152次位级一致，最大绝对差均为0。新增chi也逐态按原F64字核对。

前1152次是旧解析lambda500的零交互扩展；它有33个非零系数，并非原单轮SGD checkpoint。仅额外4次使用lambda40修复。对实际F64权重精确归一化，在原q盒与Rhi=10043/500下，partition误差上界依次约2.2436152e-7、1.0964557e-7、1.4343029e-7、2.5054474e-7，均小于19/193200。ROOT另枚举每态14个赔率多面体顶点，核到相同精确上界。

实际权重只证明属于P_Rhi；相对P_exp(3)可使用单侧上界，不声称其regret非负或权重必属该更窄类别。q>=1/3、eta=7/10时CE单侧上界为30/7乘partition上界。有限均匀随机数sampler、真实生成核和root误差仍单列。

parent aggregate CPU为7.9549199999999995秒，publication前elapsed为14.618227097205818秒；后者不是精确最终退出墙钟。parent/reaped-child peak RSS分别23,986,176 B和242,364,416 B，不能相加。原120秒whole deadline、1 GiB cgroup、单CPU/nice15有原回执；CPU30/31秒作用于每进程，不冒称aggregate CPU30秒。进程组消失，11源与20输入前后身份一致。

本轮没有训练、rollout、新Q、CDF、LP、RNG或physical sampler；accepted=false、fresh_quality_evaluation=false。完整1,440,432 B JSONL显示5760个旧bounded logits恰为±1.5，属于饱和观察，未执行backward。新90策略加62非策略会形成152参数生产布局；本模块未改写原147参数checkpoint。

### 5.3 零点附近存在共同小步改善方向

[小参数方向证明](POLICY90_NEAR_ZERO_LOCAL_DESCENT_ZH.md)固定同一四态q盒和62非策略参数，从phi90=0出发，取d[0]=-1、d[4]=1、d[80]=2、d[84]=-2，其余为0。令h=e(-1+2*tanh(n))，合法logits为(l,0,0,-l)、l=1.5*tanh(epsilon*h)，于是U'(0)=3h(q_TEXT−q_STOP)/8。

四态整个q盒均有U'(0)<=−3/8000及|U''|<=8。固定epsilon=1/32000可保证每态partition下降至少3/512000000，eta=7/10下CE改善至少3/358400000。这说明结构修复也有零点附近的小步方向；它是事后固定q的理想实数证明，没有执行SGD或实际F64有限步，不覆盖其他1148态、早期占用、root收益或新增特征费用。

## 6. 推理循环与实验闭环

可执行推理循环是：编码并记录初值/噪声/预算；根据同一当前状态构造 legal actions；计算带身份的 continuation 或区间；解 portfolio；实际执行选中动作并扣真实费用；更新状态/信念；直到终端完成或预算规定的强制完成。回退策略必须在相同生成模型与费用下有效；生成器已经更新时，仅回退旧 policy 不等于回退旧系统。

[端点不可识别反例](ENDPOINT_NONIDENTIFIABILITY_ZH.md)还证明：相同encoder初值与强制完成终点law，即使decoder、费用、预算和信息类全相同，也可对应不同的最优STOP和初始资源配置。动态law必须另有识别或明确结构假设。

已有 Natural36 不是这个在线闭环。它是固定 8 图的同图像特征重构，36 个预设计划，既没有 NDU learner，也没有像素或四模态输出。1/7/25 步各自完成 [0,1] 网格，共享初噪声而不共享中间状态。若作为整条宏动作，必须收取整条轨迹费用；若要 STOP/CONTINUE，需要同一中间状态、同一后继推进语义及可部署的 continuation。

764dce2d039e41249d0b403cb08f64d840a6a2de 的[固定网格 cursor](../real_backbone/muni_natural_features/shared_prefix_20261218/)现已完成独立 V2 科学执行：同一 25 步 master grid 分 1/6/18 步，在 1、7 处创建新 cursor 恢复；12 端点与原 25 步输出逐字一致，600 batch/4,800 sample 调用，36 checkpoint，18 个拒绝场景均无新增调用且状态不变。它仅证明同进程固定网格分段恢复，没有执行 online NDU actor 或评价中间自然质量，也不证明崩溃恢复。

原请求 1a2881ad637-774e-49db 的 launch_unknown 历史及未来启动 fence 保留。新的独立 V2 job 1a28849b2e8-774e-4bbb 已有权威成功退出与完整原件，不能据此补写原未知请求。afff73a 保存 1,243,496 B、49 成员 ZIP；2038c6c 的[原件独立 reader](../real_backbone/muni_natural_features/shared_prefix_20261218/independent_v2/independent_review/)又核 42 个 NPZ、865 个 NPY header、12 端点、全部 600 trace、36 checkpoint 与成本账本，CPU 0.619590425 秒，无 Torch/NumPy/model/RNG。旧 1/7 独立全网格仍没有被当成这批共享前缀。

本轮真实结果在 matched 条件下显示：一步标准化 MSE 约7.5，明显较差；7→25 的 NFE 从14到50，raw cosine 平均收益极小，第三噪声还下降；25步 MSE 两 posterior 均低于标准化零基线，但八图检索不能代替独立语义质量。原负比较和所有 seed 保留。[接线静审](../real_backbone/muni_natural_features/NATURAL36_WIRING_SEMANTICS_AUDIT_ZH.md)未找到足以解释这些现象的具体归一化/后验/CFG 接错。

下一项应复用已存在的 FieldSession/rollout，将它接到准入的自然请求、当前状态特征和完整费用合同。其 FINISH 用当前已付费 field 构造到 u=1 的 Euler 大步并反标准化输出；它不执行剩余所有细网格步，也不在接口内调用外部 scorer，后续媒体解码/评分须按真实终端合同另接并计费。以独立、固定评价比较静态预算、随机合法分配、风险中性及递归 NDU，并分开报告模态质量、一致性、成本和失败率。训练/评价划分、共同初噪声耦合与完整负结果必须在执行前固定。现有8图诊断不足以承担泛化比较。

同图像重构还保留已可访问的 identity-copy 基线；在非负额外费用和同一单调重构目标下，不能承诺生成控制器优于直接复制。已有 FieldSession 的最小请求适配、因果特征与费用缺口，以及尚未形成可执行闭包的 caption→image-feature 准入，见[当前措辞和接口核查](../real_backbone/muni_natural_features/NATURAL36_WORDING_AND_CONTROLLER_GAP_ZH.md)。

[Natural36 全部原件](../real_backbone/muni_natural_features/desktop_admission_v3/results/desktop_science_20261217_v1/)现已在25849ac完整可达：11件、5,469,231 B，含输入、噪声、输出、配对差值、权重绑定和完整执行账本。独立对象传输24.547秒，原Git身份逐件一致。原件可达性与独立解码重算分开验收。并行e9c25fe现已完成全部NPZ的CRC/数组读取与派生指标复算：1264项指标比较最大误差9.992007221626409e-16；另14项输入检查的sampled context跨库最大差9.5367431640625e-7，在其2e-6门限内。没有重跑模型、RNG或训练。原未知NPZ job仍保留未知历史状态，但不再阻断新的独立复算结论。用于传输原件的唯一临时ref已在确认11原件可达后，按预期commit条件删除，记录见304fc7b。

[Count-tail v5 实际结果](../global_ndu_20261216/policy_only_training/bounded_class_partition/joint_subtree_tightening/count_tail_v5/actual_mac_20261218/)在冻结候选、原网格和同一理想law下新增两个嵌套尾质量约束。实际448 LP、896精确极值、32个新增image-exp、0新增CDF，约4.16秒完成。16个prompt均严格收紧，但总体区间宽度只减少约0.0116432%；partition ratio仍为[0.9847350644247666,1.0016493155273277]，CE gain仍为[-0.00235422414305455,0.02197520588020125]。因此仍inconclusive、accepted=false。已经回收54原件、1,412,995 B，不能把区间变窄当成严格正收益。

## 7. 四模态 encoder 的新候选

本轮核对了2026年10月公开的EmbeddingGemma 2，并实际取得固定revision f9972ac的API/config/README。API返回公开、gated=false、Apache2.0；四模态统一768维，权重标称1,488,915,288 B，15资产共1,525,810,627 B，固定LFS SHA与事前声明一致。这次小元数据查询没有下载、哈希权重或执行模型。

[官方核对与最小合同](embeddinggemma2_encoder_research/)保留8192 token官方支持范围、实际config与模型卡sliding-window差异、BF16/FP32数值要求和预处理身份。新候选可以按正常流程准入，旧一代的访问门槛不适用于该公开版本；生成器条件适配仍需解决。[适配与控制目标证明](embeddinggemma2_encoder_research/ENCODER_ADAPTER_CONTROL_BOUND_ZH.md)说明：相同768维、甚至完全相同的cosine几何，也不能证明固定decoder的输出不变；八图不能识别一般768维跨基底线性映射；岭回归的唯一正则化解不能替代未见条件验证。该证明还给出entropic目标在一致return和联合law误差下的策略转移界，明确不能把embedding MSE直接代入TV误差。实际模型准入、四模态数值检查、条件映射与独立生成评价仍需执行。

## 8. HIA 的作用与真实边界

HIA 适合实现有清晰离散语义的动作 mask、预算账本、portfolio 求解、联合原子备份、资源/状态版本绑定以及可重复的 host ABI。本轮有理选择器的真实 830 native + 830 VM 调用已经通过；原 2304 条 TT consumer 的 run50206482207 因 CPU 上限退出，保留2069条完整前缀，未达到完整验收。其完整1,356,515 B ZIP及167成员身份已恢复并在83fe7ac归档；恢复原件没有改变原失败结果。新 prepared batch 只将两个固定程序的完整静态验证前移，仍逐次执行全新原 VM 和 native；源、等价论证与两轮独审已发布。其独立 [run50228551485](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50228551485) 绑定0311ac3，已实际completed/success。原始JSONL完整包含2304条：两赔率配置各1152，native=VM=expected；独立审阅另从原Q原件恢复完整host tuple和VM report hash。原runner记录aggregate CPU3.794407秒、运行段墙钟4.142101秒，在原20/21 CPU、60秒wholewall、256MiB上限内完成且group_absent=true。prepared factory admission为2，实际native和VM调用仍各2304。这个有限执行门已通过；accepted=false、物理采样误差与全局NDU最优性未由它验证。完整1,386,552 B ZIP、170成员CRC及两份inventory已恢复，53项交付在a90f68a发布；ZIP SHA256为5409fc92d03ecb72eb81579f8637843613dcbf8854ad8851ee262b2e1adbaf24。旧失败继续保留。

将高维 encoder/flow/decoder 真正迁入 HIA，还需要张量布局、浮点与混合精度、并行 reduction、attention、自动微分/伴随、GPU/NPU 后端、checkpoint 与算子误差合同。当前小整数控制核的原生正确性不代表这些神经张量能力已完成。

可行的增量路径是在已经固定的边界上先让 HIA 接管控制与账本，再逐步迁入有明确行为和性能证据的神经算子；最终是否全 HIA 由实际覆盖决定，不能把 Python 驱动或外部 PyTorch 执行重新命名为 HIA 原生。HIA 能帮助实现与验证控制语义，不能补出不存在的数据、critic 误差界或全局神经优化定理。

## 9. 未闭合项的验收条件

| 项目 | 已有证据 | 还缺的决定性证据 |
|---|---|---|
| 共同控制状态 | encoder/历史充分性的条件证明 | 真实可达域充分性或可用近似误差界 |
| 非线性备份 | JointAtom参考、正单调有限Python、joint/count-N/owner entropic Rust；原workspace59测试全部通过 | critic完整消费者、真实数值包络与自然校准；fix/fmt后源未另测 |
| controller 训练 | 有限递归梯度、4轮partition首跑；新增四媒体共同生成/反馈参数真实训练达到固定两参数类最优 | 自然encoder/critic/生成器共享神经权重端到端收益及更大策略类 |
| 共享策略 | 原85四态障碍、90解析修复、1152零扩展与四态F64机制、零点有限步证明 | 实际费用、152参数生产接线、全状态训练及独立自然收益；旧v5比率仍跨1 |
| 实际数值 | 有理HIA控制核与原生执行 | 浮点生成/采样误差到控制目标的总界 |
| 自然输入 | Natural36 及共享前缀 V2 完整原件/独立复核；已有 FieldSession/FINISH | 自然请求/因果特征/费用与 online NDU 接线，独立质量及四模态媒体输出 |
| 工程闭环 | 账本、回执、回滚与局部实现 | 生产消费者、完整重启/版本/费用一致性 |
| 原件完整性 | JointAtom、v5、Natural36全部11件与独立数组复算、TT完整2304及ZIP、policy90完整结果已核 | 原Colab19件完整恢复；原未知作业保留历史状态账本 |

不能用一个完成百分比把这些不同性质的任务合并。理论可行、接口可执行、有限算法正确、真实学习收益和生产完成是不同结论；每一项应由其对应证据关闭。

## 10. 当前资源与执行选择

2026-12-18新的[Colab实际提交](colab_step_projection_reproduction_20261218/actual_submission/)仍只有唯一原execute。原RECONCILIATION_REQUIRED之后，正常inspect-v5已观察到REMOTE_TERMINAL/compute_succeeded；CAS完整449B stdout自报云端scientific_complete与transport_complete。正常collect-v2实际失败COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS，19科学文件仍缺。649e466保留当前安装源码闭包、原runner身份与实际CAS；终态写入在逐文件缓存之前，不能由终态推完整回收，也不能从源推定runtime消失责任方。旧inspect未知历史及其future-launch fence保留，新旧两组十九件严格分开。

早期格式修复后的 run50254848491/attempt1 已实际通过，12 命令 exit 0，真实 just fmt 执行，完整 89,571 B/57 成员 ZIP 与全部 53 manifest 文件已在 88f2a69 归档。它绑定旧 29d14d2，不能覆盖新 e873 Rust 代码。Mac 两次新 Rust 门都未进入测试，V2 原 checkout 超时/cleanup EPERM 与后续 PID 只读观察见 [Mac 最终记录](mac_crate_gate/results_v2/)。

旧[Actions工程门](joint_crate_actions_v1/)的run50272875469已真实编译并测试55项，54通过、旧loaded harness1失败；12新增joint/entropic全通过，完整ZIP在e8172dd。bc45090修正进程观测harness并包含新owner adapter；2cdf545唯一触发的run50287439796现已完成59/59测试，4个owner和12个joint/entropic全部通过。完整332成员ZIP、独立复核及实际fix/fmt四文件已在890ffef发布；测试绑定fix之前的bc45090，后处理源未追加测试。以下段落保留历史资源与失败原貌。


最新复核为2026-12-18 07:47 UTC：[正常资源查询原件](resource_recheck_20261218_0747/)显示Colab qiqian/T4已authenticated=true、ready=true、profile_binding_ready=true，active_runtime_count=0；资格仍不保证分配。Kaggle三个已配置账号仍HTTP_ERROR。两个查询实际exit0且日志完整，没有新云科学任务或账户轮换。下段05:42结果保留为当时选择desktop机制验收的历史依据，不能继续据此称Colab当前未认证。

原科学请求07:51的完整inspect保持原request/account/job/source/intent与21项manifest，报告REMOTE_TERMINAL和provider成功终态；没有outputs或release证据。原5,418 B execute回执也已按原SHA恢复，与manifest及terminal构成完整三锚。对精确原CAS目录的有界文件名遍历完整结束，只见原stdout/stderr两个日志，19件科学数据仍缺；旧collector管理目录不存在不等于从未执行。见[恢复观察](resource_recheck_20261218_0747/RECOVERY_OBSERVATION_ZH.md)。

旧collector随后经正常运行时正式future-launch fence，历史unknown保留。保持原科学身份的正常collection-only v3实际failed/exit2、日志完整，空间预检通过，明确返回COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS。因此当前provider路径已不能恢复旧runtime数据；后续独立复现必须采用新执行身份，不能把其结果补写成原19件。

独立格式run50250701225在08:04 UTC结束为failure。完整42成员ZIP与平台SHA匹配，回执确认Git status因threaded lstat资源错误退出128，尚未调用just fmt；source pin、完整1,076路径diff及其0个formatter-owned变化检查已通过。此处是工程门的实际失败，完整原件保留，修复与后续真实格式执行另记，不改写policy90机制结果。

2026-12-18 00:42纽约时间，正常hepta-compute的Colab qiqian evaluate返回AUTH_KEYRING_LOCKED，Kaggle已配置候选返回HTTP_ERROR，均ready=false；较早Colab ready的回执作为历史保留。小规模policy90机制验收随后已在已有desktop CPU reference完成，见5.2。实际metadata与工具版本检查已确认Python3.12.3、Torch2.14.1+cpu、NumPy2.4.6和just1.51.0；该preflight没有调用Torch模型、训练或科学计算。原始回执及待source闭包复核的选择见[环境记录](../global_ndu_20261216/policy_only_training/policy90_mechanism/environment_20261218/)。本次没有修改正常路由、凭证或资源限制。


## 11. 2026-12-18 12:54 UTC：本轮新增证明、训练与实现

### 根目标与风险状态

固定根η必须与随机折扣的根单位一致；局部单位的风险参数为η_t=η_root D_t。每层固定相同局部η可能改动最优动作。9cc4/487720的7/7精确检查保留随机折扣联合性、STOP归零及错排反例。
普通后验不能替代未归一化风险信息，只保存归一化风险belief还会丢掉partition质量。[88e968f首跑](fixed_eta_risk_filter/ACTUAL_RESULT_ZH.md)把物理滤波、参考分布风险滤波与DPP对照独立路径穷举：6组、134策略、16,402完整路径，其中128主策略在两参考观测分布下相同。完整策略保证限于非零风险、相同support及可行预算；零风险锥边界只保值。

### 从误差界到真实更新

[c3955df理论](self_normalized_risk_gradient/)证明自归一化梯度有限样本有偏，ESS不能代替置信界；随机分母下是联合误差事件，critic值误差也不能直接充作梯度误差。有效梯度误差与统一曲率界必须同时约束实际可行步，所需生产常数没有设为0。

[partition训练首跑](partition_gradient_gate/ACTUAL_RESULT_ZH.md)直接估计Z=E exp(−ηR)的梯度，消除本有限模型中的随机分母。η=ln2，两步共享独立Bernoulli参数，R=2·1{动作不同}。四seed各65536路径，全部四轮执行：首步接受、随后三步hold；Z由23/32降为36241427185/57982058496。
共享独立参数类最优5/8，差2640625/57982058496；真正历史反馈可达1/4，属于更大类，本次未达到。每轮先固定提交决定，再做真值审计。保留全部轮级计数、分数、决定及RNG状态，没有逐路径保存有序序列。实际CPU1.254668秒，parent测量1.360107931秒，原件含父回执73326B。PRNG不证明条件IID，此门不等于自然神经模型或BP替代。

### HIA的实际新增范围

三操作终值核计算u0+u1+select(u1,u0)，两个checked add保留溢出语义；dyadic共同分母和增长界解释其有限风险意义。22例在baseline/candidate native/VM四臂一致，每臂16正常和6溢出均保完整u64。直接object1088B、shared ELF13728B、五份SMT和349629B完整成本账已按服务hash核回。自有输入规范化推得778B canonical Core并匹配服务hash，这是内容身份推导，不是原unknown读取成功。
独立SafeCore验证针对实际同一ELF，依赖明确caller/loader/stack/solver条件。baseline=candidate，artifact_bytes改善0、净收益false；外部费用null、full_search_cost_complete=false。ledger中未归属调用不能全计入此context，native child时间已包含于evaluation不能重复相加。
该整数核及dyadic增长证明不自动覆盖训练所得非dyadic分母、完整risk filter或F32/F64/tensor/GPU。原canonical读取job仍unknown/cancel_unknown，未据后续hash改写。

### 仓库与下一条实链

[main009f新审阅](main009f_encoder_pipeline_audit/MAIN009F_ENCODER_PIPELINE_REVIEW_ZH.md)新增12源全文、301978B、7813行。公开V3/V4投影及序列评分存在；source_bytes摘要不等于真实预训练encoder，scalar cell score也不等于四类decoder完成回执。7c2c37a是历史PR base，三读current main仍009f，本轮没有新增main差分。

[f6c3430 V4 cache](sequence_cache_v4/CONTRACT_AND_TEST_PLAN_ZH.md)新增退休Arc计费与实例内epoch/generation fence，并调用原Reader；6Rust文件新增473行、6必要测试已在6da03ec接入真实两crate工程门；唯一run50304023397于13:52仍queued。新wrapper没有自动迁移全部旧调用点，owner/current-use与跨重启恢复仍开放。

当前普通Colab缺完整模型snapshot输入，child的32MiB文件增长限额不能新建1.49GB完整权重；没有拆权重或改profile。预训练encoder四输入worker和一次生命周期controller已有源候选，未实际执行。
该独立tiny门现已完成正常Colab执行、完整原件回收与独立数值复核，见下节。其业务身份与旧19件缺失原件严格分开。


## 12. 2026-12-18 13:54 UTC：四媒体真实联合更新与工程结果

### 12.1 两项共享参数确实由采样梯度更新

[tiny实际报告](tiny_multimodal_joint_20261218_v1/ACTUAL_RESULT_ZH.md)和完整原件已在840c44f推送。固定16个四输入bit context及4个有序输出模态对，四轮每cell 1,024条路径，共262,144条；真实text、PNG、WAV、AVI bytes经发送、接收、hash与有限码字解析，第二输出命令使用第一输出实际接收的bit。固定码字不是预训练语义encoder，完整byte传输也不是网络吞吐实验。

两项共享参数分别控制生成匹配率ω及反馈翻转率p；两次生成共享ω。R=1[Y1=T]+1[Y2≠Y1]，η=ln2，理想模型有
Z=(1−ω/2)(1−(ωp+(1−ω)(1−p))/2)。
直接用exp(−ηR)乘联合score估计Z梯度，实际可行更新同时扣固定梯度误差与曲率项；每轮先固定接受决定再做真值审计。初值ω=5/8,p=1/2，参数域ω∈[5/8,3/4],p∈[1/4,3/4]，四轮3接受、1hold，最终ω=p=3/4、Z=55/128。该域两偏导严格为负，所以这是所声明两参数类的全局最优；不外推为全神经权重或所有历史策略的全局最优。更大完整反馈类可得25/64，此差距保留。

同一最终生成器的最优静态输出组合Z=29/64。扣固定逻辑反馈费κ=1/64后，CE改善严格下界67/1856>0；fee不是测得的端到端部署费用。正确联合law的Z=110/256，而错误输出边际乘积给119/256，会相对static116/256反转排序。这说明本例必须保留输出相关性，不否定正确的条件分解。

各轮真实计数与理想Z分别保存，固定PRNG不被当作IID证明。接受门的概率解释明确依赖所声明条件独立模型；实际四轮误差事件均真，不等于一般自然任务的置信保证。

### 12.2 完整接收、实际资源与HIA可组合范围

唯一正常Colab execute与collect均成功，完整274,385B science ZIP、worker receipt、stdout/stderr按原manifest核回并确认release。独立reader逐件解析13ZIP成员、8媒体、64×8×4计数、参数链及接受margin，finite gate通过；原owner的数值字段未改写。完整307,416B原件包另含运输失败/恢复原文、接收程序、原源与独审，不重跑科学。

worker实际CPU54.849714秒、发布前wall55.092880809秒、RSS109,805,568B；owner全流程198.272983229秒。T4分配不证明GPU执行，正常32MiB为文件增长限制。原两组各19件缺失科学文件仍不完整。

最终ω=p=3/4为dyadic，固定诱导核可将第一步风险质量表示为(9,15)/64与(10,6)/64（T=0）；现有HIA checked-add终值核对应33/128与22/128，合计55/128。T=1两行交换对称相同。核选择位是bool(Y1)，并非采样策略硬币B；B吸收入此固定诱导核。详细[条件绑定](tiny_multimodal_joint_20261218_v1/final_policy_to_hia/FINAL_POLICY_TO_HIA_ZH.md)是解析组合，没有新增native/filter/CE/log执行。中间非dyadic训练参数与fee因子2^(1/64)仍在该核外。

### 12.3 当前生产工程

run50287439796绑定bc45090，已在原workspace实际完成just test→just fix -p→just fmt：59测试全部通过，含4个新owner与12个joint/entropic测试。原1,466,256B/332成员ZIP及35项独立复核在890ffef；4个实际fix/fmt后文件已按原preimage应用。其中1处Clippy改为同语义match guard，其余为格式；测试绑定fix/fmt之前的源，后处理源未额外重测。

6da03ec的缓存门固定f6c3430，真实原workspace同时测试infer-core与infer-worker-host；run50304023397已排队，结果未到不写通过。后续接线优先补controlled owner-fit的真实步骤/时间/工作内存口径，再将CellUpdate请求的dataset/frontier/generation/credit/mask与实际产物绑定，保留原owner与DENY_ALL权限。

完整预训练模型仍需正常provider的只读输入能力、固定15资产真实字节与生命周期，再进入实际encoder/decoder适配及自然任务。新的资产观察器仅核原输入，不授予provider权限，不修改profile或现有资源限制。


## 13. 2026-12-18 14:54 UTC：真实回执与进一步可验收条件

### 13.1 新拟合源与严格数值接收

2bc2d45在原owner冻结/strict-fit路径加入WorkControl，并只从同一owner/artifact产生实际数值观察，保存F64原位字、count/N、配对来源及完整目标。
6c3bc48在原sample/cell循环完成后递增私有计数，同一Instant计时；普通失败保留实际工作和原始错误。预留预算不是完成量，未知内存仍为None。四个新stage2测试尚未运行。
ec06415唯一触发的[run50314502248](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50314502248)固定2bc2d45，14:48仍queued。5f3b4b3独立接收器将从真实日志重建六项来源/模型/目标/位字，再调用原精确区间核心；目前未执行。旧59项不覆盖这批新增源，待运行64项也不覆盖后来的stage2。

### 13.2 完整模型执行入口

[desktop实际预检](desktop_model_admission_v1/actual_preflight_1a2898bd2b4/ACTUAL_PREFLIGHT_ZH.md)已在5f3b4b3完整发布。普通H job 1a2898bd2b4-774e-596a成功exit0，24,094B stdout和0B stderr完整接收；第一次status的SSH运输错误保留，同一原job观察恢复，没有重启任务。
依赖metadata、CPU-only Torch及可用盘/内存为观测，不是模型已加载。14:54前新环境准备已由普通H启动job 1a289a5275b-774e-5a36，尚未完成，源SHA62a87fdd固定；900秒/4GiB/一个CPU为本次请求上限。新独立CPU方案冻结同一完整模型revision与四输入工作量，使用新目录/环境。15资产完整身份、12forward、原向量、tower调用及后续真实decoder/控制仍待执行。Colab的缺输入能力与Kaggle认证故障不因新的desktop任务消失。

### 13.3 Encoder初值的决策价值

[新证明](encoder_decision_acceptance_v1/ENCODER_INITIAL_DECISION_VALUE_ZH.md)在固定η、共同完整收益[a,b]及可测耦合条件下，良路径收益差≤δ、失败概率≤ε时，得到锐误差
\[
\Psi=\delta_*+\eta^{-1}\log[1+\epsilon(e^{\eta(D-\delta_*)}-1)],\qquad D=b-a,\quad\delta_*=\min(D,\delta).
\]
每步失败界必须条件于此前匹配，才可取ε_path≤1−∏(1−ε_k)，无需独立性。初值同一fibre内对所有共同合法策略统一误差≤e，代表策略的真实损失≤2e+τ。
共享网络的完整历史近优界还需分别保留A_info+A_shared+2E+τ_opt。非凸驻点与embedding相似度不提供这些项；即使compressed模型完全准确，丢失已揭示决策信息仍可有正gap。两项原拟有理常量已独立手算，没有新增checker或重复实验。一般递归driver仍用自己的比较条件和误差传播。

### 13.4 HIA与学习更新

[最新合同与实现判断](HIA_NDU_TRAINING_BOUNDARY_20261218_ZH.md)对Hepta a2f/Runtime e615五份当前合同全文审读。变化Core在受支持域内必须保持实际baseline行为，是编译优化的接受条件；学习有意改变参数和输出，由owner版本与共同NDU任务评价负责。
随机轨迹费用须进入共同收益或递归driver；仅对明确的外层J−κ目标才外扣κ，已计费用不得重复扣。新来源不代表安装升级或本任务新增HIA机器执行；高维tensor、浮点、梯度和GPU仍需真实证据。


## 14. 2026-12-18 18:06 UTC：实际数值、私有训练更新与自然生成候选

### 14.1 真实 Rust point 已接严格参考

[52a8584原件](owner_numeric_actions_v1/actual_50314502248/RESULT_ZH.md)包含run50314502248的64/64 JUnit、46命令、1,501,252B/358成员ZIP与全部来源针。测试绑定2bc2d45；test32.377448s、fix9.233772s、fmt0.214887s，后处理两个numeric源按正确前像应用，两个已被Stage2改变的controlled源未覆盖。后处理字节没有借测试前结果外推为已重测。

六组从实际stderr抽取，完整重建owner/model/profile/source/target/count/N及F64原位字。独立严格接收6/6，CPU0.230695s、wall0.278702s；原核心与输入前后字节相同。实际F64的0.7解释为精确二进制有理值。

read的CE向外显示为[0.332899211411,0.332899211412]、[−0.00329301838457,−0.00329301838456]、[−0.931336731959,−0.931336731958]；相应点绝对误差严格上界为2.22033183658e−16、1.28923692150e−16、7.25534349004e−18。abstain精确0。该有限两动作比较已经显示风险参数改变最优动作；严格判定使用原Fraction端点。

F64点不落在极窄真值包含区间内不等于失败，评价是点到真值区间的误差。tilted weights误差、生产普遍数值界与自然总体保证保持未建立；孤立六行数值自洽也不能自授owner来源认证。

### 14.2 真实 resident 到私有下一代

[8c4bc46源码及审阅](terminal_table_update_v2/ROOT_APPLICATION_ZH.md)接入真实native owner：opaque resident、原Memory/ledger/registry、Evaluator signed freeze、实际full-mean Replay范围、同producer/objective/run下一generation、完整cell mask和实际fit/process工作共同绑定候选。源码794行与合同/审阅分开提交。80d660b已推固定8c4bc源的双crate门，实际run50354880829 queued；覆盖B1、Stage2/3和私有V2，本次编译、测试、fix/fmt与完整收件仍待。

同一plan/evidence在拟合后及发布前后重新freeze。独审发现并修复ACK重试问题：原source撤销或resident消失后的失败，仍可返回同一完整操作的真实历史ACK及原错误，既不恢复模型也不恢复授权；历史查账自身失败仍可能替代前置错误，此限制保留。原fixture补相应真实重试断言，未运行不写通过。

监督仍是指定terminal表的条件均值，不是风险敏感partition目标或NDU advantage。process HWM是整进程历史近似观察，不是本次独占working set；原None未填零。通用CellUpdate、耐久累计失败费用、共享参数全局选择与NDU credit继续开放。

### 14.3 环境首次成功与真实媒体入口

V1–V5失败原件保留；正式metadata的112477B原stdout与63成员archive已闭合。V6正常job1a28a2e1f85-774e-5f37权威succeeded/exit0，六命令成功且清组，39包/10个Transformers源针符合固定锁；wall140.062720s、CPU55.596174s。原24官方轮55350765B并行下载32.352076s，未取用V5未观测缓存。V6完整67原件与V5失败29原件的纯IO归档进程均exit0，ZIP分别1774620B、1569990B；全字节分页接收/CRC/逐成员身份未完成前不写已收齐。

模型资产请求绑定实际environment及runtime两SHA。原job1a28a362b03-774e-5f81启动unknown，正常status/read未找到原job目录；正式retire_unobserved只封未来启动，历史未知与quiescence未证实保留。没有把提交请求写成已下载模型。原create-only资产stage在任何GET之前原子创建，恢复未删除它或把未知partial当完整资产。新同源同预算job1a28a3e2d7b-774e-5fc8现已权威failed/exit1；HTTP200声明1488915288B，实际524178767B短读，wall325.589419s/CPU8.675080s，严格拒绝ASSET_INCOMPLETE。35原件及7完整小件已接收，ROOT独立189项联合收件检查通过；partial未读或验全，不派首12forward。新range方案准备中；原子stage互斥不能说明旧unknown历史从未执行。

[EPIC16元数据](epic_candidate16/)固定16个不同participant、8train/8eval，16原URL的HEAD完整stdout均200、无redirect，总声明1956384776B。随后从原job目录正常读取exit/started/witness，绑定同job/nonce及exit原SHA，确认exit0、完整durable日志；五次status运输失败保留。be3c85b已推完整GET源码和实际启动原件，正常job1a28a4bf1b0-774e-603d launched；900秒/1GiB/CPU100，16件正文预期1956384776B。完整正文/MD5/SHA、实际GET终态、音轨/PTS、clean/damaged派生及64自然encoder仍须验收。许可与研究范围按原资料保留。

### 14.4 完整神经输出过程的参考实现

[神经媒体候选](neural_media_worker_v1/CONTRACT_AND_PLAN_ZH.md)的四新源1101行与原严格参考242行已全文双审，独立peer5976无剩余静态阻断；未执行。827187参数覆盖初值adapter、受控forward、policy与四类head。公共状态只接实际输出bytes的解码反馈，target/packet ID与私有创新标签不传入公共树构造。

每context实际产生四种基线媒体，再最多两次refine/STOP。UTF8、PNG、PCM WAV、4fps AVI来自实际head，统一质量Q=Σq/8+min(q)/2在完整终端组合上评分，结构费用另计。该逻辑fee未校准为实际部署成本，简单重构质量也不代表自然语义能力。

dyadic五动作k/16与两级实际反馈构成73叶、分母1024的完整law；八context合584atoms/N8192。这是解析概率分母，不是8192个IID样本。收益Q32量化的两端总误差至多2^-32，只有严格CE新下界减旧上界大于该数才接受，所以实际完成后gated提交能证明改进同一有限训练目标；评价participant收益另报。

连续surrogate autograd只提出candidate；argmax、codec和dyadic后的真实联合law决定提交。四臂各固定四轮，全部16proposal与初值17checkpoint保留，hold不删。固定同一generator的public-history自由菜单放松给有限policy regret上界，不声称共享神经权重可达或generator全局最优。

真实自然bank、64次forward和父监督必须完成后才可首次执行。拟96MiB/600秒为独立新阶段合同，未修改旧运行门。遗漏prefix媒体不能从hash独立评分，gradient hash也不能重建未保存梯度；这两项限制已在合同和peer中说明。

### 14.5 主干与工程队列

[main430f固定审阅](main430f_incremental_audit/MAIN430F_INCREMENTAL_REVIEW_ZH.md)相对009f有15提交，净一测试文件+4行；Root全文读608行/19773B，新增退役identity及实际reverse服务断言，没有净生产源码变化，不扩大旧全仓语义覆盖。

旧cache V1因缺两件include_str文档而编译失败，完整187成员ZIP已回收；V2补齐30针，run50335953407在17:26仍queued。fc6733 owner门50333844087同样queued。二者后续正常查询仍queued，不能证明后来的8c4bc46已通过。新run50354880829已绑定8c4bc46/tree14ce29、64针1067611B，保持完整workspace/实际NUL diff及68 Bellman期望与3个Agentd必要叶，尚无实际结果。

## 15. 2026-12-18 19:44 UTC：训练—推理等价、模态初值与实际阻塞修复

### 15.1 同一联合law连接训练与推理

[最终条件证明](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/038aa1a2bff4fd6b7328828f8308855c4a3281ef)以真实输出bytes的解码反馈定义公共历史；target、样本ID和私有创新不进入actor。五动作k/16及两次refine/STOP形成73叶、总质量1024；八context为584叶/8192质量。这是解析概率分母，不能说8192个IID样本。在线执行器必须采用同一F32、codec、动作划分与随机位解释。

Q=Σq_m/8+min(q_m)/2，费用分别10/64、15/64、19/64，初始生成/策略/refine/终端完成各按合同计一次。两策略Q32量化总误差≤2^-32，严格新CE下界超过旧上界且差值>2^-32才接受，因此通过的gated更新改善同一有限codec经验目标。连续surrogate autograd只提候选，完整新law决定提交，未证明它等于离散目标梯度。

固定decoder的公共完整历史自由策略放松给有限regret界；共享神经参数是受限子类，放松最优不等于全参数全局最优。一般g_y/g_z递归NDU仍须另行闭合。Merton结构用于联合风险、资源约束及有条件的局部求解，未假定自然输出质量都线性可加。

### 15.2 模态专属初值

[typed V2](neural_media_worker_typed_v2/)将四模态分别投影为四维，再按固定模态顺序拼接16维h0，W为4×4×768、b为4×4，解除V1平均池化强加的模态交换不变性。可分输入构造是存在性证明；每个四维投影仍有高维核，信息充分性缺口继续存在，实际质量改善待测。

V2为827123参数、17checkpoint共56244364 B；较V1少64参数/4352 B，不据此推断加速。初始化沿原形状消耗随机数后丢弃旧mask列，四臂共同初值与初始Q32 law相等门不变。固定seed只绑定初始化，不证明推理IID。ROOT独立34项双向原字替换核对、完整源与peer已发布f64093a/61f6dcd，实际训练仍未运行。

### 15.3 已应用的NDU输入边界修复

新增12全文源144037 B/4244行审计发现：完整权重校验只在score_frontier路径，单Pareto候选或abstain可能提前成功；owner生产policy digest也未做同等范围/总量校验。[f3b3d4a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f3b3d4af1a654c05d3f1f90d94bd9f602e016aed)已把共同校验移到evaluate与owner入口，保留合法Q32/digest/权限语义，非法输入错误优先级有意提前。

3生产源/2测试源合计+116/−10。新增8组非法配置×3类frontier检查，以及无效owner配置不创建store内容；ROOT在真实旧像上重建补丁的126项纯文本检查通过。测试源已提交，完整hepta-ndu test→fix→fmt尚待实际结果，旧64项数值成功不覆盖这次修改。

### 15.4 输入原件与真实失败

V5/V6完整归档已经52正常binary页接收、96成员CRC/大小/SHA核验，ZIP分别1569990 B/29成员与1774620 B/67成员。保存ROOT原报告明确578条；此前控制台总计579另列，不能称JSON内有579条。primary executor随后离线，报告原字已恢复并保Git，完整ZIP实际本地副本仍待Git发布；没有重跑环境安装。

原模型stream和EPIC16 GET均保留真实失败。固定恢复plan先全读10前缀1077242946 B并成功，15小原件与完整四页plan均收齐。阶段1–3各16/16成功；阶段4的e052在正确206后TimeoutError，7340032 B残件未验证、不计覆盖，其余15块保留。阶段5已权威succeeded0，16/16和134217728 B完整收件，wall135.146939s／CPU5.179525s；阶段6正常启动。e052另准备一次完整8MiB的独立恢复合同。最终单文件LFS/Git/视频MD5仍必须再核。

首12、自然64bank与神经四臂训练尚未运行。自然bank源已纠正最近邻图像、原生PCM缩放、半开时间窗；P还须显式绑定新的完整assembly来源，不伪装旧failed GET为成功。900秒/1GiB为各独立I/O合同，不被称为20小时研究或科学实验。

### 15.5 完整工程失败与新门

[9843b06](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9843b06f74fc003318f3be228210fc1b0bd44302)保存两旧门完整ZIP。owner JUnit为288pass/27fail，失败含23长Unix socket路径、3缺codex、1未分类wiremock；cache200pass/1缺codex。两者原just test在1200秒超时，源快照未变，fix/fmt未开始。六个新增cache测试通过不等于完整crate通过。

新Terminal门50367523849和缓存V3门50373299389已真实queued。新合同先在固定原workspace构建真实codex，核binary全字身份与版本，使用独占短tmp，再跑完整crate/test/fix/fmt；原JUnit/错误/patch保留。90分钟job、79分钟step、4500秒共享command窗依据实际18–20分钟冷编译，不改写原失败、不承诺新门必成功。格式后源码未重测的边界继续明确。

main430f的30源481172 B/12872行及新增12源按精确账本保全，不把它们说成全仓每行已审。自然总体收益、通用CellUpdate、全局共享参数求解与完整HIA神经执行仍需要各自证明、实现和实验。

## 16. 2026-12-18 20:18 UTC：单路径代码、实际恢复与工程接收

### 16.1 在线执行已形成完整依赖闭包

[d790c92](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d790c921820f2159f2a92381e8def1abbab408ef)保存在线core191行、runner266行及全部5源码依赖；ROOT全文阅读协议/peer并实际纯数据核43项字节身份。
恢复同一827123参数checkpoint后，完整输入准入才一次取2 bytes，按原动作桶/私有符号解释10位；STOP不消费未来分支位。实际decode bytes反馈，target/ID/未来随机位不进入actor。
4+d头/codec执行及费用10/64、15/64、19/64与73叶语义一致；全部4+d payload保留，最终四模态引用已有文件。单次熵API不证明IID，均匀性仍是外部条件。
256KiB在线输出须从训练96MiB内预留；实际checkpoint/bank/父监督及在线结果仍缺，没有将实现当科学改进。

### 16.2 实际输入缺口逐个修复

[4f87576](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4f87576faf6ea0bf1d7e1226b4f6dd52c12ed7e1)保存phase6成功和唯一e052恢复。独立新目录取得完整8388608 B、HTTP206与盘SHA；23.270074 wall秒/0.525893 CPU秒；原7MiB未读/未复用，phase4仍failed/2。
13小原件320315 B通过ROOT101项长度/SHA/Git、原H正文和四页plan重建；8MiB payload仍在desktop，不能称已传回本地重新验过。
phase7真实16/16成功；phase8真实12个206加4个200完整文件共92324748 B成功，phase9已启动；全15资产最终校验仍待完成。[20a8a1e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/20a8a1efeec1d0823407284d172cbdb4bf9e887d)assembler V2只替换e052来源，不改变coverage，保留失败链。
首12原worker与receiver均已全文审：前者直接科学worker，后者事后七角色纯数据收件；不是Python父监督。worker可保持原字，逐15资产再次核API完整身份，由正常H提供600秒/12GiB/CPU100外层监督。
worker/API/runtime lock已实际写入并file_info核完整SHA，仍待模型组装实际成功后绑定新RUN；尚无forward。
自然P显式接受assembly.v2完整16视频/173块，四个科学依赖原字不变。P/E的singleton affinity不是CPUQuota能代替，正准备最小同PID收紧与exec接线，保留原remaining和输出界。

### 16.3 第三个完整失败和后续门

[0147658](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0147658bf38e02fe747fdab2737d2edf2aad6d7c)保存private V1 run50354880829完整1295958 B ZIP/295成员/5008359原字节，ROOT1177项独立纯数据核通过。
原test命令1200.516011秒超时、exit143且group_absent；stderr仍在编译，没有Finished/Starting/Summary/JUnit。用例计数未知，不把其他run的socket/CLI症状移入本次；fix/fmt未启动。
64源pins1067611 B在source/before/final逐字相等；test_source_unchanged=false是未达到成功赋值位置，不表示这批原字节改变。没有取消或重跑。
Terminal V2、cache V3及NDU配置完整门分别50367523849、50373299389、50376429517，实际查询均queued。新NDU门已发布18b1d64，不再是准备中，也尚未通过。
V5/V6原578检查报告仍完整存Git；主执行器更换丢失本地ZIP后，正按原版本正常只读重收，没有重跑安装或实验。

### 16.4 研究与全仓审计仍需的证据

初值、受控forward、递归NDU和同一在线law的实现已推进；下一项科学验收取决于真实自然bank与完整新law更新，不由排队状态、同维embedding、静态peer或哈希替代。
固定主干dataset与独立witness当前性缺口正核实。已有Cell journal的未知派发/成本缺测HOLD机制也已全文确认，不能笼统说仓库缺少所有失败保守机制。

## 17. 2026-12-18 20:40 UTC：完整模型、首轮编码真实失败与生产当前性修复

| 范围 | 已完成或实际观察 | 尚待完成 |
| --- | --- | --- |
| 控制理论与训练接口 | 038aa1a 条件等价证明、typed V2 的827123参数与同一codec/law在线执行器保留；一般g推导另行完整审阅 | 自然bank、真实训练checkpoint、线上生成与端到端质量收益 |
| NDU生产校验 | f3b3d4a修复无效scalarization配置；run50376429517的完整NDU工程job已实际success，artifact17264118884共2118106 B | 全ZIP/JUnit、两必要case、70源和fix/fmt前后身份独立收验；未提前报告用例数或格式后已测试 |
| 账本当前性 | 4989800已应用四Rust +234/-0；ROOT74项原字/前像/双向差分核；拒绝未确认当前dataset，保留原认证恢复 | 整个learning-ledger工程门；新增两回归尚无实际通过记录 |
| 模型15资产 | 正常assembly job1a28ad27e26-774e-64ad succeeded/0；1525810627 B全部完整；权重1488915288 B整SHA与固定LFS一致；43原件664129 B齐，ROOT566项核 | 资产资格不等于encoder质量或生成收益 |
| 首12 encoder | job1a28ad94601-774e-64df真实failed/2；首text前向6144 B向量与920 B记录保留；11输出原件97896 B齐，ROOT108项核 | TF加载报告set导致JSON出版错误；正在窄修；其余11前向、重复一致性和四模态数值门未通过；原CPU/RSS未出版 |
| 自然视频 | phase10真实failed/2，11/16完整，5块body读取超时；旧partial保留；phase11启动返回launch_unknown，原job只读核实中 | 5缺块独立小Range恢复、后续phase及全16视频MD5；unknown不重启、不视作未执行 |
| 自然编码P/E | P assembly.v2静态源已发布；E发现相同loading-info set问题，原E禁止派发；同PID affinity监督封装在独审 | E窄修及源闭包、实际资源准入、P/E和64forward bank |
| 环境原件 | V5失败/V6成功两完整ZIP按原version只读重收；548项独核、96成员CRC/SHA全部一致；原ROOT578项报告保留 | 没有重装环境或重复旧科学运行；本地恢复不改变旧失败/成功 |
| private工程V2 | run50367523849 checkout连接github.com:443三次内部fetch失败128；880 B原ZIP三成员齐，ROOT69项核，后续编译测试全部skipped | 原helper只接受attempt1；准备保留同产品源码/68pins/预算的新单push事件，未直接rerun旧event |
| cache工程V3 | run50373299389正常checkout/toolchain均success，build/test/fix/fmt步骤实际in_progress | 完整终态与原件；未由进行中推断通过 |
| 审计范围 | 固定main430f的30件、另12件及新18件全文账本分别保留；新18件238155 B/6269行 | 清单覆盖不等于整仓逐行已审；训练失败成本durable journal与通用credit仍待闭合 |

所有新失败、unknown、缺失成本和历史负结果保持原状态。阶段4失败与e052恢复、phase10五缺块及新恢复计划分别记账，不把局部成功写成原任务成功。

原43件模型组装原件、首轮11件失败前缀、环境两ZIP及private checkout原件均有独立ROOT接收记录。读取与保全不替代未完成的科学或工程门。

## 18. 2026-12-18 21:09 UTC：递归控制完整推导、153项工程通过与实际12前向

| 范围 | 已完成或实际观察 | 尚待完成 |
| --- | --- | --- |
| 一般递归NDU | 051a882发布309行完整g_z/受控扩散HJB、两类伴随、初始encoder/反馈/decoder总导数及解析物理组合最优例；ROOT24项原字核 | 一般g实际求解器、有效误差与神经共享参数全局优化 |
| NDU生产校验 | 3c0a989完整保存584成员ZIP/70针/153唯一JUnit全过，两新case真实通过；ROOT2153项独核；唯一fmt元组换行按精确前像应用 | 后处理未重测；该单包门不覆盖其它crate或自然训练收益 |
| 账本当前性 | 4989800四Rust修复已应用；76fec80触发整包run50387340004/job155455848880，实际queued；ROOT87项静态核 | 实际test/fix/fmt和两必要恢复case |
| 完整模型与首12 | 15资产1525810627 B全核、权重LFS一致；set报告修复已推；新job1a28af3f5d1-774e-6582实际succeeded/0且12 forwards，CPU111.485997s/wall117.2495044s/RSS5148684288 B；211272 B ZIP已收齐 | ROOT完整ZIP/12记录独核；generation/semantic/portfolio接受仍false；旧V1失败及成本缺失保留 |
| 自然视频 | 五缺块恢复job1a28af94b4c-774e-65a8成功，20/20子Range与5/5新完整块，CPU3.916293s/wall71.388258s；完整72593 B回执已收；旧phase11未来封存，新后继job1a28afc1ee8-774e-65b7正常launched | 39原件继续收齐、后继终态、phase12–20、typed assembler V3及16视频完整MD5/SHA |
| P/E与神经训练 | 修复E07ba已推；同PID affinity封装独审通过；ROOT全文读训练admission259/parent308/phase111 | P V3/最终闭包与自然64bank；旧ENCODE_SHA与新E不兼容正做最小级联修正；训练与在线结果缺失 |
| private与cache工程 | 原checkout失败保留；同source/68pins/资源新push触发private run50386516568/job155452929103 queued；cache50373299389 build/test/fix/fmt仍in_progress | 各自完整终态与原件，不借用NDU153项成功 |
| 全仓与真实owner | 固定main430f及30+12+18来源阅读账保留；已确认既有inference durable机制 | 真实learner锁内attempt与最终admission后结算继续接线；清单覆盖不等于整仓逐行已审 |

原失败、unknown、负结果与缺失成本保持原状态。五缺块恢复不改写phase10失败；phase11后继不改写旧unknown或把成本记零。

### 18.1 理论与生产修复

[051a882](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/051a882d35226ae4ac8fff761a7729cf34faa8e5)保留sigma同时进入扩散生成元和Z的控制依赖；加权/归一化伴随及共享参数总导数包括encoder初值、反馈与终端decoder。精确非entropic物理组合例中，删g_z项使最优−1错成+1，值差2T。Brownian鞅表示与光滑/可积/选择条件明确；神经参数驻点、离散worker和自然总体收益没有被等同。

[3c0a989](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3c0a9896c9a37306b04641605f101799fe852e08)保全NDU2118106 B原ZIP、584成员、8303353 B原字、70针及46命令；ROOT2153项核验通过。实际JUnit147主crate+6binary全过、零failure/error/skipped，test/fix/fmt均exit0。唯一fmt元组换行已按当前精确前像应用，postprocessed_content_tested=false保留。

### 18.2 实际编码、恢复与新接线缺口

首12旧作业的set序列化错误已限定修复，新作业真实12 forwards成功。完整ZIP正常同version收齐，ROOT独立核完才关闭收件门；数值/调用通过不替代自然bank或生成质量。

五个失败8MiB块以每块四个固定2MiB条件请求实际恢复，资源/socket上限不变，旧27262976 B partial未读/未复用。旧phase11 unknown已按正常入口future-fence；有限unit/目录观察绑定到新业务目录和schema，历史成本仍unknown。显式后继、后续12–20与完整视频验收分别记账。

训练父门全文审阅发现旧admission仍钉修复前E的SHA，必然拒绝新版bank；正在只更新身份常量与闭包，保留科学源、576秒子窗口/1GiB/485件输出及全部负结果。模型、训练和在线效果仍须真实完成。


## 19. 本轮：从模型误差到策略损失，以及生产训练记录的真实接线

本表覆盖截至研究提交 2dfc657 的已接收事实；各 CI 状态取最近一次正常 API 观察。后文较早记录保留其原时点和固定源码范围。

| 范围 | 已完成或实际观察 | 尚待完成 |
| --- | --- | --- |
| 一般递归 NDU | 051a882 的 309 行 HJB、受控扩散、g_z 与伴随推导保留；3715dd2 新增 233 行 encoder/forward/driver/decoder 误差、统一策略 regret 与离散联合核 TV 界，独立数学复核通过 | 验证实际模型的统一误差常数、一般 g 求解器、STOP/reset 边界与神经参数优化残差 |
| NDU 生产数值 | 3c0a989 完整保全 584 成员 ZIP/70 针/153 项实际 JUnit 全过；ROOT2153 核；唯一 fmt 换行按精确前像应用 | 后处理源码未重测；这些测试不提供自然生成收益 |
| 缓存工程 | 856d7e2 接收实际 run50373299389 全319成员及313内部原件，236/236测试通过，ROOT2110核；fix 实际600秒超时，fmt未开始 | 67aef93 的同固定源码 fix→fmt 新门50395766805最近queued，原失败保留 |
| 账本当前性 | 4989800 四Rust修复已应用；整包门50387340004最近queued | 实际 test/fix/fmt及必要恢复用例 |
| 私有训练链 | 固定8c4bc46的新门50386516568最近in_progress，实际checkout与工具链步骤通过 | 正在进行的build/test/fix/fmt真实终态与原件；不能提前记测试通过 |
| 持久化训练记录 | e0f8ab9 Stage1、aeea160默认接入已发布；c2e51d2完整Agentd门50398509641最近queued | aeea固定源实际工程结果；恢复与部署迁移仍有独立边界 |
| 五个旧训练入口 | 73078e9 显式容量V2保留V1八次语义；3c00c8d迁移五入口为显式ID、只读恢复拒绝新fit、历史查询不重训；ROOT202/167静态核 | 新3c00固定源码完整工程门；长期续写、轮换、旧版本迁移与全部外部caller |
| 完整模型与首12前向 | 15模型资产1525810627 B已由正常作业核验；first12 V2实际12次四模态前向成功；完整30件与ZIP由ROOT281核，CPU111.485997秒/wall117.249504秒/RSS5148684288 B | 完整64-bank、自然输入推广及生成策略收益；12次前向不等于四模态大模型已训练 |
| 视频输入与第13段 | recovery10五块实际完成并ROOT406核；phase13实际61子段/16canonical成功、126308699 B；2dfc657保全完整205869 B回执/四正常页/32独立小原件，ROOT300核 | phase13另53件小原件未独立收；ROOT未重哈希媒体本体；16整视频publisher MD5尚待assembly |
| 明确失败与未知 | 原11后继实际五块失败；新recovery11 job1a28b3267c8-774e-66af为launch_unknown，同key正常reconcile只复用身份且未重发；12原四块失败，恢复源已准备；14原unknown已future-fence，新显式后继源0e59a97已审未运行；15实际failed/2，已读e224_p1为RemoteDisconnected | 11原未知状态仍未权威解决；12/14新实际执行；15完整回执与明确恢复；16–20尚未运行。未知成本保留null |
| 真实四模态训练 | P/assembler已加入13–20与14显式后继的typed检查；四科学源保留；admission/parent已按修复后的E更新身份 | 当前严格拒绝15失败；最终闭包、正常P/E、64-bank、原件准入和实际训练/在线比较仍开放 |
| HIA当前能力 | 另固定Hepta a4a871，分工全文读14件255182 B/4812行；实际整数、CFG回边、调用和直接native路径存在；当前原始CI日志已接收 | 原生浮点/张量/GPU及全模态训练尚未闭合；native两个worker超时、formal首次import前缺jsonschema；旧a2f95完整基线未知，未声称精确版本差分 |
| 资源与审计范围 | normal host_list仍列原7配置host；desktop两次固定10秒health实际timeout；旧Colab原runtime缺失与Kaggle401记录保留；全仓索引与分工全文ledger按固定源累计 | desktop真实连接恢复、已启动未知job核实、不可取回旧云原件；全仓每行覆盖与全部生产质量仍未宣称完成 |


### 19.1 新推导怎样约束方法实现

[3715dd2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3715dd2a5141750d542feabbdd003e03c36310b8)保留完整证明及独立复核。共同状态和噪声、统一闭环Lipschitz与S²/H²条件下，forward均方误差M_t经正BSDE integrating factor传播为效用误差E_T；固定真实g/G、同策略类及实际模型内优化残差δ_opt给出真实regret≤2E_T+δ_opt。连续公式保留g_z的矩放大，不把二次driver直接当全局Lipschitz。

有限离散entropic核误差为log(1+TV·(exp(η·span)-1))/η，可与reward误差、折扣和有限时域逐步累加。比较的是联合四模态输出及随机成本分布。边缘拟合、encoder重复性、有限样本区分度以及神经参数驻点均不自动给出统一误差或全局最优。硬阈值初值±ε的效用差恒1反例说明STOP/reset和量化需要额外边界论证。

### 19.2 已实际写入生产源的迁移

[73078e9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/73078e959cacb4b0fe6c97b9e9cd854ce64a59fa)保留旧V1头、8次上限和六项原测试，新增明确V2头/objective及16次窗口；字节上限仍16MiB，单帧1MiB。[3c00c8d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3c00c8d63d0bfe1f110ba32570d3d20d2eac9628)将五个已有训练入口纳入显式ID：journal sync与witness在真实fit之前，最终admission之后结算，再发送live reply。同ID查询只返回事实；恢复文件拒绝新fit；原Err、partial work及独立storage error保留。旧无计量路径成本保持null。

ROOT分别做202和167项字节/差分/前像核，独立同行已读实际代码。原九个必要测试叶与真实native训练参数均保留，新增V2两叶。aeea门不会测试未来3c00源码；后者需要单独冻结工程门。16次窗口仍不足以闭合长期训练，明确续写/轮换/旧历史迁移正在独立实现。

### 19.3 真实资源和下一依赖

phase13的完整正常终态与回执已经独立接收，32小原件之外的53件保持明确未收。新recovery11的原请求正常同key管理复核返回reused=true、retried_launch=false、状态不可用；后续固定health为SSH timeout，没有将其视作未执行或零成本，也没有改账户、凭据或传输路径。14显式后继绑定已封存原unknown历史，当前只完成源码审阅；15完整失败集合仍须读真实原回执。

下一实际科学步骤仍是满足typed原件准入后的完整视频assembly、正常P/E、64-bank、冻结训练与在线质量/成本比较；已证明的有限控制与当前数学条件不能替这些实际步骤宣布收益。

## 20. 本轮：编码充分性、实际 Cell 接线与工程修复

### 20.1 动态组合的数学对象

目标仍是学习共同任务下的多模态生成控制器。encoder形成初始状态后，控制器继续观察真实生成状态、剩余预算、已生成前缀、decoder状态、合法动作和反馈，选择计算、生成、停止与最终输出。整条路径使用同一目标与联合动态；逐轮任意重设风险系数或把四个模态分别最优后相加，不构成所求的全局最优。

一般递归NDU采用共同创新下的受控forward/backward：
\[
dX_t=b(t,X_t,a_t)dt+\sigma(t,X_t,a_t)dW_t,\qquad
dY_t=-g(t,X_t,Y_t,Z_t,a_t)dt+Z_t\,dW_t,\quad Y_T=G(X_T).
\]
在既定可解性、比较、适应性与验证条件下，动作Hamiltonian为
\[
H=b\cdot p+\tfrac12\operatorname{tr}(\sigma\sigma^\top M)
  +g(t,x,y,\sigma^\top p,a).
\]
动作改变扩散时，不能漏掉经Z=σᵀp进入driver的项。STOP/reset须有自己的边界与跳转语义，一次worker返回不自动成为任务终值。[一般推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/051a882d35226ae4ac8fff761a7729cf34faa8e5)与[模型误差到策略损失](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3715dd2a5141750d542feabbdd003e03c36310b8)分别保存条件和证明。

Merton结构用于共同预算、联合风险和反馈资源配置，并在满足二次结构的局部子问题中提供解析形式。实际同时执行多个生成过程的份额、随机抽取一个动作的概率、合成已生成内容的权重是不同变量，成本与风险公式不能混用。跨模态一致性与交互质量必须留在联合动态和终端目标中。

### 20.2 编码充分性与实际数值误差

[b397c1c的321行推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b397c1c1f60bd84a6c7f71be5e40c4847e4354fe)要求编码保持完整决策算子：同一编码纤维应有相容的合法动作、终值与联合reward/下一状态/创新/成本作用。相同均值、相同next-state边际或高cosine都不能替代这个条件。

有限时域算子误差满足e_t≤ε_t+L_t e_{t+1}，在同策略类和全局离散选择等条件下给2e_0+δ_opt损失界；神经共享参数的表示缺口另外记账。联合边际相同而风险不同、forward同分布而g_z方向不同、Gaussian Euler权重失去单调性的反例继续保留。

[7b34b68的205行推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7b34b68349dbfc167581f166f1772cc92c842468)固定实际数值消费者：原F32到Q24误差≤q/2，原stem还存在向零截断；一行相对同一存储参数的误差小于q+(q/2)‖w‖₁。改变时间单位必须同步变换b、σ、Z、g。随机费用须沿真实联合路径进入风险目标，不能任意先取期望再从非线性效用中扣除。

### 20.3 已应用到实际 Cell 的数值通道与错后保全

[925d28b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/925d28ba8460d035da489a6ea8a583b942d1a0a7)把原 IEEE F32 词和真实冻结 projector 接到 Q24 stem。[843c1a7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/843c1a7a592d7a612f7f903666ffc9a3bb44d9dc)接入既有 bind→enter→infer_with_clock→decide→commit。features 包含 20 个 stem 值、三个 u64 的精确分段、完整 mask，以及有界 decoder/context/prefix 的 presence、长度和实际字节。None、empty、zero 区分，超界拒绝，已有 template observation 不被丢弃。新 dimension/profile 显式绑定，不能让旧 16/20 维 head 自动接受新布局。

同一向量实际进入 control request，私有对象保完整原词与 profile。843c 三 Rust 为 +585/−0：生产 302 行、五项 fixture279 行、lib 四行；这些是源码和未运行 fixture 的事实。[完整合同与应用审阅](f32_word_cell_v1/)保留真实 producer、相应 head 训练/校准和 effect 接线边界，没有创建默认投影权重或授予生产权限。

后续 [3a8ad6d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183)把执行 control 后的 queue 写入和 pending 检查错误，连同原始返回 Result、请求/输入事实一并保留到 OwnerAfterControl。既保存原 Err，也保存仍未经后续完整准入的成功返回；Box/Arc 保持值与共享所有权边界。它证明 control 调用已经返回，**不证明 native kernel 已运行或未运行**，也没有把未知工作或费用补成零。原 owner 健康、pending、恢复重读、输出验证和 commit 条件继续有效；不能从诊断 payload 直接提交或自动重派。这七源及先前 F32/Cell 改动由同一个固定 3a8 的新 whole 三 crate 工程门验收，当前尚无该门的实际测试通过结果。

[有限输入与时钟证明](f32_word_cell_v1/F32_CELL_INPUT_DISTINGUISHABILITY_AND_CLOCK_ZH.md)的范围不变：给定 profile，时钟/mask/optional 字节辅助块可逆；量化及后续 head 仍可合并不同状态。精确 u64 分段在进位处不保持微秒邻近的平滑几何，不能直接把 head 输入权重范数当时间 Lipschitz 常数。

观测余量 D−t₀ 在排队后不自动刷新，原 owner 仍检查真实 clock。若另有共同合法动作集、真实分数对时间/余量统一 Lipschitz 和估计误差 e，则等待 δ 后的局部分数损失≤2[e+(L_t+L_b)δ]；这些常数尚未实测。commit 采样时未过期不保证 fsync/ACK 或后来媒体动作仍有预算，effect owner 须重新准入。

### 20.4 实际工程结果与具体修复

| 固定事件/源码 | 实际原结果 | 本轮推进与适用范围 |
| --- | --- | --- |
| 50386516568 / 8c4bc46 | 391 个最终 JUnit 成功；fix600.054742 秒超时；fmt 未开始 | 491 成员 CRC，数据 reader V3 的9613检查/68针/42命令保留。原 CI 仍 failure，早期 reader 分类错误及其失败不改写 |
| 50395766805 / f6c3430 | fix/fmt 均 0，没有 test | 316 原件/34 针/40 命令数据检查6815项；888d8aa应用四真实后像。旧236通过与另一次600秒fix超时分账，后处理内容未测试 |
| 50387340004 / 4989800 | 136 个 JUnit 成功、46 命令均 0 | 完整548成员/2,280,878 B ZIP归档，两fmt后像应用；另一个显式ignored增长测试未跑，不写137全运行 |
| 50398509641 / aeea160 | CLI build0；test在no-run编译阶段101，fix/fmt未开始 | 原stderr为Sha256Digest无Display；b891865仅调用公开as_str()，不改格式语义和权限。该修复未追溯改变旧门结果 |
| 50406283311、50410430082 | completed/failure，旧Prompt/V3完整ZIP已由正常Mac接收 | 固定旧源码、下载/接收原件及失败阶段分别保留；没有重跑旧实验 |
| 50417917466 / 925d28b | 最近正常API为completed/success，两crate完整步骤和上传成功 | 这是平台层结果；大ZIP、197针、全部JUnit和后像仍待完整独立验收。不得先填总用例数，也不覆盖843c或3a8 |
| 50426317393 / 3a8ad6d | 最近正常API为queued，事件3ab02f1 | 同源CLI/短临时目录/whole Neuron、NDU、Agentd，原90分钟合同；41个必要叶与whole范围分开，实际总数未知 |

最近观察的[正常 Git 原文](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/29514c405eacd561b46d1f788347ae1cd46ab47d)固定上述新旧事件状态，没有 rerun、cancel 或替换正在运行的源码。原 NDU 153 项及其584成员完整验收仍只属于原固定 NDU 源；不能称为 Neuron 用例数或后续 source 的通过。Mac/Git 的字节、CRC、XML、patch 检查是数据接收，不能替代产品编译或测试；fix/fmt 后像是否测试始终单列。

### 20.5 输入恢复、V9 实际失败和自然训练的剩余距离

历史完整模型资产及 first12 的 12 次真实四模态 forward 已通过并保存30件原件；它们验证当时环境、资产、原始768维输出与来源。当前39包科学环境尚未恢复，正常 stdlib 传输解释器恢复不能代替 Torch/processor/model 环境的完整恢复。完整64-bank和实际四模态训练仍未运行，旧 natural36 质量/区间不利结果继续保留。

此前成功canonical、失败partial、权威failed和unknown分层保存。新显式后继有自己的source/request/output和实际成本，不把future-fence当过去未执行或全机静默证明；历史未知成本保留null。V9准备包的范围为16整视频、173canonical、708parts、21producer jobs、22replacements、18contexts。这些是待核输入覆盖，不是已完成的整媒体结果。

V9正常作业1a28c476652-774e-71b3已经真实失败，exit1；[完整stdout回执](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/80691ea0f8664bad57d2e5bc1beb7574cb0cf1a5)为4271 B，[正常status](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/638fa44df0715585e996a3e273ad1731a776c2c4)确认stdout/stderr完整耐久、stderr0、非timeout。source/graph与冻结原件匹配；错误EXTERNALLY_BOUND_COMPLETE_ORIGINAL_REQUIRED，objects为空、model_loaded=false、science_executed=false。完整9件失败原件141,264 B已随[f5c1b6f2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f5c1b6f237c90dced40a1a92a6b2dd2810e1c915)归档；CPU0.148872秒是worker观测，不是完整H费用。

ROOT将实际失败定位到copy_original：旧prefix_receipt包含原bytes/sha256/git_blob/stat，通用exact-three-key身份门拒绝这一已有typed形状。它不能被改述为“原始body缺失”。V10保留严格hash与原stat、使用新目录和原预算，已通过正常作业1a28c5f11e5-774e-72da返回success0。完整[115,200 B回执](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/63f7aedc1e90eff749b01a33ddcb898a7965483b)已按SHA43d9947105d0be86be980422ed2582a0ef265a4e873912575b562d774ac51093逐字收到：16视频1,956,384,776 B、708分片，publisher MD5全部一致；worker wall55.80541832186282秒/CPU48.439831秒/RSS39,444,480 B。68份证据857,735 B加回执为972,935 B，低于原1 MiB门。68证据叶和完整stdout仍在逐件收取，P/E和环境恢复另行验收；V9旧失败、静审范围与历史unknown费用不改写。

P的元数据输入上限已明确为8 MiB；P输出仍为4 MiB/152件，E为8 MiB/295件、64forward。600秒外层、扣除shim耗时后的原窗口和实际MemoryMax须分别绑定，未来bank、正常H原件与资源字段仍未产出者继续null。后续必须取得完整组装及16视频publisher身份、实际P结果、E完整bank、固定训练与在线运行；所有输出cap只能由真实产物验收，不能用预算数值或计划文件替代。

### 20.6 训练、推理和 HIA 决策

训练须分别解决表示、联合动态/critic及真实反馈策略。encoder/decoder可先冻结作可辨别对照，再验证联合更新的额外收益。直接权重编辑是候选更新算子，要在同一端到端目标、费用与失败/回滚规则下和梯度方法比较；Merton类比或FBSDE边界条件没有自动提供全局解，也未证明全面替代BP的时间优势。

推理在每个真实owner边界保持同一输入、模型/目标身份、合法动作集、预算和联合创新，执行一次动作后以原事实更新状态。未知或失败forward不能标missing，未知费用不填零，worker终态不自动成为任务terminal。3a8的原返回/后续owner双错误保全是具体修复；它不认证外部producer，不恢复未知费用，不给失败之后重新派发或跳过完整准入的权限。

HIA的语言/backend、正式证明子集和实际运行结果分别验收。旧有界整数native-VM参照保留；固定a4a871审阅中的浮点/张量/AD/GPU自然训练缺口未关闭。新[227行grid64候选](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5f3fe06a88d29264c11713444b4dbdb9fdefe043)及[独立静审](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/21a93ca58387eeb7b9dde35e919da8c25fb86f8d)只针对非负d的整数算法。当前native lowering_refinement只覆盖unsigned scalar acyclic shared，不能把该signed算术与loop候选标为已证明的native lowering。ROOT已完整读回manifest/validation/workload/compiler/cost/artifact合同，并从原H作业恢复objective完整结果、成功终态和SHA。首次source_artifact请求accepted后结果unknown；同一原job目录查询FNF不能推出历史未执行。没有换key，也未进入candidate、编译或VM/native运行；源码注册状态仍pending，不能用合同读取或注册请求代替运行验收。

[实际16例对照表](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/3f0f76b3f1e6fe30d7e261a1e98082d2e7e5790d)已给每个正系数输入h/d、counts、gap和packed值，与227行准备源一并归档于[ea500b18](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ea500b18ba48f27f6ed3bc708ae01662731d1b9b)；它是下一步逐字验收的固定依据，不是本次HIA执行。signed-d参考另有新输出合同，不能复用旧非负packed-gap接口。

### 20.7 计算率理论与两个实际有限参考

新[计算率稿](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d9519c3b023d27402ee43ae5afffc7a4d69fae99)在独立非预见计算时钟/bracket合同下区分漂移q_i与扩散√q_i；相关噪声另保交叉项。固定affine-z子问题F(q)=Σ(h_i q_i+d_i√q_i)只在相应系数和预算条件下采用凹性/KKT；等式预算和不等式预算分别处理。离散候选必须属于指定格点，可把格点近似、数值区间和优化残差分开计入界。真实价值函数的Hamiltonian残差界仍要求同一forward/driver/边界、有效线性化和正权真鞅条件，不从Python通过推出一般NDU误差已测。

[非负系数有限greedy补充](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5ff221a768710921c199c06446161aedf0b2e054)处理固定m=4、R=1、N=64、p24、h为[-1024,1024]整数、d为[0,1024]整数。前缀交换给格点最优结构；实际选max lower bound/min index并累积排除winner的frontier差。平方根上下界和gap均用明确整数缩放，64位中间量另核。完整p96穷举是独立参考，不被标成HIA或64位实现。

非负实际作业1a28c2292e6-774e-7011一次success0：16例通过、12项指定拒绝，每例47,905点、合计766,480点，原worker6575检查；CPU2.577199秒、wall2.8850064519792795秒、RSS19,968,000 B。19manifest叶224,578 B及report/manifest共21业务文件231,174 B均按原version、bytes、SHA/Git完整接收，[完整DELIVERY](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/badde90c7cf56fd27704e26bf582dc5bb4566f83)保全部原件及读取失败历史。

其独立只读结构审阅对已接收候选/frontier/计数/gap/packed/区间做5538项检查，没有重跑root、PRNG或oracle；6575与5538是两个不同检查集合。原hash保存了穷举流承诺，但未保存全部766,480点的逐点正文，因此不能声称从全部逐点原件再次重算该hash。8个固定种子的64次stdlib PRNG调用不作IID或总体统计保证。

[任意符号推导](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/4952261ed464d5120805702179c5f5a4dadb3f87)将非正通道支持压缩到至多一个正分配坐标，再与正通道前缀族组合；这避免对负平方根系数直接套用凹greedy。另一次固定signed源e2b7b1c的实际作业1a28c386215-774e-7101为success0：16例/12拒绝/766,480点/7380检查，CPU2.540613秒、wall2.9653081679716706秒、RSS19,988,480 B。固定负系数反例的旧greedy为[0,64,0,0]、值−2；新方法为[64,0,0,0]、值−1。该结果针对固定可分离格点目标，不是自然模型收益改善。

signed的[50件归档提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/182915c2bdf5533fe9a6a1fd954a3313060f95fa)包含19叶245,804 B、report/manifest共252,292 B业务原件、正常H原文与源/证明/peer。ROOT完整接收和身份已核，[独立验收](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/1e5f997cda4c2462af582839861a6eccbc311d17)再完成7848项自有数据谓词，与7380个原worker检查明确分开；没有重跑oracle或重新生成全枚举哈希。ROOT随后按原job补齐55 B stdout，确认passed=true、21文件/252292 B、error=null及0stderr；早先[实际报告](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/3392f04e11cbb38b7d4545745934f7a17580efd6)中的日志缺失状态保留为历史。两次worker成本均截至最终report写出前，外层成本由各自H回执界定；不同输入不作速度胜出比较。

这些结果提供真实有限算法参照及后续HIA/实现的固定对照。连续signed内层的[有理区间与可微性稿](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/9bbbb5781216d423bed3818c0d97fe5d6b2153c8)已完成条件式推导与静审，显式保留向上舍入、端点和梯度的附加条件；尚无该连续方法的资源有界实现或新运行。一般g求解、实际系数辨识、自然多模态生成收益、共享神经参数全局最优和全部生产接口仍分别开放。源码全文覆盖继续按已固定文件账本累计，不把本节原件广度称作全仓语义审计完成。
