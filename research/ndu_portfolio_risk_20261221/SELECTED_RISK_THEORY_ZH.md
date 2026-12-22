# 真正 selected-subgraph 的条件 OCE：梯度、耦合与有限样本边界

日期：2026-12-21。状态：理论与实现合同；本文不报告新训练、测试通过、运行时节省或 GitHub 发布。

## 1. 固定依据与适用目标

本次通过 GitHub 连接器读取同一固定版本 `0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75`：

- [GRADIENT_AND_ALLOCATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75/research/ndu_portfolio_risk_20261221/GRADIENT_AND_ALLOCATION_ZH.md)。本文延续其条件 CE/OCE、输入间梯度重加权、分层 baseline 限制和普通梯度步边界。
- [recursive_critic_real_integration_20261221/IMPLEMENTATION_CHECKLIST_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75/research/ndu_completion_20261219/recursive_critic_real_integration_20261221/IMPLEMENTATION_CHECKLIST_ZH.md)。该目录在此 ref 的清单只有这个文件，状态为 SOURCE ONLY；不能据此宣称真实模型已经完成递归 critic 接入。

该接线清单要求保留 live encoder、概率、状态与成本链，区分值残差和梯度残差，并要求更新邻域的覆盖、曲率及实际成本来源。本文只处理**固定风险参数的条件 entropic CE 及其 root OCE 下界**，不是一般 NDU driver、隐式递归效用或任意非线性 critic 的求解定理。

特别地，下面的 critic 是每个输入的根标量，不把随机估计的节点值、伴随或比率递归代入任意非线性算子。一般递归接线仍需原清单的值/梯度残差和敏感性条件；不能因为 root OCE 有无偏估计器就删除这些要求。

## 2. 有限轨迹 law 与全部参数链

固定与参数无关的输入分布 \(\mu\)，以及模型参数 \(\theta\)，其中包含共享 encoder、生成器和控制器；独立 critic 参数为 \(\psi\)。在一个开参数域 \(U\) 内，对每个输入 \(x\) 假设：

1. 最大生成步数有限，合法终止轨迹的离散索引集合 \(\mathcal T_x\) 固定。STOP、模态选择、token 及其他实际随机选择全部属于轨迹；确定性单选节点可视为概率 1。
2. 对每个合法前缀，所有非结构零分支概率严格为正，归一化为 1；这些概率及固定索引下的状态、输出与奖励在 \(U\) 内可微。
3. 概率、奖励和成本使用同一个模型快照。没有未纳入 law 的采样、筛选、拒绝后重采样或随机输出节点；有限求和与求导可交换。涉及总体 \(\mu\) 时另假设相应导数可积。

令 \(h_0=E_\theta(x)\)，并沿固定动作索引更新 \(h_{t+1}=F_{\theta,t}(h_t,a_t,x)\)。以 \(H_t\) 表示动作前缀、live 状态、预算和必要 cache；定义
\[
p_\theta(\tau\mid x)=\prod_{t<N(\tau)}q_{\theta,t}(a_t\mid H_t),\qquad
\ell_\theta(\tau,x)=\sum_{t<N(\tau)}\log q_{\theta,t}(a_t\mid H_t).
\]
固定轨迹求导时，动作索引固定，\(h_t\) 不固定。特别是 \(D_\theta\ell\) 包含前面状态/encoder 对后面 logits 的影响，不只是最后一层 actor 参数导数。

净奖励定义为同一联合输出和同一已支付成本的函数，例如
\[
R_\theta(x,\tau)=G_\theta(x,Y_\theta(\tau),h_{N(\tau)})
-\lambda\left[C_{0,\theta}(x)+\sum_{t<N(\tau)}\kappa_{\theta,t}(h_t,a_t,h_{t+1})+C_{\rm emit,\theta}(h_{N(\tau)})\right].
\]
因此 \(D_\theta R\) 必须保留联合质量、连续输出、encoder、状态及参数依赖费用的直接链。即使 \(\kappa\) 没有显式参数，它也可能通过 \(h_t\) 依赖 \(\theta\)。若成本只是固定动作的离散查表，固定路径的直接成本导数为零，但动作分布的成本导数仍由 score 项承担。随机成本与其后继状态应一起进入轨迹 law，不能先取平均再移出非线性效用。

