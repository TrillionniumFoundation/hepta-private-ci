# 两原子 NDU 的全实轴单调界与生成时钟一致性

## 范围

本文是固定 law、固定偏好系数下的实数推导，不改变已冻结的任何 N2 / N7 候选、protocol、评分函数或 native adapter。实际源的 native driver 仍使用 h=1、continuation box [-0.35,1]，费用位置也保持原合同。本文没有生成模型、native、codec、目标、优化器或数值资格调用。

推导对应原 \(\rho y+\kappa y^3+A\tanh^2z\) 结构。原代码可核来源包括：modal_native_adapter.py 的 SHA256 84c3c523b6a80924732713cb773997f8fb3f162f0aac529e7099298422b5fedc；ndu_weighted_driver.py 的 SHA256 12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd。该实现不因本文而变成一般 h 的连续时间求解器。

## 命题一：唯一性、全实轴单调与收缩

取两原子权重 \(w_-,w_+>0\)、\(w_-+w_+=1\)，增量差 \(d=x_+-x_-\ne0\)，步长 \(h>0\)，固定 \(\rho>0,\kappa\ge0,A\ge0\)。定义

\[
m=w_-v_-+w_+v_+,\qquad z=(v_+-v_-)/d,
\]

并令 \(C_h(v_-,v_+)=y\) 是唯一实根

\[
(1+h\rho)y+h\kappa y^3=m-hA\tanh^2z. \tag{1}
\]

左边导数 \(D=1+h\rho+3h\kappa y^2>0\)，且值域为整个实数轴。因此任意实数两个 continuation 都存在唯一根。隐函数求导给出

\[
\partial_- C_h={w_-+hA s(z)/d\over D},\qquad
\partial_+ C_h={w_+-hA s(z)/d\over D},\quad
s(z)=2\tanh z\,\operatorname{sech}^2z.
\]

令 \(u=\tanh z\in(-1,1)\)，则 \(s=2u(1-u^2)\)。在闭区间求极值，导数 \(2-6u^2=0\)，得

\[
\sup_{z\in\mathbb R}|s(z)|={4\over3\sqrt3}.
\]

因此与 continuation 宽度无关的充分条件为

\[
{4hA\over3\sqrt3\,|d|}<\min(w_-,w_+),
\]

等价的无平方根严格不等式为

\[
16(hA)^2<27\min(w_-,w_+)^2d^2. \tag{2}
\]

条件 (2) 成立时两个子值导数在整个 \(\mathbb R^2\) 严格为正。并且

\[
\partial_- C_h+\partial_+ C_h={1\over D}\le {1\over1+h\rho}.
\]

沿两输入点之间线段积分，得到全局 sup-norm 界

\[
|C_h(v)-C_h(\widetilde v)|
 \le {1\over1+h\rho}\|v-\widetilde v\|_\infty. \tag{3}
\]

这是同 law、同 coefficients、同 h、同增量的比较。把 encoder / state / policy / probability / preference 参数也改动时，不能直接套 (3)；这些改变是额外算子误差或完整链式导数的一部分。

条件 (2) 是充分条件，不是声称每个具体子值处的必要条件。等号情形可得非严格单调，但本文不用它代替严格准入。原 whole-box 条件用 \(|\tanh z|\le |z|\) 得到含 continuation 宽度的界；这里利用饱和导数的精确最大值，提供另一条全实轴的实数充分条件。

## 命题二：理想两原子 Brownian 增量的统一步长范围

对 \(p=w_+\in(0,1)\)，取

\[
x_-=-\sqrt{hp/(1-p)},\qquad
x_+=\sqrt{h(1-p)/p}.
\]

这给出 \(E[x]=0\)、\(E[x^2]=h\)，且

\[
d^2={h\over p(1-p)}.
\]

设 \(m_p=\min(p,1-p)\)、\(M_p=\max(p,1-p)\)。条件 (2) 化为

\[
16hA^2M_p<27m_p. \tag{4}
\]

若 \(p\in[1/16,15/16]\)、\(0\le A\le1/4\)，则所有

\[
0<h<9/5
\]

都满足 (4)。更直接地，原无根号差的下界为

\[
27m_p^2d^2-16(hA)^2
 \ge {9h\over5}-h^2
 =h(9/5-h)>0.
\]

