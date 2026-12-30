# R355：联合分布未识别时的输出组合目标与单步全局控制

状态：数学推导与实现合同；没有新模型、NDU 根、训练、世界样本、数值优化或部署实际。本文的符号量是一般变量，不是把四个旧数据集拼成一条已观测的共同任务。已读固定 main 85f378d 的 risk_threshold.py 与 ROBUST_LAW_IDENTIFIABILITY.zh.md：前者研究二点 entropic utility 的样本阈值，后者给 CTMC law 不可识别例。本文处理固定边际下多输出组合的相关性极值，并接合当前 moment-NDU 的单步控制。

## 1. 输出组合首先需要一个固定目标

在一个已公开、固定的条件状态 s 下，令 Q=(Q_1,...,Q_M) 表示 M 个输出贡献的随机质量，所有坐标已经按任务合同映射到同一效用单位。每个模态原始 MSE、token loss、音频相似度不能直接相加。用户给定的目标、必需输出、缺失惩罚、质量刻度与信息边界在优化前固定。

这里 w 是实际可执行的非负暴露或组合动作，满足 w>=0、1^T w=1 和其他固定凸约束；一步继续值假设恰为 Y_w=w^T Q。这个线性暴露模型要求该步 Q 的条件边际在比较 w 时保持不变。若 w 实际改变 decoder、生成分布、质量尺度或用户偏好权重，就不能直接套用固定分布凸优化。一般计算预算分配 a 应保留 Q(a)、p(.|s,a) 和同一个外部任务效用；不能让控制器通过降低某模态的考核权重获得“提升”。

令 δ>0、ρ>λ>=0、β>=0，沿用现有 qualified_implicit_ndu.py 的数学函数：
\[
 H(v)=(1+\delta\rho)v+\delta\lambda\log\cosh v,\qquad
 H'(v)\ge a:=1+\delta(\rho-\lambda)>0. \tag{J1}
\]
对于确定费用 c(w)>=0，令
\[
 \Phi_P(w)=E_PY_w-\delta\beta
 \left(\sqrt{1+\operatorname{Var}_P(Y_w)/\delta}-1\right)-c(w),
 \quad U_P(w)=H^{-1}(\Phi_P(w)). \tag{J2}
\]
费用在本步只扣一次，对应现有实现的 rate=-c/δ。structural Work、验证耗时与真正计费各自记录，不能未经换算直接当作 c。

### 不变域

若每个 Q_i∈[-B,0]、βB<=1、0<=c(w)<=δ(ρ−λ)B，则 Y_w∈[-B,0]，根落在 [-B,0]。对固定有限 law 的原子 y_j，令 μ=Σp_jy_j、r=sqrt(1+Var(y)/δ)，
\[
 \partial_{y_j}\{\mu-\delta\beta(r-1)\}
 =p_j[1-\beta(y_j-\mu)/r]\ge p_j(1-\beta B)\ge0. \tag{J3}
\]
风险调整均值至少为 −B，至多为 0。又 log cosh B<=B，故
\[
 H(-B)\le-B-\delta(\rho-\lambda)B\le-B-c(w)
 \le\Phi_P(w)\le0=H(0).
\]
严格递增性给唯一根。对一般有界 law，沿从常数 −B 到 Y 的线段用同一导数/有界收敛得到同样结论。此处为精确实数结论；现有 float64 residual 是诊断，P160 是另有舍入约定的外包围路线。

## 2. 固定边际不足以确定 NDU：精确反例

取 M=2、Q_1,Q_2 各以 1/2 概率取 −1、0，w=(1/2,1/2)，其余参数和费用相同。

- 同向耦合 Q_1=Q_2：E Y=−1/2，Var(Y)=1/4。
- 反向耦合 Q_2=−1−Q_1：Y 恒为 −1/2，Var(Y)=0。

两者的全部单模态边际相同。β>0 时同向耦合的 RHS 严格较低，因此 NDU 严格较低。仅知道各模态均值、方差，甚至完整边际，都不能确定真实组合的 NDU。独立假设给 Var(Y)=1/8，它不能由边际观测推出。该反例不涉及现有 checkpoint 的统计结论。

## 3. 非负组合的最坏相关性有精确解

设各边际 F_i 已固定且有界，\(\mathcal P(F_1,\ldots,F_M)\) 为所有拥有这些边际的耦合集合。令 U 在 (0,1) 均匀，定义
\[
 Q_i^\uparrow=F_i^{-1}(U),\quad \mu_i=EQ_i,\quad
 \Sigma^\uparrow_{ij}=E[Q_i^\uparrow Q_j^\uparrow]-\mu_i\mu_j. \tag{J4}
\]
逆分布取标准广义逆；零质量原子不改变 law。Σ↑ 是这一真实共同随机向量的协方差矩阵，因此半正定。