共享 prefix 的部署费用按合同只支付一次。训练为了估计一次请求而执行的多个 Monte Carlo continuation、完整树核验以及 critic 审核开销，另入训练成本账；不能把它们悄悄混成一次部署轨迹的 \(R\)。若合同改为对实际执行的全部候选收费，则必须相应改变 \(R\)，不能继续声称与单路径目标相同。

## 3. 总体 OCE 的模型与 critic 导数

以下固定 \(x\) 和 \(\gamma>0\)，记
\[
Z_x=\mathbb E_{p_\theta}e^{-\gamma R_\theta},\quad
V_x=-\frac{\log Z_x}{\gamma},\quad
w(\tau)=e^{-\gamma(R_\theta(\tau)-c_x)},\quad
M_x=\mathbb E w=e^{\gamma(c_x-V_x)},
\]
\[
L_x(\theta,c_x)=c_x+\frac{1-M_x}{\gamma}.
\]
这里 \(c_x\) 在模型偏导中作为独立数值槽固定。由固定支持及归一化，
\[
\mathbb E_{p_\theta}D_\theta\ell
=\sum_{\tau\in\mathcal T_x}D_\theta p_\theta(\tau\mid x)=0.
\]
对有限和逐项求导得到
\[
\partial_\theta L_x\big|_{c_x}
=\mathbb E\left[wD_\theta R-\frac{w}{\gamma}D_\theta\ell\right]
=\mathbb E\left[wD_\theta R+\frac{1-w}{\gamma}D_\theta\ell\right]. \tag{1}
\]
另一方面，
\[
\partial_{c_x}L_x=1-M_x,\qquad
\partial_{c_x}^2L_x=-\gamma M_x<0. \tag{2}
\]
唯一标量最大点为 \(c_x=V_x\)。若 \(c_x=c_\psi(x)\)、\(p,R\) 不依赖 \(\psi\)，则
\[
\nabla_\psi L_x=(1-M_x)\nabla_\psi c_\psi(x).
\]
\(\partial_{c_x}L_x\) 的单轨迹无偏估计正是 \(1-w\)，不是 \(w-1\)；用最小化优化器时应最小化相应负目标。

令 \(\widetilde p(\tau)=p(\tau)e^{-\gamma R(\tau)}/Z_x\)。直接求导 \(V_x\) 可得
\[
g_x:=\nabla_\theta V_x
=\mathbb E_{\widetilde p}\left[D_\theta R-\frac1\gamma D_\theta\ell\right],\qquad
\partial_\theta L_x\big|_{c_x}=M_xg_x. \tag{3}
\]
这是同一输入内的正倍率，不是输入平均后的方向等价。\(\gamma\to0\) 时模型估计器趋于 \(D_\theta R+(R-c_x-b)D_\theta\ell\)，恢复期望奖励梯度；\(\gamma=0\) 应单独实现，critic 在该极限不再由严格凹的标量 OCE 唯一确定。

## 4. 真正逐步采样的随机 surrogate

条件于更新前历史 \(\mathcal F\)、输入 \(x\)、\(\theta\) 和 critic 快照，每步执行以下语义：

1. 仅在已访问前缀上计算合法 logits 和其归一化概率 \(q\)。采样使用 \(\operatorname{sg}(q)\)，其中 \(\operatorname{sg}\) 表示停止梯度。
2. 将抽到的整数动作当作固定索引，在原来的 live `log_softmax` 输出中取对应项，累加 \(\ell\)。不能 detach 被选中的 log-probability。
3. 只执行该动作需要的后继计算，并保留选中状态和输出到 \(R\)、后续 logits 的直接链；合法停止后不执行后继生成分支。

