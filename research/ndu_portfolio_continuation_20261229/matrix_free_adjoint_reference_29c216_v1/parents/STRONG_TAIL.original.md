# 统一分层深度的强化伴随尾界

状态：纸面推导，经独立数学审阅；没有数值、模型或性能运行。采用 THEORY_ZH.md 的全部固定图条件：非负Flow同层且行和≤bar-kappa，其中0≤bar-kappa<1，Reset单位且严格降低fuel，Stop零行，nu非负且总质量1。每层统一使用n≥1，近似入流来自已经截断的高层计算。

## 定理

逐层Neumann算法的完整残差实际上满足更紧的界
\[
r\ge0,\qquad \|r\|_1\le\bar\kappa^n.
\]
因而
\[
\|\lambda-\widehat\lambda\|_1\le C_K\bar\kappa^n,\qquad
\|DJ-\widehat\lambda^\top b\|_*\le B_bC_K\bar\kappa^n,
\quad C_K=K+\frac1{1-\bar\kappa}.
\]

这改进了主文由各层入流总量得到的充分界 \(C_K(K+1)\bar\kappa^n\)。主文原界仍成立；不同n_k时原来的逐层残差公式仍可使用，不能直接套共同n的强化式。

## 完整证明

先取0<bar-kappa<1。将同一A的每条Flow边除以bar-kappa，Reset保持单位边，Stop仍为零行，得到非负次随机核 \(\widetilde A\)。该核不需要有严格小于1的谱半径；以下只计算有限前缀的概率。

把逐层算法展开为从nu出发的路径：进入某个fuel层后，完成该层第n条Flow转移时，尚未把目标节点计为访问、也尚未执行目标节点可能的Reset，就人工截断。层内有限Neumann和恰保留此前节点的访问质量；其未计入前沿正是
\(r_k=(A_{kk}^{\top})^n u_k\)。
跨层只传播实际已保留的Reset访问，所以较低层u_k只包含此前没有被截断的路径。

因此所有r_k合起来是互斥的“首次人工截断”前缀，而不是对每一层的未截断精确入流分别计数。每条截断前缀至少经过n条全局Flow边；若其Flow边总数为m≥n，则
\[
\operatorname{weight}_{A}(\text{prefix})
=\bar\kappa^m\operatorname{weight}_{\widetilde A}(\text{prefix})
\le\bar\kappa^n\operatorname{weight}_{\widetilde A}(\text{prefix}).
\]
这些首次截断前缀是前缀无包含关系的事件。在次随机核及总质量1的非负nu下，其总权重≤1。求和得到
\(\sum_k{\bf1}^{\top}r_k\le\bar\kappa^n\)。
每层至多保留n次层内访问，Reset次数至多K；人工截断路径的展开有限，没有对无限访问数求和的隐含交换。

bar-kappa=0时所有Flow行均为零，所有B_k=0；n≥1直接给r_k=0。于是残差界对全范围成立。由主文完整逆算子界
\(\|(I-A^\top)^{-1}\|_{1\to1}\le C_K\)
及参数对偶范数界即可得到其余两式。

## 使用方式与边界

预先选择n满足 \(B_bC_K\bar\kappa^n\le\epsilon_g\)，即可取得所声明精确实数、同一冻结图的梯度截断预算。浮点实现的真实残差、局部b误差及前向值误差仍须另行核算。

关键条件包括共同n、首次截断、nu非负总质量1，以及低层入流来自截断后的高层。用各层独立的精确入流替换u_k，或者把不同完整模型的路径拼在一起，会破坏本证明的互斥前缀关系。本文没有给这些修改授权，也没有以几何尾界代替真实模型质量或硬件计时。
