# 在 logits 空间中的受保护稳健编辑

## 光滑且保留整个单纯形的全局修正不可能

设类别数 $C\ge2$，$R:\mathbb R^C\to\Delta^{C-1}$，且 $R(p)=p$ 对整个闭单纯形成立。取不同的 $i,j$。由于 $R_i\ge0$ 且 $R_i(e_j)=0$，若 $R$ 在顶点 $e_j$ 可微，则 $\nabla R_i(e_j)=0$。但对于 $0\le t\le1$，

$$R_i(e_j+t(e_i-e_j))=t,$$

右侧方向导数为1，与可微性要求的 $\nabla R_i(e_j)^\top(e_i-e_j)=0$ 矛盾。因此不存在处处可微、全局映到概率单纯形并固定整个单纯形的修正映射；全局 $C^1$ 更不可能。连续性还意味着“只固定严格内部但定义在全部空间”的全局 $C^1$ 方案同样不能绕过该结论。

这个结论不排除非光滑的单纯形投影、不排除仅在受限输入域定义的映射，也不排除不固定原概率的全局光滑 decoder。它说明原线性分数的物理概率语义与任意输入的光滑合法概率，不能通过一个保留所有有效输入的免费后处理同时获得。

## 明确采用 logits 语义

给定固定特征 $X\in\mathbb R^{N\times d}$、基线 logits $Z_0=XW_0$、正则系数 $\lambda>0$、正交保护列 $B$，编辑量满足 $B^\top\Delta=0$。每个支持样本只提供既定概率不确定集合 $\mathcal C_i\subset\Delta^{C-1}$，非空、紧、凸。目标为

$$\min_{B^\top\Delta=0}F(\Delta)
=\frac\lambda2\|\Delta\|_F^2+
\sum_i\left[\operatorname{LSE}(z_i)-\min_{p_i\in\mathcal C_i}p_i^\top z_i\right],
\quad Z=Z_0+X\Delta.$$

该目标是对集合中最坏软标签的交叉熵。$\operatorname{LSE}$ 凸、负的线性最小值凸、ridge严格凸，所以存在唯一权重更新。一般不确定集合会在最坏标签切换处产生非光滑点。输出为 $q_i=\operatorname{softmax}(z_i)$；所有有限实数 logits 都得到合法概率。这里的区间仍约束不确定目标 $p_i$，不声称 $q_i\in\mathcal C_i$。

保护满足 $B^\top\Delta=0$，所以被 $B$ 张成的锚特征 logits 保持，decoder概率随之保持。若仅关心类别概率，允许各锚 logits 加共同常量还可进一步放宽保护；本轮采用更严格的同logits合同，以便和先前编辑一致。

## 熵对偶与可计算 gap

用 $\operatorname{LSE}(z)=\max_{q\in\Delta}(q^\top z+H(q))$，$H(q)=-\sum_jq_j\log q_j$，约定 $0\log0=0$。令 $P=I-BB^\top$。交换强凸、coercive的权重最小化与紧凸域上的最大化，得到强对偶

$$\max_{q_i\in\Delta,\ p_i\in\mathcal C_i}
D(q,p)=\langle q-p,Z_0\rangle+\sum_iH(q_i)
-\frac1{2\lambda}\|PX^\top(q-p)\|_F^2.$$

对任意可行 $q,p$，$D(q,p)\le F^\star$。给定二者，内层最优权重为 $\Delta=-PX^\top(q-p)/\lambda$。这是条件闭式更新；$q,p$ 本身仍须通过数据和凸优化求出，不能称整个训练具有一次闭式解。

取正交可达基 $V$，令 $\Delta=VA$、$S=XV$；无可达分量的权重增加ridge而不改变 logits，故真实数精确秩下可从最优解去除。写

$$G(A;p)=\lambda\|A\|_F^2/2+\sum_i\operatorname{LSE}(z_i)-\langle p,Z\rangle,$$

则

$$\nabla_A G=\lambda A+S^\top(q-p),\quad
\nabla^2G=\lambda I+\sum_i(s_i s_i^\top)\otimes[\operatorname{diag}(q_i)-q_iq_i^\top].$$

Hessian至少为 $\lambda I$。对固定 $p$ 可用解析Newton步和Armijo下降处理，无需反向自动微分。令 $p_i^{\rm adv}\in\arg\min_{p_i\in\mathcal C_i}p_i^\top z_i$，在任意 $A$ 上以 $q=\operatorname{softmax}(Z)$ 构造对偶点，有精确恒等式

$$F(A)-D(q,p)=
\langle p-p^{\rm adv},Z\rangle+
\frac1{2\lambda}\|\lambda A+S^\top(q-p)\|_F^2.$$

两项分别是当前目标相对最坏目标的差距与固定目标一阶残差。因此内层Newton尚未收敛时，这个gap仍可核查；不能仅因Newton返回就声明整个稳健编辑完成。不同迭代的最小primal与最大dual也能组合成有效上、下界。

## 外层更新及数值范围

精确解固定 $p$ 的内层后，$d(p)=\min_A G(A;p)$ 可微且凹，$\nabla_p d=-Z(A(p))$。强凸性给出梯度Lipschitz上界 $L=\|S\|_2^2/\lambda$；实现以 $1/L$ 步长在 $\prod_i\mathcal C_i$ 上投影上升。若可达秩为0，则直接用最坏目标，权重保持0。

固定精度、有限预算的内层Newton并不自动继承精确外层算法的渐近保证。本实现依靠实际primal/dual gap验收；预算耗尽、线搜索失败、执行异常均单独返回，并保留已用成本、历史和最佳可行编辑。

真实SHD集合仍使用阶段1的paired坐标区间与单纯形交集：$(a,d)$ 的正交变换对应原类别概率。不会把paired区间换成更宽的逐类box，也不会将query标签或精确teacher点交给编辑器。

数值实现用保护null空间中的SVD；丢弃低于声明阈值的奇异方向，因此数值报告中的对偶和最优性范围是保留子空间。FP64可行性、原始/对偶值与gap残差属于数值核查，不是区间算术保证。dense Newton限制在最多2048个保留系数；这不是适用于任意大模型的求解器。

该过程只编辑固定特征的读出层。没有对encoder信用分配的替代证明，也没有普遍训练速度优势。严格评分规则使最终输出和优化目标的语义一致，效果仍由冻结数据划分上的实测决定。
