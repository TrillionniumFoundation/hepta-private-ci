# 不使用 learned critic 的递归 harmonic actor 梯度

日期：2026-12-08。本增量适用于固定生成器、固定 STOP 边界、固定信息状态与有限时域的特定 harmonic NDU。它给出精确随机算法、期望成本和有限预算偏差界；尚未形成原生神经资格或训练收益结论。

## 1. 结果与条件

设剩余时域为 \(H\)，非停止节点满足

\[
U_t=\tfrac12+\frac{1/2}{\mathbb E_{\nu_t}[1/U_{t+1}]},\qquad
\nu_t(da,ds'\mid s)=\pi_\phi(da\mid s)K_t(ds'\mid s,a).
\]

固定终端和固定 STOP 值 \(G\in[1,2]\) 与 actor 参数无关。完整原核 \(K\)、encoder、效用系数和可行动作集合固定。每次条件转移使用正确的独立随机量；策略支持与求导条件同既有 actor 定理。记

\[
C_t=1/U_t,\qquad q_t=\mathbb E_{\nu_t}C_{t+1},\qquad
C_t=F(q_t)=\frac{2q_t}{1+q_t},\quad C_t,q_t\in[1/2,1].
\]

存在只调用原 \(\nu\) 和终端效用的递归 Bernoulli 程序，返回一个均值为 \(C_t\) 的零一变量。再在根节点重复完整程序直至返回一，最后一棵成功树的全部 actor log-score 之负和，是 \(\nabla_\phi\log U_0\) 的无偏估计量。

**所有失败根查询、失败子查询与成功查询都计入成本**。全部原转移调用的期望不超过 \(2H\)；若同时计入终端 Bernoulli 查询，下面定义的 primitive 次数期望不超过 \(2(H+1)\)。无限版本没有确定的资源上限；有限预算版本具有明确偏差，不能继续声称无偏。

## 2. 递归 Bernoulli 程序

边界节点直接返回 \(\operatorname{Bernoulli}(1/G(s))\)，不产生 actor score。非边界节点执行：

