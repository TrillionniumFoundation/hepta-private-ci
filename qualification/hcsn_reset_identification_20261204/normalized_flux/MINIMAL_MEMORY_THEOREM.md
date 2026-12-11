# 为什么三个连续读出不是完整的神经元记忆

本节为已经定义的正性保持有限网格 recurrence 给出解析结论，不使用数值秩阈值、训练实验或新的数据。结论涉及所有允许完整初始分布的精确实现；它不排除特定输入分布、受限初态或误差容许下的小状态近似。

## 1. 固定输入下的线性状态系统

固定单元输入 u、步长 dt>0、n>=2 个 active 状态和 L>=1 个 refractory 队列位置。记 active 概率列向量为 p，队列概率为 q=(q0,...,q[L-1])。原 killed birth-death generator 为 Q，其内部上下跳转率都严格正，首节点的 killing rate d0>0，最上节点反射。reset 向量 kappa>=0 且其元素之和为 1。

令 R=(Id-dt Q^T)^(-1)。研究中的完整一步更新为

\[
p^+=Rp+\kappa q_0,\qquad
q^+=(q_1,\ldots,q_{L-1},\ dt\,d_0 e_1^T Rp).
\]

设 P 为这个 (n+L) 维线性映射。其单个 refractory 质量读出为

\[
z=C_z(p,q)=\sum_{j=0}^{L-1}q_j.
\]

这与当前 finite-step 算法完全一致，未把 end-of-step reset 改成另一种连续重置规则。

## 2. P 是不可约、非周期的随机矩阵

由于 Q 的 active birth-death 链不可约，R 的每个元素都严格正。可直接用

\[
R=\int_0^\infty e^{-s}e^{dt\,sQ^T}\,ds
\]

看出：被杀链在任意正时间从任一 active 节点到另一 active 节点都有正概率。

原 generator 满足 1^T Q^T=-d0 e1^T，因而

\[
\mathbf1^T R+dt\,d_0 e_1^T R=\mathbf1^T.
\]

加上 reset 的单位质量与队列移位，P 每列和为 1。任何 active 节点都能一步到达所有 active 节点及队列末端；队列逐步移到 q0 再进入至少一个 reset 节点。所以 P 的有向图强连通。active 节点还具有正的自环，故 P 非周期。

有限维 Perron-Frobenius 结论于是给出：1 是唯一位于单位圆上的特征值，其余特征值模小于 1。这一步只使用正率和 reset 合同，不要求 reward 特征一般位置或任何 fitted eigenvalue gap。

## 3. 仅观察完整 z 时间序列，就能区分所有完整初态

**命题。** (C_z,P) 是完全可观测的 n+L 维线性系统。

证明只需排除复数域中非零特征向量 v=(p,q) 满足 Pv=lambda v 且 C_z v=0；这是有限维 PBH 可观测性判据，不要求 P 可对角化。

队列方程给出 q_j=lambda^j q0，所以

\[
0=C_zv=q_0\sum_{j=0}^{L-1}\lambda^j.
\]

多项式 1+lambda+...+lambda^(L-1) 的零点都是非 1 的 L 次单位根。它们不可能是 P 的特征值；lambda=1 时该多项式为 L。因此 q0=0，进而所有 q_j=0。

active 方程化为 Rp=lambda p。若 lambda=0，则 R 可逆，已经得到 p=0。否则队列最后一项的方程给

\[
0=dt\,d_0e_1^TRp=dt\,d_0\lambda p_1,
\]

所以 p1=0。将 Rp=lambda p 改写成

\[
Q^Tp=\frac{1-1/\lambda}{dt}\,p.
\]

Q^T 第一行及从第二节点向第一节点的严格正率推出 p2=0；逐行递推又推出 p3=...=pn=0。与非零特征向量矛盾，命题得证。

因此矩阵由 C_z、C_zP、...、C_zP^(n+L-1) 逐行组成时，列秩为 n+L。无须通过一次浮点 SVD 来判断一个极小 singular value 是否为零。

## 4. 对当前三通道神经元的含义

当前读出 m=(z,A,B) 是完整概率状态的三个线性泛函。概率状态还有总质量为 1 的约束。当 n=104、L=5 时，状态维数为 109，simplex 内部的自由维数为 108。

将质量行与三个读出行堆叠，秩最多为 4，所以存在至少 105 维的扰动空间 delta，满足总质量扰动为零且当前三个读出不变。取一个严格正的概率状态 p_star，并取足够小的非零 epsilon，就能使 p_star+epsilon*delta 与 p_star-epsilon*delta 都是合法概率状态。

它们当前三个连续通道完全相同。上面的可观测性命题却保证：在相同固定输入下，必有 k=1,...,108 中某个未来时点，其 z 不同。因而不能只把当前三元组 m 当作这个完整 finite-law 模型的精确 Markov 状态。把两个初态的当前 boundary 也设为同一个值，并不能弥补这个信息缺失。

这个结论不反对层间仅传递少量连续通道：每个单元可以保留自己的完整内部状态，向外只输出 m 或 boundary。它限制的是用这几个即时输出完全替换内部 probability/age memory，同时还要求对所有完整初态精确等价。

它也不说明一条随机神经元样本路径需要 108 个变量。单路径仍可只保存 active 位置或 refractory age，加上随机驱动和离散模式；这里讨论的是把全分布的确定性期望流精确作为网络状态的合同。用采样近似期望会引入另一类误差和梯度估计问题。

更一般地，若某个连续状态编码要对 simplex 内部的全部完整初态精确产生相同未来输出，那么它必须是单射，否则两初态被编码成同一状态，却按命题应产生不同未来 z。连续单射不能把一个 108 维开集编码进更低维欧氏状态空间。因此在这个全初态、精确、连续编码合同下，108 个实自由度是状态维数的下界。允许不连续编码、限制可达初态族或允许近似，会改变这个论证的适用范围。

这里的拓扑步骤可直接用 invariance of domain：若编码维度 d<108，把编码补零嵌入 R^108，就得到 108 维开集到 R^108 的连续单射。该定理要求其像为开集，但像包含在低维线性子空间中，不可能是开集。

## 5. 研究路线如何受这个结果约束

正核 257 项到较少项的压缩针对 stationary 输入到均值输出的计算；它没有压缩这里的 active/age 动态状态。它可以减小一个基本非线性算子的计算成本，但不是证明动态神经元已经只需三个数存储。

可以继续研究有误差界的 reduced-order density、有限 phase-type 近似、受限初态流形、只保留任务所需未来泛函，或直接定义一个低维神经元近似模型。这些路线需要各自的 approximation/任务证据。这里的精确下界也不意味着实际任务一定需要 108 维记忆，因为任务可能只访问完整状态空间的一小部分。

所有这些结论针对当前有限网格与 end-of-step refractory recurrence，未声称给连续扩散/任意 hard-age PDE 一个有限维最小实现，也未证明一种新模型比 LIF、SSM、RNN 或 Transformer 更差。它明确了从两种价格特征走向可训练动态网络时，必须单独处理的记忆问题。

标准背景工具的教学来源：Stephen Boyd, Stanford EE363 lecture notes 的 PBH observability test（https://stanford.edu/class/ee363/lectures/allslides）；David Nadler, Berkeley Math 215A Lecture 21 的 Invariance of Domain（https://math.berkeley.edu/~nadler/215a.lecture21.pdf）。当前 birth-death/queue 系统的逐步应用和适用范围在上文单独证明，不宣称 PBH 或维数定理是本研究新结果。
