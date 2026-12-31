# PFT / FBSDE 权重反演：数学核验与 HCSN 源码对照

日期：2026-12-31。保留原始数学推导与源码审阅，并纳入随后完成的原始二进制全盒q、实际异步复核、结构法和同步对照。实际数值及完整成本见各独立结果目录。

## 1. 核心结论

给定输入与最终输出，通常不足以唯一反推出大模型权重场。FBSDE 的适定性是在动力学系数、终端函数和噪声/滤过已经固定后，求状态与伴随过程；它不自动解决未知系数的逆问题。可直接求解的是具有足够观察、固定基点、明确参数图和保留约束的局部编辑问题。

恢复的 HCSN 七坐标工作已经实现了其中一个严格实例：固定期限和票息，选择七个连续值观察，预条件后的端点图在已验证小盒内收缩。它支持该图的局部反演。仍需把真实 checkpoint 的 tensor、模块观测、局部有效性及独立任务收益与该图绑定，才成为实际大模型权重编辑。

## 2. 源码审阅结论

已完整阅读以下恢复原件：`exact_async_core.py`、`actual_bindings.py`、`exact_endpoint_codec.py`、`observed_point.py`、`run_hcsn_async.py`，及冻结 `model.py`、`interval_ad.py`、`centered.py`、`DESIGN.json` 和 `BRIDGE_THEORY_V1_ZH.md`。原件来自 `PFT_HCSN_Async_Prepared_Source_V1/`，依赖绑定提交 `020b83f3208b06d1413e1da5642c6003ea6dd35f`。

执行前源码审阅未发现阻挡首次stub资格或真实单轨迹实验的数学/绑定问题。随后资格、单轨迹和独立端点复核已经完成；下面保留审阅依据，实际结果另见local_async与synchronous_comparison目录。

| 审阅项目 | 结论 |
|---|---|
| 异步数学对象 | `interval` 使用 `x[owner]`，七个观察共用同一个完整混合读向量；没有把旧 residual 加到另一个当前坐标上。 |
| 日程与误差包络 | owner 每七次事件覆盖全部七坐标，读龄至多六；十三事件一轮与原稿一致。 |
| 初始包络 | 中心门 D≤5e−6，q=.3，所以 E0=1/140000 合法，且大于固定噪声平台。 |
| 坐标存储误差 | 使用拟存储值到整个点值区间的最大距离，含精确 2^-48 网格舍入。 |
| 输入/输出转换 | 网格有理数精确转终止十进制；输出从 `_mpi_` 二进制端点转换，无 float 或显示字符串中转。 |
| 矩阵与观察完整性 | A 全部 49 个非零项保留，七观察顺序与固定设计绑定。 |
| 停止检查 | 在当前完整状态重新求全部七观察，以 residual/(1−q) 控制到真实根的距离。 |
| 观察器仪表 | 临时替换类在 finally 恢复；成功路径核验一次构造、四资产 equity/first-hit 对和七观察。 |
| 历史 q 来源 | 旧结果曾依赖显示值加宽1e−70。新增原始二进制全盒核验和纯Fraction重放已关闭该显示值假设，精确q上界0.28724331064719402558<.3；仍依赖明确的mpmath 1.3.0区间语义。 |

桥接原稿已经正确区分固定 ε 的误差平台与精确收敛，也明确排除了 stale-additive 套用原定理。不能把这两项已解决风险再列作现存 blocker。

### 2.1 真实的分支边界

固定图是 `ClosedHX` 的普通商非共振表达式。先前整盒验证已覆盖参数、分母、正平方根/对数、停止条件、正边界/权益、观察资产相对边界裕度和 CDF 级数域；`centered.py` 传播二阶包含并用中心 Taylor 交集改善包络。

待建立的是**不同执行对象之间的对应**：R11 的近边界 Taylor/混合分支、实际神经元 reset 轨迹及真实大模型张量均不自动属于该固定解析图。当前 first-hit 是解析期望观察，没有执行神经元逐次 reset 状态轨迹。

## 3. 端点反演的严格边界

以下命题为自含推导。

### 命题一：端点不能识别一般时间参数场

连续深度网络 h'(t)=a(t)h(t) 的终点为 h(T)=h(0) exp(∫a)。任何积分等于 log(y/x) 的 a(t) 均把 x 映射到 y。若非零 v 满足 ∫v=0，a 与 a+v 对所有输入给出同一个终点映射。写成边值问题没有增加消除该自由度的信息。

### 命题二：参数的结构等价

双层线性网络 W2 W1 x 在 (W2,W1)→(W2 G^-1,G W1)、G 可逆时不变。ReLU 也有正缩放及置换自由度。唯一性需在固定规范、商空间或指定编辑子空间上陈述，不能把函数唯一性替换为原始张量唯一性。

