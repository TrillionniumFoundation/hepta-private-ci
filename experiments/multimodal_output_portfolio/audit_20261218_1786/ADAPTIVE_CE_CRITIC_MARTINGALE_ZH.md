# 自适应 selected-action CE critic：统一鞅梯度界与随机条件风险最优点

本文处理 iid 推导没有覆盖的情形：动作、特征和下一次条件 outcome law 可以随已观察历史变化；平均条件风险及其最优参数因而都是随机的。证明先在确定的参数球上建立统一梯度事件，再代入随机最优点。没有在数据依赖参数上使用固定点 Hoeffding，也没有新增实验、solver 或对既有源码/科学结果的修改。

## 1. 可用于证明的实际信息顺序

条件于批次开始的信息 F0，固定 encoder、feature/label 单位与版本、每 action 的 prior p_a、eta>=0、lambda>0、有限动作集合及以下界和置信预算。它们不能再根据本批 feature/label 挑选。之后的行为动作可随历史自适应，但这不改变本次 critic 目标的定义。

令 (F_i) 为真实声明的信息滤过。第 i 次 label 揭示前，实际动作 A_i、含 bias 的特征 x_i、是否纳入训练的指示 I_i^a 均为 F_{i-1} 可测；I_i^a∈{0,1}，只有实际所选且符合预定资格的 action 才可能取一。Y_i 在 F_i 中揭示。这里的 i 是合法的观察顺序，不是把历史 rows 随意排序后自动得到的信息顺序；不需要 Y_i 独立。

在 I_i^a=1 的事件上，几乎必然 |x_ij|<=b_aj、|Y_i|<=M_a，维度 d_a 有限，R_a²=Σ_j b_aj²。这些支持界对整个声明的过程成立，不是样本最大值。使用 Y_i 给定 F_{i-1} 的固定正则条件分布核，统一定义下面所有 theta 的条件期望；有界性保证所需连续性和求导。未选动作的项恒为零，既不生成反事实 label，也不假定其条件 law 已识别。

Y_i 的含义必须在该观察方案中固定。若要把条件风险解释为原 Decision 时刻的预测价值，F_{i-1} 必须对应其信息集，或另有严格的信息转换。延迟/并行 episodes 按“哪一个先完成”排序、在看见结果之后决定记录身份、以及事后重新标为最终标签，都不能未经证明就当成这里的可预测选择。source 的签名、当前可读性与唯一 episode ID 本身不建立这个滤过。

## 2. 两个目标与一个可提前确定的参数球

使用同一残差 proper loss

\[
\ell_\eta(r)=\frac{e^{\eta r}-1-\eta r}{\eta^2},\quad
\psi_\eta(r)=\ell_\eta'(r)=\frac{e^{\eta r}-1}{\eta};\qquad
\ell_0(r)=r^2/2,\quad\psi_0(r)=r.
\]

令 n_a(t)=Σ_{i<=t}I_i^a。只在 n_a(t)>0 时定义

\[
\widehat J_{a,t}(\theta)=\frac1{n_a(t)}\sum_{i\le t}I_i^a\ell_\eta(x_i^\top\theta-Y_i)
+\frac\lambda2\|\theta-p_a\|^2,
\tag{1}
\]
\[
m_{i,a}(\theta)=E[I_i^a\ell_\eta(x_i^\top\theta-Y_i)\mid F_{i-1}],\qquad
\overline J_{a,t}(\theta)=\frac1{n_a(t)}\sum_{i\le t}m_{i,a}(\theta)
+\frac\lambda2\|\theta-p_a\|^2.
\tag{2}
\]

式 (2) 是各次**原条件核**下的平均风险，不是在观察未来后重新条件化旧 Y_i。它不是某个固定 iid 总体风险，也不是 E[hat J|最后历史]。分母和各个 m_i 都可随机；记两个无约束实数最优点为 hat theta_a,t 和 bar theta_a,t。

设 B0_a=Σ_j b_aj|p_aj|+M_a，V_a=ell_eta(B0_a)，选定

\[
S_a\ge\sqrt{2V_a/\lambda},\quad
\Theta_a=\{\theta:\|\theta-p_a\|\le S_a\},\quad
B_a=B0_a+R_aS_a,\quad c_a=c_\eta(B_a),\quad
c_\eta(B)=\begin{cases}(e^{\eta B}-1)/\eta,&\eta>0,\\B,&\eta=0.\end{cases}
\tag{3}
\]