这里 detach 采样概率只是把离散抽样交给 likelihood-ratio 项处理，并不改变抽样 law；不是 straight-through 或 Gumbel 松弛。若还随机抽 token、模态、终止等，每项对应的 log-probability 均须累计，不能只保存路由器的 score。

设 \(K\) 条条件 iid 轨迹，定义 \(A_i=(1-w_i)/\gamma\)。用于**上升**的模型 surrogate 为
\[
S_\theta=\frac1K\sum_{i=1}^K
\left[\operatorname{sg}(w_i)R_i+
\operatorname{sg}(A_i-b_i)\ell_i\right]. \tag{4}
\]
若 \(\mathbb E[b_iD_\theta\ell_i\mid\mathcal F,x]=0\)，则
\[
\mathbb E[\nabla_\theta S_\theta\mid\mathcal F,x]
=\partial_\theta L_x\big|_{c_x}. \tag{5}
\]
证明：自动微分仅给出 \(w_iD_\theta R_i+(A_i-b_i)D_\theta\ell_i\)；对每项取期望并使用式 (1) 即得。采样器不需要可微，但 \(R_i\) 的直接梯度不可删除。对 \(w_i\) 或 \(A_i\) 再求导会添加未出现在式 (1) 的项。

critic 可用同一更新前样本构造
\[
S_\psi=\frac1K\sum_i\operatorname{sg}(1-w_i)c_\psi(x). \tag{6}
\]
其梯度条件无偏。也可直接最大化 \(K^{-1}\sum_i[c_\psi+(1-e^{-\gamma(\operatorname{sg}(R_i)-c_\psi)})/\gamma]\)，前提是模型链和采样 law 不参与该 critic 反传。

式 (4)、(6) 是**一阶梯度 surrogate**，其数值不是 OCE 值，也不是 CE；不可用它们的标量大小报告风险效用或对其机械地二次求导声称得到真实 Hessian。报告 OCE 值应另算 \(\widehat L_x=c_x+(1-K^{-1}\sum_iw_i)/\gamma\)。数值实现可以用等价的稳定 `expm1` 表达，不能静默截断指数权重后仍宣称式 (5) 无偏。

同批数据可同时产生模型和 critic 的更新前梯度；应在任一 optimizer 改参数前完成两个梯度的计算。若先用这批轨迹更新 critic，再把更新后的 critic 填回同批模型 surrogate，则 critic 与被估计轨迹相关，式 (5) 的条件独立前提不再成立。可改用新鲜独立轨迹或严格排除当前评估样本的 cross-fitting，并明确其新的条件目标。

## 5. iid leave-one-out baseline 的独立性

当 \(K\ge2\)，取
\[
b_i=\frac1{K-1}\sum_{j\ne i}A_j.
\]
条件于 \(\mathcal F,x\) 和更新前 critic，各轨迹独立，故 \(b_i\) 与第 \(i\) 条轨迹独立：
\[
\mathbb E[b_iD_\theta\ell_i\mid\mathcal F,x]
=\mathbb E[b_i\mid\mathcal F,x]\,
\mathbb E[D_\theta\ell_i\mid\mathcal F,x]=0.
\]
\(b_i\) 即使通过其他样本数值依赖模型参数，也必须在式 (4) 中停止梯度；独立性是概率条件，不是由 detach 创造的。\(K=1\) 取零或事先给定的输入 baseline，不能除以 \(K-1\)。

若误用包含自身的平均 \(b_i=K^{-1}\sum_jA_j\)，则
\[
\mathbb E[b_iD_\theta\ell_i]=K^{-1}\mathbb E[A_iD_\theta\ell_i],
\]
score 信号被缩为原来的 \(1-1/K\)，直接奖励导数没有同步缩放；这不是整体学习率改变。

依赖当前完整轨迹的 baseline 一般不能乘完整 \(\ell_i\)。动作前状态 baseline 可乘该步 score，因为 \(\mathbb E[D_\theta\log q(a_t\mid H_t)\mid H_t]=0\)；不能把同一个结论用于依赖未来状态的全轨迹 baseline。family 条件采样也不是这里的 iid law，通常 \(\mathbb E[D\log p\mid\mathcal F_f]=D\log P_f\ne0\)，不得直接移植 family-specific LOO。