**定理 J1。** 对每个非负 w，
\[
 \sup_{P\in\mathcal P}\operatorname{Var}_P(w^TQ)
 =w^T\Sigma^\uparrow w. \tag{J5}
\]
同一个共同分位耦合同时实现所有非负 w 的上确界。于是
\[
 \inf_{P\in\mathcal P}U_P(w)
 =H^{-1}\!\left\{\mu^Tw-\delta\beta
 \left(\sqrt{1+w^T\Sigma^\uparrow w/\delta}-1\right)-c(w)\right\}. \tag{J6}
\]

**证明。** 把每个有界 Q_i 平移为非负 X_i；协方差不受平移影响。由 layer-cake 与 Tonelli，
\[
 E[X_iX_j]=\int_0^\infty\!\!\int_0^\infty
 P(X_i>x,X_j>y)\,dx\,dy
 \le\int_0^\infty\!\!\int_0^\infty
 \min\{P(X_i>x),P(X_j>y)\}\,dx\,dy.
\]
同分位构造中两个超水平事件都是同一 U 轴的上端区间，交集概率等于上述最小值，所以每一对乘积期望同时达到上界。对角方差由边际固定；所有交叉项系数 2w_iw_j 非负。求和得到 J5，且同一耦合实现等号。均值不随耦合变，风险罚随方差非减，H^{-1} 递增，故得 J6。证毕。

它是“所有边际相容耦合”这一明确 ambiguity set 的精确最坏情形，不是把不同数据集硬配对后声称真实世界 law。若 admissible set 还要求语义一致性、已知交叉矩或其他限制，Σ↑ 仍给安全外部最坏界，等号可能不再可达。负暴露改变交叉项符号，不能使用 J5。

### Bernoulli 与有限离散实现

若 X_i∈{0,1}、P(X_i=1)=p_i，则同一个 U 上取 X_i=1{U>1−p_i}，
\[
 \Sigma^\uparrow_{ij}=\min(p_i,p_j)-p_ip_j. \tag{J7}
\]
对于 Q_i=a_i+d_iX_i、d_i>=0，均值为 a_i+d_ip_i，协方差为 d_id_j 乘以 J7。若质量的好坏标签相反，先规范单调原子顺序，不能只更改概率名字。

一般有限边际：收集 0、1 和每个边际的内部累计概率，精确排序去重。相邻断点间各广义逆恒定，区间长度给联合原子质量；原子数至多 1+Σ_i(K_i−1)。所有边际、质量和、顺序及 Σ↑ 可用有理数核验。四个 Bernoulli 边际至多 5 原子；四个四点边际至多 13 原子，均满足当前 Torch NDU 的最多 64 原子入口。四个 64 点边际最多 253 原子，不能未经新接口资格直接送入当前入口。本文没有执行上述新菜单。

## 4. 一个真正可以全局求解的单步输出组合问题

固定 μ、Σ>=0、δ、β；Σ 可为已识别共同 law 的协方差，或 J4 的精确最坏协方差。设 C 是非空紧凸可行集，c 为其邻域上的连续凸费用。考虑
\[
 \max_{w\in C}\Phi(w),\quad
 \Phi(w)=\mu^Tw-\delta\beta
 \left(\sqrt{1+w^T\Sigma w/\delta}-1\right)-c(w). \tag{J8}
\]
H^{-1} 严格递增，所以 J8 与最大化对应 NDU 完全等价，不需要在每次优化迭代中嵌套求 H 的根。

**定理 J2。** J8 是连续凹目标在紧凸域上的最大化，存在全局最优解，可转写为凸最小化。若 β>0 且 Σ 在 C 的每个非零可行弦方向上正定，则风险项严格凹，最优解唯一；严格凸费用也可提供唯一性。

