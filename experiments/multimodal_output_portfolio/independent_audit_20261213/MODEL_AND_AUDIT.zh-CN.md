# Hepta Neuron 全模态输出组合：数学模型、仓库审计与可检验实现

研究日期：2026-12-13，America/New_York。本文区分已提交源码、既有实验记录、本次独立执行和仍未证明的命题。

## 1. 判断与审计范围

**这个方向在数学上可以成立，适合建模成“学习生成动力学，再在信息与资源约束下优化递归效用”的问题。Merton 的动态配置思想有用，但金融投资的闭式比例公式不能直接变成四模态生成器。**

项目已经越过了纯概念阶段：未合并研究分支包含真实媒体上的小型联合训练、可学习状态、四个输出头、两次反馈决策、共享预算和有限场景 Bellman。最关键的科学问题仍未解决：条件价值是否校准、是否描述了正确的联合未来、精确规划能否带来独立数据上相同真实成本下的净收益。

| 来源 | 固定提交 | 本次用途 |
|---|---|---|
| main | `e76b324a27d8fdb4a3aeddbf2794123c860c48d5` | 全树清点、NDU/Neuron 实现与正式规格 |
| V7/V8 | `54d88766abcdf72399b77e1e2dcf93a24a2adacf` | 研究版本定位 |
| V9/V10 | `b06697dcd64f41ab740f00a82ea3be3b0047927a` | 最新联合训练、动态控制、Bellman 与真实复评底座 |
| HeptaRuntime | `71cd458a91e8e963c616c0cbe1512ca48743e53d` | 计算与 HIA 接口文档；另读实际安装 profile |
| Hepta | `e63949fb5030ad5f916a6626dc0ed84a0c02c94c` | HIA 原生价值计算及保证范围 |

main 全树有 12,548 个跟踪路径，包括 6,834 个 Rust、532 个 Python、621 个 Markdown 文件。本次远端快照有 5,796 个分支。V9/V10 提交的 portfolio 目录有 767 个文件，其中 V10 290 个；整个 portfolio 目录含 9 个 HIA 文件。

**这是全树和分支清点、主题检索、核心实现与证据链审查，不是已逐行审完 5,796 个分支，也不是重跑了全部历史训练。** main 的状态登记不能代替未合并研究分支进展。“全仓只有 V6 fixture”不成立；本文不提供没有定义分母的完成百分比。

## 2. 当前工程到底完成了什么

### 2.1 main 的正式语义与可复用部件

`docs/learning/NDU_FBSDE_SPEC.md` 区分偏好状态、输出观察、成本、风险、控制、递归效用与参数学习：

\[
dP_t=b_\theta(t,P_t,O_t,C_t,R_t,A_t)dt+\sigma_\theta(\cdots)dM_t^P,
\]
\[
dU_t=-f_\phi(t,P_t,O_t,C_t,R_t,A_t,U_t,Z_t)dt+Z_t\,dM_t^U,
\qquad U_T=G(P_T,Y_T,J).
\]

这里 `P` 是该规格的偏好状态，不应不加说明地改作输出 latent。`J` 是不可变目标，`Y_T` 要有独立最终观察，不能由被优化的 critic 自己声明成功。条件回归满足 `Z Σ = B`；只有驱动协方差确实为 `dt I` 才能简化成 `B/dt`。`U` 和 `Z` 都不是参数梯度。

| 实现 | 能支持什么 | 不能由它推出什么 |
|---|---|---|
| `hepta-ndu/src/model.rs` | 价值向量、硬约束、Pareto 与登记标量化 | 已识别用户真实偏好 |
| `recursive.rs` | 1–512 步 Q32 递归、外供即时值与终值 | 已求解完整随机 FBSDE |
| `conditional_moments.rs`、`covariance.rs` | 声明条件分组内的中心化矩与回归 | 分组充分、校准或无未来泄露的自动证明 |
| `modality_portfolio.rs` | 比较外供候选值、扣预算、要求反馈 | 运行四模态神经核或学会生成 |
| `hepta-neuron/src/multimodal_stem.rs` | 已有 features 的有界 Q24 共享投影 | 原始声画和开放文字的通用语义 encoder |
| `shared_encoder.rs` | 一次物理 forward 的共享与所有权接口 | 已训练通用 encoder 的权重 |

main 的 `docs/STATUS.md` 登记 91 个工作包：43 planned、25 source_implemented、20 execution_pending、2 semantic_review_pending、1 blocked_external。它不是最新所有研究的完成度。

### 2.2 最新 V10 已有真正的小模型训练

V10/joint 的编码矩阵、可学习阈值状态、四个输出头和行动分配器共同反传。既有归档包括 90 个联合实验模型、60 个两决策模型。真实媒体来自 CREMA-D；输出为四类情绪分布、24×40 声谱、10×10 静帧和 6×10×10 视频帧。

这些边界必须保留：情绪分布不是开放文本生成，声谱预测不等于已经合成自然语音，低分辨率补全不是通用长视频。generation 目录的冻结语言模型与合成声画实验不能自动与 joint 拼成一个端到端全模态大模型。

event 核是三步离散阈值释放、适应与复位。它是 Hepta 风格的可训练状态，不是已经在该任务识别了完整随机首达时间、恢复分布和连续 HCSN 生成元。

已读部署路径屏蔽情绪标签和未来媒体目标；均值、标准差与尺度来自训练数据。但媒体抽取用完整 clip 的已知长度确定相对前缀，不直接证明未知长度直播流的因果性。同一批 27 位留出演员和台词组被多个版本重复探索；后续修复、预算和 Bellman 研究都应标为探索性。

### 2.3 解析核正确与最终更强是不同命题

