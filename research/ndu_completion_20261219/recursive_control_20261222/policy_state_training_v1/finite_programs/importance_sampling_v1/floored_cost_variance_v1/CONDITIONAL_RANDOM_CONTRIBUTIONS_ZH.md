# 条件随机训练贡献下的成本—方差分配

## 1. 与已证明定理的接合

本节把 [全局最优定理](THEOREM_ZH.md) 从确定向量贡献推广到训练中的条件随机贡献。全局最优证明和 [求根结构](SOLVER_STRUCTURE_ZH.md) 的目标形式不变；需要正确替换的是二阶系数，而不是把随机贡献先取平均再求平方。

设 \(\mathcal F\) 包含当前参数、已有训练历史和独立先导观测。以下量都在当前批抽样前固定，或为 \(\mathcal F\)-可测：

\[
p_i\ge0,\quad \sum_i p_i=1,\quad
l_i>0,\quad \sum_i l_i<1,\quad q_i\ge l_i,\quad \sum_iq_i=1.
\]

对每个索引 \(i\)，指定当前分支的条件贡献分布 \(H_i\in\mathbb R^d\)，以及

\[
\mu_i=\mathbb E[H_i\mid\mathcal F],\qquad
m_{2,i}=\mathbb E[\|H_i\|^2\mid\mathcal F]<\infty.
\]

这里的分支条件分布不随 proposal \(q\) 改变。实际抽样先令
\(\Pr(I=i\mid\mathcal F)=q_i\)，随后从该分支的条件分布采样贡献 \(H\)；等价地，

\[
\mathcal L(H\mid I=i,\mathcal F)=\mathcal L(H_i\mid\mathcal F).
\]

这不要求各个潜在 \(H_i\) 之间具有某种可观测的联合分布，也不要求一次生成全部分支。它要求 proposal 不能利用尚未采到的当前贡献来反向决定当前索引。

## 2. 无偏性、真方差与全局最优参数

定义实际执行的非自归一重要性估计

\[
Y=\frac{p_I}{q_I}H,\qquad
\mu=\sum_i p_i\mu_i.
\]

直接按索引条件化：

\[
\mathbb E[Y\mid\mathcal F]
 =\sum_iq_i\frac{p_i}{q_i}\mu_i=\mu,
\]

\[
\mathbb E[\|Y\|^2\mid\mathcal F]
 =\sum_i\frac{p_i^2m_{2,i}}{q_i}.
\]

因此正确的系数是

\[
\boxed{
A_i=p_i^2m_{2,i},\qquad M=\|\mu\|^2,\qquad
V(q)=\sum_i\frac{A_i}{q_i}-M.
}
\]

由条件 Jensen 不等式和三角不等式，

\[
\|\mu\|
 \le\sum_i p_i\|\mu_i\|
 \le\sum_i p_i\sqrt{m_{2,i}}
 =\sum_i\sqrt{A_i}.
\]

所以 \(0\le M\le(\sum_i\sqrt{A_i})^2\) 自动成立。若至少一个 \(A_i>0\)，正探索下限和固定正成本 \(c_i\) 满足主定理全部前件，因而存在唯一的全局最优 proposal：

\[
r_i=\max\!\left(l_i,\sqrt{\frac{A_i}{\alpha+\beta c_i}}\right).
\]

所有 KKT 关系、精确全局差值、外层单调性与根误差界均直接适用，无需对随机贡献重新假定目标凸性。

**不能使用 \(p_i^2\|\mu_i\|^2\) 代替 \(A_i\)。** 例如 \(H_i\) 是均值为零、非零方差的随机符号贡献时，该替代会把真实的正二阶矩变成零。若所有分支均值为零，这种错误还会把一个非平凡的方差分配问题错误判成目标恒零。

当 \(A_i=0\) 且 \(p_i>0\) 时，非负随机变量 \(\|H_i\|^2\) 的条件期望为零，故该分支在当前条件分布下 \(H_i=0\) 几乎处处。最优分布仍给它规定的 \(l_i\)。这不说明未来参数下该分支也没有训练价值。

## 3. 固定批量与随机执行成本

设每个分支还产生非负成本 \(K_i\)，满足

\[
0<c_i=\mathbb E[K_i\mid\mathcal F]<\infty.
\]

允许同一分支的成本与贡献相关，但其联合条件分布在本次优化中不得依赖 \(q\)。同一批内取固定整数 \(n\ge1\)，令 \((Y_j,K_j)\) 条件独立同分布，设

\[
\overline Y_n=\frac1n\sum_{j=1}^nY_j,\qquad T_n=\sum_{j=1}^nK_j.
\]

则

