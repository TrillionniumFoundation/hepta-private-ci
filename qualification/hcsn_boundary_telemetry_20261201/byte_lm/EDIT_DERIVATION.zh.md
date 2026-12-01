# 用一次线性求解直接更新真实字节预测的读出

在一个已训练模型上冻结原来的 token embedding、事件动力学和输出权重。输入与输出共享同一张 embedding；若直接写入原矩阵，传给神经元的输入也会变动。因此实验在原 logits 上增加一个独立的可移除更新。令 $h_i\in\mathbb R^9$ 是训练区间内估计的八个白化主成分与截距，$a_i\in\mathbb R^{256}$ 是父模型 logits，$y_i$ 是真实后继字节，新的 logits 为 $a_i+h_i^\top D$。更新矩阵有 2,304 个系数，整个预测增量矩阵秩至多为九。

设 $p_i=\mathrm{softmax}(a_i+h_i^\top D)$。平均负对数似然加 $\lambda\|D\|_F^2/2$ 的梯度是
$$
G=H^\top(P-Y)/n+\lambda D.
$$
单行 log-sum-exp 的 Hessian 为 $A=\operatorname{diag}p-pp^\top$。其第 j 行非对角元绝对值之和与对角元相等，均为 $p_j(1-p_j)\le1/4$。Gershgorin 区间给出 $0\preceq A\preceq I/2$。将其沿任意矩阵方向积分，即得全局二次上界
$$
L(D+U)\le L(D)+\langle G,U\rangle
+\tfrac12\operatorname{tr}[U^\top M U],\qquad
M=H^\top H/(2n)+\lambda I.
$$
因 $\lambda>0$，$M$ 正定。解 $MU=-G$ 就得到对全部 256 类共同的一次直接更新，且
$$
L(D+U)\le L(D)-\tfrac12\operatorname{tr}(G^\top M^{-1}G).
$$
该下降保证覆盖完整的训练正则化交叉熵；验证或测试分数要独立测量。零系数出发时还可沿这一方向对真实训练目标作非负一维精确线搜索，因目标严格凸且含二次惩罚，若方向非零，最优步长有限。重复使用二次上界也可以构成凸目标的迭代求解器，其中每一步都使用观测标签和当前概率，成本随步数增加。

该更新只对固定表示进行线性映射，能通过代数一步计算，并不能给未训练的输入 embedding、不可逆分层表示或未知事件驱动器提供目标。实际验证将相同的 8,192 个原始字节标签交给一步法、线搜索、八步法、Adam 与 L-BFGS，分别计量表征提取、求解与独立测试成本。