历史 HCSN R12 有真实训练和解析算子桥。同控制器下，解析核心对普通核心的八个拟合结果：IID 效用差 +0.002965，95% 区间 [-0.005335,+0.011265]；OOD -0.005578，区间 [-0.018804,+0.007648]。两者 Holm p 均 0.71875，质量与保守成本门槛均未建立。

同一有限生成元的普通 HMM 和分布 cell 是同一个推断算子，必须保留强对照。改善可能来自共享控制器、按需解码或更少内存分配，不能自动归因于金融解析结构。

### 2.4 最接近本次提问的 V10 Bellman 结果

每请求 17 条路径，双请求 289 对。每请求基础成本 59,552 个线性 MAC；预算约束实际作用于一对请求，要求 pair total ≤ 160,000，严格等 MAC 比较另要求 pair total 等于原策略的 reserved spend。80,000 是构造该双请求预算的每请求记账标量，不是每条请求各自的硬上限。10 个冻结 event/risk-1.5 模型、三个固定配对种子，按同一演员配两条请求；在指数矩尺度合并，演员整簇 bootstrap。

| 既有记录 | Bellman CE − 基准 CE（越低越好） | 95% 区间 |
|---|---:|---:|
| 两句、相同实际 MAC | -0.00008227 | [-0.00022711,+0.00005935] |
| 两句、相同预算上限 | -0.00016082 | [-0.00041272,+0.00010270] |
| 六句、相同实际 MAC | -0.00007422 | [-0.00017793,+0.00002421] |
| 六句、相同预算上限 | +0.00024660 | [+0.00003791,+0.00045424] |

两句等额仅 51/6,480 个首动作改变，额外约 12.3 微秒/请求。六句上限说明：**把代理模型求得更精确，不保证真实目标改善。** 这些是既有归档结果；本次复现状态由实际回执单独记录。

### 2.5 未合并 Rust 输出组合选择器的实现与近似范围

固定分支 `fix/rust-consolidation-ndu-output-portfolio-20261212-5905`、提交 `5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a` 还包含 main 清点之外的实际实现：[选择器源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src/output_portfolio.rs) 478 行、[类型定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src/output_portfolio_types.rs) 132 行和 [digest 构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src/output_portfolio_digest.rs) 71 行。不能因它未合入 main 就把项目描述成没有输出组合代码。

`select_output_portfolio_v1` 明示其为有界、确定性的 greedy QP/MPC coordinates，不是 Merton 闭式解。候选总数至多 128，并需唯一的零值 `NoChange`。它绑定 objective／encoder／snapshot／future-window 等标识，返回 advisory allocation 与 digest；receipt 不包含执行令牌，各输出协议的实际组合仍由调用方完成。

对允许分数权重的候选，源码先按单候选 adjusted score 排序，再尝试 `min(weight_cap, remaining)`。若此权重违反组合资源、延迟或二次风险上限，就把该候选置零并继续；没有进一步缩小到恰好满足预算的分数。这是明确的贪心近似，不能当成一般连续权重优化的全局解。

独立数学例子取两个可分配候选：utility 为 \((10,1)\)，resource cost 为 \((2,1)\)，caps 均为 1，资源预算为 1，风险／协方差及所有 soft prices 为 0，另有合法零值 `NoChange`。按源码分支推断，第一候选整额超预算而被跳过，随后选择 \((0,1)\)，效用为 1。允许分数配置的同一线性模型选择 \((.5,0)\)，余下 .5 给 `NoChange`，效用为 5；对所有可行 \(a,b\ge0\)，\(10a+b\le5(2a+b)\le5\)，所以该值确为最优。.5 与这里的整数都可被 Q32 精确表示，这个差异不是舍入造成的。

协方差接受域也有明确限制：源码要求对称、非负对角、逐行对角占优。这是 PSD 的充分条件，不是必要条件。对角为 1、所有非对角为 .9 的 3×3 风险子块，特征值为 \((.1,.1,2.8)\)，严格正定，但每行非对角绝对值和为 1.8，因此会被该检查拒绝；添加 `NoChange` 的零行／列后整体仍是合法半正定矩阵，也不改变这个限制。

上述依据为**静态源码解释和独立 LP／特征值检查，本次未编译或执行这份 Rust 实现**；记录见 [Rust selector 范围检查](results/rust_selector_scope.json)。它们刻画已经声明的近似与 profile 范围，不构成安全漏洞结论，也不表示源码违背既定近似契约。该分支是实质工程进展，但不能据此声称已实现一般最优 portfolio，或支持任意 PSD 语义协方差。

## 3. 用户构想的数学表达

输入为 \(x=(x^{text},x^{audio},x^{image},x^{video},mask)\)，任务与偏好为 \(J\)，可定义初值：

\[
(m_0,h_0,z_0^{1:4},\beta_0)=E_\theta(x,J,\xi_0).
\]

\(m_0\) 是可再次读取的输入记忆，\(h_0\) 是共享语义，\(z^m\) 是输出 latent，\(\beta\) 是未观察因素的 belief，\(\xi_0\) 提供多样性。若仅保留压缩向量，需满足目标充分性：\(p(y\mid x,J)=p(y\mid E(x,J),J)\)。不同输入被编码成相同状态后，最优控制也无法恢复丢失的区别。实际可允许 cross-attention 或受控读取输入记忆。

确定性初值加确定性动力学只有一个结果；多解生成需要随机初值、随机转移或显式多假设分支。完整控制状态建议为：

\[
S_t=(m_t,h_t,z_t^{1:4},v_t,r_t,\beta_t,B_t,k_t,c_t,J).
\]

\(v,r\) 包括电压、适应、恢复和复位阶段；\(B\) 是资源向量；\(k\) 是解码进度；\(c\) 是已提交、不可撤回的前缀。真实媒体到达时钟与生成器 refinement 时钟应分别记录。