同批 LOO 的各个梯度项彼此相关，虽仍无偏，不能在方差或浓度分析中把它们当成互相独立的 \(K\) 个向量。

## 6. 共享 encoder 时必须区分总导数与偏导数

若实际 critic 为 \(c_{\theta,\psi}(x)=C_\psi(E_\theta(x))\)，且模型更新允许经过这条链，则
\[
D_\theta L_x(\theta,c_{\theta,\psi})
=M_xg_x+(1-M_x)D_\theta c_{\theta,\psi}. \tag{7}
\]
式 (4) 只覆盖第一项；要获得总导数，还需 \(\operatorname{sg}(1-w)c_{\theta,\psi}\) 对模型的梯度。忽略第二项后只能称为固定 critic 槽的偏梯度，不能称原组合标量函数的完整梯度。

本轮独立更新合同应明确写为：

- critic 可以有自己的 encoder；或者输入 \(C_\psi(\operatorname{sg}(E_\theta(x)))\)。后者数值上借用当前 encoder 表示，但不允许 critic loss 更新模型 encoder。
- 模型 surrogate 使用更新前 \(c_x\) 的停止梯度值；critic surrogate 使用停止梯度的奖励与输入表示，仅更新 \(\psi\)。模型的生成、状态、奖励与 score 路径中的 encoder **不得**因此 detach。
- 数值 \(c_x\) 会随以后模型快照改变，但当前步只声称对扩展目标 \(L_x(\theta,c_x)\) 的模型偏导无偏；不声称它等于复合函数 \(L_x(\theta,C_\psi(E_\theta(x)))\) 的总导数。
- critic 输入只能使用预声明的输入/可用历史，不得读取该条轨迹的未来奖励、隐藏目标答案或最终输出而仍把 \(c_x\) 当作轨迹无关根标量。

这也解释了为何本文的值误差方向界不否定递归接线清单中“value 小但 gradient 大”的反例：本文刻意固定 critic 槽，消除了 \(D_\theta c\)；一般递归或共享 live critic 不具有这个消除。

## 7. 零概率、合法 mask 与时钟边界

### 7.1 支持与数值零

结构性 mask 可令非法分支严格为零，并将其从求和和抽样支持删除；不对其取 `log(0)`。固定合法支持内要求严格正概率。若一个名义合法动作的概率在整个 \(U\) 恒为零，也可明确定义为结构零后排除；若它会随参数穿越零、阈值或 top-k 边界，本文的固定支持证明不适用。

mask 可以依赖离散前缀。若它依赖连续状态、参数相关剩余预算、argmax 或硬阈值，必须证明在考察邻域及整条候选更新线段内支持不变，或者另行处理边界项与非光滑性。仅在当前点观察“mask 没变”不够。

浮点 softmax 下溢不是结构零证明；加 probability floor、修改温度或强行删分支会改变 law。应使用合法 logits 上的稳定归一化及足够精度，检查采样 law 和被记录 logp 一致；不能用事后 floor 掩盖不一致。有限合法支持本身也不自动给出良好的 score 范数或指数矩上界。

### 7.2 固定离散步不等于物理等待时间

对于预声明的固定步生成模型，\(p=\prod_tq_t\) 就是其 law，不应凭空加入物理强度或等待 score。STOP 是 categorical 决策则计其 logp；强制终止是概率 1 则 score 为零。

若另建物理时间跳跃过程，在固定观察时限 \(T\)、相同计时路径测度下，一个典型 likelihood 为
\[
\log p_\theta(\tau)=\log\mu_\theta(s_0)
+\sum_j\log\nu_\theta(e_j\mid s_{t_j-})
-\int_0^T\nu_\theta^{\rm tot}(s_t)\,dt. \tag{8}
\]
它包含事件率、所有无事件等待区间及末段删失，求导还须保留参数相关状态链。只记录归一化 mark 概率 \(q=\nu/\nu^{\rm tot}\) 会漏掉事件数量/时钟的导数；即使零次事件，等待项也可能有非零 score。若使用等待时间的重参数化、参数相关时限或随机停止边界，需要对应的路径测度和链式推导，不能不经证明混加或删除项。

