# 主报告与新训练协议独立审查

审查者 `/root/ndu_theory`，2026-12-09。对象是 `DESIGN_AND_AUDIT_B388.zh-CN.md` 的 217 行稿，以及 `ndu-cv-training-intervention/PROTOCOL.json` 的注册准备稿。没有观察新的训练端点结果。

## 主报告需补充的四个具体边界

### 1. 全局 MMD law coupling 不能自动进入单路径 Bellman

现稿 §4.2 写全局条件输出律的 MMD²，紧接着 §4.3 给单状态 harmonic Bellman/PDE。两者分别成立，但当前连接容易被读成后一个式子已经求解前一个非局部约束。

建议在递推前直接插入：

> 下式首先适用于固定模型、局部 Markov 效用、真实可行控制和所声明的信息集。若把全局输出律的 MMD² 同时作为约束或偏好的一部分，单一路径状态通常不充分。生成—生成项 E k(Y,Y') 依赖整条政策诱导的条件输出律，需要保留 nu_t=Law(S_t | 公开输入及共同信息)，或在固定 law/dual 条件下求局部控制后，再满足生成 law 的一致性。已有有限 law-state 算法只证明其注册的有限族；不能直接把 MMD 作为一个只依赖当前轨迹的 terminal G 塞入同一 PDE。

belief 与 law state 也不应混为一个概念：前者描述同一请求中尚未观测的状态，后者描述同政策产生的整个人群输出分布。若目标是 E_o MMD²(P(.|o),Q(.|o))，必须保留条件于 o 的 law；混成无条件总体 P 会丢失输入条件校准。

双副本技巧只在两个副本使用同一政策且条件独立时估计原 MMD。若把两个副本组成可彼此观察、彼此协调的 joint-state controller，然后无约束求 Bellman，已经扩大了合法政策族，会优化另一个问题。固定 mean embedding 的线性化或 Lagrange multiplier 也需要一致性/对偶条件，不能据其局部解直接宣称全局最优。

### 2. harmonic 符号正确，需限定局部方程与停止条件

逆值递推 z/(i z+beta) 和连续式 W_t+inf_a{L^a W+delta W−ell W²}=0 的符号正确。建议写作 delta^a、ell^a，并明确 G>0、beta>0 和有效正值区间。

当前内点 PDE 不包含 STOP。若在同一局部 profile 下提供 stopping variational inequality，令 g=1/G，则应写

\[
\min\{g-W,\;W_t+\inf_a(\mathcal L^aW+\delta^aW-\ell^aW^2)\}=0.
\]

理由是 inverse value 最小化且 W≤g；在停止区 continuation 的一阶差非负。实际交付费用、reset、预算和 law-state 约束仍需要各自真实边界。不能用这个局部 VI 回避第一项的 law coupling。

### 3. time-change 与共同噪声必须分清构造

ds_m=a_m dt 导致 sqrt(a_m) 缩放的表达对明确注册的操作时钟模型成立。但“多个模态使用同一个 Brownian，再各自换不同时间”不是自动等价的共同物理时钟相关 Brownian SDE。

若定义的是同一物理时间下 dW^m d(W^n)^T=rho_mn dt，则交叉协方差为 sqrt(a_m a_n) sigma_m rho_mn sigma_n^T dt。这是模型定义，应由实际共用创新实现。

若实际构造是 B(A_m(t)) 与 B(A_n(t))，不同操作时钟可能暴露彼此的未来增量，不能直接假设它们在同一联合 filtration 下仍为标准 Markov Brownian drivers；sqrt(a_m a_n)rho 公式并不自动适用。严格串行的 time sharing、并行共噪声和完整输出律的 root randomization 也是不同机制。现稿最后两句方向正确，建议补这一限定，避免制造虚假的分散化收益。

### 4. 410 out-of-fold 表不是已证明未知输入的统一部署模型

当前 410 结果来自四个不同 FIT 头及各自 DEV 分配器的 out-of-fold 汇总。它是合法的交叉拟合评估形式，但 fold assignment 由既定数据分割产生，不是未知请求自然附带的输入特征。

建议把“可部署选择器”改为“在每个冻结 fold 模型内只使用公开 context 的选择器”，并补充：

> 已知有限 catalog 可以用 public_sha 到冻结表/路由的映射实际交付。对未知输入，需要另行冻结一个最终训练模型、公开可计算的 router 或 ensemble，再独立评价其实际输出律与成本；不能把四折各自的 TEST 预测直接当成该统一部署程序已通过的证据。

尤其不能为新的未知输入读取其 latent config 或 target law 来决定应该使用哪个 fold。把四头直接平均也会改变输出律，不能继承原来的 410 或混合到 560 后的 cap/utility 证书。

## 新训练协议：样本、成本、失败与基线

### 已核算正确的计数

8 个训练端点 = 2 estimator × 2 learning rate × 2 training seed；每端点 30 updates，每 update 4 完整路径，所以训练为 240 updates、960 paths。祖先加 8 端点，共 9×120×4=4,320 confirmation paths。合计 5,280 paths、15,840 core transitions、21,120 媒体文件。这些总数彼此一致。

若沿用每路径 185 logical credits，训练为 177,600、confirmation 为 799,200，总计 976,800。CV v2 前置资格的 195 paths 和其成本另计，不能消失，也不能重复记进新的训练 5,280。这里没有给 physical wall/CPU time 作保证。

相同训练 seed 下 raw/CV 与两个 learning rates 共用案例/创新地址，属于有意配对。240 是模型—案例的实际执行数，不是 240 个独立训练重复。训练随机性只有两个注册 seeds。

### 统计范围目前表述合格，runner 必须保持配对

协议已经明确 mask 权重为 1/15，这是独立注册的 uniform-mask estimand；不是偷偷替换另一个部署 mask law。每 mask 8 个 confirmation cases 的分层 bootstrap 只能描述冻结端点条件下的评估 Monte Carlo 波动，不含训练分布不确定性。2,000 bootstrap 次数也不会把原来的 8 个 strata 内样本变成 2,000 个独立实验。

4 个同 seed/LR 的 CV−raw 比较、8 个端点−ancestor 比较、4 个 LR 比较，共 16 组；两个指标合计 32 个 nominal intervals。协议已声明没有 multiplicity-adjusted family confirmation，不根据一个 interval 过零挑“成功者”，这点正确。

实际 bootstrap 实现必须对所有端点和对照使用同一个 mask 内 case 索引矩阵。分别重采样两臂会破坏原配对设计。最好在解读任何 confirmation 结果前冻结全部 8 个端点 checkpoint identity；早到结果不能反过来修改后续训练或协议。

### 失败分母不能收缩

协议正确保留 8 个计划训练端点与 9×120 个 confirmation model-cases。未完成 30 updates 的 checkpoint 不能充作完整端点，不能用祖先顶替，也不能丢掉报错 seed。若只获得若干共同完整 cases，可以作为明确标记的 partial descriptive readout；它不是原 120-case 完成结果，也没有自动的缺失随机性保证。

每个失败、blocked endpoint、未执行 mask/case 应有明确状态。成功其他独立 jobs 不会让失败分母自动闭合。数值 kernel 变更必须新 source seal 和映射；同一路径的错误不能靠更换 seed 隐藏。

### 强比较对象是必要且已列出的

同 learning rate、同 training seed 的原 target/text RB 是直接 estimator 对照；未训练祖先是不可省略的强基线。如果 CV 优于 raw，但仍比祖先差，只能说减少了这次训练损害，不能说该训练方式产生了净学习增益。两个 learning rates 帮助区分部分尺度效应，但不构成 optimizer 全局搜索。

相同 clip=5 和 Adam 保证优化程序可比较，却不保证 unbiased gradient 经 clip/Adam 后的期望更新仍相同。该研究测量完整估计器加同一优化程序的实际效果，不能把任何端点差全部解释为“仅方差降低”的因果效应。

此协议仍是原有限人口上的 post-selection 新抽样 follow-up，不能与 410 的 latent-disjoint fold 泛化混用，也不能当成未知自然多模态任务的训练成功。当前审查没有发现协议级统计阻断，但不预先宣布 runner、bootstrap 或实际结果通过。
