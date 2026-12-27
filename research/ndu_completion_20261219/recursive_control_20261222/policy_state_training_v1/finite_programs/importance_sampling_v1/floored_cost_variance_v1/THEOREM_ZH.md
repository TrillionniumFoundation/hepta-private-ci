# 带严格探索下限的成本—方差全局最优分布

原始完整推导：Git blob `96826026bfd81c7d664fd7893b38643d04d3d945`，SHA256 `1d8bd1e9b70e8b253140d41d5d1d63bd343c4e63e35f15679a507e685544c765`。本文按数学主题拆分，保留原节号和公式编号。

## 1. 范围与结论

本文处理一个有限维、参数固定的采样分布优化问题。它扩展 importance_sampling_v1 中不设探索下限的成本—方差结论，允许某些二阶系数为零；全部证明在本文给出。这里的全局最优只针对明确给定的采样问题，不等于完整模型训练、动态控制策略或真实风险约束已经得到全局最优。

设索引集合为 \(i=1,\ldots,n\)，其中 \(n\ge1\)，并给定

\[
l_i>0,\quad L:=\sum_i l_i<1,\quad
c_i>0,\quad A_i\ge0,\quad \sum_i A_i>0,
\quad 0\le M\le A_\Sigma:=\left(\sum_i\sqrt{A_i}\right)^2.
\]

定义

\[
\mathcal Q_l=\{q:\ q_i\ge l_i,\ \sum_iq_i=1\},\qquad
C(q)=\sum_i c_iq_i,\quad S(q)=\sum_i\frac{A_i}{q_i},
\]
\[
V(q)=S(q)-M,\qquad \Gamma(q)=C(q)V(q).
\]

所有 \(A_i,c_i,l_i,M\) 在本次优化中固定；尤其 \(c_i\) 不能依赖 \(q\)。记 \(c_{\min}=\min_i c_i>0\)、\(c_{\max}=\max_i c_i\)。由 Cauchy–Schwarz，

\[
S(q)\ge A_\Sigma\ge M,\qquad
c_{\min}\le C(q)\le c_{\max}.
\]

**主结论。** \(\Gamma\) 在 \(\mathcal Q_l\) 上存在唯一全局最优分布 \(r\)。KKT 条件不仅必要，而且全局充分；这个结论不要求 \(\Gamma\) 是凸函数。最优解具有

\[
r_i=\max\left\{l_i,\sqrt{\frac{A_i}{\alpha+\beta c_i}}\right\},
\qquad
\beta=\frac{S(r)-M}{C(r)}\ge0,
\]
\[
\alpha=M+\sum_i\gamma_i l_i\ge M,\quad
\gamma_i\ge0,\quad \gamma_i(r_i-l_i)=0.
\]

所有分母严格为正，且 \(\alpha+\beta c_{\min}>0\)。若 \(A_i=0\)，必有 \(r_i=l_i\)，而非任意分配剩余概率。

第 4 节给出精确全局差值恒等式和严格下界；第 5–7 节给出可求根形式、活动约束切换处的正则性与误差界。内层条件 \(\alpha\ge M\) 的有效区间必须明确限定为 \(\beta\in[0,\beta_{\max}]\)，不能任意外推到全部非负 \(\beta\)。

## 2. 最优解存在，KKT 条件必要

集合 \(\mathcal Q_l\) 非空、紧致。例如 \(q_i=l_i+(1-L)/n\) 严格满足所有下界。由于 \(q_i\ge l_i>0\)，目标函数在包含该集合的正正交域上光滑，因此至少有一个全局最优解。

在任一可行点，不能同时有全部 \(q_i=l_i\)，否则概率和为 \(L<1\)。故活动下界梯度与概率和等式梯度线性无关，常规有限维约束资格成立。对局部最小点 \(r\)，取拉格朗日函数

\[
\mathcal L(q,\lambda,\nu)
 =C(q)(S(q)-M)+\lambda\left(\sum_iq_i-1\right)
   +\sum_i\nu_i(l_i-q_i),\qquad \nu_i\ge0.
\]

驻点方程为

\[
c_i(S(r)-M)-C(r)\frac{A_i}{r_i^2}+\lambda-\nu_i=0.
\]

令

\[
\beta=\frac{S(r)-M}{C(r)},\quad
\alpha=\frac{\lambda}{C(r)},\quad
\gamma_i=\frac{\nu_i}{C(r)}.
\]

则

\[
\frac{A_i}{r_i^2}=\alpha+\beta c_i-\gamma_i,
\qquad
\gamma_i\ge0,\quad \gamma_i(r_i-l_i)=0. \tag{1}
\]

将 (1) 乘 \(r_i\) 后求和，利用 \(\sum_i r_i=1\) 和
\(S(r)=M+\beta C(r)\)，得到

\[
\alpha=M+\sum_i\gamma_i r_i
      =M+\sum_i\gamma_i l_i\ge M. \tag{2}
\]

由于 \(V(r)\ge0\)，有 \(\beta\ge0\)。若 \(\beta=0\)，则
\(M=S(r)>0\)：后一个严格不等式来自至少一个 \(A_i>0\)。因此
\(\alpha\ge M>0\)。若 \(\beta>0\)，则 \(c_{\min}>0\)。两种情况均给出

