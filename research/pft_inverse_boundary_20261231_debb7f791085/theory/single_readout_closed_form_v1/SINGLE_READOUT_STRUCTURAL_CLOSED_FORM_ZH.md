# 单读出权重的结构保留闭式解

状态：解析推导。日期：2026-12-31。本文没有运行新的模型、矩阵实验或原生程序。

## 1. 目标与适用对象

对一个被编辑的读出行，把权重增量写成列向量 \(w\in\mathbb R^d\)。其余读出行保持不变时，考虑结构风险

\[
 R(w)=|\beta^\top w|+\sqrt{w^\top Qw},\qquad Q=Q^\top\succeq0. \tag{1}
\]

在 LayerNorm 的完整结构域上，\(P=I-\mathbf1\mathbf1^\top/d\)、\(\Gamma=\operatorname{diag}(\gamma)\)，取 \(Q=d\Gamma P\Gamma\)。这里 \(d,\beta,\gamma\) 属于原特征契约；投影保护子空间不会改变原始 \(d\)。

把固定目标位移与精确保留条件写为

\[
 Aw=b,\qquad A\in\mathbb R^{m\times d},\quad b\in\mathbb R^m. \tag{2}
\]

每个目标特征给出一行 \(x_i^\top\) 和指定 logit 位移，每个精确保留特征给出一行 \(h_j^\top\) 和零位移。特征必须已经固定；最终 token 不会自动给出这些等式。

**结论。** 只要 (2) 可行，(1) 的全局最小值与一个达到该值的增量都有闭式表达。允许 \(A,Q\) 奇异，允许零风险方向，无需对目标函数做梯度迭代。计算仍包含伪逆、子空间和平方根，其成本、数值稳定性与实际执行须另行验证。多个编辑行的两两差分最大值相互耦合，仍需要联合优化。

## 2. 消去硬约束与二次项

首先检查 \(AA^\dagger b=b\)；否则硬约束不可行。满足时令

\[
 w_0=A^\dagger b,\quad N^\top N=I,\quad
 \operatorname{ran}N=\ker A,\quad
 H=N^\top QN,\quad c=N^\top Qw_0. \tag{3}
\]

零列的 \(N\) 也允许。所有可行解是 \(w_0+Nz\)。始终有 \(c\in\operatorname{ran}H\)：若 \(v\in\ker H\)，则 \((Nv)^\top QNv=0\)，半正定性给出 \(QNv=0\)，故 \(v^\top c=0\)。

定义

\[
 \bar w=w_0-NH^\dagger c,\qquad q_0=\bar w^\top Q\bar w\ge0. \tag{4}
\]

于是 \(A\bar w=b\)、\(N^\top Q\bar w=0\)，每个可行解重新写成 \(\bar w+Nz\)，且

\[
 (\bar w+Nz)^\top Q(\bar w+Nz)=q_0+z^\top Hz. \tag{5}
\]

因此 \(q_0\) 是可行集合上的最小二次能量。再设

\[
 t_0=\beta^\top\bar w,\qquad a=N^\top\beta,\qquad
 a_0=(I-H^\dagger H)a. \tag{6}
\]

\(a_0\) 是 \(a\) 在 \(\ker H\) 中的分量。

## 3. 两个退化分支

若 \(a_0\ne0\)，取

\[
 z_*=-t_0a_0/\|a_0\|^2,\qquad w_*=\bar w+Nz_* . \tag{7}
\]

由 \(Ha_0=0\)、\(a^\top a_0=\|a_0\|^2\)，可知 \(\beta^\top w_*=0\)、\(w_*^\top Qw_*=q_0\)。任一可行权重的风险至少为 \(\sqrt{q_0}\)，所以

\[
 \boxed{R_*=\sqrt{q_0}.} \tag{8}
\]

这个分支使用零二次成本方向消除均值项，不能因 \(H\) 奇异而跳过。

以下设 \(a_0=0\)，即 \(a\in\operatorname{ran}H\)。令

\[
 \rho=a^\top H^\dagger a\ge0.
\]

若 \(\rho=0\)，则 \(a=0\)，均值项在可行集合上固定。此时

\[
 \boxed{w_*=\bar w,\qquad R_*=|t_0|+\sqrt{q_0}.} \tag{9}
\]

硬约束已唯一确定权重的情形也包括在内。

## 4. 精确降为标量问题

现设 \(a_0=0,\rho>0\)。固定 \(t=\beta^\top w=t_0+a^\top z\)，令

\[
 z_t=H^\dagger a\,(t-t_0)/\rho.
\]

对任意满足 \(a^\top z=t-t_0\) 的 \(z\)，有

\[
 z^\top Hz-\frac{(t-t_0)^2}{\rho}
 =(z-z_t)^\top H(z-z_t)\ge0. \tag{10}
\]

因此原问题精确等价于

\[
 \min_{t\in\mathbb R} f(t),\qquad
 f(t)=|t|+\sqrt{q_0+(t-t_0)^2/\rho}. \tag{11}
\]

一个全局最优解为