\[
\mathbb E[\|\overline Y_n-\mu\|^2\mid\mathcal F]=V(q)/n,\qquad
\mathbb E[T_n\mid\mathcal F]=nC(q),
\]

从而

\[
\boxed{
\mathbb E[T_n\mid\mathcal F]\,
\mathbb E[\|\overline Y_n-\mu\|^2\mid\mathcal F]
=C(q)V(q)=\Gamma(q).
}
\]

这里是两个条件期望的乘积。如果再对随机的 \(\mathcal F\) 取无条件期望，不能将 \(\mathbb E[C]\mathbb E[V]\) 与 \(\mathbb E[CV]\) 混为一谈。

实际成本可以随机，甚至与该次贡献相关；这不会改变上述等式。它仍然不等于随机停时的误差，或预先给定墙钟预算下的吞吐与收敛速度。

## 4. 实际成本乘误差：精确相关修正

进一步假设混合矩
\(\mathbb E[K\|Y-\mu\|^2\mid\mathcal F]\) 有限。记 \(Z=Y-\mu\)。展开

\[
T_n\left\|\frac1n\sum_j Z_j\right\|^2
 =\frac1{n^2}\sum_{a,b,c}K_a\, Z_b^\top Z_c.
\]

当 \(b\ne c\) 时，条件独立和 \(\mathbb E[Z\mid\mathcal F]=0\) 使对应期望为零，包括 \(a=b\) 或 \(a=c\) 的情形。剩余项中，\(a=b=c\) 有 \(n\) 个；\(b=c\ne a\) 有 \(n(n-1)\) 个。因此

\[
\boxed{
\mathbb E[T_n\|\overline Y_n-\mu\|^2\mid\mathcal F]
=\Gamma(q)+\frac1n\operatorname{Cov}
 (K,\|Y-\mu\|^2\mid\mathcal F).
}
\]

若优化目标改为左侧，通常需要额外的分支混合矩，不能直接复用只含 \(A_i,c_i,M\) 的全局最优结论。修正的符号也不固定。

一个完全有理的例子说明两种目标的排序可以不同。取
\(p=(1/2,1/2)\)、确定贡献 \(H=(1,-1)\)、确定分支成本 \(c=(1,9)\)，探索下限 \(l=(1/10,1/10)\)。

对于 \(q=(1/2,1/2)\)，有 \(\mu=0\)、\(C=5\)、\(V=1\)、\(\Gamma=5\)，且 \(K\) 与 \(Y^2=1\) 的协方差为零。

对于 \(q=(3/4,1/4)\)，贡献为 \(Y=2/3\) 或 \(-2\)，故

\[
C=3,\quad V=4/3,\quad \Gamma=4,\quad
\mathbb E[KY^2]=28/3,\quad
\operatorname{Cov}(K,Y^2)=16/3.
\]

于是固定 \(n\) 时，实际成本乘误差的期望为 \(4+16/(3n)\)。当 \(n=1\) 时它是 \(28/3>5\)，尽管两个期望的乘积已经由 5 降到 4。这里是解析代入，不是模型性能实验。

## 5. 接入 NDU 联合梯度与先导估计

\(H_i\) 应包含当前目标所要求的完整随机梯度贡献，包括相同归一化下的风险修正、约束乘子和目标 law。遗漏风险项后求出的最优 proposal 只对应被遗漏后的另一个估计器。

若训练更新使用 \(Y-k\)，其中 \(k\) 是当前批前已固定的预算梯度项，则

\[
\operatorname{Var}(Y-k\mid\mathcal F)
=\operatorname{Var}(Y\mid\mathcal F).
\]

因此这里的 \(M\) 仍是 \(\|\mu\|^2\)，而不是 \(\|\mu-k\|^2\)。如果把随机预算估计并入贡献，则必须重新定义完整随机向量及其二阶矩。

实际训练通常只能估计 \(A_i,M,c_i\)。可以用先导数据估计它们，再冻结 proposal 并进行下一批抽样。只要实际执行分布满足正探索下限，且权重使用实际的 \(p_i/q_i\)，条件无偏性仍成立。但估计值上的全局最优不自动成为真系数上的全局最优，估计出的 \(M\) 还可能违反理论范围。

探索下限给出权重上界 \(p_i/q_i\le p_i/l_i\)，却不自动给出 \(\|H_i\|\) 或 \(\|Y\|\) 的几乎处处上界。随机梯度只假设二阶可积时，应使用二阶矩结论；需要有界增量的集中不等式必须另外满足贡献有界或相应尾部条件。

本推广闭合了固定批量、条件随机贡献的数学接合。训练收益、真实多模态解码器调度、动态预算和随机停止仍需各自的实际模型与观测支持。