\[
\alpha+\beta c_i>0,\qquad
\alpha+\beta c_{\min}>0. \tag{3}
\]

这些正性结论是后续平方根和严格唯一性的前件，不能省略。

## 3. 截断平方根形式及零系数

若 \(r_i>l_i\)，互补松弛给 \(\gamma_i=0\)，于是

\[
r_i=\sqrt{\frac{A_i}{\alpha+\beta c_i}}.
\]

若 \(r_i=l_i\)，由 (1) 及 \(\gamma_i\ge0\)，

\[
\frac{A_i}{l_i^2}\le\alpha+\beta c_i,
\]

即无下界平方根解不大于 \(l_i\)。因此 (1) 等价于

\[
r_i=\max\left\{l_i,\sqrt{\frac{A_i}{\alpha+\beta c_i}}\right\},
\]
\[
\gamma_i=
\begin{cases}
0,&r_i>l_i,\\
\alpha+\beta c_i-A_i/l_i^2,&r_i=l_i.
\end{cases} \tag{4}
\]

等号 \(r_i=l_i=\sqrt{A_i/(\alpha+\beta c_i)}\) 允许 \(\gamma_i=0\)；不能将所有触及下界的坐标都当作严格互补。

特别地，若 \(A_i=0\)，则 (3) 与 (4) 给出

\[
r_i=l_i,\qquad \gamma_i=\alpha+\beta c_i>0.
\]

所以零系数坐标仍具有规定的探索质量，但不会在最优分布中获得额外自由质量。这也是严格正下限使原先可能出现的边界不取到问题消失的具体机制之一。

## 4. 精确全局差值与充分性

现在不预设 \(r\) 是最小点，只要求它满足可行性及 (1)–(3)，并令
\(\beta=(S(r)-M)/C(r)\)。取任意 \(q\in\mathcal Q_l\)，定义

\[
e_i=r_i-q_i,\quad
D=\sum_i\frac{e_i^2}{q_i},\quad
E=\sum_i c_i\frac{e_i^2}{q_i},\quad
C=C(q),\quad C_r=C(r),\quad \Delta C=C-C_r.
\]

由于 \(r_i=q_i+e_i\)、\(\sum_i e_i=0\)，有

\[
\sum_i\frac{r_i^2}{q_i}=1+D,\qquad
\sum_i c_i\frac{r_i^2}{q_i}=2C_r-C+E.
\]

由 \(A_i=r_i^2(\alpha+\beta c_i-\gamma_i)\) 以及
\(M=\alpha-\sum_i\gamma_i r_i\)，直接展开：

\[
S(q)-M
=\alpha D+\beta(2C_r-C+E)
-\sum_i\gamma_i\frac{r_i e_i}{q_i}.
\]

再用 \(\Gamma(r)=\beta C_r^2\)，得到无近似的恒等式

\[
\boxed{
\Gamma(q)-\Gamma(r)
=C\left[\alpha D-\sum_i\gamma_i\frac{r_i(r_i-q_i)}{q_i}\right]
+\beta\left[CE-(\Delta C)^2\right].
} \tag{5}
\]

式 (5) 的两个额外结构都不可丢失。

首先，若 \(\gamma_i>0\)，互补松弛要求 \(r_i=l_i\le q_i\)，因此

\[
-\gamma_i\frac{r_i(r_i-q_i)}{q_i}\ge0. \tag{6}
\]

其次，因为 \(\sum_i c_iq_i(e_i/q_i)=C_r-C=-\Delta C\)，加权方差恒等式给出

\[
CE-(\Delta C)^2
=C\min_{a\in\mathbb R}\sum_i c_iq_i(e_i/q_i-a)^2.
\]

使用 \(c_i\ge c_{\min}\)，以及
\(\sum_iq_i(e_i/q_i)=\sum_i e_i=0\)，可得

\[
CE-(\Delta C)^2
\ge Cc_{\min}\min_a\sum_iq_i(e_i/q_i-a)^2
=Cc_{\min}D. \tag{7}
\]

合并 (5)–(7)：

\[
\boxed{
\Gamma(q)-\Gamma(r)
\ge C(q)(\alpha+\beta c_{\min})
   \sum_i\frac{(r_i-q_i)^2}{q_i}.
} \tag{8}
\]

右侧系数严格为正，且 \(D=0\) 当且仅当 \(q=r\)。因此任何 KKT 点都是严格的唯一全局最小点。第 2 节已经保证存在一个最小点及其 KKT 乘子，故最优分布存在且唯一。这里没有使用目标凸性，也没有把一个局部驻点求解器的数值输出自动升级为全局解。

还可从 \(q_i\le1\) 得到

\[
\Gamma(q)-\Gamma(r)
\ge c_{\min}(\alpha+\beta c_{\min})\|q-r\|_2^2.
\]

这是相对已确定最优点的全局增长界，不是声称 \(\Gamma\) 在整个约束集上强凸。


后续：[求根结构与误差界](SOLVER_STRUCTURE_ZH.md)，[例子与统计应用](APPLICATIONS_ZH.md)。