**证明。** 取 L^TL=Σ，
\[
 \sqrt{1+w^T\Sigma w/\delta}
 =\|(1,Lw/\sqrt{\delta})\|_2
\]
是仿射映射的欧氏范数，故为凸函数。负号和凸费用给凹性；紧性与连续性给取得。记 r=sqrt(1+w^TΣw/δ)，若 c 二阶可微，
\[
 \nabla\Phi=\mu-\beta\Sigma w/r-\nabla c(w),\qquad
 \nabla^2\Phi=-\beta\Sigma/r+
 \frac{\beta(\Sigma w)(\Sigma w)^T}{\delta r^3}-\nabla^2c(w).
\]
半正定 Cauchy–Schwarz 给任意方向 d：
\[
 d^T\nabla^2\Phi\,d
 \le-\beta\,d^T\Sigma d/r^3-d^T\nabla^2c\,d\le0.
\]
沿可行弦严格负即严格凹。若 c 不可微，用凸性和次梯度形式，不以二阶公式作前提。证毕。

引入 t>=||(1,Lw/sqrtδ)||_2，最小化 δβ(t−1)+c(w)−μ^Tw 是等价凸形式。“SOCP”还要求 c 的 epigraph 和 C 本身为线性或二阶锥可表示；任意凸 c/C 只保证凸优化。β=0 时辅助 t 可以省略。

### 全局停止误差可直接计算

对可微费用、任意可行 w 和 g=∇Φ(w)，凹性给
\[
 0\le\Phi(w^*)-\Phi(w)
 \le G_C(w):=\max_{v\in C}g^T(v-w). \tag{J9}
\]
这是一次线性支持函数问题，不需要知道 w*。若 C 是单纯形，
\[
 G_C(w)=\max_i g_i-g^Tw.
\]
G_C(w)=0 充要于 w 的一阶全局最优条件；单纯形中等价于活跃坐标 g_i 同为最大值，未使用坐标不超过它。一般线性约束可以使用 KKT 或线性支持函数。

由 J1，
\[
 0\le U(w^*)-U(w)\le G_C(w)/a. \tag{J10}
\]
若梯度只有逐坐标有效外包围 g_i∈[l_i,u_i]，且 w 为精确可行单纯形点，可使用
\[
 \overline G=\max_i\{(1-w_i)u_i-\sum_{j\ne i}w_jl_j\}. \tag{J11}
\]
每个 i 的表达式逐系数取最坏端点，所以 \(\overline G\ge G_C\)。必须接合梯度区间、可行性和 a 的舍入方向，不能用最近舍入的浮点 gap 声称严格误差。本文没有产生 gap 数值或优化结果。

### 可训练参数的导数