式 (8) 只是边界说明，不把本文有限离散支持证明自动扩展到连续时间。state-dependent costs 同样不能补偿一个缺失的等待 likelihood。

## 8. 强耦合：fulltree gather 与真正 selected 执行

**命题。** 固定输入、参数邻域、critic 快照以及同一批合法路径索引 \(\tau_1,\ldots,\tau_K\)。若满足下列条件，则完整树后 gather 与只执行所选子图给出相同的 \(R_i,\ell_i,c_i\)，以及式 (4)、(6) 的模型/critic 一阶梯度。

1. 对每个已选前缀，两者使用相同初值、纯函数算子、参数、合法菜单和归一化；未选分支不会影响已选状态或其归一化。分支间 BatchNorm、跨样本排序或全树归一化等额外依赖必须排除或完整纳入相同计算。
2. 已选路径的状态、奖励及成本作为参数函数在邻域内一致，并保留相同 Jacobian；cache 复用不 detach，不原地破坏图，不遗漏共享参数的梯度累加。
3. 其他随机量关闭或按输入/路径/prefix 显式耦合；同一个顺序 RNG seed 不保证不同执行顺序下 dropout 或其他噪声相同。
4. 两者采用同一成本、合法终止、批次归约、critic detach、baseline 及样本配对合同。式 (4) 外的正则项如存在，也要相同。

**证明。** 初始 encoder 输出与 Jacobian 相同。沿每个固定前缀归纳，相同父状态与算子产生相同后继状态、合法 logits 和局部 Jacobian；因此各已选 logp、终端输出、每笔费用以及其链式导数相同。求和得到同一 \(R_i,\ell_i\) 及其导数。相同 critic 与其他样本使 \(w_i,A_i,b_i\) 数值相同；将这些值代入式 (4)、(6) 的 VJP 即得相同梯度。完整树上未选的 gather 项系数为零；共享 prefix 的所有选中贡献按链式法则累加，与复制或复用该纯函数子图一致。

这要求函数和导数的一致性，不是“某个参数点 reward 恰好相同”就足够。可用共同的逐前缀随机数构造祖先采样耦合；完整叶 categorical 与逐步抽样虽然可有同一边际 law，但使用相同全局 seed 不自动产生相同索引。资格比较宜显式重放索引，覆盖 STOP、各模态顺序、重复 prefix、单合法动作、零 baseline 和 iid LOO。

需要单独处理未访问参数：数学梯度为零，但 fulltree 可能产生零张量，selected 可能产生 `grad=None`。optimizer 是否跳过该参数、衰减动量、推进步数或应用 weight decay 可能不同。因此“补齐数学零后梯度相同”**不能直接推出 Adam 状态或后续训练轨迹相同**；若比较更新等价性，必须统一这些语义。

该命题也不比较两个执行器的耗时。selected 可能减少算子工作，却增加调度、动态索引、小 batch、同步或核启动开销；critic、合法 logits、质量评分和诊断也可能占主导。浮点 kernel/归约顺序还可能带来容差差异。必须另外测完整墙钟、峰值内存、训练吞吐与实际分支调用，且不能把 fulltree oracle 时间排除后宣布整体加速。

## 9. CE oracle 与两种可运行 partial OCE

精确 \(c_x=V_x(\theta)\) 在数学上依赖模型；验证式 (1) 时，应先以完整有限 law 得到数值，再把它作为 \(\operatorname{sg}(V_x(\theta))\) 送入 surrogate。由式 (3)，此时 \(M_x=1\)，期望偏梯度正好等于 \(g_x\)。

