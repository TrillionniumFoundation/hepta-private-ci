# 固定特征 CE critic 的有限样本误差：只在总体最优点集中梯度

本文补充 `ce_population_policy_gap_zh.md` 尚未给出的统计事件。结论是独立、固定 law 的 selected-action 样本下，正则经验 critic 接近相应正则总体 critic 的条件定理；不是 K 的真实来源读取已经证明 iid、动作覆盖或策略收益。本文没有新增拟合、采样或 solver。

检索固定 J `397c25864d2a8ec44657b0e8f7e09fb77a0c18a0` 的 docs/research、hepta-neuron/hepta-ndu/hepta-bellman-operator 及本次审计文档，未发现相同的有限样本推导；原文把统一统计偏差作为另需满足的假设。下面只引用 Hoeffding 原论文的有界独立变量不等式，其余强凸与误差传播在此直接证明，不作为新的一般统计定理主张。

## 1. 抽样对象与固定条件

对每个待分析动作 a，取 n_a>=1 个 episode 的数值对 (x_i,Y_i)，x 含常数一的 bias，维度 d_a。它们在给定声明的历史条件后 iid 来自同一 P_a；P_a 是实际所选动作下的联合 feature/target law。每个 episode 只贡献该 action 的一行，不能把相关的同一 episode 多次决策当成独立样本。

令 x=phi(H)，H 是本次比较固定的动作前信息。后文条件 Bayes CE 相对于同一个 H；可以声明 H=x，但这会改变比较的信息集。特征丢失 H 中预测所需信息造成的误差留在表示误差中，来源真实性或 iid 不会自动证明 encoder 充分性。

encoder、Q24 feature 解释、label 单位/量化、target/continuation 版本、行为 law、prior p_a、风险率 eta>=0、lambda_a>0 均在本批样本之前固定。允许条件于过去训练得到的 prior，再使用独立的新 episode；若 prior、encoder、eta 或 lambda 由本批标签选出，以下固定点集中证明不能直接套用。bootstrap target 随本批候选参数变化也不属于同一个目标。

一个充分的 selected-action 抽样设计是：固定总 episode 数下，完整三元组 (H,A,Y) iid，A 由固定行为机制产生；条件于动作分配序列，各 action 的保留行 iid 来自 P((x,Y)|A=a)。于是可对实际 n_a 条件化。动作之间不需要独立，后文使用 union bound。适应采集、按标签停止、重复 episode、结果依赖的成熟/可读性筛选需要另外证明相应统计性质；唯一 episode ID 和全部行通过 owner 校验都不能代替这一条件。

定义残差损失及导数

\[
\ell_\eta(r)=\frac{e^{\eta r}-1-\eta r}{\eta^2},\quad
\psi_\eta(r)=\frac{e^{\eta r}-1}{\eta};\qquad
\ell_0(r)=r^2/2,\quad\psi_0(r)=r.
\]

对每个动作分别以其 n_a 归一化：

\[
L_a(\theta)=E_{P_a}\ell_\eta(x^\top\theta-Y),\quad
J_a(\theta)=L_a(\theta)+\frac{\lambda_a}{2}\|\theta-p_a\|^2,
\quad
\widehat J_a(\theta)=\frac1{n_a}\sum_i\ell_\eta(x_i^\top\theta-Y_i)
+\frac{\lambda_a}{2}\|\theta-p_a\|^2.
\tag{1}
\]

记无约束实数最优点为 theta_a^lambda、hat theta_a。假设总体积分及求导成立，且两个最优点存在；有界 x,Y 是简单充分条件，因为 ridge 使连续目标 coercive 且 lambda_a 强凸。bias 也正则化。部署参数域、Q24 与真实 solver 拒绝条件另外保留。

## 2. 只集中一个固定点的梯度

设总体支持上 |x_j|<=b_aj，R_a²=Σ_j b_aj²，并且

\[
|x^\top\theta_a^\lambda-Y|\le B_a,\qquad
c_\eta(B)=\begin{cases}(e^{\eta B}-1)/\eta,&\eta>0,\\B,&\eta=0.\end{cases}
\tag{2}
\]

这些是总体支持界，不能用当前样本最大值替代。待分析动作集合与 delta_a>0、Σ_a delta_a<=delta<1 须在本批 H/x/Y 之外固定，或者仅依赖所条件化的动作分配序列/计数；不能按本批特征或标签选择置信预算。对给定分配序列中 n_a>0 的这些动作，条件概率至少 1-delta，积分后也保持该概率；n_a=0 不在结论内。同时有

\[
\boxed{\|\widehat\theta_a-\theta_a^\lambda\|_2\le s_a
:=\frac{c_\eta(B_a)R_a}{\lambda_a}
\sqrt{\frac{2\log(2d_a/\delta_a)}{n_a}}.}
\tag{3}
\]

**证明。** 在与本批数据无关的固定总体最优点定义 g_i=x_i psi_eta(x_iᵀ theta_a^lambda−Y_i)。其第 j 坐标位于 [−b_aj c_eta(B_a), b_aj c_eta(B_a)]。Hoeffding 的双侧形式和 d_a 个坐标的 union bound 给

\[
\left\|\frac1{n_a}\sum_i g_i-Eg_i\right\|_2
\le c_\eta(B_a)R_a\sqrt{2\log(2d_a/\delta_a)/n_a}.
\tag{4}
\]

范围为零的坐标恒定，直接取零误差。由于 ∇J_a(theta_a^lambda)=0，(4) 恰是 ||∇hat J_a(theta_a^lambda)|| 的界，正则项没有抽样误差。再由经验目标的 lambda_a 强单调性和 ∇hat J_a(hat theta_a)=0，

