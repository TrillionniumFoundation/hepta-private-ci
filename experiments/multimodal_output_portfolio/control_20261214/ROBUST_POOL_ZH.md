# 公开初始抽选的有限候选库：稳健质量约束修复

本轮在看到 `ROBUSTNESS_RESULTS.json` 后提出：δ=0.001 时 11 个 context 仍有满足 90% 质量要求的策略，但两个原保存 profile 各只有 3 个策略保住这一承诺。这里用已保存的控制器构造明确可执行的修复，再量化其效用代价。**这是诊断后提出的后续方法，使用同一批 128 个已知模型 context；没有新的泛化评价或置信区间。**

冻结对象为 `ROBUST_POOL_PROTOCOL.json`、`robust_pool_control.py` 和本文的理论部分；由主线程先提交 GitHub，再执行首次计算。所有旧 source/protocol/results 保持不变。完整输入 SHA-256 在新协议中；结果再保存协议、源码、理论前缀及输入字节的 SHA-256。

## 1. 候选、物理预算及评价 profile

每个 context、每个 δ∈{0,0.001,0.01,0.05} 的候选顺序固定：

1. `saved_expected`：旧受约束 occupancy LP 的完整 expected 控制器。
2. `saved_entropic`：旧受约束 occupancy LP 的完整固定 η=2 entropic 控制器。
3. `robust_quality`：该 δ 的已保存稳健质量 oracle 动作表。

原 117 个不可行 context 没有前两项的可执行策略，因此标记 **unavailable**，不得伪造零值、拿 learned policy 补位或删除这些 context。第三项在全部 context 都有定义；候选可执行不等于它满足所要求的成功率。全部 128×4 个候选库都要保留。

冻结模型的状态为 `(累计四种 refine 次数, 质量 bits)`，h=4−累计 refine 数。第三项按 h 和 bits 查询原动作表；h=0 必须 emit。每条路径最多 4 次 refine，加一次 emit，仍满足 cap=5。抽选 ID 和实际路由的硬件开销不在这些抽象 work units 内，不据此声称物理时延或能耗保证。

终端整数质量 G∈{0,8,16,32,40,100}；失败事件 A={G<40}。完整净收益为

\[
R=G/100-\sum_{a=1}^4 n_a\,\mathrm{price}_a-0.02.
\]

所有调用价格只扣一次，累计 counts 保留路径信息。风险 profile 沿用旧实验的**固定 η=2 完整终端指数矩**，随机动作和初始 ID 抽选都进入初始 CE：

\[
\mathrm{CE}_2(R)=-\tfrac12\log E[e^{-2R}].
\]

它不是一般 NDU，也不是后来带变化 η 或 discount 的 `MONOTONE` 递归 profile。不同阶段的模型不能因名称都含 entropic 而混用同一个 LP。

## 2. 博弈顺序与极值分解

先按固定分布 w 抽选一个完整候选 ID，然后将 ID 告诉 nature；后续保持这个候选直到 emit。nature 还观察实际动作。每个时间、增广状态、动作及 ID 分支可以独立选择原正概率支持内的 q，满足 TV(q,K)≤δ。抽选本身不由 nature 扰动。

这要求 **ID 分支也可拼接的矩形性**。如果真实问题要求所有候选共享一个事先固定的未知参数或 stationary kernel，公开 ID 本身不足以产生这种自由度，下面的等式不自动成立。这里采用的正是协议注册的、按 ID 可拼接的条件行模型；不覆盖漏掉的 successor 支持。

分别定义每个完整候选 j 的三个最坏指标：

\[
F_j=\sup_{\nu_j}P_{j,\nu_j}(A),\quad
L_j=\inf_{\nu_j}E_{j,\nu_j}R,\quad
M_j=\sup_{\nu_j}E_{j,\nu_j}e^{-2R}.
\]

在上述信息结构下有精确等式：

\[
F(w)=\sum_jw_jF_j,\qquad
L(w)=\sum_jw_jL_j,\qquad
M(w)=\sum_jw_jM_j.
\]