两个目标在 p_a 处均不超过 V_a，而 loss 非负，所以两个最优点都在 Theta_a。连续、coercive、lambda 强凸给存在唯一性；用可数稠密点的近最小化序列即可得到可测版本。条件于 F0 后，球和网格在观察本批数据之前固定。对 Theta_a 上所有参数和合法 label，残差不超过 B_a。

## 3. 同时覆盖随机计数与停止的结论

对每个 a 和可能的正整数 k，事先固定网格半径 epsilon_a,k>0 与 delta_a,k>0，使 Σ_aΣ_k delta_a,k<=delta<1。只研究最多 T 个观察时，可取 k=1..T、delta_a,k=delta_a/T；不固定终止时刻时，可取 delta_a,k=6 delta_a/(pi² k²)，Σ_a delta_a<=delta。网格与预算可依赖已条件化的 F0，不能依赖本批结果。

定义

\[
L_{a,k}=d_a\log(1+2S_a/\varepsilon_{a,k})+\log(2d_a/\delta_{a,k}),
\]
\[
\gamma_{a,k}=c_aR_a\sqrt{\frac{2L_{a,k}}k}
+2R_a^2e^{\eta B_a}\varepsilon_{a,k}.
\tag{4}
\]

则以至少 1-delta 的概率，对所有声明的 action、声明时间范围内所有观察时刻 t 和 k=n_a(t)>0，同时有

\[
\sup_{\theta\in\Theta_a}
\|\nabla\widehat J_{a,t}(\theta)-\nabla\overline J_{a,t}(\theta)\|_2
\le\gamma_{a,k},\qquad
\boxed{\|\widehat\theta_{a,t}-\overline\theta_{a,t}\|_2\le\gamma_{a,k}/\lambda.}
\tag{5}
\]

因此可以在合法的随机停止时刻使用同一个事件；这里也包含随机 action 计数。有限 T 的版本只覆盖预先声明的时间范围，不能事后选一个更大 T 却沿用原置信预算。计数为零的 action 没有此结论。选定 epsilon_a,k 随 k 下降时，有限维界可以有 sqrt(log(k)/k) 的参数率；较大的 eta、参数球或小 lambda 会使常数很大，不能由形式收敛率声称实际足够精确。

## 4. 完整证明

**条件指数引理。** 若 Z 在给定 F 后的区间 [l,u] 内，令 h(s)=log E[exp(sZ)|F]。指数倾斜后的 Z 仍在该区间，故 h''(s)=Var_s(Z|F)<=(u-l)²/4：取区间中点，方差不超过到中点的二阶矩。由 h(0)=0、h'(0)=E[Z|F] 并积分两次，所有实数 s 均满足 E exp(s(Z-E[Z|F]))|F <= exp(s²(u-l)²/8)。这是条件 Hoeffding 指数界；没有独立性要求。

**固定网格点、坐标和第 k 次选择。** 给定 a、k，取 Theta_a 的 epsilon_a,k 网格 Q_a,k，其大小 M_a,k<=(1+2S_a/epsilon_a,k)^d_a。构造最大 epsilon 分离集后，用互不相交的半径 epsilon/2 小球与外半径 S+epsilon/2 的体积比较即得此界，最大性给覆盖。

固定 u∈Q_a,k 与坐标 j，令

\[
g_i(u)=I_i^a x_{ij}\psi_\eta(x_i^\top u-Y_i),\quad
D_i(u)=g_i(u)-E[g_i(u)\mid F_{i-1}],\quad
S_t(u)=\sum_{i\le t}D_i(u).
\]

当 I_i^a=1 时，未中心化 g_i 的条件范围宽度至多 2b_aj c_a；I_i^a=0 时 D_i=0。上面的引理因而使

\[
Z_t(s)=\exp\{sS_t(u)-s^2b_{aj}^2c_a^2 n_a(t)/2\}
\tag{6}
\]

成为初值为一的非负超鞅。令 tau_k 为 action a 第 k 次合法选择的时刻。对 tau_k∧m 有 E Z<=1，再由 Fatou 得 E[Z_tau_k; tau_k<infinity]<=1；不需要把无界停止下的期望等号当作已知，也不需要统一可积性。Markov 与 s=q/(b_aj² c_a² k) 给