\[
\lambda_a\|\widehat\theta_a-\theta_a^\lambda\|^2
\le-\langle\nabla\widehat J_a(\theta_a^\lambda),
\widehat\theta_a-\theta_a^\lambda\rangle
\le\|\nabla\widehat J_a(\theta_a^\lambda)\|
\|\widehat\theta_a-\theta_a^\lambda\|.
\]

相除，再跨动作 union bound 即得 (3)。全过程没有在数据选择的 hat theta 上使用固定点 Hoeffding，也不需要覆盖整个参数域。原始不等式来自 Hoeffding (1963), *Probability Inequalities for Sums of Bounded Random Variables*, Theorem 2, p.15：[DOI](https://doi.org/10.1080/01621459.1963.10500830)，[原论文扫描](https://userpages.cs.umbc.edu/lomonaco/f08/643/hwk643/Hoeffding.pdf)。

**可提前给出的 B。** 若 |Y|<=M_a，令 B0_a=Σ_j b_aj|p_aj|+M_a、V_a=ell_eta(B0_a)。由 J_a(theta_a^lambda)<=J_a(p_a)<=V_a，得到 ||theta_a^lambda−p_a||<=sqrt(2V_a/lambda_a)，故可以取 B_a=B0_a+R_a sqrt(2V_a/lambda_a)。这可能很松，尤其大 eta、小 lambda；有限并不意味着界有实用大小。eta=0 按连续定义使用同一公式。

## 3. 数值求解与量化是另外的确定性项

若实际部署参数 tilde theta_a 相对同一经验无约束最优点有严格的参数误差界 epsilon_alg,a，则在 (3) 的事件上

\[
\|\widetilde\theta_a-\theta_a^\lambda\|\le t_a:=s_a+\epsilon_{\rm alg,a},
\qquad
|x^\top\widetilde\theta_a-x^\top\theta_a^\lambda|\le R_a t_a.
\tag{5}
\]

若先证明实数候选的求解误差 epsilon_solve，再逐坐标最近 Q24 舍入且所有参数域检查通过，可以取 epsilon_alg<=epsilon_solve+sqrt(d_a)/(2·2^24)。如果使用 G 对**实际已部署参数**的整数 residual/direct bound，epsilon_alg 已包含该次参数舍入，不得重复加一次。Q32 label 转为 Q24 的误差、encoder 特征误差属于不同目标/表示之间的比较；(1) 首先固定实际训练的 label 与 feature law。

未来 eta>0 的 solver 若用梯度误差界，则 epsilon_solve<=(||computed gradient||+严格梯度计算误差)/lambda_a；用 primal/dual gap 则需严格上、下界。现有 eta=0 的整数 ridge 验证器不能作为非零 eta 的误差验证。本文不实现任何新 solver。

## 4. 总体目标、正则偏差与策略边界

在 (5) 的事件上，从 theta_a^lambda 到 tilde theta_a 的线段上，残差绝对值至多 B_a+R_a t_a，所以总体 J_a 的 Hessian 算子范数不超过

\[
K_a(t_a)=\lambda_a+R_a^2\exp\!\bigl(\eta(B_a+R_a t_a)\bigr).
\]

总体最优点梯度为零，沿线段积分可得

\[
0\le J_a(\widetilde\theta_a)-J_a(\theta_a^\lambda)
\le\tfrac12 K_a(t_a)t_a^2.
\tag{6}
\]

这首先比较同一个**正则总体**目标，不把正则总体最优点等同条件 CE。令 L_a^* 为 q*(H,a)=CE_eta[Y|H,A=a] 的总体风险，期望仍按实际 H|A=a 分布；对任意固定线性类比较点 bar theta，最优性还给

\[
L_a(\widetilde\theta_a)-L_a^*
\le \underbrace{L_a(\bar\theta)-L_a^*}_{\text{表示/比较点误差}}
+\underbrace{\frac{\lambda_a}{2}\|\bar\theta-p_a\|^2}_{\text{非负正则代价上界}}
+\underbrace{\tfrac12 K_a(t_a)t_a^2}_{\text{统计与部署参数误差传播}}.
\tag{7}
\]

证明是 J_a(tilde theta)<=J_a(theta_a^lambda)+(6)<=J_a(bar theta)+(6)，再减去部署参数的非负正则项。(7) 不要求未正则化类内最优点存在，也不隐藏 approximation gap。参数层面的 s_a 和 epsilon_alg 分别有抽样条件与确定性数值来源；风险层面的平方可以包含交叉项，不能把它们误当独立随机误差直接相加方差。

若要转成动作选择界，仍须使用 `ce_population_policy_gap_zh.md` 的条件 CE 校准、相应动作/状态权重、覆盖及部署 occupancy 条件。观察 n_a>0 不代表每个状态上行为 propensity 有正下界；n_a=0 的 action 没有式 (3)，原 solver 保持该行也不产生覆盖证明。参数差的 (5) 是相对正则线性总体 critic，不能省略它与真实 CE 之间的表示和正则偏差。

## 5. 与当前 K 的准确关系

K 的完整 Dataset、多 Memory/Cell 当前读取、原签署关系、唯一当前 terminal Outcome 和稳定 Decision sample ID，解决实际数值行的来源与整批一致性；它没有声明这些 episode 独立。当前 K 只调用原 unit-weight eta=0 masked ridge，所有行仍须满足同一 profile/scope，未选动作没有伪标签，数值候选仍不等于行为采用。将本定理用于某个真实 cohort，必须另给其固定抽样、独立性、总体界、action 计数与目标 law 的依据；更正、撤回或数据依赖选择可能改变这份统计解释。
