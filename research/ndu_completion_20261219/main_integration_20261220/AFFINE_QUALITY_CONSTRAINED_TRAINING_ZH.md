# 原仿射 NDU：质量约束下的最优组合与 encoder / generator 梯度

日期：2026-12-20。**固定 f51fff008 执行输入后，一次 Fraction 核对已实际通过；完整输入、结果和时间范围见[执行记录](affine_quality_constrained_20261220/EXECUTION_REPORT_ZH.md)。** 本文是经典参数约束包络与线性规划基敏感性在项目有限策略混合上的特化，不主张新的通用优化定理。

## 1. 本次补什么

[AFFINE_NDU_FORMATION_ZH.md §8](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md) 已证明固定生成核下，外部期望质量约束可以写成有限 LP；其 F5/F6 已给完整 encoder、generator、actor 梯度。[有限策略包络](AFFINE_OPTIMAL_POLICY_TRAINING_ZH.md) 处理固定可行策略集合上的最大值，并明确没有涵盖移动可行集。本次连接这两处：**生成器更新会改变每个策略的质量，因此即使物理动作菜单不变，满足质量下界的混合策略集合也会移动。**

实际 [affine 训练](affine_bridge_training_20261220/RESULTS_ZH.md) 更新了共享 trigram logits，但没有训练 encoder 或施加本节的质量约束；测试名称为 sealed_test 的复用开发集上，对 NLL 的 32 个 context 有 22 个期望收益改善、10 个下降。均值目标提高不等于每项任务质量保持。本结论不诊断这些下降的训练原因，也不据已知结果追设阈值。