1. 从同一冻结原状态抽 \((A,S')\sim\nu_t\)，记录 \(s_\phi=\nabla_\phi\log\pi_\phi(A\mid s)\)。
2. 在 \(S'\) 递归调用程序，得到子结果 \(B'\) 和整个子树的 score。
3. 把本次动作 score 与子树全部 score 加入本树的累计量。
4. 若 \(B'=1\)，返回一和本树累计 score。
5. 若 \(B'=0\)，独立掷公平 coin：一半概率返回零；另一半概率回到步骤 1。重试仍从同一冻结原状态出发，之前已发生的本树 score 和费用继续保留。

若子查询成功概率为 \(q\)，一次失败后继续重试的概率为 \((1-q)/2\)。因此

\[
P(B=1)=\frac{q}{1-(1-q)/2}=\frac{2q}{1+q}=C.
\]

单个父节点的原转移尝试次数期望为

\[
A=\frac2{1+q}=\frac Cq\le\frac43.
\]

直接把 \(4/3\) 每层相乘会给出过松的指数成本。不同深度的值和继续概率不能作为互不相关的最坏量处理。

## 3. 为什么整棵树的期望成本仍然线性

令 \(m_h(s)\) 是一次根查询中、最多 \(h\) 层的所有原转移调用次数期望；终端的 \(m_0=0\)。成本递推为

\[
m_h=A\{1+\mathbb E_\nu m_{h-1}\}.
\]

若 \(m_{h-1}(s')\le2(h-1)C_{t+1}(s')\)，则

\[
m_h\le A\{1+2(h-1)q\}
=C/q+2(h-1)C\le2hC.
\]

这也可解释为子节点的 \(C\) 加权质量守恒：\(A\mathbb E C_{t+1}=C_t\)。固定 STOP 只使后续展开提前结束。

现在从原根状态独立重复完整查询直到返回一。每轮的成本和成功事件可以相关，不能假设它们独立；但下一次完整重试与过去独立。更新方程仍给出

\[
\mathbb E T_{\rm total}=m_H+(1-C_0)\mathbb E T_{\rm total}
=m_H/C_0\le2H.
\]

这里的原转移可以是一项昂贵的 Hepta 计算。上界是次数，不是墙钟、FLOPs、内存或媒体 I/O。实际 transition、状态复制、actor score、边界效用、随机数与所有证据写入都须测量。

## 4. 为什么必须使用完整成功树的 score

设 \(S_b=\mathbb E[S_{\rm tree}\,1\{B=b\}]\)。在一次父节点尝试中，令

\[
v_b=\mathbb E_\nu\big[s_\phi P(B'=b\mid S')+S_{b,\rm child}(S')\big],
\qquad D=(1+q)/2.
\]

原策略 score 的均值为零；子程序的总 score 均值也为零，所以 \(v_0+v_1=0\)。完整树满足

\[
S_1=\frac{v_1+\tfrac12v_0C}{D},\qquad
S_0=\frac{(2-C)v_0}{2D}.
\]

由 \(v_1=\nabla_\phi q\) 归纳得 \(S_1=\nabla_\phi C\)、\(S_0=-S_1\)。因此最后成功树的条件均值为

\[
\mathbb E[S_{\rm tree}\mid B=1]=\nabla_\phi\log C_0,
\qquad
\boxed{\widehat G=-S_{\rm successful\ tree},\quad
\mathbb E\widehat G=\nabla_\phi\log U_0.}
\]

本树内部所有曾经失败的子查询也要进入这个 score。只保留通往最后成功 leaf 的那条路径，会遗漏导数。相反，外层此前失败的**完整根查询**不进入最终梯度，它们的所有计算与原件仍保留；若把直到成功的所有根查询 score 都加起来，其均值反而为零。

这一 identity 只对 actor 参数求导。生成器或 encoder 参数还带有原转移、路径和终端效用的导数，不能仅复用 actor score。终端 \(G\) 的随机环境条件也不能被隐藏在一个错误的复用 target 中。

## 5. 二阶矩与完整的硬预算

令 \(M_h=\mathbb E T^2\)，\(m_{0,\rm child}=\mathbb E[T_{\rm child}1\{B'=0\}]\)。一次尝试失败的成本一阶量为

\[
d_0=(1-q)+\mathbb E_\nu m_{0,\rm child}.
\]

一次根查询的二阶递推为

\[
M_h=A\{1+2\mathbb E m_{h-1}+\mathbb E M_{h-1}+d_0m_h\}.
\]

使用 \(m_h\le2hC\)、\(m_{0,\rm child}\le m_{h-1}\)、\(q\ge1/2\)，可归纳得到

\[
M_h\le a_hC,
\qquad a_h=\frac43h^3+3h^2-\frac13h.
\]

充分的标量递推为 \(a_{h+1}-a_h=4h^2+10h+4\)，\(a_0=0\)。对于外层重复直到成功的总成本，令 \(m_0=\mathbb E[T1\{B=0\}]\)，则

\[
\mathbb E T_{\rm total}^2
=\frac{M_h+2m_0\mathbb E T_{\rm total}}C
\le a_h+8h^2.
\]

不能只限制原转移次数：当 \(H=0\) 时，根可能反复进行终端 Bernoulli 查询，但原转移调用恒为零。为硬预算定义 primitive 成本 \(W\)：每次非终端循环尝试计一，每次终端/固定 STOP Bernoulli 查询也计一，包括外层所有失败查询。这样每次实际重试都推进预算。

取 \(n=H+1\)，终端 \(W=1\) 满足归纳基底，得到保守而有效的界

\[
\mathbb E W_{\rm total}\le2n,\quad
\mathbb E W_{\rm successful\ tree}^2\le a_n,\quad
\mathbb E W_{\rm total}^2\le b_n:=a_n+8n^2.
\]

若每个 actor score 的范数不超过 \(B\)，则 \(\mathbb E\|\widehat G\|^2\le B^2a_n\)。实际 tanh actor 只训练最后一层时，可取 \(B=\sqrt{2(d_h+1)}\)；这是一种明确的新训练 scope，不覆盖任意完整 MLP 更新。

执行预算最多 \(R\) 次上述 primitive；若在预算内尚未得到完整成功根查询，则按预先声明返回零梯度，并完整保留所有已发生前缀。耦合同一无限算法，有限估计量为 \(\widehat G_R=\widehat G1\{W_{\rm total}\le R\}\)。由二阶 Markov 与 Cauchy–Schwarz，

\[
\boxed{\|\mathbb E\widehat G_R-\nabla\log U_0\|
\le\frac{B\sqrt{a_nb_n}}R,\qquad
\mathbb E\|\widehat G_R\|^2\le B^2a_n.}
\]

这个界可能很松，不能由它宣称实用低方差。若超时、磁盘不足或数值失败采用其它规则，必须重新定义它们在随机过程中的作用，不能事后把失败当作上式预登记的 primitive cap。

## 6. 条件核、隐藏 target 与信息 filtration

递归程序在同一信息状态上需要真正条件独立的子查询。若目标依赖未观察的 latent target，而两个 suffix 复用同一 target，仅让 core/emission 随机流不同一般不够。

要计算 observed-information NDU，\(K\) 必须包含该信息状态下正确的 latent/posterior 与反馈转移 law；需要分支时，应按该条件 law 生成独立、内部自洽的后续环境。或者先证明该 target 已由当前合法 history 确定。把 private target 直接加入条件会改变 filtration，不能因此声称解决原用户的全局 NDU。

独立 holdout 的某些 shared-latent residual 估计可以作为保守上界；那个结论不使本递归 Bernoulli 程序变成 exact。数据分布、策略、生成参数与 oracle 必须冻结，不能在查询中按已见结果调整它们。

实际媒体交付、codec 和终端评分若尚未发生，应作为声明核中的随机阶段计费。已完成 terminal state 上的 \(G\) 才是这里的已知边界 payoff。浮点 guard 与有限 PRNG 也不是理想随机 law 全域精确性的证明。

## 7. 独立精确参考

`recursive_bernoulli_actor_reference.py` 没有随机采样，而是使用联合概率生成函数解析求和局部无限重试：

\[
f_1(z)=\frac{A_1(z)}{1-A_0(z)/2},\qquad
f_0(z)=\frac{A_0(z)/2}{1-A_0(z)/2},\qquad
A_b(z)=z\mathbb E_\nu f_{b,\rm child}(z).
\]

从一、二阶导数独立恢复按结果分组的成本矩，同时递推完整树 score 的一、二阶矩，再与直接 Dual 求导的递归 utility 比较。原转移成本的 terminal 值为零，包含边界查询的 primitive 成本 terminal 值为一。

实际通过 36 个有限模型、时域 0 至 5、174 个递归节点核对；30 个非平凡模型同时构成“只取成功 spine 的 score”错误反例。检查包括全部失败与成功查询的总成本、二阶上界、成功树 score 二阶矩及方差非负。结果 SHA-256 为 `36d807ba1e43476dbc9ca79ff4aef613071585a5e23099eca5fb5f5e1f79c1a9`。

这是有限有理数验证与一般解析证明的组合。没有运行 Torch、原生神经模型、真实 posterior oracle 或 optimizer；没有把随机成本算法描述成已经满足 Kaggle 的固定导出和墙钟预算。