对于固定耦合且光滑的 μθ、Σθ、cθ，在固定 w 处
\[
 \partial_\theta U=
 \frac{(\partial_\theta\mu)^Tw
 -\frac{\beta}{2r}w^T(\partial_\theta\Sigma)w
 -\partial_\theta c}{H'(U)}. \tag{J12}
\]
这里 δ、ρ、λ、β 固定；profile 可训练时须加入 H 和风险项对 profile 的显式导数。Σ↑ 随离散概率排序变化仅分段光滑；断点、并列和活动集变化应使用适当方向导数/次梯度或保留离散决策，不能声称全局普通 Jacobian。J12 是固定 w 的偏导，未自动包含依赖 θ 的优化器 w*(θ) 的导数，也未把非凸 encoder/decoder 训练变成凸问题。

## 5. 动态最大化需要递归目标与足够状态

推理状态至少包含当前生成状态、共同语义/信念、尚欠输出、预算/时钟和可用动作。encoder 给 z0=Eθ(xobs)；未来未观察目标和评估标签不进入初态或决策信息。若 z 不具有受控 Markov 充分性，应扩展为观测历史或其已证明充分的 belief state。

对于有限时域、有限状态和动作，给定终值 V_T、STOP 值和本步 joint-law 集合，定义
\[
 V_t(s)=\max\left\{\operatorname{Stop}_t(s),
 \max_{a\in A_t(s)}\inf_{P\in\mathcal P_t(s,a)}
 H_{t,s,a}^{-1}\!\left(
 E_PV_{t+1}(S')-\delta\beta
 [\sqrt{1+\operatorname{Var}_P(V_{t+1}(S'))/\delta}-1]
 -c_t(s,a)\right)\right\}. \tag{J13}
\]
若各步维持 J3 的单调域、law 集合非空紧、合法 STOP 与终值同域，且 ambiguity set 按条件状态/动作矩形分解，向后归纳给这个递归零和控制问题的最优值及确定性 Markov 控制；内层极小和外层有限极大均取得。证明从终步开始：紧性/连续性使局部最坏 law 取得，单调递归保持子策略的序，各状态/动作的最坏选择按矩形性拼接，再逐层构造达到 J13 的策略和对手。精确实数或具有合适误差包围的实现才对应这一结论。

矩形性是建模条件。未知但固定、跨所有状态共享的真实世界参数会耦合各行 law；把它拆成可随每个状态变化的对手会扩大 ambiguity set。所得值可作更保守目标，不能称为原固定世界问题的精确最优值。应把联合参数/后验纳入状态或保留全局一致约束。

J6/J8 的显式协方差解只在该步继续值真为固定边际的非负线性组合时适用。一般 HCSN 转移后的 V_{t+1}(S') 是非线性函数，不能只凭各输出 Σ 求其分布。J13 仍需真实 joint transition 或明确外部 ambiguity set。训练使状态/law/decoder 同时变化时必须重新绑定。

Merton 类比可用的位置是状态、受控前向过程、预算、递归效用和最优反馈。Merton 经典模型与 Duffie–Epstein 递归效用提供方法背景；本离散 Hepta NDU 的形式、单调域和边界条件由本项目定义，金融闭式解不能直接成为全模态模型的全局训练证明。[R1–R2]

## 6. 实现合同与当前完成范围

先实现固定边际→共同分位原子→协方差及单步 score 的纯计算接口，保留原边际身份、单位、共同条件、排序、精确质量和固定费用。单步 solver 返回可行 w、score、梯度外包围和 J11 gap；H 根仅用于报告 NDU 或后续递归。现有 HIA risk_weight7 可支持原子风险权重计算，仍须保留同一 forward tape 与 denominator；新的分位和 solver 接口尚无 HIA 原生实际。

本文已给出边际不足的反例、全 Fréchet 集中非负线性输出的精确最坏 NDU、固定协方差/凸费用的全局单步选择，以及梯度误差到 NDU 误差的转换。真实共同任务/质量单位、边际校准、充分状态、费用标定和计算实现继续保留为具体工作；没有新实验数据，没有自动采用。

## 来源

- [S1] 已审 R354 owner blob b0d959db94229921f0c2f61c1ba891901df4a77d 中 deploy/source/.../qualified_implicit_ndu.py（6,398 B）。J1/J2 对应 _h、rhs 与 first-order implicit pullback，按精确实数推导；浮点资格另列。
- [S2] 固定 main 85f378d，experiments/multimodal_output_portfolio/robust_joint_20261228/risk_threshold.py，blob a1edb97a15dfdb3b6accddbc10ea927cf642789b（3,692 B / 6209649f2bd1a33d68f4fde44c8fc0c1061033b8e6d7b261f3b0f238275dac13）。
- [S3] 同快照 research/wsp_continuation_20261226_29b5/robust_law_identifiability/ROBUST_LAW_IDENTIFIABILITY.zh.md，blob 253ba486c6ac4650c407ca1ef40a58f36a268195（7,357 B / 191372249768e668a75af9fdc4a132b10357e15d7508e5dd4bffaa0f1303dfaa）。
- [R1] Robert C. Merton (1971), “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” Journal of Economic Theory 3(4), 373–413. [期刊原始页面](https://www.sciencedirect.com/science/article/abs/pii/002205317190038X), DOI 10.1016/0022-0531(71)90038-X。
- [R2] Darrell Duffie and Larry G. Epstein (1992), “Stochastic Differential Utility,” Econometrica 60(2), 353–394. [作者提供的期刊原文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。其背景仅用于递归效用与动态控制定位；J1–J13 的本项目接合与证明在本文完整给出。

## 实施补充：独立 peer 后的四项合同

上述5/13原子数量只满足当前Torch入口的原子数上限；CPU float64、logit绝对值32、profile和rate_bound仍需分别满足。精确有理law与浮点softmax law不默认相同；零质量必须明确删除，极小质量需保留误差。费用变换rate=-c/delta还要求c<=delta*rate_bound。13原子也不在旧7-lane HIA的既有资格内。

加入公开posterior或联合参数信息本身不证明矩形性。必须证明公开状态的受控充分性，保留跨状态、动作、日期的共同一致约束，并确保actor不读取隐藏真实参数。

固定可行集和适当Danskin条件下，精确内层最优值的envelope导数可用J12在最优w处取值。有限步近似actor、变化可行集、非唯一接缝和law对参数的全部依赖需要另行处理。

同一负质量的折现可以抬高旧NDU数值而不改变输出。实际质量、clock与完整激活费用分别记录；评价权重、真实价格和质量刻度不能作为自报收益变量。R356以STOP质量为锚的新偏好另有定义和证明，不改判旧实验。

独立完整peer：0ab512b208efaefabc957d9d95c582285c841919。本文保留原J1–J13，以上内容只明确实现合同；实际R355有限菜单另有结果记录。