### 命题三：有限观察的局部维数

设 G:U⊂R^p→R^m 为 C1，邻域内 Jacobian 秩恒为 r。常秩定理给出 G(θ)=G(θ0) 的局部解集维数 p−r。若在已固定规范的 p 个坐标上 Jacobian 列满秩，可选择非奇异输出子块并由逆函数定理获得局部唯一性。单点秩亏本身不足以否定唯一性，例如 x↦x^3 在零点导数为零却仍单射。

生成 token 仅给排序约束，比连续 logits 更弱；用户提供的最终答案通常还不是完整终端隐藏状态。

## 4. FBSDE 与 Schrödinger bridge

标准 FBSDE 在给定 bθ、σθ、fθ、gθ 后求 (X,Y,Z)，满足 X0=x、YT=gθ(XT)。四步法的解耦 PDE 求的是这些过程，不是由一个末端样本同时识别未知系数。[R1]

若控制仿射进入漂移 b=b0+B u，代价为 V+uᵀRu/2，R 正定，则 Hamiltonian 对控制的极小点为 u*=−R^-1 Bᵀp。p 仍需解伴随系统；非线性状态问题不会因此成为全局凸问题。反馈控制 u(t,x) 也不自动等于跨时间共享的固定 tensor，必须提供控制到权重的实现映射和共享约束。

Schrödinger bridge 固定参考路径律 R 与两端分布，最小化 KL(P||R)。在可行集合凸、存在有限KL可行律且极小值取得时，严格凸性给出唯一最优路径律；唯一性来自参考过程与正则目标，不能解释为端点识别了真实原始权重。[R2] 2025 年线性 Gaussian snapshot identification 仍交替估计轨迹和参数，解析计算依赖其结构假设。[R3]

## 5. 可以精确直接求解的权重块

冻结特征 h，编辑线性块 W，要求 ΔW h=r，并保留特征矩阵 K：ΔW K=0。令 P=I−K K†，v=P h。

- 若 v=0 且 r≠0，不可行。
- 若 v≠0，唯一最小 Frobenius 范数解为 ΔW=r vᵀ/||v||²。

证明：保留约束使每一行位于 range(P)，该空间中 h 的投影是 v；逐行应用 Cauchy–Schwarz 的等号条件即得。

多目标 H、残差 R，令 Hbar=P H。可行条件 R=R Hbar† Hbar，最小范数解 ΔW=R Hbar†。上游特征变化、下游非线性和未观测任务需要另外验证。

更一般地，固定 θ=θ0+Bz，线性化约束 Az=r，正定代价 M 给出唯一最小代价可行解 z=M^-1 Aᵀ(A M^-1 Aᵀ)†r，可行当且仅当 r∈range(A)。解析局部导数避免通用 BP 图，但仍使用导数信息；应分别计量无需 BP 与完全无导数。

若端点图二阶导数范数≤L，非线性余项≤L||Bz||²/2，因此一阶保留约束仅给二阶漂移界。七参数金融图的已知 L/q/半径不能直接移植到真实大模型的新 B。

## 6. 实际 reset 模块需要的观测

例：x'=a，到阈值 L 后 reset 为0，x0=0。终点 xT=(aT) mod L 不能区分 a=(xT+nL)/T 的不同 reset 次数。记录事件数可消除该特定歧义。

真正动态 cell 应记录事件类型、时刻、跳前/跳后状态和模式。guard g(t,x,θ)=0 的事件时间导数含分母 κ=|g_t+g_x f^-|。固定事件序列、无同时事件、事件间隔正及 κ 严格正下界时，可用隐函数定理建立统一导数界。盐跃矩阵含 reset Jacobian 和事件时间变化，单独微分 reset map 会遗漏后者。[R6]

将入射流组成 G(t,θ)，令 G(τ(θ),θ)=0，有

Dτ=−Gθ/Gt，

D²τ[u,v]=−(Gθθ[u,v]+Gtθ[u]Dτ[v]+Gtθ[v]Dτ[u]+Gtt Dτ[u]Dτ[v])/Gt。

这给出可计算 Hessian 界；切触附近 1/κ 可能发散。这是未来 reset 实现的义务，而不是当前已经验证的金融图缺陷。

## 7. 分布式求解、成本与 HIA

同 checkpoint、同参数规范和同编辑基底下，每节点提供局部二次项 ||Ai z−ri||²_Wi/2。聚合 H=Σ AiᵀWiAi+λM、g=Σ AiᵀWi ri，解 Hz=g，与集中式同一二次问题严格一致。这里取Ωi半正定、λ≥0、M正定；λ>0时H正定给唯一解，λ=0时还需合并设计列满秩，否则应声明共同的最小范数选择规则。不同基点的非线性 patch 简单平均没有此等价性。