所有项目来源绑定已发布 commit `eefdb087e328615601e7b72511fd7147be9905c0`，见 [REVIEWED_SOURCES.json](affine_quality_constrained_20261220/REVIEWED_SOURCES.json)。经典参数约束包络的来源为 Milgrom 与 Segal (2002) §3.5 / Corollary 5；本文只使用其问题视角，以下稳定基结论另给完整有限维证明。[作者保存的正式论文](https://web.stanford.edu/~isegal/envelope.pdf)

## 2. 固定的策略技术与外部质量

参数 \(\theta\) 位于开邻域 \(U\subset\mathbb R^p\)，收集本次允许训练的 encoder 与 generator 参数。保留原 driver 对 \(Y\) 仿射、与 \(Z\) 无关的目标。每个策略 \(i\in\{1,\ldots,n\}\) 是固定有限公开历史上的一个完整、可执行、非预见策略：可以包含多模态联合生成、反馈、停止与真实收费，不只是单次 token 选择。

本节必须同时满足以下条件：

- 原始事件标签、有限时域、任务输入分布、外部评分规则与质量阈值固定。全部被列入的策略在所述参数邻域内均保持物理硬可行，实际资源及停止合同沿用[责任合同](AFFINE_BUDGET_LIABILITY_CONTRACT_ZH.md)，不能用本节的期望质量约束替代逐路径预算。
- 策略能够读取的信息集合保持不变。encoder 可通过概率核与状态特征改变结果，但不能使原可实现策略在更新后失去必要观察。若只允许读取压缩编码，须证明所列策略在整个邻域都可由该编码实现；否则这是放宽模型，不能声称它就是可部署的内层最优。
- 对每个策略，原 affine 期望净值 \(J_i(\theta)\) 和每项固定外部质量期望 \(Q_{mi}(\theta)\) 均有限且 \(C^1\)。随机耗时、开始费用、拒绝、未知费用和真实停止按照各自实际联合核计入 \(J_i\)，不以平均时钟或只保留成功路径替代。
- 固定有限事件上的零概率标签若仍有已定义的可微延拓，可用直接概率导数；本节不额外假定任意零支持采样器都有正确 score 梯度。

在真实任务开始、尚未看到未来隐藏结果时，按 \(w\in\Delta_n\) 抽取一个策略索引，随后执行该完整策略。抽样必须与未来未公开的质量、费用独立，并保留实际选中策略的身份。不能事后从若干已完成输出中按隐藏分数挑选，把这种选择冒称事前混合。每个策略本身可以按后来真实公开的反馈自适应。

全局任务分布上的混合值和质量由全期望公式给出：
\[
J(w,\theta)=\sum_iw_iJ_i(\theta),\qquad
Q_m(w,\theta)=\sum_iw_iQ_{mi}(\theta).
\]
策略表若包含全部确定性公开历史策略，预先抽取完整随机计划可以表示相应有限行为随机策略；若仅列一个候选池，本节的最优性只相对于该池。逐任务条件化选择也必须写入策略技术或显式扩充状态，不能悄悄改变混合律。

固定外部阈值 \(\tau\in\mathbb R^m\)，定义
\[
F(\theta)=\max_{w\ge0,\ {\bf1}^{\mathsf T}w=1,\ Q(\theta)w\ge\tau}
            J(\theta)^{\mathsf T}w. \tag{Q1}
\]
这里 \(J\) 是 \(n\) 维列向量，\(Q\) 是 \(m\times n\) 矩阵。质量阈值不是待训练参数。可行域非空时，它是单纯形中的闭集，最优值可达到。

Q1 约束的是预先声明任务分布上的**期望质量**。它不保证每个输出都过门、每位参与者都有改善或真实人群泛化。逐输出成功事件、机会约束和硬任务完成需要另外定义。若本次只用有限开发数据计算 \(Q\)，结论也只属于那个固定分布，不会变成未知总体保证。

## 3. 对偶符号与可核验上界

对最大化问题及下界约束 \(Qw-\tau\ge0\)，取 \(\lambda\ge0\)：
\[
L(w,\lambda;\theta)
  =J(\theta)^{\mathsf T}w+\lambda^{\mathsf T}(Q(\theta)w-\tau). \tag{Q2}
\]
任何可行 \(w\) 都满足 \(L\ge J^{\mathsf T}w\)。因此每个 \(\lambda\ge0\) 给出上界
\[
F(\theta)\le
\max_i\left[J_i(\theta)+\sum_m\lambda_mQ_{mi}(\theta)\right]
 -\lambda^{\mathsf T}\tau. \tag{Q3}
\]
上界要对 \(\lambda\) **最小化**，不是最大化。等价对偶写成
\[
\min_{\nu\in\mathbb R,\lambda\ge0}
 \{\nu-\lambda^{\mathsf T}\tau:
 \nu\ge J_i+\lambda^{\mathsf T}Q_{\cdot i}\quad\forall i\}. \tag{Q4}
\]
以下通过一个实际基证书同时证明原始最优、对偶最优和局部微分；不要求读者先假设任意情形下都可选一个光滑最优解。

## 4. 稳定基下的完整外层导数

增加非负质量余量 \(s=Qw-\tau\)，令
\[
z=(w,s),\quad
\mathsf A(\theta)=
\begin{pmatrix}{\bf1}^{\mathsf T}&0\\Q(\theta)&-I_m\end{pmatrix},
\quad b=\binom1\tau,\quad c(\theta)=\binom{J(\theta)}0.
\]
Q1 成为 \(\max c^{\mathsf T}z\)，满足 \(\mathsf A z=b,\ z\ge0\)。

**命题 Q1（充分的局部正则条件）。** 在 \(\theta_0\) 有一个包含 \(m+1\) 个列的固定基 \(B\)，满足：

1. \(\mathsf A_B(\theta_0)\) 可逆；
2. \(z_B=\mathsf A_B^{-1}b\) 每个分量严格正，\(z_N=0\)；
3. 令 \(y=\mathsf A_B^{-\mathsf T}c_B\)，全部非基约化成本
   \(r_j=c_j-\mathsf A_j^{\mathsf T}y<0\)。

再将邻域限制在 §2 的真实核、信息与硬菜单合同共同成立的开域内。则有一个更小邻域，其中该基保持唯一原始最优解、对偶证书，\(F\) 为 \(C^1\)。写 \(y=(\nu,-\lambda)\)，有 \(\lambda\ge0\)，且
\[
D F(\theta)[d]
 =\sum_iw_i^*(\theta)\,D J_i(\theta)[d]
 +\sum_m\lambda_m^*(\theta)\sum_iw_i^*(\theta)\,D Q_{mi}(\theta)[d]. \tag{Q5}
\]
这是一组充分条件，不是所有可微点的必要条件。仅有可行性、零对偶 gap 或唯一最优 \(w\) 不能替代这组局部条件。

**证明。** 可逆性、严格正基变量、严格负非基约化成本是有限个连续条件，因此在足够小的邻域内保持。逆矩阵为 \(C^1\)，故 \(z_B,y\) 为 \(C^1\)。任意可行 \(z\) 满足
\[
c^{\mathsf T}z
 =y^{\mathsf T}\mathsf A z+r^{\mathsf T}z
 =y^{\mathsf T}b+\sum_{j\in N}r_jz_j
 \le y^{\mathsf T}b.
\]
候选基解达到等号；严格负约化成本使任何最优解都必须 \(z_N=0\)，再由 \(\mathsf A_B\) 可逆得唯一基解。又有 \(\mathsf A^{\mathsf T}y\ge c\)；余量列为 \((0,-e_m)\)，故 \(-y_{m+1}\ge0\)，即 \(\lambda_m\ge0\)。其余列给出 Q4 的不等式，最优原始值等于对偶值 \(y^{\mathsf T}b=\nu-\lambda^{\mathsf T}\tau\)。基变量严格正也使任一最优对偶在基列上取等，因而此时该 \(y\) 唯一。

对基等式直接求导：
\[
D z_B[d]=-\mathsf A_B^{-1}(D\mathsf A_B[d])z_B,
\]
因为 \(b=(1,\tau)\) 固定。于是
\[
D F[d]=(D c_B[d])^{\mathsf T}z_B
       -y^{\mathsf T}(D\mathsf A_B[d])z_B.
\]
第一项为 \(\sum_iw_i^*DJ_i[d]\)；矩阵只有 \(Q\) 块变化，第二项为
\(\lambda^{*\mathsf T}(DQ[d])w^*\)，得到 Q5。证毕。

这也解释为何不能只固定当前最优组合求 \(J\) 的导数：最优组合为满足移动质量约束而变化，其一阶贡献由对偶项承载。阈值固定，所以没有 \(-\lambda^{\mathsf T}D\tau\)；降低阈值不是合法的训练技巧。若质量约束全部严格松弛，相应乘子为零，Q5 才退回普通的目标分支导数。

## 5. 对实际训练接口的含义

每个 \(D J_i\)、\(D Q_{mi}\) 仍由已有 F5/F6 对完整联合核求导。若
\(p_\theta(e\mid h,a)=P_\omega(e\mid h,a,E_\psi(h))\)，则两类值都需把概率导数传回 \(E_\psi\)；不能只对内部净收益传 encoder 梯度，而把质量约束的概率变化 detach。固定外部评分在固定事件标签上不能被参数自行改写，但输出分布变化仍会改变其期望。

在已证明的正则点，一个可执行步骤为：

1. 在同一参数、数据和评分版本上计算策略 \(J_i,Q_{mi}\)，精确解 Q1，并保存实际最优 \(w^*,\lambda^*\)、可行余量和基证书。
2. 求参数导数时固定这次求得的 \(w^*,\lambda^*\)，反传
   \[
   \sum_iw_i^*\left[J_i(\theta)+\sum_m\lambda_m^*Q_{mi}(\theta)\right].
   \]
   若优化器使用最小化 loss，取其负号。这是当前点的正确 envelope 梯度，不是让优化器同时任意增大乘子或降低阈值。
3. 更新 generator / encoder 后重新计算质量、可行组合及对偶。旧 \(w^*\) 可能已不可行；旧证书或旧梯度不自动适用于新版本。一次有限 Adam 步也不由 Q5 自动得到增益保证。
4. 若最优基退化、近似 LP 尚未给出所需证书、质量估计尚未校准，必须保留该不确定性；不能把任意返回的乘子当作可微最优值的精确梯度。

若训练的是尚未达到内层最优的神经 actor，其当前策略梯度仍属于 F5/F6，而不自动等于 Q5。参数更新引起物理硬菜单变化、encoder 可区分历史变化或策略技术变化时，Q1 的索引与可行技术不再固定，也不在本命题内。外层 \(\theta\) 一般仍为非凸问题；内层 LP 的有限全局最优不能证明神经权重全局最优。乘子带来的梯度是固定约束问题的导数修正，不是把原 affine 目标换成 entropic CE。

## 6. 一个新的两策略精确例

这是人工有限核，不生成媒体，也不是费用 owner 的运行记录。一次决策后终止，\(\delta=0\)，完成费用和耗时在本例明确为零；固定硬费用预算为 1。

| 完整策略 | 外部终端质量 | 开始费用 | 原 affine 净值 |
|---|---|---:|---:|
| A | Bernoulli(\(\theta\)) 的 0 / 1 结果 | 0 | \(J_A=\theta\) |
| B | 确定为 1 | \(3/4\) | \(J_B=1/4\) |

两动作在 \(\theta\in(0,1)\) 始终合法。固定外部期望质量下界 \(\tau=3/4\)。以 \(w\) 的概率在任务开始选择 A，其余选择 B：
\[
Q(w,\theta)=w\theta+(1-w),\qquad
J(w,\theta)=w\theta+(1-w)/4. \tag{Q6}
\]
当 \(1/4<\theta<3/4\)，质量要求
\(w\le1/[4(1-\theta)]\)，而净值随 \(w\) 严格增加。因此
\[
w^*=\frac1{4(1-\theta)},\quad
F(\theta)=\frac3{16(1-\theta)},\quad
\lambda^*=\frac{\theta-1/4}{1-\theta}. \tag{Q7}
\]
取两个策略概率为基变量，基矩阵
\(\mathsf A_B=\left(\begin{smallmatrix}1&1\\\theta&1\end{smallmatrix}\right)\)
可逆，两个基变量严格正，唯一非基变量是质量余量，其约化成本为 \(-\lambda^*<0\)。所以 Q1 的局部条件实际成立。

在 \(\theta_0=1/2\)：
\[
w_A^*=w_B^*=\frac12,\quad F=\frac38,\quad \lambda^*=\frac12,
\]
\[
F'=\frac34
=\underbrace{\frac12}_{\text{固定当前组合的净值导数}}
+\underbrace{\frac12\cdot\frac12}_{\lambda^*\,\sum_iw_i^*Q_i'}.
\tag{Q8}
\]
漏掉约束项会把 \(3/4\) 写成 \(1/2\)，即使每个策略的净值梯度本身算得完全正确。冻结 \(w=1/2\) 后把 \(\theta\) 减少 \(\varepsilon>0\)，质量会成为 \(3/4-\varepsilon/2\)，已经不可行；它不是原最优值在两侧共同可用的固定分支。

### 唯一最优组合仍可不可微

在 \(\theta_c=3/4\)，唯一最优混合是 \(w_A=1\)。其左邻域仍由 Q7 给出，右邻域则是可行且最优的纯 A：
\[
F(\theta)=
\begin{cases}
3/[16(1-\theta)],&1/4<\theta<3/4,\\
\theta,&3/4\le\theta<1.
\end{cases}
\]
因此通常意义的左、右导数分别为 **3、1**。沿任意标量方向的单侧方向导数是
\[
D_+F(\theta_c;d)=
\begin{cases}d,&d\ge0,\\3d,&d<0.\end{cases}
\tag{Q9}
\]
没有普通双侧导数。对偶最优乘子恰为 \([0,2]\)：对这些乘子，
\(\nu=3(1+\lambda)/4\) 满足对偶不等式且值均为 \(3/4\)。
任意 \(\lambda\in[0,2]\) 返回的参数偏导 \(1+\lambda\) 不能被统称为同一个普通梯度；例如 \(\lambda=1\) 给出的 2 既不是左导数，也不是右导数。此时基退化，命题 Q1 的严格正基变量条件失败。唯一 primal 不足以恢复微分结论。

## 7. 冻结的一次算术核对与证据边界

[PLAN.json](affine_quality_constrained_20261220/PLAN.json) 固定本例、费用、阈值、参数点及差分间距 \(1/64\)；[check_quality_envelope.py](affine_quality_constrained_20261220/check_quality_envelope.py) 只使用标准库 Fraction。**已在独立静态审阅及源码发布后实际执行一次，exit 0、PASS，无重试。** `RESULT.json`、原始 stdout/stderr 与 EXIT 已保留；四份运行输入前后匹配固定提交 f51fff008。

检查器采用两条有限路径：独立枚举一维可行区间的端点取得 primal 最优；另用 \(2\times2\) 基方程及其导数求原始 / 对偶证书与 Q5。它只检查本节新增例子，不重跑既有生成模型、数据评分、预算责任例、F5/F6 或原生测试。

实际核对内容是：正则区间的三点基证书与零对偶 gap；中心的 \(3/4=1/2+1/4\) 导数；冻结混合向左更新导致质量违反；转折点的唯一最优混合和三个明确对偶证书；相邻精确值和有理数割线恒等式。有限割线不冒称导数数值近似的严格误差证明，左右极限 3 / 1 来自上面的解析公式。

这项有限检查不提供真实模型的质量校准、神经 Hessian 界、真实账单上限或总体泛化结论；也不说明当前 trigram 或 Qwen 实验已经执行了内层约束组合求解。它补的是一个实际外层训练会遗漏的数学项及其可执行有限证书。

## 参考依据

Milgrom, P. 与 Segal, I. (2002), “Envelope Theorems for Arbitrary Choice Sets”, *Econometrica* 70(2), 583–601，§3.5、Corollary 5：[作者保存的正式 PDF](https://web.stanford.edu/~isegal/envelope.pdf)。其中参数约束问题采用 max、\(g\ge0\)、非负乘子和 \(f+\lambda g\) 的符号。本文没有直接套用该文全部一般方向导数条件；命题 Q1 使用上文可逐项核验的更具体稳定基条件，并给出独立证明。