population envelope 中 \(\partial_cL=0\) 可消去最优 critic 的总导数，但有限批次的 \(1-\widehat M\) 通常不为零。若把 oracle 槽作为 live critic，另将式 (6) 的 critic 链接回模型以实现组合 OCE 的总导数，会多出随机项 \((1-\widehat M)D_\theta V_x\)；它在精确 oracle 和相应独立条件下可以均值为零，却不是本轮定义的 partial surrogate，增加依赖与开销。式 (4) 本身的系数 detach 已切断这条链；接口上仍应把用于强耦合资格的 oracle 槽明确标为停止梯度，防止混用总导数实现。

完整树 oracle 只能用于有限资格参照和预声明的离线诊断，**不能在每个 selected 训练步枚举全树求 oracleCE，再把训练称为真正稀疏执行**。当前主实现固定 learned critic，对比 dense 与 selected 的执行等价性；下面的 fixed scalar 是未执行的候选目标对照，不计入本轮训练数：

| 训练臂 | 当前步根标量 | 模型更新 | critic 更新 |
| --- | --- | --- | --- |
| learned critic | 更新前 \(C_\psi(\operatorname{sg}(E_\theta(x)))\) 或独立输入网络 | 式 (4)，对 critic 槽偏导 | 式 (6)，只更新 \(\psi\) |
| fixed scalar | 预声明、与输入及当前轨迹无关的 \(c_0\) | 同一式 (4) | 无 |

两者须匹配模型初始化、输入、抽样数、baseline 规则及模型更新预算，并分列 learned critic 的额外代价。训练目标梯度无偏不等于这两种方法对 \(J=\mathbb E_xV_x\) 同样正确，更不保证 learned critic 胜出。

事实上，对全输入共享固定 \(c_0\)，
\[
\mathbb E_xL_x=c_0+\frac{1-e^{\gamma c_0}\mathbb E_xZ_x}{\gamma}.
\]
它与 pooled CE \(-\gamma^{-1}\log\mathbb E_xZ_x\) 单调等价，不是条件 CE 平均 \(\mathbb E_x[-\gamma^{-1}\log Z_x]\)。即使学习一个全局标量而非输入条件 critic，也只能在该标量族内恢复 pooled CE；不能把二者的输入间风险偏好混为一谈。

## 10. bounded critic error 的向量方向保证

令 \(J=\mathbb E_xV_x\)、\(g=\nabla J\)，固定 critic 槽时 \(h=\mathbb E_x[M_xg_x]\)。假设当前参数点上，对 \(\mu\) 几乎处处的输入均有 \(|c_x-V_x|\le\varepsilon\)，并记 \(\overline G=\mathbb E_x\|g_x\|<\infty\)。由 \(|M_x-1|\le e^{\gamma\varepsilon}-1\)，
\[
\|h-g\|\le B_c:=(e^{\gamma\varepsilon}-1)\overline G,\qquad
\langle g,h\rangle\ge\|g\|(\|g\|-B_c). \tag{9}
\]
证明仅用三角不等式和 Cauchy–Schwarz；若 \(\|g_x\|\le G\)，可取 \(\overline G\le G\)。当 \(\|g\|>B_c\) 时，population 偏梯度是 \(J\) 的上升方向。输入梯度相互抵消时，\(\|g\|\) 可以远小于 \(\overline G\)，所以一个看似小的 critic 误差仍可能不足以保证方向。

若 critic live 共享 encoder，式 (7) 给出
\[
\|h_{\rm total}-g\|
\le(e^{\gamma\varepsilon}-1)
\mathbb E_x[\|g_x\|+\|D_\theta c_x\|].
\]
此时还需 critic 导数的可积上界；单独的值误差不能提供它。原梯度文档的两输入反例在 \(\gamma=5\) 时给出真实方向 \(0.05\) 而 OCE 偏方向 \(-0.4\)，与式 (9) 不矛盾，因为没有满足使下界为正的统一误差条件。