\[
P\{\tau_k<\infty,\ |S_{\tau_k}(u)|\ge q\}
\le2\exp[-q^2/(2b_{aj}^2c_a^2 k)].
\tag{7}
\]

范围为零的坐标直接取零误差。每次选择之间 S_t 和 n_a(t) 都不变，所以 (7) 同时处理所有 n_a(t)=k 的时刻。对该网格的 M_a,k 个点和 d_a 个坐标 union bound，取 q=b_aj c_a sqrt(2k log(2d_a M_a,k/delta_a,k))，在概率至少 1-delta_a,k 的事件上，网格各点的梯度均值误差二范数至多 c_a R_a sqrt(2L_a,k/k)。

**从网格到任意参数。** 单行 loss 的 Hessian 为 exp(eta r) x_i x_iᵀ，在 Theta_a 上范数至多 R_a² exp(eta B_a)。其条件期望也有同一界；除以已选计数后，经验梯度与条件梯度之差至多 2R_a² exp(eta B_a)-Lipschitz。因此离网格 epsilon 内的任意 theta 多出至多式 (4) 的第二项。正则梯度在两边完全抵消。再对 a,k 用 Σdelta_a,k<=delta，即得式 (5) 的统一梯度事件。

**合法代入随机最优点。** 事件已对整个 Theta_a 成立，故可代入随机的 bar theta_a,t。令 d=hat theta−bar theta，由经验目标的 lambda 强单调性及两个各自的最优一阶条件，

\[
\lambda\|d\|^2
\le-\langle\nabla\widehat J(\overline\theta),d\rangle
=-\langle\nabla\widehat J(\overline\theta)-\nabla\overline J(\overline\theta),d\rangle
\le\gamma_{a,k}\|d\|.
\]

非零时相除，零时直接成立，完成 (5)。若只用固定 theta 的尾界而跳过网格/统一事件，这一步通常不成立。

## 5. 数值误差与正则/表示误差继续分开

若实际部署参数 tilde theta 相对同一个经验最优点有严格确定性误差 epsilon_alg，则在上述同一事件上，对满足 ||x||₂<=R_a 的特征有

\[
\|\widetilde\theta-\overline\theta\|\le\rho_{a,k}:=\gamma_{a,k}/\lambda+\epsilon_{\rm alg},
\quad |x^\top(\widetilde\theta-\overline\theta)|\le R_a\rho_{a,k}.
\tag{8}
\]

G 对实际 Q24 部署参数的 residual/direct bound 只在原 eta=0 目标上供给 epsilon_alg，已包括该次参数舍入。非零 eta 必须使用自身可靠的求解/算术误差界；高精度 reference 的普通差值不自动成为严格界。label 量化或 encoder 更换是另外的目标/表示比较。

记 bar L 为 (2) 的未正则部分，bar L* 为每个实际已选时点、在其原 F_{i-1} 下的 Bayes CE 风险之平均。沿 bar theta 到 tilde theta 的线段，bar J 的 Hessian 范数至多 K_a(rho)=lambda+R_a² exp(eta(B_a+R_a rho))。因而同样有

\[
\overline J(\widetilde\theta)-\overline J(\overline\theta)
\le K_a(\rho)\rho^2/2,
\]
\[
\overline L(\widetilde\theta)-\overline L^*
\le [\overline L(\theta^c)-\overline L^*]
+\lambda\|\theta^c-p_a\|^2/2+K_a(\rho)\rho^2/2.
\tag{9}
\]

第一式由总体梯度在最优点为零并沿线段积分；第二式由 bar J(bar theta)<=bar J(theta^c)，再丢去部署参数的非负正则项。比较点 theta^c 可以是任一有限线性参数，不需要未正则类内最优点存在。表示/encoder 信息损失、正则代价、统计与数值误差仍是不同来源；rho 的平方含交叉项，不可当独立噪声相加方差。

式 (9) 首先关于**这条行为轨迹已选时点的平均条件风险**。条件核可以随历史变化，因此小 gamma 不证明一个固定自然分布已被学会，也不证明换策略后的 law 相同。转为真实动作选择改善仍须 `ce_population_policy_gap_zh.md` 的受控条件 law 识别、全动作/状态覆盖、近似 greedy 和部署 occupancy 条件；未选动作没有项，n_a>0 也不等于每个状态都有正 propensity 下界。本文不重复该文的 2e actor 或一般 NDU 递归误差证明。

