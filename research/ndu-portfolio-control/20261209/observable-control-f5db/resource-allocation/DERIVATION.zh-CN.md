# 输出过程的资源配置：从 harmonic NDU 到可执行的局部分配算子

## 1. 这个增量解决什么

已有仓内 `DESIGN_AND_AUDIT_B388.zh-CN.md` 已正确区分操作时间的
`sqrt(a_m)` 噪声缩放与资产持仓的 `a_m` 缩放；
`event-time-reset-b388/PROOF_AND_INTERFACE.zh-CN.md` 第6节已有固定策略的
连续 harmonic 逆值方程。这些不记为本轮新推导。

这里补充两项实现结论：为什么最简单的独立计算时钟模型通常产生集中调度；
以及在明确的严格凸并发费用下，怎样精确求解一个局部最优的多模态资源配置。
该局部问题的唯一最优解不等于未知生成器参数、continuation 或全局输出律的最优解。

## 2. 与现有递归的相容关系

仅在明确定义的扩散近似、光滑正值函数和合法控制下，取
`i_h=r(s,a)h+o(h)`、`beta_h=1-delta(s,a)h+o(h)`。
设 `W=1/V`，原单步算子是

\[
g_h(\mathbb E W_{t+h})=
\frac{\mathbb E W_{t+h}}{i_h\mathbb E W_{t+h}+\beta_h}.
\]

由条件生成元展开
`E W(t+h,S_{t+h})=W+h(W_t+L^a W)+o(h)`，分母展开给

\[
W_t+\inf_a\{\mathcal L^aW+\delta^a W-r^a W^2\}=0.
\tag{1}
\]

这个展开需要余项对允许动作一致，`W` 保持正有界区间；
它是局部一致性推导，没有证明现有 interval-end reset 核收敛到此扩散。

用 `D^a=sigma^a(sigma^a)^T`，对倒数作链式求导，将式(1)乘以 `-V^2`，
极小变为极大，得到

\[
V_t+\sup_a\left\{
b^a\cdot\nabla V+\tfrac12D^a:D^2V+r^a-\delta^a V
-\frac{(\nabla V)^TD^a\nabla V}{V}\right\}=0.
\tag{2}
\]

因此光滑表示中的递归效用 driver 为
`f=r-delta*V-||Z||^2/V`、`Z=(sigma^a)^T grad V`。
风险项在倒数变换后已出现，不能再另外凭空加一个金融方差惩罚。
预算作为状态 `B` 且 `dB=-c(a)dt` 时，式(2)另含 `-c(a)V_B`。
STOP 使用真实交付核的 harmonic 值；首达重置使用原真实边界算子。
一般跳跃或 non-Markov 信息结构不能直接套用这个纯扩散式。

## 3. 为什么简单模型不自动给出分散配置

在明确的共同物理时钟模型中，令不同模块的 Brownian 创新相互独立，

\[
b^a=\sum_m a_m b_m,\qquad D^a=\sum_m a_mD_m,\qquad
a_m\ge0,\quad \sum_m a_m\le A.
\]

若即时收益率、折现率及资源消耗对 `a` 也都是仿射的，固定状态与真实
`V,grad V,D²V,V_B` 后，Hamiltonian 恰为

\[
H(a)=H_0+\sum_m a_m h_m,\quad
h_m=b_m\cdot\nabla V+\tfrac12D_m:D^2V
-\frac{(\nabla V)^TD_m\nabla V}{V}
+r_m-\delta_m V-c_m V_B.
\tag{3}
\]

于是只要最大 `h_m` 为正，把全部容量给一个最大指标模块便达到局部最大；
最大值非正时允许零分配。并列时可以混合，但没有严格分散化优势。
这是单纯形上的线性规划结论。`V` 可以含复杂的跨模态语义耦合，
所以最优模块会随状态和时间改变；集中调度不表示最终只交付一种模态。
完整问题仍需完成任务、遵守 deadline 和真实停止/交付条件。

若错误地按资产暴露给方差乘 `a_m²`，则会人为制造严格凹目标。
精确反例取两个漂移 `6/5,1`，单位方差，方差系数 `1/2`，容量1。
正确时间分配的分数为 `7/10,1/2`，最优 `(1,0)`；
错误的资产式问题给 `(3/5,2/5)`，在真实时间目标上损失 `2/25`。
这个反例说明建模差异，不是对任何实际 Hepta 工作负载的测量。

## 4. 有严格凸并发代价时的解析分配