若一次随机估计满足 \(\|\widehat h-h\|\le\eta\)，则
\[
\langle g,\widehat h\rangle\ge\|g\|(\|g\|-B_c-\eta). \tag{10}
\]
若整条 \(\theta+\alpha\widehat h\) 线段位于支持不变域，且 \(\nabla J\) 在该线段具有有效的 Lipschitz 常数 \(L_J\)，则
\[
J(\theta+\alpha\widehat h)-J(\theta)
\ge\alpha\langle g,\widehat h\rangle-\frac{L_J\alpha^2}{2}\|\widehat h\|^2. \tag{11}
\]
当内积严格为正时，\(0<\alpha<2\langle g,\widehat h\rangle/(L_J\|\widehat h\|^2)\) 足够。它是普通向量步的充分条件，依赖未必可获得的真实梯度及全线段曲率；没有建立这些来源就不能把它当实测准入门。它不是 Adam、动量、梯度裁剪、长期收敛或全局最优的保证。

若需有限批次概率版本，可在冻结参数和 critic 下，取 \(N\) 个独立估计块的平均。设第 \(j\) 个坐标每块落在 \([-H_j,H_j]\)，维数为 \(d\)；逐坐标 Hoeffding 加 union bound 给出，以至少 \(1-\delta\) 概率
\[
\eta\le\sqrt{\frac{2\log(2d/\delta)}N\sum_{j=1}^dH_j^2}.
\]
坐标界必须来自 reward/score/权重/baseline 的有效界，不能用观测最大值替代。iid LOO 可放在每个独立块内部，但不能直接把块数 \(N\) 换成块内相关项总数 \(NK\)。此单步条件概率也不自动变成所有自适应训练步同时成立的保证。

## 11. 有限批次：无偏、系统误差与自归一化偏差

### 11.1 冻结 critic：OCE 值与梯度均无 Monte Carlo 偏差

固定更新前 \(\theta,c_x\)，令 \(\widehat L_x=c_x+(1-\overline w)/\gamma\)。则
\[
\mathbb E\widehat L_x=L_x,\qquad
V_x-L_x=\frac{e^{\gamma\Delta_x}-1-\gamma\Delta_x}{\gamma},\quad \Delta_x=c_x-V_x.
\]
由指数函数 Taylor 余项，\(|\Delta_x|\le\varepsilon\) 时
\[
0\le V_x-\mathbb E\widehat L_x\le\frac\gamma2e^{\gamma\varepsilon}\varepsilon^2. \tag{12}
\]
这是 critic 引起的 population 下界缺口，不会仅因增大批次而消失。式 (5) 对 OCE 偏梯度同样无 Monte Carlo 偏差；相对 CE 平均的向量偏差则由式 (9) 控制。

若 \(w\in[w_-,w_+]\)，条件 iid 的 Hoeffding 界为
\[
|\widehat L_x-L_x|\le\frac{w_+-w_-}{\gamma}\sqrt{\frac{\log(2/\delta)}{2K}}
\]
且成立概率至少 \(1-\delta\)。单个 \(\widehat L_x\) 仍可能高于 \(V_x\)；总体 OCE 下界不是每个有限样本值的下界。

### 11.2 同批拟合最优标量：经验 CE 的向上偏差

令 \(Z_i=e^{-\gamma R_i}\)，并假设 \(0<a\le Z_i\le b<\infty\)。例如已证明 \(R\in[r_-,r_+]\) 时，可取 \(a=e^{-\gamma r_+}\)、\(b=e^{-\gamma r_-}\)。对同一批样本优化无约束标量 critic，解为
\[
\widehat c=-\gamma^{-1}\log\overline Z,\qquad
\sup_c\widehat L_x(c)=\widehat V_x=-\gamma^{-1}\log\overline Z.
\]
Jensen 不等式及 \(-\log(z)/\gamma\) 在 \([a,b]\) 上的二阶导上界给出
\[
0\le\mathbb E\widehat V_x-V_x
\le\frac{\operatorname{Var}(Z)}{2\gamma a^2K}
\le\frac{(b-a)^2}{8\gamma a^2K}. \tag{13}
\]
证明：在 \(\mathbb EZ\) 展开，线性项期望为零；二阶余项至多 \((\overline Z-\mathbb EZ)^2/(2\gamma a^2)\)，再用 iid 方差及有界变量方差上界。风险权重动态范围大时，此界可以很松。