\[
 t_*=
 \begin{cases}
 0,&\rho\ge1,\\[1mm]
 \operatorname{sign}(t_0)
 \left(|t_0|-\rho\sqrt{q_0/(1-\rho)}\right)_+,&0<\rho<1,
 \end{cases}
 \qquad
 \boxed{w_*=\bar w+NH^\dagger a\,(t_*-t_0)/\rho.} \tag{12}
\]

约定 \(\operatorname{sign}(0)=0\)。

**证明。** 对称性允许先设 \(t_0\ge0\)。把 \(t<0\) 改为 \(0\)，或把 \(t>t_0\) 改为 \(t_0\)，均不会增加任一项。因此只需 \(0\le t\le t_0\)。当 \(0<t<t_0\) 且根号正时，

\[
 f'(t)=1-\frac{t_0-t}{\rho\sqrt{q_0+(t-t_0)^2/\rho}}. \tag{13}
\]

若 \(\rho>1\)，右侧至少为 \(1-1/\sqrt\rho>0\)。若 \(\rho=1,q_0>0\)，也严格为正；若 \(\rho=1,q_0=0\)，整个区间风险相同。三者均允许选择 \(t_*=0\)。

若 \(0<\rho<1,q_0>0\)，内部驻点满足 \(t_0-t=\rho\sqrt{q_0/(1-\rho)}\)。函数凸，所以驻点落在区间内时最优，否则 \(0\) 最优。若 \(q_0=0,\rho<1\)，函数在该区间递减，最优点是 \(t_0\)，仍符合 (12)。负 \(t_0\) 由对称性得到；\(t_0=0\) 直接成立。

最小值也可以直接写为

\[
 R_*=
 \begin{cases}
 \sqrt{q_0+t_0^2/\rho},&t_*=0,\\
 |t_0|+\sqrt{q_0(1-\rho)},
   &0<\rho<1,\ |t_0|>\rho\sqrt{q_0/(1-\rho)} .
 \end{cases} \tag{14}
\]

在分支交界处两式一致。这里给出的是一个最优解：\(\ker H\) 中的自由方向，以及 \(\rho=1,q_0=0\) 的平坦区间，都可能导致不唯一。没有同时声称该解最小化欧氏编辑范数；若需要第二级目标，应另行明确。

## 5. 显式的全局最优性下界

定义凸紧集合

\[
 \mathcal K=\{s\beta+Q^{1/2}u:\ |s|\le1,\ \|u\|\le1\}.
\]

由 Cauchy–Schwarz 不等式，

\[
 R(w)=\max_{g\in\mathcal K}g^\top w. \tag{15}
\]

若找到 \(g\in\mathcal K\cap\operatorname{ran}A^\top\)，令
\(\lambda=(A^\top)^\dagger g\)，则任一可行 \(w\) 都满足

\[
 R(w)\ge g^\top w=\lambda^\top b. \tag{16}
\]

以下构造使得在上面的 \(w_*\) 处取等号。因此 (16) 可以独立验证全局最优值，无需依赖求解器报告。

记 \(q_*=w_*^\top Qw_*\)、\(t_*=\beta^\top w_*\)。若 \(q_*>0\)，取

\[
 g=s\beta+Qw_*/\sqrt{q_*}, \tag{17}
\]

其中：

- \(a_0\ne0\) 的分支取 \(s=0\)；
- \(a_0=0,\rho=0\) 的分支取 \(s=\operatorname{sign}(t_0)\)；
- \(\rho>0,t_*\ne0\) 取 \(s=\operatorname{sign}(t_*)\)；
- \(\rho>0,t_*=0\) 取 \(s=t_0/(\rho\sqrt{q_*})\)。

最后一种情形有
\(|t_0|\le\rho\sqrt{q_0+t_0^2/\rho}\)，恰由 (12) 的 \(t_*=0\) 条件保证，故 \(|s|\le1\)。其他情形也显然满足。令 \(u=Q^{1/2}w_*/\sqrt{q_*}\)，有 \(\|u\|=1\)，所以 \(g\in\mathcal K\)。

对于所有上述分支，(5)、(7)、(12)、(13) 逐一给出

\[
 N^\top g=0,\qquad g^\top w_*=R_*.
\]

于是 \(g\in(\ker A)^\perp=\operatorname{ran}A^\top\)，(16) 的下界恰好等于已构造的上界。

若 \(q_*=0,R_*=0\)，取 \(g=0\) 即可。若 \(q_*=0,R_*>0\)，只剩两种情形：

1. \(\rho=0,a_0=0\)。取 \(g=\operatorname{sign}(t_0)\beta\)，因 \(a=0\) 而有 \(N^\top g=0\)。
2. \(0<\rho<1,q_0=0\)。此时 \(t_*=t_0\ne0,w_*=\bar w\)。取
   \[
   g=\operatorname{sign}(t_0)(\beta-QNH^\dagger a). \tag{18}
   \]
   写 \(u=-\operatorname{sign}(t_0)Q^{1/2}NH^\dagger a\)，有
   \(\|u\|^2=a^\top H^\dagger a=\rho<1\)，故 \(g\in\mathcal K\)；
   \(N^\top g=\operatorname{sign}(t_0)(a-HH^\dagger a)=0\)。
   因 \(Q\bar w=0\)，仍有 \(g^\top w_*=|t_0|=R_*\)。