## 6. 停止可以覆盖，事后撤回筛选不能偷偷沿用同一界

统一事件允许按已见数据停止，也允许从已声明的完整统计前缀中选择一个前缀；后者仍必须有其真实 Dataset 与当前来源资格，不能裁切 receipt 伪造授权。它不允许把任意事后保留集合当成原可预测 I_i。若 Memory 在看见 Y_i 后撤回某些旧来源，或统计过程只挑选有利已完成 episode，最终保留指示通常不是 F_{i-1} 可测。

**一个解析反例。** 取 eta=0，单一 bias feature x=1，p=0，lambda>0，Y_i 独立等概率为 ±1。在原预测信息下，条件风险为 (theta²+1)/2，正则最优点为零。如果事后只保留 Y_i=+1 的 rows，则只要还有一行，经验正则最优点恒为 1/(1+lambda)，不会随保留样本增多趋于零。把这个结果依赖的保留集合重新称为 n 个可预测样本，会错误得到趋零界。把已看见 Y 的筛选信息事后塞入“过去”虽能改变条件期望，却已更换原预测问题。

有三类合法处理方式。其一，在新的当前授权范围内按预先确定的可预测方案收集/分析；原来源撤回后不能为了维持统计结论继续使用失效源。其二，事前声明有限个可预测 mask 过程，对所有过程再做 union bound，然后允许从中选择；网格界的对数项需加这份选择复杂度。极端地声明所有 2^T 个确定索引子集可以覆盖任意事后筛选，但代价含 T log 2，不能再宣称原先的有效样本率。其三，另外证明具体缺失/撤回机制与重加权/条件 law 的正确性；仅有一个权限字段不是这种统计证明。

标签更正同样必须明确 Y_i 的观察时点和版本。旧值与更正值不能当成两个独立新 episode；若更正改变本来分析的 label law 或保留规则，旧事件不能自动替新目标背书。K 的稳定 Decision sample ID 和重复合并拒绝是必要的数据一致性措施，但不足以恢复这里的可预测性。

## 7. 仓内对应与下一份采集契约

固定 J 的 docs/research、hepta-neuron/hepta-ndu/hepta-bellman-operator 以及本次审计文档中，未检到“随机平均条件风险最优点的统一鞅梯度”这一结果。现有 `ce_finite_sample_regularized_critic_zh.md` 是条件 iid 固定总体最优点集中；`ce_population_policy_gap_zh.md` 给条件风险到策略的校准；当前 `cell_terminal_cohort.rs` 解决真实 selected-action 终局 rows 的完整来源、作用域与再验证，三者作用不同。

K 的 profile 固定 encoder/normalization/target units/prior/behavior/run/delay，保存完整原 Dataset/Decision/Outcome 和 Cell admission，且所有坏行整批拒绝。它没有定义统计上的预可预测纳入规则或前 label 信息滤过，也没有声明经过当前撤回/更正投影的 rows 是上述序列。Cell 的 monotonic 微秒与 Outcome 的 Unix 时间不可直接拼成一个证明所需的共同顺序。

下一份可执行采集契约需把实际 owner 事件对应到：本次 label 之前已经固定的 action/feature/纳入规则、原信息 frontier、唯一 episode 与 label 观察版本、固定 critic/target 参数，以及预先声明的支持界和置信预算。并行延迟反馈需要专门验证其 reveal/selection 顺序；不能只给已完成 rows 加序号。网格仅用于证明，不要求训练实现枚举；换 prior/encoder/target 或开始新批次时，应重新定义目标并为重复分析分配置信预算。

这些统计条件没有扩张现有 Memory grant、K 的 eta=0 scope 或 L 的只读使用边界。一般递归 NDU 还须固定正确 joint transition/continuation target；本定理不会把终局 CE 标量监督自动变成全局递归 teacher。

一手背景：[Hoeffding (1963)](https://doi.org/10.1080/01621459.1963.10500830) 的有界变量指数法；[Azuma (1967), 原文](https://www.jstage.jst.go.jp/article/tmj1949/19/3/19_3_357/_pdf/-char/en) 的有界鞅差指数方法。这里的条件引理、停止、网格及随机最优点代入均已逐步证明；没有把这组经典工具或 HJB 称为新的基本理论。