该结果只针对同批经验标量最优点；任意有限步神经 critic 训练不自动具有同样偏差符号或同样误差率。

### 11.3 detach 同批最优 critic 不能消除统计相关偏差

仍固定 \(x,\theta\)，若把上述 \(\widehat c\) 停止梯度后填回式 (4)，取零 baseline，则 \(w_i=Z_i/\overline Z\)。定义向量
\[
s_i=D_\theta\ell_i,\qquad
Y_i=Z_i\left(D_\theta R_i-\frac{s_i}{\gamma}\right),\quad
z=\mathbb EZ,\quad y=\mathbb EY.
\]
回填后的模型估计器及真实条件 CE 梯度分别为
\[
\widehat h_{\rm plug}=\frac{\overline Y}{\overline Z}+\frac{\overline s}{\gamma},\qquad
g_x=\frac yz.
\]
虽然 \(\mathbb E\overline s=0\)，比率一般有偏。记 \(\Delta=\overline Z-z\)，由恒等式
\[
\frac1{\overline Z}=\frac1z-\frac\Delta{z^2}+\frac{\Delta^2}{z^2\overline Z}
\]
得到精确偏差分解
\[
\mathbb E\widehat h_{\rm plug}-g_x
=-\frac{\operatorname{Cov}(Y,Z)}{Kz^2}
+\mathbb E\frac{\overline Y\Delta^2}{z^2\overline Z}.
\]
若还具有 \(\|Y_i\|\le H\)，则
\[
\|\mathbb E\widehat h_{\rm plug}-g_x\|
\le\frac{\|\operatorname{Cov}(Y,Z)\|+H\operatorname{Var}(Z)/a}{Kz^2}. \tag{14}
\]
证明使用 \(\operatorname{Cov}(\overline Y,\overline Z)=\operatorname{Cov}(Y,Z)/K\)、\(\|\overline Y\|\le H\)、\(\overline Z\ge a\) 和 \(\mathbb E\Delta^2=\operatorname{Var}(Z)/K\)。这是**同批标量最优回填、零 baseline** 的有限样本偏差界；不是任意网络 critic、共享 encoder 或一般 recursive critic 的界。

此处的回填估计器也不应混同为“只对经验 CE 数值做普通 autodiff”：完整随机 law 的导数还有采样分布项。若用同批 \(\widehat c\) 再构造 LOO，其他样本的 \(A_j\) 通过共同分母 \(\overline Z\) 依赖当前样本，原第 5 节独立性也失效。冻结更新前 critic 或严格样本分离才保留本轮式 (5) 的合同。

## 12. 供实现审阅的验收边界

- **模型链完整性：** 每项 categorical、STOP 和生成选择均有正确 logp；reward、state-dependent cost、共享 encoder 与连续输出均有直接导数。
- **两块独立性：** 记录 critic 输入 detach、参数归属、更新前快照、两个梯度的计算顺序；不以图 detach 冒充统计独立。
- **真实 selected 执行：** 不生成未选后继，不在每步计算 oracleCE；保留合法菜单归一化和已选依赖。训练开销与有限全树诊断分账。
- **强耦合资格：** 固定索引比较 reward、logp、模型及 critic 全参数梯度，覆盖稀有合法路径；另查 `None`/零梯度的 optimizer 语义，不只比较某个 actor 坐标。
- **目标与证据分层：** conditional CE、pooled CE、OCE、梯度 surrogate 分别报告；保留负结果。小 value MSE、单点一致、低 MAC 和有限数学实例均不能替代一般 NDU、Adam 改善、泛化或真实运行时收益的证明。

本文仅闭合上述有限固定支持、独立根 critic、明确梯度合同下的理论推导。实际 sampled 执行资格、bounded-error 来源和完整耗时由主实现与实验另行验证；本文不报告 fixed-scalar 训练结果。