完整 Hessian 每节点通信 O(k²)，矩阵无关求解减少每轮通信但增加往返。效率必须包含特征/切线形成、通信、求解、保留验证和拒绝修改成本。

当前单 worker 七 owner 的每坐标更新需全部七观察；一个观察器调用计算四资产。dense A 意味着不能把单坐标更新记为一个观察或零成本。单机异步不应被预设为比共享一次 f(z) 的七坐标同步更新更快。

固定130事件日程的纯符号输入分析：141次逻辑观察最多135个不同符号输入，有6次重复（multiplicities 5,2,2）。这是调度组合分析，不是运行或性能结果；真实量化状态可能出现更多重复。若未来引入精确输入缓存，可保持轨迹语义，但必须单独记缓存命中、身份核验、端点保留和真实 oracle 调用；当前冻结实现明确没有该缓存。

HIA 能承载精确状态、量化、版本绑定、确定性 patch、通信和回滚；也可优化已知结构的局部切线及低维求解。语言不能增加可辨识信息。目前 mpmath 的 exp/log/sqrt/CDF 包含仍是完整解析执行的一部分，外层改为 HIA 不能等价于全图 HIA 原生完成。还需验证实际部署精度是否保留已接受修改。

## 8. 当前完成项与后续接口

1. 已完成原冻结资格、七坐标实际复核、新二进制q、结构法和同步基线；保留点值端点、误差、完整成本及独立复核。
2. 选定真实 checkpoint 的模块 tensor 与连续值观察，将参数场变量与实际权重绑定。
3. 在同一基点/预算上比较同步与异步、解析块编辑与梯度、保留约束与无保留，并验证跨样本任务收益。
4. 先证明分区统计量与集中式求解一致，再测真实多节点通信与故障；逻辑 owner 数量不等于物理运营商。
5. HIA 实现固定图数值与 patch 语义并作差分核验，随后计量端到端成本。

## 原始文献

- R1 Ma, Protter, Yong (1994), Four Step Scheme, PTRF 98:339–359. https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MPY-PTRF93publised.pdf。
- R2 Léonard (2014), Schrödinger problem survey, DCDS 34(4):1533–1574. https://www.aimsciences.org/article/doi/10.3934/dcds.2014.34.1533 ；原文 https://www.math.ucdavis.edu/~saito/data/acha.read.s19/leonard_survey-schroedinger-problem-optxport.pdf。
- R3 Morimoto, Kashima (2025), Linear System Identification from Snapshot Data by Schrodinger bridge, L4DC/PMLR 283:579–590. https://proceedings.mlr.press/v283/morimoto25a.html。
- R4 Bona-Pellissier, Malgouyres, Bachoc (2022), Local Identifiability of Deep ReLU Neural Networks: the Theory, NeurIPS 35. https://proceedings.neurips.cc/paper_files/paper/2022/file/b0ae046e198a5e43141519868a959c74-Paper-Conference.pdf。
- R5 Martinelli et al. (2024), Expand-and-Cluster: Parameter Recovery of Neural Networks, ICML/PMLR 235:34895–34919. https://proceedings.mlr.press/v235/martinelli24a.html。
- R6 Kong et al., Saltation Matrices: The Essential Tool for Linearizing Hybrid Dynamical Systems，作者原文 https://arxiv.org/pdf/2306.06862。

以上链接为原始研究来源；本节的代数命题及反例已在正文给出自含推导。

## 后续更新：当前PFT源文与新原始二进制核验

已直接读取hepta-papers journal/jmlr@b7d754cd9549595dda77432accbc3c9d0a62b87b的02_framework.tex和03_analysis.tex。当前PFT完整状态含参数、优化器记忆与训练上下文；观测场是指定token-loss面板和momentum投影；后向量为终端损失/运行费用的条件价值。它不是prompt/token端点的直接权重反演。论文有特定标量全耦合族在明确coercivity下的全局有限时域与极限定理，也显式使用伴随反传，不能将新版误标为concept_only或天然无梯度。

本次已新增独立原始二进制全盒q核验：中心和ρ=1e−5各一次evaluate，精确q<.3，全部定义域门通过，完整child CPU5.378357秒/wall5.777305秒，无自动重试。原始端点在q_binary_recheck/，不属于原异步轨迹费用。新的有理重放独立检查196个预条件Hessian包含及最终q公式；稀疏A扰动界也已绑定该二进制q，移除了旧printed-bound guard假设。

新增结构化逆问题推导在hcsn_structural_inverse_reduction.md：3D F逆、1D单调G逆、Call/边界线性消元与余下1D r。相应候选和同设置同步基线均已各一次运行并通过严格端点验收；结构候选1.1022 CPU秒、同步0.905547 CPU秒，当前结构法没有净效率优势。结果与共享设置成本见local_method_comparison.md/.json。