故理想实数两原子算子在 h=1 时有至少 \(4/5\) 的该平方量差。这个数字是针对 (2) 左右差的无量纲实数界，不是 continuation 导数的直接下界，也不是当前浮点程序的观测值。

实际 native 源先产生 binary64 的 p、1-p 和平方根增量字值，并在 native 内做自己的均值/协方差计算。要将 (2) 应用于“这些字值作为实数”的参考算子，应先精确规范化实际两个正 raw weights，再用实际增量字值的差求有理平方。虽然 (2) 的核验本身只需有理数运算，本文没有运行该数据核验，更没有把理想 Brownian 等式追溯强加给浮点字值。原代码仍可拒绝 box 外的 continuation，不能把数学全域结论当成实现已接受全域。

## 命题三：正确的 h 缩放给出 BSDE / HJB 的局部一致性

以下仅说明标量 Brownian、单个光滑候选函数的局部一致性。设 \(p\) 有统一正下界且远离1，\(b,\sigma\) 在当前状态有界，令

\[
X_\pm=x+b h+\sigma x_\pm,\qquad
v_\pm=V(t+h,X_\pm).
\]

假设 \(V\) 在当前点邻域内属于 \(C^{2,4}\)，相关时间、空间及混合导数局部有界；系数在此局部一致性比较中固定。因两原子的一阶矩为0、二阶矩为h、三阶绝对矩为 \(O(h^{3/2})\)，

\[
E[v]=V+h\big(V_t+bV_x+\tfrac12\sigma^2V_{xx}\big)+O(h^{3/2}),
\qquad
z=\sigma V_x+O(\sqrt h).
\]

将这些式子代入 (1)，利用严格单调的左边先得 \(C_h(v)=V+O(h)\)，继而

\[
{C_h(v)-V\over h}
 =
 V_t+bV_x+\tfrac12\sigma^2V_{xx}
 -\rho V-\kappa V^3-A\tanh^2(\sigma V_x)+O(\sqrt h).
\]

因此当 \(V=C_h(v)\) 时，对应的局部 PDE 为

\[
V_t+bV_x+\tfrac12\sigma^2V_{xx}
 -\rho V-\kappa V^3-A\tanh^2(\sigma V_x)=0.
\]

增加固定 running utility \(\ell(t,x,a)\) 时，(1) 的右边增加 \(h\ell\)，PDE 相应增加 \(\ell\)。引入控制后还需要对合法控制取上确界；这一步不自动给出共享神经网络参数类中的全局最优。

若 p=1/2，奇数矩消失；在更强光滑性下可以得到更高阶局部截断误差，但本文不把它当作一般 p 的阶数。这里只证明局部一致性，不证明有状态插值、停止、跳跃、可变控制、无界状态或共享网络时的全局收敛。后者仍须稳定性、比较原理、适当状态近似和可拼接控制类等独立条件。

## 费用、生成时钟和现有代码的分界

连续 running 费用应按真实所用时钟缩放。若 \(\ell\) 每单位逻辑时间计价，单步是 \(h\ell\)；若按模态工作量计价，需要 \(h\sum_m\kappa_m r_m\) 或明确的实际离散 work。不可把原固定1步 normative fee 在 h 变小时保持不变，然后声称收敛到同一连续 running 成本。真正一次性的启动/切换费用属于 impulse 或 stopping 结构，也不应被机械乘 h。

同一个有限 h 下，把费用放进 nonlinear C0 的 continuation、C0 方程右边或在 C0 之后扣除是不同目标。对于有界 predictable running 费 h c，合适条件下这些形式可能有同一一阶极限；这不允许在当前冻结 h=1 实验中挪动 terminal/current/dynamic_root/critic 费用。

模态生成时钟 \(ds_m=r_mdt\) 时，扩散强度是 \(\sqrt{r_m}\)。因此 NDU 的 z、law、h 和生成过程的噪声必须共享明确的时钟。当前源明确标记 h1_model_reference_not_QVI_or_wall，不能据此断言它已等同于物理 QVI tick、GPU wall time 或一般可调生成时钟。

本文提供一个可核验的下一步设计约束：新 profile 应显式记录 h、实际 raw law、增量字值、费用时钟与 C0 参数，并分别实现 forward 和完整 pullback。已有原 profile、科学候选和 T 屏障保持其冻结定义。