控制包括更新哪些模态、投入多少步骤、读取哪个信息源、继续或停止、可选复位和提交时机。它只能依赖当前信息，不能读取最终标签、未来真实 loss 或事后最优路径。组合对象是一组相关的生成轨迹与交付物；文字、声画不能按金融资产比例直接相加。

冻结模型 \(\theta\) 的推理为：

\[
\pi^*_\theta\in\arg\max_{\pi\in\mathcal A(J)}U_0^{\theta,\pi}.
\]

约束是真实动力学、非预知性、资源、必需输出与提交规则。外层训练再优化 \(\mathbb E_{(x,J)\sim\mathcal D}[U_0^{\theta,\pi_\theta}(x,J)]\)，结合独立质量评估和生成学习目标。“最大化 NDU subject to 最优 portfolio”循环使用了尚待求解的最优性；应先指定可行集合与动力学，再优化控制。参数学习和推理决策各有不同的误差与验证责任。

## 4. Merton 能提供什么，以及映射必须改变什么

Merton 的经典问题让财富随资产回报增长，并选择消费与风险敞口；常系数、特定效用和约束下才有闭式策略。它提供的是动态控制与价值函数的方法。[Merton 原论文](https://www.sfu.ca/~kkasa/Merton_71.pdf)不包含多模态生成的统计学习结论。下面是本次提出的工程映射。

| 金融对象 | 本研究中可用的对应对象 | 必须保留的差别 |
|---|---|---|
| 资产与风险敞口 | 各模态、候选轨迹、精修与观察动作 | 输出不是可自由相加和买卖的资产 |
| 边际回报 | 额外动作对最终联合质量的条件贡献 | 需要由数据识别，不能由模态名称指定 |
| 回报相关性 | 共享语义、错误、环境和后续反馈的联合变化 | 原始特征协方差不等于行动收益协方差 |
| 财富与消费 | 剩余资源、继续／停止和交付 | 算力、延迟预算通常递减，不按收益复利 |
| 风险偏好与效用 | 登记 NDU、质量底线和硬风险上限 | 权重或标量化要有任务语义，不能事后挑选 |

典型资源过程是 \(dB_t=-c(S_t,a_t)dt\)，不能直接替换成财富的几何布朗运动。若任务要求同时交付文字、声音、图片和视频，缺失必需模态应违反可行性或明确扣分，不能让平均效用靠只输出便宜文字获得提高。解码成本、critic、搜索、规划和必要的数据处理都应进入实际资源账本。

一种可检验的局部近似为

\[
\max_{w\ge0,\,\mathbf1^\top w\le1}
\mu^\top w-\frac\gamma2w^\top\Sigma w.
\]

它在 \(\Sigma\succ0,\gamma>0\) 时严格凹，可以通过支持集与 KKT 条件精确求解；余量代表零收益的保留预算。其“全局最优”只针对这张二次收益表。`analytic_checks.py` 已用独立数值优化验证该问题，但没有把四个真实生成头的收益识别成这个模型。

**配置敞口与配置推进速率还存在不同的噪声缩放。** 若 \(a_m\) 控制某模态的内部生成时钟 \(d\tau_m=a_mdt\)，相应扩散可以写作

\[
dz_t^m=a_m f_m(z_t)dt+\sqrt{a_m}\,G_m(z_t)dW_t^m.
\]

把 drift 和 diffusion 都乘 \(a_m\) 会改变方差规律。对于相关增量，交叉项可为 \(\sqrt{a_ma_n}G_m\rho_{mn}G_n^\top\)，不一般等于金融线性敞口的 \(w^\top\Sigma w\)。真实媒体到达时间、生成器内部时间、控制决策时间与墙钟时间需要明确对应，不能把缩短某个模拟步数直接记为实际加速。

## 5. NDU、HJB、BSDE 与 Hepta 首达／复位

### 5.1 先把全局效用定义成可递归的目标

全局目标应评估联合任务完成、最差模态、语义与时间一致性、资源及风险，而非机械累加各 neuron 的局部奖励。若 NDU 仅给 Pareto 顺序，通常没有唯一的最优组合；应登记一个任务相关的标量化，或者报告完整的可行 Pareto 集。

逐时刻重新优化 \(\mathbb E_t[R]-\gamma\operatorname{Var}_t(R)/2\) 一般不能直接沿用同一个 Bellman 递归。可用可加目标、满足条件的递归效用，或明确的预承诺／状态增广。[Duffie–Epstein 原文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)给出了随机递归效用及其时间一致性的条件；这些条件不能仅凭一个 `recursive` 函数名获得。

本次有限模型使用固定风险系数的嵌套 entropic certainty equivalent：

\[
\operatorname{CE}_\eta(X\mid\mathcal F_t)
=-\eta^{-1}\log\mathbb E[e^{-\eta X}\mid\mathcal F_t],
\qquad \eta>0,
\]

\(\eta=0\) 使用条件均值极限。固定 \(\eta\)、同一条件概率模型以及适当可积性使其满足递归关系；本次测试把嵌套计算与直接联合分布核对。随时间任意改变风险系数或重写偏好，需要另行定义相容的动态目标。

### 5.2 可作为基线的受控生成过程

令 \(x\) 表示非预算状态，\(B\) 表示资源向量。一个含有限强度跳变的模型为

\[
dx_t=b_\theta(S_t,a_t)dt+\sigma_\theta(S_t,a_t)dW_t
+\sum_j[R_j(x_{t-})-x_{t-}]dN_t^j,
\qquad dB_t=-c(S_t,a_t)dt-\sum_jd_j(S_{t-},a_t)dN_t^j.
\]

这里 \(N^j\) 使用非补偿跳过程，强度为 \(\lambda_j\)，\(d_j\) 是该次跳变的资源扣款；跳变的可行性或终止规则须保证预算不为负。下式的 \(\mathcal L^a\) 包含 \(\lambda_j[V(t,R_jx,B-d_j)-V(t,x,B)]\)、非预算状态的漂移和二阶扩散项，连续预算漂移另外列出；不能重复计算同一跳漂移补偿。可加效用基线的 HJB 为

\[
0=V_t+\sup_{a\in\mathcal A(S,B)}
\{\mathcal L^aV-c(S,a)^\top\nabla_BV+r_J(S,a)\}.
\]

终端条件是独立评估的联合效用 \(V(T,S)=\Phi_J(S)\)。预算耗尽时只能执行仍合法的零成本结束／交付。允许主动停止时，加入障碍 \(\Phi_{stop}-V\)，并取它与继续方程的最大值为零。

### 5.3 随机递归 NDU 与参数学习必须分开

在相应的扩散、跳过程与信息结构下，递归效用可写为

\[
U_t=\Phi_J(S_T)+\int_t^T F_J(S_s,a_s,U_s,Z_s,\Gamma_s)ds
-\int_t^T Z_s\,dW_s-\int_t^T\int\Gamma_s(e)\,\widetilde N(ds,de).
\]

若驱动不具鞅表示性，还需要正交鞅项；这与仓库规格中的要求一致。在充分 Markov 状态与匹配的 Brownian 驱动下，\(Z=\sigma^\top\nabla_xV\)、\(\Gamma(e)=V(R_eS)-V(S)\)，HJB 将即时奖励项替换为相应的 \(F_J\)。这些等式是特定条件下的表示，不可把它们替代任意驱动下的 `Z Σ = B`。

**\(Z\) 是效用对随机创新的暴露，不是模型权重梯度。** 要更新 encoder、neuron 或 decoder，仍需链式求导、伴随、score／likelihood-ratio 等与实际模型一致的估计器。参数化、路径依赖、离散选择和状态分布变化都要计入。冻结并交叉拟合的 critic 可以减少同一批噪声同时用于估值和选动作的偏差，但不会自动证明估计无偏或支持充分。

现有 bounded Q32 递归提供了数值语义；它尚不足以证明高维随机 BSDE 的存在、唯一性、比较性质或离散收敛。特别是持续 clipping 的连续极限可能需要障碍／反射结构，不能直接称作标准平滑 FBSDE。

### 5.4 自然首达边界与可控复位不是同一问题

自然阈值首达 \(\tau=\inf\{t:g(x_t)=0\}\) 若强制执行复位，应给出价值边界

\[
V(t,S^-)=r_{reset}(S)+V(t,R(S),B-d_{reset}).
\]

若复位是控制器可选动作，则定义干预算子 \(\mathcal MV=\sup_\zeta[V(t,R_\zeta S)-k_\zeta(S)]\)，在继续方程之外加入 \(\mathcal MV-V\) 形成 QVI。强制首达不能被随意改成一个可调整强度的 Poisson 动作。需要资源成本、恢复期或非爆炸条件排除无限瞬时复位。

给定有限状态与已知转移的 backward induction 可以证明该离散模型中的最优性。连续模型还需正确的 HJB／QVI、终端与边界、可积性和可行的最大化 selector。神经 critic 的平均残差很小，不等价于这些条件同时成立，也不等价于训练参数的全局最优。

## 6. encoder 初值与 Doob 控制：一个不能省略的反例

给定同一个用户输入，设基准生成路径 \(P_0\) 的随机初值为 \(X_0\sim\mu_0\)，终点奖励为 \(R\)。对路径分布进行 KL 正则优化，其无额外初始边缘约束的解为

\[
\frac{dP^*}{dP_0}=\frac{e^{R/\tau}}{Z},
\qquad h(t,x)=\mathbb E_{P_0}[e^{R/\tau}\mid X_t=x].
\]

这一解的初始分布一般为 \(\mu_0^*(x)=\mu_0(x)h(0,x)/Z\)。固定原始 \(\mu_0\)，只对每个初值施加 Doob 修正，得到的是 \(e^{R/\tau}/h(0,X_0)\) 的逐初值归一化。它可以正确解决“固定初始边缘”的问题，却不等于前面的全局 tilt。

本次精确反例使用初始概率 \((.5,.5)\)、各初值产生好结果的概率 \((.9,.1)\)，好／坏结果指数权重分别为 9 和 1：

| 目标或处理 | 好结果概率 |
|---|---:|
| 固定初始边缘的条件 tilt | 0.7439024390 |
| 全局 tilt | 0.9 |
| 初始边缘调整为 \((.82,.18)\) 后 | 0.9 |

差异不是 Monte Carlo 误差。还存在精确价值关系 \(V_{global}-V_{fixed}=\tau D_{KL}(\mu_0\Vert\mu_0^*)\)，本例 \(\tau=1\) 时为 0.2634775028。确定初值或初始 \(h\) 为常数时，两种目标一致。若选择重加权，它只可作用于同一输入下合法的生成潜变量，不能靠重新选择用户请求或测试样本提高分数。

[Adjoint Matching](https://arxiv.org/html/2409.08861v5)专门讨论 initial value function bias 和 memoryless noise schedule；[DOIT](https://arxiv.org/html/2602.16198v1)讨论冻结预训练模型的 Doob 推理调整及其误差条件，稀有高奖励区域仍会造成采样困难。这些工作支持使用随机控制工具，但不证明可以跳过基础生成模型训练。[2026 年统一分析](https://arxiv.org/html/2605.00229v1)也说明奖励引导与随机控制已有系统研究；本项目的新增贡献必须落实到 Hepta 状态、可识别目标及可重复的控制增益。

## 7. 联合未来、可观测性和校准误差

### 7.1 独立边际不能确定 continuation 的联合价值

V10 每条请求有八个条件场景，组合成等权 8×8 直积。对固定路径，\(\mathbb E[a_i+b_j]\) 只由边际决定；但同一首动作下先对合法末路径取最大值，通常破坏了加性。因此共同演员、共享环境和预测误差是否相关，可能影响最优首动作。它们是调查依赖的理由，不是已知协方差的数值证据。

本次以 \(C_g(i,j)=\max_{\ell\in L_g}R_\ell(i,j)\) 表示首动作组 \(g\) 的续值。合法菜单先执行同实际成本与硬预算过滤；计算不恢复被排除的路径。对 uniform 边际的所有 coupling，纯动作最坏／最好值可以通过 permutation assignment 精确求得。

混合控制解 \(\max_{w\in\Delta}\min_{\Pi}\langle\sum_gw_gC_g,\Pi\rangle\)。实现分别求 controller 的 transport-dual LP 和 nature 的 primal LP，并以 assignment 再检查 best response，记录可行性、互补性和对偶差。它要求所有首动作共享同一个 ex ante joint law；若 nature 观察随机动作后可换 coupling，混合优势退回纯策略下界。

有限反例保持两侧 uniform 边际不变：独立分布选择保守动作，正相关和负相关分别选择另两个动作。另一个 2×2 例子中，两纯动作最坏值均为 0，等权混合对共同 coupling 保证 1。它们证明“边际正确但依赖错误”足以改变结论，未证明 V10 真实依赖等于其中某一种。[证明与范围](PROOF_joint.md)给出完整 LP 及检查。

### 7.2 scenario-wise max 可能是信息上界

只有实际晚期观察足以选择该最大化动作时，\(C_g\) 才是可实施续值。隐藏 fair bit 决定两种末动作谁得 1，而晚期观察恒定时，scenario-wise max 恒为 1，可实施策略最多得 .5。即使边际与单路径得分完全正确，信息缺口也不能被忽略。

已读 V10 的 `deliver/choose` 使用晚期 prefix 状态和条件读出，真实 loss 在后续评价中计算；不能据此指控它直接用测试标签选路径。但是“不直接读取标签”仍不足以证明每个经验场景上的最大值都可由该观察实现。不得把看见未来真实 loss 后的最优路径当作线上策略。

还有两个未闭合的预测语义问题。[固定 V10 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b06697dcd64f41ab740f00a82ea3be3b0047927a/experiments/multimodal_output_portfolio/v10/joint/dynamic/bellman.py)把 `early` 与近邻 `late` 读出按 `.5*(early+late)` 合成场景，尚未验证它们是同一 continuation target 在嵌套信息集下相容的条件预测。若理想预测为 \(M_k=\mathbb E[D\mid\mathcal F_k]\)，必须满足 tower 关系 \(\mathbb E[M_{late}\mid\mathcal F_{early}]=M_{early}\)；分别回归、取近邻再平均并不自动建立这个关系或正确的条件分布。近邻检索使用 32 维隐藏状态，条件读出还拼接 summary；目前也没有证据证明这些表示保留了完整历史中所有影响目标与转移的信息，或构成充分的 Markov／belief 状态。后续须检验条件预测的一致性与额外历史信息的预测贡献，不能仅凭状态维数和 Bellman 命名认定它们成立。

### 7.3 有认证误差时，可以给条件下界

若真边际与登记边际的 TV 距离分别至多 \(\epsilon_1,\epsilon_2\)，逐坐标 maximal coupling 可以构造具有登记边际的 \(Q\)，满足 \(TV(P,Q)\le\min(1,\epsilon_1+\epsilon_2)\)。若登记 payoff 的公共范围宽度为 \(R\)，实际可执行 payoff 对它的全域 uniform error 至多 \(\delta\)，则

\[
\mathbb E_P[r_\pi]\ge L_\pi-\delta-R\min(1,\epsilon_1+\epsilon_2).
\]

这适用于纯策略和前述共同 coupling 的混合策略。若还存在经认证的可观测策略缺口 \(\eta\)，需要再减 \(\eta\)。本次 3×3 构造使 \(\epsilon_1=\epsilon_2=.1,\delta=.07,R=1\) 的界同时取等，独立 L1 transport LP 确认最小 joint TV 为 .2。

**目前没有对 V10 认证这些 \(\epsilon,\delta,\eta\)。** 等权近邻不自动代表真实 uniform 条件边际，有限表的范围不自动覆盖未见未来，平均 MSE 也不能代替 uniform error。新反例中产品平均误差仅 .1，真实共同依赖下收益却为 0；误用平均误差会伪称下界 .9。因此上述是条件定理和敏感性分析，不能写成真实模型的收益保证。

还有一个限制“统一改善”的短推论：若 ambiguity 集合包含独立 law \(P_{ind}\)，且基准 \(g_0\) 精确最大化同一 \(C_g\) 在该 law 下的期望，则任意纯／混合策略 \(w\) 都满足

\[
\inf_{P\in\mathcal A}\mathbb E_P[C_w-C_{g_0}]
\le\mathbb E_{P_{ind}}[C_w-C_{g_0}]\le0.
\]

robust max-min 可以改善最坏的绝对收益，却不能在所有这些 laws 上保证严格优于独立最优基准。统一改善需要缩小并验证 joint 集合，或改善 payoff／策略能力。这个命题要求基准使用同一 continuation 评分；不能直接套到以另一种 open-loop 评分选首步的策略。它是精确算术命题，源码中的 `1e-13` tie 属于另行计入的数值容差。

## 8. 本次实际运行的有限验证

### 8.1 数学基准与反例

以下结果来自本目录保留的源码、测试和 JSON；它们校验控制数学和实现，不替代 V10 的真实媒体复评。

| 检查 | 独立参照 | 本次结果 |
|---|---|---|
| 30 个固定 seed 的 SPD 二次组合问题 | 支持集线性求解与 SciPy SLSQP | 最大 KKT residual 2.498×10⁻¹⁶；目标差 3.564×10⁻¹⁴ |
| 已知相关性下的配置反例 | 两种策略都用真实完整协方差计分 | 完整协方差 0.423158；对角近似策略 0.364667 |
| Gaussian/LQ 控制 | 81 点中心差分与独立终值积分 | 最大 HJB residual 1.148×10⁻⁷；终值均值误差 5.55×10⁻¹⁷ |
| Doob 随机初值 | 精确有理数及 log-space 计算 | .743902 与 .9 的目标差异成立，KL 价值差一致 |
| Joint dependence | 3×3 全 permutation 与独立 matrix-game LP | 纯／混合 transport 表述一致；动作翻转与 mixed gap 反例成立 |
| 边际与 uniform error 扩展 | gluing 与独立 minimum-L1 LP | tight 例的 joint TV=.2；收益与下界差 2.78×10⁻¹⁷ |

Gaussian/LQ 使用已知标量目标，其解析最优控制为 \(u^*=-\sigma\kappa(x-y)/[\tau+\kappa\sigma^2(T-t)]\)。这个已知 \(y\) 是数学题目的输入，不允许作为真实模型推理时的未知测试标签。有限差分 residual 也不是连续全域的形式化误差证书。

结果文件：[数学校准](results/analytic.json)、[联合依赖反例](results/joint_dependence.json)、[边际误差与可观测性检查](results/marginal_error.json)。对应实现使用 NumPy／SciPy，未以它们冒充已经运行的 HIA 神经训练核。

### 8.2 36 个有限 belief-state 控制案例

本次另外构建了可完全枚举的四模态、三质量等级、有限预算模型。预算为 4／6／8 个抽象动作单位，prior 为 1/5／1/2／4/5，风险系数为 0／.4，一致性奖励为 0／2，共 36 个组合。未来 regime 隐藏，普通生成结果提供反馈；策略还可购买一次额外观察。预算不会被放宽。

动态策略使用已知模型的精确 backward induction；比较对象包括预付固定尝试次数、24 个固定优先顺序中的最优者、一步 greedy、冻结 belief 和去掉一致性奖励后再按真实目标评分的策略。固定优先顺序能免费跳过饱和或不可负担的模态，使用质量和剩余预算反馈，但不使用 belief 或额外观察。它与预付计数策略不构成包含关系：前者在 24 个案例更好，后者在 12 个案例更好。

| 动态效用减去对照 | 最小值 | 最大值 | 网格均值 | 严格为正 |
|---|---:|---:|---:|---:|
| 最佳固定优先顺序 | 0.038373 | 0.421201 | 0.155003 | 36/36 |
| 最佳预付计数 | 0.046951 | 0.191073 | 0.127551 | 36/36 |
| 严格冻结 belief | 0.047289 | 0.328335 | 0.150202 | 36/36 |
| 一步 greedy | 0.023023 | 0.121114 | 0.047941 | 36/36 |
| 去一致性奖励的 planner | 0 | 0.084239 | 0.010630 | 8/36 |

完整枚举在本地 CPU 用时约 14.14 秒，最大缓存 7,613 个状态。36 个 dominance 检查全部通过。这里“36”是人工登记参数网格，不是 36 个独立真实样本；这些效用差与网格均值没有人群统计推断的含义。抽象预算也不能换算为真实 GPU 时间或 MAC 节约。

**负结果同样保留：36 个案例中，动态策略在完整路径上购买额外观察的概率全部为 0。** 该模型中的优势使用了普通生成反馈与动态分配；本次没有建立付费主动 probe 的收益。去一致性对照也只有 8 个案例严格变差，不能由此宣称一致性项在所有条件下都有增益。

严格冻结消融在当前输入和所有未来规划 successor 中都保持初始 prior；真实评估仍使用原 Bayesian 模型。结果保留在 [完整有限案例](results/finite.json)，代码的 scope 与执行设备字段明确其范围。

### 8.3 对十个冻结真实模型的本次复现与新消融

本次已从固定 V10 源码和真实 checkpoint 重建原 train/development critic 与 scenario memory，十模型参数、回归器、planner 和 memory 摘要全部与原归档一致。原 `deliver` 与数值缓存逐路径一致，原路径计数、MAC、CE 和 actor bootstrap 均通过复现。这是实际运行的验证，不只是读取旧结果。

在预登记的相同成对生成器 MAC 菜单上，新增独立 Bellman、最坏依赖纯策略和共同依赖混合策略比较，结果如下。这里 CE 是指数损失的确定性等价，越低越好；不同于前文奖励型 CE 的符号约定。

| 数据组 | 原独立策略 CE | 稳健纯／混合 CE | 新方法减原方法 | 95% actor bootstrap 区间 |
|---|---:|---:|---:|---:|
| 两句，3,240 pairs | 0.466294570076 | 0.466364833386 | +0.000070263310 | [-0.000069756444,+0.000214791926] |
| 六句，9,690 pairs | 0.464086900525 | 0.464156061581 | +0.000069161056 | [-0.000028224265,+0.000172592221] |

两组分别改变 40 和 93 个 pair 的首动作选择；三方法的总生成器 MAC 分别都为 487,879,400 和 1,456,745,168。全部 LP 证书残差低于 8×10⁻¹⁶。代理表上的最坏值提高了，实际 CE 的点估计却都稍差，两个区间跨零；纯／混合实际得分相同，未建立额外混合收益。该结果不证明总体伤害，也不支持真实收益改善。

十模型、三配对的重复评估仍只有 27 个 actor cluster；六句与两句使用相同 actor，不能当作独立确证。原来的评估人群已被反复探索，故本次保持探索性标记。按 owner 和 pairing 的完整结果全部保留，未选择性省略不利分组。资源口径只固定生成器 MAC，没有把 LP、所有反事实缓存、总墙钟或总能耗计为相同。

### 8.4 终端收益锚定的 posthoc critic 诊断

在上述方法和结果冻结后，额外登记只诊断、不拟合、不调参的检查。每条 refine 路径与同首动作的停止路径比较，以原代码一致的指数损失差作为真实目标。两句／六句 forecast continuation 的 MAE 分别为 0.086871／0.096634；其平均高估为 0.010830／0.018045，95% actor 区间分别为 [0.001959,0.019213]／[0.010328,0.025926]。

同一目标的 `mean(late−early)` 分别为 −0.009753／−0.001042；区间为 [-0.012904,-0.006615]／[-0.004802,+0.002743]。两句的弱无条件 tower 必要条件出现偏离；六句区间跨零不代表条件 tower 相容性通过。所有十二路径的结果均保留，以显示路径间可能的抵消。

这些样本预测误差包含不可约未来波动，不能当作条件均值误差、一致误差 δ 或策略 regret 界。本次也没有证明 critic 偏差是负策略结果的唯一因果来源。证据支持优先修复有真实终端监督的动态条件预测，而不是继续把更精确的代理最优值当作真实质量改进。

本次新策略和诊断实际在 ROG CPU 执行。Kaggle 的正式输入流程进入待对账状态，后续只读诊断返回 `403 / datasets.get` 权限拒绝，没有观察到 kernel submit；不能宣称云端计算已完成。平台执行状态及后续复核以独立运行回执为准。源码、冻结协议及信息边界见 [V10 复现适配器](V10_ADAPTER.md)，完整执行记录见 [公开执行回执](results/PUBLIC_EXECUTION_RECEIPT.json)。

## 9. 从训练到推理的实现顺序

### 9.1 先学习生成，再学习怎样分配生成

第一阶段应建立可独立评价的 encoder、共享状态和各模态生成器，冻结输入边界、缺失模态规则、解码目标及数据拆分。低维声谱／图像补全可继续作可控试验，再扩展开放文字、可听语音及长程视频。离散文字可以使用自回归或离散转移过程；[Discrete Flow Matching](https://arxiv.org/abs/2407.15595)提供了直接为离散变量定义流的一种方法，不要求把 token 当连续可微像素。采用哪种生成范式需要实际质量与成本比较。

第二阶段记录所有控制所需的因果信息：决策时可见状态、行为策略、候选动作、被执行动作、资源增量、后续观察与独立最终评分。若某些动作在训练日志中没有足够支持，critic 不能凭任意外推使它们成为高可信候选。支持采集可以在预先限定的合法菜单内随机化；概率与日志必须可核对。

critic、联合回报模型和策略应交叉拟合，拆分按演员／实体／会话等真实依赖单位进行。训练模型、挑动作、选择超参数和最终评价分别承担不同角色。同一 critic 给自己挑出的输出打高分，不是独立改进证据。

### 9.2 校准以后再比较同资源控制

第三阶段检验 continuation 分布、条件边际、联合依赖和 ranking calibration。应报告预测值与真实结果的偏差、区间覆盖、out-of-support 频率和行动支持；没有 uniform 误差证书就保留敏感性区间。平均预测误差较小与动作选择后误差较小也不是同一个命题。

第四阶段冻结协议，在相同输入、合法动作、目标、解码器及真实资源下比较固定配置、强 greedy、标准 DP／MPC、学习控制器与本研究方案。真实资源包括输入处理、生成、critic、搜索、规划、重复采样和必要的数据传输；MAC、墙钟、显存与最终质量应分别报告，不相互替代。先固定实际支出，再补充同上限但允许不同支出的比较。

V10 现有参与者和台词已被多轮探索，新的确证性结论需要新的冻结评价或能够说明重复使用影响的方案。保留所有 seed、失败案例和预算不一致，不应从候选方案中事后只挑改善的一条当作原先检验。

### 9.3 用 2×2 实验区分 neuron 与 controller 的贡献

第五阶段至少使用下列结构，并匹配参数量、训练数据、优化预算和 critic 容量：

| 状态核心 | 登记固定配置 | 同目标动态控制 |
|---|---|---|
| 普通可学习 RNN／SSM 对照 | \(U_{00}\) | \(U_{01}\) |
| Hepta 状态／解析核心 | \(U_{10}\) | \(U_{11}\) |

固定核心下的差值测量控制贡献；固定控制方式下的差值测量核心贡献；\((U_{11}-U_{10})-(U_{01}-U_{00})\) 描述交互。还应拆开 shared state、reset、belief、joint-law 和校准的消融，避免把更强 evaluator、更多采样或新的预算规则混入“解析 neuron 更强”的结论。

相同状态、候选、目标和算术下，普通 DP 与所谓 NDU backup 应一致。若不同，先定位语义或数值差异。NDU 的价值在于明确、可追踪的目标和控制契约，而不是把一个同样的 Bellman 算子改名后取得额外的数学优势。

第六阶段才把有独立收益证据的 planner 蒸馏为低开销 policy／critic。蒸馏后要重新检查失配、资源、风险与退回策略；复杂 planner 的表现不会自动传给小 policy。需要维持随机性的 robust mixed policy 还应保存其抽样语义，不能无说明地改成最大权重的确定动作。

## 10. HIA 的实际用途与当前边界

本次现场只读 profile 为 `hepta.hia.program.direct-linux-x86_64.v1`，`self_hosted: false`。目标是 Linux x86-64／SysV AMD64 LP64，外部 ABI 为 integer／bool scalar 输入，至多一个 scalar／unit 返回。已观察的 opcode 列表包含整数、位、buffer、借用、调用和所有权操作，没有暴露浮点、tensor 或 autodiff opcode。原始回执为本次 `runtime_hia_observation.json`；catalog SHA-256 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。

独立 native refinement 的已观察范围是有明确 caller／loader 假设的窄标量 profile，含不超过 64 个操作等限制；一般 canonical Core-to-machine refinement 标记为 unsupported。源码中的其他 selfhost-u8 profile 不能当成当前安装 producer。这些观察支持一个真实但有边界的原生执行通路，不能证明完整张量训练、自举工具链或 GPU 后端已完成。[Runtime HIA 接口文档](https://github.com/TrillionniumFoundation/hepta-runtime/blob/71cd458a91e8e963c616c0cbe1512ca48743e53d/docs/HIA_AGENT_NATIVE_MCP.md)应与现场 profile 一起使用。

近期可实施的 HIA 工作包括：有界状态与动作 ABI、预算计数、合法性 mask、Q32 价值备份、舍入与 tie-breaking、执行来源与结果记录。相关 [Hepta 原生 NDU 语义](https://github.com/TrillionniumFoundation/Hepta/blob/e63949fb5030ad5f916a6626dc0ed84a0c02c94c/docs/HIA_NDU_NATIVE_VALUE.md)明确要求在相同输入和算术下与普通 DP 核对；不能把外部计算的 belief／终值误记为本地学习出的 FBSDE。

把本次小型控制器移植时，应先固定 reference 输出与边界行为，再核对溢出、舍入、最优动作集合与预算耗尽。预测值的量化误差也会改变动作选择，必须进入误差账本。若要把整套训练转为 HIA，还需要浮点／张量算子、反向或其他训练估计器、设备执行、数值精度、内存管理和吞吐实测等完整链条。

**HIA 可以提高执行语义的可核对性；模型质量仍取决于状态表示、数据、目标和校准。** 当前研究的数值证据是已执行的 Python／NumPy／SciPy 与既有训练记录，现场 HIA profile 读取本身不构成神经模型原生执行证据。资源平台的 readiness 同样不等于实际分配、训练或模型质量；以每个真实任务的执行和算术回执为准。

## 11. 开放验收与继续工作的判据

| 验收项 | 本次可以确认的进展 | 仍需取得的证据 |
|---|---|---|
| 输入到初值与生成 | 已有真实媒体的小型联合训练和明确状态建模 | 开放文本、自然语音及更长声画任务的独立质量与因果输入边界 |
| Hepta neuron 的额外价值 | 有可训练 event 状态、解析核与历史对照 | 同数据同资源下对强普通核心的确证收益、连续首达／恢复的有效性 |
| NDU 随机语义 | 正式规格、有限递归与本次一致性检查 | 高维条件过程的识别、早晚预测的 tower 相容性、估计误差与适用的收敛条件 |
| 联合未来控制 | 已核对有限 transport、混合策略与误差定理 | 真实条件边际、依赖、行动支持、状态／belief 充分性与可观测性校准 |
| 最终控制收益 | 有限给定模型中动态控制优于登记对照 | 新冻结数据上的同实际成本净收益；保留 V10 阴性与变差结果 |
| 主动观察 | 动作与成本模型已覆盖 | 本次 36 案例从未买 probe，尚无付费观察收益证据 |
| 初值分布与引导 | 已复现目标错配及一致性条件 | 真实生成器的初始 law、可实现引导和额外推理成本 |
| HIA 完整训练执行 | 已观察 bounded scalar 原生通路 | 张量／训练／设备链条和原生端到端验收 |

下一阶段最有价值的闭合对象，是把已有 V10 的预测场景、合法菜单、可见信息和实际交付路径逐项对齐，在冻结的真实评估中比较校准后的独立、依赖敏感与 robust 控制。数学问题精确求解以后仍然可能不改善真实结果；出现这种情况应定位状态、预测、支持或目标误差，而不是继续把更复杂的求解器当作生成能力的替代。

本文的完成声明限于所列审计、证明和已执行检查。完整全模态基础模型、真实条件误差认证、持续高维 FBSDE 与全 HIA 训练系统的剩余工作仍需逐项通过上述验收。

## 12. 固定源码与执行记录

- [main NDU FBSDE 规格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/docs/learning/NDU_FBSDE_SPEC.md)
- [main 状态登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/docs/STATUS.md)
- [V10 联合模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b06697dcd64f41ab740f00a82ea3be3b0047927a/experiments/multimodal_output_portfolio/v10/joint/network.py)
- [V10 Bellman 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b06697dcd64f41ab740f00a82ea3be3b0047927a/experiments/multimodal_output_portfolio/v10/joint/dynamic/bellman.py)
- [V10 原始 Bellman 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b06697dcd64f41ab740f00a82ea3be3b0047927a/experiments/multimodal_output_portfolio/v10/joint/dynamic/bellman_results.md)
- [V10 复现适配器](V10_ADAPTER.md)、[公开执行回执](results/PUBLIC_EXECUTION_RECEIPT.json)、[现场 HIA profile](results/runtime_hia_observation.json)、[源码覆盖清单](SOURCE_AUDIT.json)

现场 profile 和资源 readiness 都按各自观察时点解释；readiness 不代表实际计算完成。数值重放、ROG 运算与云平台执行分别以各自回执为准。