若目标中实际包含可解释的并发/资源费用
`sum eta_m*a_m²/2`，且每个 `eta_m>0`，局部问题为

\[
\max_{a\ge0,\ \sum a\le A}
\sum_m\{h_ma_m-\tfrac12\eta_ma_m^2\}.
\tag{4}
\]

费用必须来自预先定义的目标或实测资源模型；
不能为得到漂亮的分散配置而把它冒充已观察的系统特性。
这里的 `eta` 是 Hamiltonian 中的有效系数。例如，若物理资源消耗为
`c(a)=sum c_m*a_m+sum gamma_m*a_m^2/2`，仅通过预算状态计价，
则对应 `eta_m=V_B*gamma_m`，不能直接把物理 `gamma_m` 当成效用单位的 `eta_m`。
若 `V_B=0`，这一来源的费用不产生严格凹性；必须回到实际目标判断，不能强设正系数。
对 `A>=0`，KKT 条件给唯一的最优分配向量

\[
a_m^*=\frac{(h_m-\lambda)_+}{\eta_m},\quad
\lambda\ge0,\quad
\lambda(A-\sum_m a_m^*)=0.
\tag{5}
\]

先检查 `lambda=0` 的配置是否在容量内；若超出，排序分数并逐个扩大正活跃集合。
`A=0` 时分配唯一为零，但容量乘子一般不唯一；可取 `lambda=max(0,max_m h_m)`。
对活跃集合 `I`，

\[
\lambda=
\frac{\sum_{m\in I}h_m/\eta_m-A}
{\sum_{m\in I}1/\eta_m}.
\tag{6}
\]

找到满足所有活跃分数不小于 `lambda`、其余分数不大于 `lambda` 的集合即可。
`allocator.py` 用精确有理数实现排序解，包含零容量、非正分数和边界并列。
接口只解决一个总容量约束；多种资源的独立硬约束、离散批量、启动费和最小块大小
需要相应的合法调度问题，不能在返回连续 rates 后悄悄忽略。

**最优性证明。** 对任意可行 `a`，严格凹二次型满足

\[
F(a)-F(a^*)=\nabla F(a^*)\cdot(a-a^*)
-\tfrac12\sum_m\eta_m(a_m-a_m^*)^2.
\]

由式(5)与容量互补性，第一项不大于零，故 `a*` 为唯一全局最大。
这里“全局”只指固定 `h,eta,A` 的这个有限维局部子问题。

**分数误差。** 若 `|h_m-hat h_m|<=epsilon`，两者使用同一 `eta,A`，
则近似解 `hat a` 在真实局部目标下满足

\[
0\le F_h(a^*)-F_h(\hat a)\le2A\epsilon.
\tag{7}
\]

证明是在真实与近似目标中插入两个最优解，各产生至多 `A*epsilon` 的误差。
严格凹性还给
`sum eta_m*(a_m*-hat a_m)^2/2 <= F_h(a*)-F_h(hat a)`。
这不提供真实 continuation 误差、生成模型误差或未知任务上的统计保证；
这些必须由单独的学习/评估证据给出。

## 5. 在 Hepta 中的接线

现有有限动作 owner 应继续使用实际离散转移和预算支持。
只有当并行后端确实暴露可分配的操作速率、其转移模型及计费时，
才把式(5)作为 `NDU continuation -> local resource scores -> legal rates` 的求解器。
encoder、Neuron、decoder 和全局联合风险仍共同决定 continuation；
这里不替代任何一个模块。

式(1)–(3)首先对应固定局部目标的控制问题。全局 joint MMD 的学生自相似项依赖
整个输出 law，不能作为一个未经证明的单路径固定终值直接塞入这些局部方程。
若加入此约束，必须先给出相应 law/preference 状态或其他等价的全局 formulation；
此时新增的状态导数和约束项也会改变 `h_m`。固定 kernel mean 的局部线性化与外层
一致性本身不保证原非凸约束问题的全局最优。

本增量不读取私有权重，也不执行神经计算。`check_allocation.py` 独立核验
KKT 条件、分数扰动损失界与错误噪声缩放反例；精确检查不冒充模型训练收益。
复算：`python -B check_allocation.py NEW_RESULT.json`，拒绝覆盖已存在结果。

理论背景见 [Merton (1971), Journal of Economic Theory](https://www.sfu.ca/~kkasa/Merton_71.pdf)
及 [Duffie–Epstein (1992), Econometrica](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。
本文式(3)–(7)在声明的资源模型内独立推导；未把文献解释为已经验证 Hepta 资源模型。