证明：对任意 nature，按 ID 条件化，每个分支分别受该候选极值约束，得到一个方向的不等式。反向给每个正权重候选选 ε 最优 nature，并按 ID 拼接；加权误差至多 ε。令 ε→0 即得等式。当前有限图和闭 TV 行集合还保证极值达到。

三个指标的极值通常由不同 nature 达到。计算必须独立求最大失败、最小均值和最大指数矩，不能用同一条质量最坏轨迹代替另外两个优化。最坏 CE 为

\[
\inf_\nu\mathrm{CE}_2(R\mid w,\nu)
=-\tfrac12\log M(w),
\]

所以不应平均候选的 CE。若 nature 不能按 ID 拼接，通常只有 F(w)≤ΣwF、L(w)≥ΣwL、M(w)≤ΣwM；那是另一个问题。

## 3. 三个候选指标的有限递推

令 t(i)=(1{G_i<40},R_i,e^{-2R_i})。候选反馈概率为 π(a|i)，其中 a=0 表示 emit。倒序计算每个 k 的 continuation value：

\[
V_k(i)=\pi(0|i)t_k(i)+
\sum_{a=1}^{4}\pi(a|i)\operatorname{ext}_{q\in\mathcal U_{i,a}}
\sum_{i'}q(i')V_k(i').
\]

失败与 moment 取 max，收益取 min。固定支持 TV 行的线性极值使用既有 exact mass-transfer 算法；其独立小 support LP 核验已经存在于绑定的旧稳健结果，不重复求原 occupancy LP。

每个指标保存自身的极值转移见证，在同一 DAG 上另做独立前向 occupancy 传播，核对终端对应目标、总概率和支持内最大 work。前向计算不读取倒序 value 数组。三个 root 数值即 F、L、M；旧候选的 F/L 必须复现旧稳健结果，质量候选 F 必须复现 1−既有稳健 reachability 值。

## 4. 候选库优化、支持数与对偶

对可用候选解两个问题，ρ=0.1：

\[
\max_{w\ge0,\,\mathbf1^Tw=1,\,F^Tw\le\rho} L^Tw,
\qquad
\min_{w\ge0,\,\mathbf1^Tw=1,\,F^Tw\le\rho} M^Tw.
\]

可行集非空当且仅当 minⱼFⱼ≤ρ。它是紧多面体，线性目标在极点达到最优；存在支持数至多 2 的最优解。若支持至少 3，存在非零支持内方向 z，使 1ᵀz=Fᵀz=0；足够小的 ±εz 都可行，故原点不是极点。质量约束不活跃时只需一个非零权重。退化情况下支持更多的最优解也可能存在。

源码枚举所有可行单点，再枚举每对不同 F 候选与边界 Fᵀw=ρ 的交点：

\[
w_i=\frac{F_j-\rho}{F_j-F_i},\quad w_j=1-w_i.
\]

只保留两权重均在 [0,1] 的交点；相等 F 的 pair 无需除零。既定顺序与 10⁻¹² 目标 tie tolerance 保证可复现，而非事后按结果选择权重。

独立 `linprog(highs-ds)` 对每个 context、δ 和目标做一次最多三变量的小 LP，包括不可行库，共 1024 次。它不调用旧 occupancy LP solver。把两个目标都写成 min cᵀw，expected 用 c=−L，moment 用 c=M，则求解器对偶为

\[
\max_{y\le0,\,z\in\mathbb R}\rho y+z,
\quad r=c-Fy-z\mathbf1\ge0.
\]

检查全部 primal/dual 约束、stationarity、rⱼwⱼ=0、y(ρ−Fᵀw)=0 及 duality gap；对枚举选出的 w 也检查这些残差，不只检查求解器自有 primal。结果的 `LP.y_le0`、`z_free`、`reduced_costs` 保留对偶数值，`weights_available` 使用本 row 可用候选的顺序。浮点 tolerance 不是系数的严格区间上界，因此“恰好 0.1”只报告到实测残差。

含质量 oracle 的库在该 oracle 可行时一定可行。旧稳健 Bellman 已排除的 context 不能被较小的候选库救活；本轮必须完整保留它们。δ=0 时，原 expected/entropic 全有限策略最优解各自属于候选库，而库又是原全部随机策略的子集，因此两个目标的库最优值必须复现旧目标值。该退化检验不证明 δ>0 时库包含全策略稳健最优解。

## 5. 可执行规则与初始失败承诺

读取 row 对应目标的 `weights`，按固定顺序 `[saved_expected,saved_entropic,robust_quality]` 用一次独立 Uniform[0,1) 做累积概率抽选，揭示 ID，再执行引用所定义的整个候选。禁止每个动作重新抽选 ID；那会得到新策略，其指标不再等于本计算。

候选引用由输入文件 SHA-256、context index、δ 和协议的 JSON 路径共同确定。旧策略引用完整 321 节点策略，未覆盖节点按原 `default_action`；质量策略引用已经保存的 `[context][remaining_horizon−1][state]` 表。原先 unavailable 的候选权重恒为零。

初始失败预算为 0.1，给已抽选 ID=j 分支的预算分配 Fⱼ。因此 E[F_ID]=Fᵀw≤0.1；一个 Fⱼ 可以高于 0.1，这不违背初始承诺。后续使用该候选每个节点的 worst-continuation failure 预算：

\[
b_j(i)=\pi_j(0|i)1_{A_i}
+\sum_{a\ne0}\pi_j(a|i)\sup_{q\in\mathcal U_{i,a}}q\cdot b_j(i').
\]

对任意合法 nature，该预算过程是超鞅，terminal budget 等于失败指示；结合 root 抽选得到初始 chance 保证。若执行中把每个分支预算重置为 0.1，则改变了初始问题。数值程序计算这些 continuation values 来评价候选；完整节点表可按被冻结源码和输入确定地重建，结果文件只保存 root 指标、独立前向误差与执行权重，不重复存储所有三组 nature kernel。

## 6. 代价定义、失败记录及解释边界

每个 profile 的修复代价定义为：**同一 δ 下原对应候选的最坏效用，减新组合的最坏效用**。expected 用 L；entropic 用 −log(M)/2。原候选即使不满足质量约束仍作为明确标注的代价基线。负代价代表新组合同时改进了这个目标，应保留而不裁零。

另记录对 δ=0 原有限模型最优目标的总损失，避免把转移扰动造成的效用下降和为恢复质量承诺而付出的权重代价混在一起。δ=0.001 的两种目标均报告全部可行 context 的逐项权重、最坏成功率、修复代价和总损失。其他半径及所有不可行点保存在完整 JSON；没有省掉不利样本。

失败或中断 attempt 保留；未知 LP 状态不换用启发式并称其最优。结果不足以说明真实转移位于这些 TV 球内，也不包含漏支持、学习转移误差、对原始媒体的训练、一般 NDU、变 η 递归风险或神经参数非凸优化的全局最优保证。被闭合的是**固定已知模型、固定候选库、明确公开抽选博弈下的稳健质量约束修复和代价核算**。

相关独立数学审阅见 `ROBUST_POOL_REVIEW_ZH.md`。完整结果引用 `CONSTRAINED_RESULTS.json`、`ROBUSTNESS_RESULTS.json`；两者的字节 hash 已固定在本协议中。本节以前均为执行前文本，以下才允许追加实际运行结果。

<!-- ROBUST_POOL_MEASURED_RESULTS -->

首次执行失败：JSON 序列化遇到 numpy.int64；finally 写盘也遇到同一类型错误。保留初始 checkpoint 并附失败恢复记录；内存中的未落盘进度、实际 CPU/wall 不可恢复，不用于结论。只修复 JSON 标量转换；等待修复源码提交后追加新 attempt。原冻结协议不变。