这覆盖了全部退化情形。可行性、上界与同值下界共同构成完整的最优性证明。

## 6. 对已完成三维实验的解析解释

此前唯一一次 4,096 步 PDHG 实验的条件为

\[
 A=\begin{pmatrix}1&0&0\\ 3/2&-1/2&0\end{pmatrix},\quad
 b=\binom01,\quad
 \beta=e_1,\quad Q=3I-\mathbf1\mathbf1^\top.
\]

此时

\[
 w_0=(0,-2,0)^\top,\quad N=e_3,\quad H=2,\quad c=2,
\]

所以

\[
 \bar w=(0,-2,-1)^\top,\quad q_0=6,\quad a=0,\quad t_0=0.
\]

公式 (9) 直接给出 \(w_*=(0,-2,-1)^\top,R_*=\sqrt6\)。欧氏最小编辑 \(w_0\) 的结构风险平方为 \(8\)。因此平方风险上界由 \(8\) 降到 \(6\)，降幅为 \(25\%\)。这是该结构域的理论风险及相应 KL 上界变化，不是实际 token KL 降低 \(25\%\) 的测量。

显式下界也很简单：

\[
 g=Qw_*/\sqrt6=(3,-3,0)^\top/\sqrt6,\quad
 \lambda=(-6,6)^\top/\sqrt6.
\]

直接有 \(A^\top\lambda=g\)、\(b^\top\lambda=\sqrt6\)。上述推导使用同一已公开 toy 的精确数值解释其最优值，没有新增实验，也没有将同一次实验重复计入完成数量。

## 7. 执行与去中心化接口

闭式公式使单读出头的求解不再需要按 PDHG 迭代寻找最优点。真正执行仍需完整的数据与数值契约：

1. 固定 \(A,b,Q,\beta\) 的来源、轴顺序、特征精度和硬约束含义。若从 LayerNorm 得到 \(Q\)，必须使用实际的 \(\gamma,\beta\)；只有它们的文件哈希不等于已经获得其数值。
2. 判定 \(AA^\dagger b=b\)、核空间与 \(a_0=0,\rho=0,\rho=1\) 所在分支。接近秩亏或阈值时，浮点近似不能直接冒充精确等式。
3. 对存储后的实际权重检查硬约束残差和结构风险。公式中精确可行的实数权重经过 F32 舍入后，仍可能不再满足原等式。
4. 以 (16) 的可行下界和实际权重的上界比较最优性差距。若只能获得近似 \(g,A^\top\lambda\)，需要独立残差界；不能仅凭“距离很小”声称精确最优。

列块、局部充分统计量和读出适配器可以分布在不同 Hepta cell 上；但 \(A^\dagger\)、\(\ker A\)、\(H^\dagger\) 通常涉及全局耦合。这个闭式解本身没有消除跨节点通信，也没有证明去中心化实现比集中实现更快。对于已准备的真实 \(1\times768\) 读出行，只有把其实际特征与风险契约接上之后，才能判断本结论的直接适用性。本文没有在该 checkpoint 上执行新的编辑。

## 8. 与原研究目标的关系及来源

本文解决“已知线性读出约束与结构风险时，如何直接选出一个最优权重编辑”的子问题。它使用二次投影、半正定最小二乘和一维凸优化的组合，不把这些基础运算当作新的数学原理。

原始 input 与最终 solution 通常只给出整个非线性网络的边界观测，不能据此获得 (2) 的固定特征或识别历史权重。FBSDE 的状态、伴随变量、终端条件和共享参数实现仍须满足已另行推导的条件。即使编辑解唯一，也不等于历史预训练参数唯一。

与本文直接相连的固定版本：

- [结构保留 minimax 定理，f54e5b9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f54e5b9591ab161fefc7f462a88c2d933437fb66/research/pft_inverse_boundary_20261231_debb7f791085/theory/structural_retention_minimax_v1/PROTECTED_LAYERNORM_MINIMAX_ZH.md)。
- [多读出联合 PDHG 定理，9355d04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9355d04a20fb01f4f409273512d180acd25a046a/research/pft_inverse_boundary_20261231_debb7f791085/theory/decentralized_structural_solver_v1/DECENTRALIZED_STRUCTURAL_PDHG_ZH.md)。
- [已完成的有限 PDHG 实验与精确结果，d5062be](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d5062be761f0bda6b30b779f6c601c5d957ef37d/research/pft_inverse_boundary_20261231_debb7f791085/theory/decentralized_structural_solver_v1/finite_qualification_v1)。
- [共享权重实现与 FBSDE 边界条件，d2490d4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2490d447da482564f5e52b85dbfd90ddc290820/research/pft_inverse_boundary_20261231_debb7f791085/theory/fbsde_hard_endpoint_v1/FBSDE_TO_SHARED_WEIGHT_REALIZATION_ZH.md)。

