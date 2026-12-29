# 冻结离散 NDU 的扩散局部极限、STOP 障碍及真实状态接合

状态：独立 SOURCE_ONLY 数学稿。本文不改旧 Bellman 稿、固定两期模型、HIA 叶、Torch 适配器或任何已保存实验。全文没有执行模型、forward/backward、数值参考、solver、H 或新的资格菜单；没有写普通 Git refs。网页读取仅用于核对末尾两篇原始数学文献。式中的运算是实数数学，不宣称当前 binary64 实现已经满足渐近误差要求。

## 1. 结论与本稿固定的目标

令 h>0 为固定归一化物理时间步，偏好参数为 ρ>λ≥0、β≥0，定义

\[
A(v)=\rho v+\lambda\log\cosh v,\quad H_h(v)=v+hA(v),
\tag{1}
\]

\[
F_h(Y)=\mathbb E[Y]-\beta h\left(\sqrt{1+\operatorname{Var}(Y)/h}-1\right),
\quad Q_h^u\phi=H_h^{-1}\{F_h(Y_h^u)-hc(t,z,u)\},
\tag{2}
\]

其中所有期望和方差都是同一实际公共信息下的条件量，\(Y_h^u=\phi(t+h,Z_{t+h}^{t,z,u})\)。动作 u 在本小步开始前选择，并在该步内保持。下一状态来自声明的受控扩散

\[
dZ_s=b(s,Z_s,u)\,ds+\sigma(s,Z_s,u)\,dW_s,\qquad
a=\sigma\sigma^\top.
\tag{3}
\]

在 §2 的一致条件下，局部结论是

\[
\boxed{\displaystyle
\frac{Q_h^u\phi(t,z)-\phi(t,z)}{h}\longrightarrow
\phi_t+\mathcal L^u\phi-c-\rho\phi-\lambda\log\cosh\phi
-\beta\bigl(\sqrt{1+\Gamma^u\phi}-1\bigr)},
\tag{4}
\]

\[
\mathcal L^u\phi=b^u\!\cdot D\phi+\tfrac12 a^u\!:\!D^2\phi,
\qquad \Gamma^u\phi=D\phi^\top a^uD\phi=\|\sigma^{u\top}D\phi\|^2.
\tag{5}
\]

收敛局部一致于允许的 u，因此也可对本步冻结动作取 sup。若 STOP 的公共价值是固定函数 G，候选连续时间方程为

\[
\boxed{\displaystyle
\max\!\left\{G-V,\;
V_t+\sup_{u\in U(t,z)}\left[
\mathcal L^uV-c^u-\rho V-\lambda\log\cosh V
-\beta\bigl(\sqrt{1+\|\sigma^{u\top}DV\|^2}-1\bigr)
\right]\right\}=0.}
\tag{6}
\]

式(4)是本文直接证明的局部一致性；式(6)是与此一致的 STOP 障碍问题。将一个实际离散算法的值函数证明收敛到(6)，或证明(6)就是某个全部连续时间控制类的值，还分别需要 §7 的数值条件和 §6 的动态规划/策略近似条件。本稿不把这些尚未验证的条件写成已通过。

固定八事件、两期 h=0.5 的原控制模型保持原目标。它的有限菜单、实数包围或同次 Torch/HIA 接合，并不是 h→0 的扩散极限定理。

## 2. 完整前件：公共过滤、动作与光滑性

### 2.1 用于局部定理的一组充分条件

以下条件是足够条件，不宣称最弱。

1. 在固定概率空间和公共过滤 \((\mathcal G_s)\) 上，W 是标准 r 维 Brownian motion，Z 是适应的 d 维状态。b、σ、c 不依赖待比较的价值函数，也不在每次 backup 时重新训练。给定当前公共状态后，(3)的条件转移核确定；若它不确定，必须增加状态或明确条件于完整公共历史，不能偷偷作 Markov 化。
2. 先在远离终端及物理边界的紧集 K 上工作。U 为固定紧动作集；b、σ、c 对 (t,z,u) 联合连续，b、σ 对 z 一致 Lipschitz，且本节可直接取全局有界。由此 SDE 有唯一非爆炸解。对状态依赖 U(t,z)，需另给局部可行图/选择连续性，使下列 sup 和极限仍成立；不能仅写一个动作标签。
3. 所需四阶估计明确为
   \(\sup_{(t,z)\in K,u}\mathbb E\sup_{0\le s\le h}|Z_{t+s}-z|^4\le C_Kh^2\)。
   全局有界系数下，由漂移积分的四阶界 O(h⁴) 和鞅积分的四阶界 O(h²)可得。若改用线性增长/局部系数，必须另外证明定位尾项和相应一致可积性；本文没有把本节的有界证明直接外推过去。
4. \(\phi\in C_b^{1,4}\)：φ、一次时间导数及至四阶空间导数有界，所用导数在紧集上一致连续。时间有更高光滑性也可；不要求真实最优 V 本身有这些导数。φ 是用于局部一致性/黏性解的测试函数。
5. ρ、λ、β 是固定有限参数，ρ>λ≥0。c 是完整新增成本的单位时间率；(2)使用 hc。若实际完整一阶成本是 \(hc+o(h)\)，这里的 o(h) 指同一 driver RHS 的条件标量余项具有一致绝对界；它须对 K、u 一致。随机未结算费用不能未经联合 law 论证就用这个标量替代。后文的负值域稳定性另使用 c≥0。
6. 所有 o(h) 和矩估计必须对声明的动作类一致。u 在开始时 \(\mathcal G_t\)-可测、随后冻结；不允许根据尚未披露的 W 增量、隐藏 outcome 或 source 标签选 u。此局部定理没有覆盖步内随新观测任意切换的全部策略。

在条件于 \(\mathcal G_t\) 后的确定状态 (t,z,u) 上证明即可；有非平凡初始公共 σ-域时，结论是相应条件核的结论，不能把条件期望换成无条件混合后仍声称保持原信息结构。

### 2.2 四阶矩与一致可积性的实际作用

由 φ 的有界一阶导数，

\[
|\phi(t+h,Z_{t+h})-\phi(t,z)|
\le C\{h+|Z_{t+h}-z|\}.
\]

因此归一化增量 \(X_h=(Y_h-\phi(t,z))/\sqrt h\) 的四阶矩一致有界。\(\{X_h^2\}\) 一致可积：对 R>0，\(\mathbb E[X_h^2;X_h^2>R]\le\mathbb E X_h^4/R\)。这排除由罕见大跳贡献二阶量、却在分布极限中丢失方差的错误。

本证明使用的 Itô 积分二阶/四阶可积性由上述条件保证。若只给弱收敛、逐动作的均值收敛或“embedding 看起来平滑”，均不足以替代这些条件。

## 3. 均值与完整方差的局部极限

记

\[
r(s,x,u)=\phi_t(s,x)+b(s,x,u)\cdot D\phi(s,x)
+\tfrac12a(s,x,u):D^2\phi(s,x),
\quad q(s,x,u)=\sigma(s,x,u)^\top D\phi(s,x).
\]

Itô 公式逐路径给

\[
Y_h-\phi(t,z)=D_h+M_h,
\quad D_h=\int_t^{t+h}r(s,Z_s,u)\,ds,
\quad M_h=\int_t^{t+h}q(s,Z_s,u)\cdot dW_s.
\tag{7}
\]

\(\mathbb E M_h=0\)。连续性、动作一致性及小步四阶界使
\(\sup_{K,u}|h^{-1}\mathbb E D_h-r(t,z,u)|\to0\)。例如先在一个固定空间小邻域用一致连续性控制 r 的变化，邻域外用四阶 Markov 界控制概率，再令邻域半径缩小。于是

\[
\mathbb E Y_h=\phi(t,z)+h\{\phi_t+\mathcal L^u\phi\}(t,z)+o_K(h).
\tag{8}
\]

同样由 Itô 等距，

\[
\mathbb E M_h^2
=\mathbb E\int_t^{t+h}\|q(s,Z_s,u)\|^2ds
=h\|q(t,z,u)\|^2+o_K(h).
\tag{9}
\]

有界 r 给 \(\mathbb E D_h^2=O_K(h^2)\)，而 \(\mathbb E M_h^2=O_K(h)\)。故

\[
\operatorname{Var}(Y_h)
=\mathbb E M_h^2+\operatorname{Var}(D_h)+2\mathbb E[D_hM_h],
\quad |\mathbb E[D_hM_h]|\le O_K(h^{3/2}).
\]

因此

\[
\boxed{\displaystyle
\operatorname{Var}(Y_h)/h=\Gamma^u\phi(t,z)+o_K(1).}
\tag{10}
\]

这里采用同一完整条件 law 的方差，包含漂移/噪声可能的相关性；交叉项只是按上面的阶数消失，没有被先假定为独立。当前公共状态不是另一个随机噪声项；应先条件化，再做(7)–(10)。

### 3.1 直接用于有限转移链的矩合同

若下一版本不用精确 SDE 转移，而用正概率的离散 Markov 增量 ξ_h，以下一致矩合同足够得到相同的(8)、(10)：

\[
\mathbb E\xi_h=h b^u+o_K(h),\quad
\mathbb E[\xi_h\xi_h^\top]=h a^u+o_K(h),\quad
\mathbb E|\xi_h|^4\le C_Kh^2.
\tag{11}
\]

均值由二阶 Taylor 式得出，其三阶余项期望为 O(h^{3/2})。对方差，只需把 φ 的增量写成 \(D\phi\cdot\xi_h+R_h\)，其中 \(\mathbb E R_h^2=O(h^2)\)；然后用 Cauchy 控制交叉项。(11)中的第二矩是整矩阵，不能只校验对角线。概率必须非负、总质量为一；浮点归一误差与近似矩误差另须计入实际 scheme。

一个固定分支概率、固定 O(1) 后继值差的事件树，一般有 Var(Y_h)=O(1)，不满足(10)。这时每单位时间的风险项 \(\beta(\sqrt{1+\operatorname{Var}/h}-1)\) 可能发散。把原八事件的 h 标签改小，不能制造扩散极限。若存在 O(h) 概率的真实大跳，四阶矩通常是 O(h)；其生成元含非局部跳跃项，也不能沿用本文的纯扩散结论。

## 4. 风险与隐式逆的严格展开

令 \(r_*(s)=\sqrt{1+s}-1\)，s≥0。其导数不大于 1/2；于是(10)给

\[
F_h(Y_h)=\phi+h\left\{\phi_t+\mathcal L^u\phi
-\beta\bigl(\sqrt{1+\Gamma^u\phi}-1\bigr)\right\}+o_K(h).
\tag{12}
\]

没有把该风险项近似成 \(\beta\Gamma/2\)；后者还需另外的 Γ→0 小风险幅度条件，而不是单凭 h→0。

对全部实数 v，

\[
H_h'(v)=1+h(\rho+\lambda\tanh v)
\ge1+h(\rho-\lambda)>0.
\tag{13}
\]

H_h 两端分别趋于 ±∞，故有唯一全局递增逆，逆的 Lipschitz 常数不超过 \(\kappa_h=[1+h(\rho-\lambda)]^{-1}\)。设右端 \(R_h=\phi+hK+o(h)\)，\(v_h=H_h^{-1}(R_h)\)。先用逆 Lipschitz 性得到

\[
|v_h-\phi|\le\kappa_h|R_h-H_h(\phi)|=O_K(h),
\]

再用原方程直接相减：

\[
\frac{v_h-\phi}{h}=\frac{R_h-\phi}{h}-A(v_h)
\longrightarrow K-A(\phi).
\tag{14}
\]

A 全局 Lipschitz 常数至多 ρ+λ，故该极限同样一致；不预先假设一个未知根具有可微展开。把(12)和成本 −hc 代入(14)，即得(4)。若 u 的局部一致误差是 ε_h→0，则
\(|\sup_u (Q_h^u\phi-\phi)/h-\sup_u\mathcal K^u\phi|\le\epsilon_h\)，其中 \(\mathcal K^u\phi\) 是(4)右端。

机器实现若只接受 \([-B,0]\) 内的根，这个全局实数逆证明不会自动扩大其接口。数学 STOP backup 中某动作可给出低于 −B 的值；只有真实 RHS 被证明不大于 H_h(−B)，才能据 G≥−B 安全判定该动作被 STOP 支配。不能把数值拒绝、预算不足或未知返回擅自当作被支配动作。

## 5. 跨模态协方差：两处都必须保留

将 Z 分块为各模态 Z^(m)，把 a 分成 a_mn。则

\[
\Gamma^u\phi=\sum_{m,n}(D_m\phi)^\top a_{mn}^uD_n\phi,
\qquad
\mathcal L^u\phi=\sum_m b_m^u\cdot D_m\phi
+\tfrac12\sum_{m,n}a_{mn}^u:D^2_{mn}\phi.
\tag{15}
\]

既不能在风险项删 m≠n，也不能在均值生成元删混合二阶导数。Brownian 各驱动维可以独立，但 σ 的不同行共享这些驱动，模态增量一般不独立。

严格反例：令 \(dZ_1=dW,dZ_2=dW\)，并取有界光滑
\(\phi(z)=-B/2+\varepsilon\tanh(z_1-z_2)\)，0<ε≤B/2。从 z1=z2 出发，差值始终为零，所以 Y_h 恰为常数，真实 Γ=0。此时 \(D\phi=(\varepsilon,-\varepsilon)\)，\(a=\left(\begin{smallmatrix}1&1\\1&1\end{smallmatrix}\right)\)。把 a 错换成 diag(1,1)，会得到 Γ_wrong=2ε²，并凭空多减 \(\beta(\sqrt{1+2\varepsilon^2}-1)\)。这完全位于 \([-B,0]\) 和 C_b 光滑范围内。

固定实数 V 时若参数改变真实 a，风险方向导数中还包含
\[
d\Gamma=2(DV)^\top a\,D(dV)+(DV)^\top(da)DV,
\quad d\{\beta r_*(\Gamma)\}=r_*(\Gamma)d\beta+
\frac{\beta\,d\Gamma}{2\sqrt{1+\Gamma}}.
\tag{16}
\]
所以只传播某个 embedding 的 cotangent、遗漏真实 law/σ 的参数路径，也不是完整控制参数梯度。本文没有把 Brownian 鞅系数 \(\sigma^\top DV\) 当成神经参数梯度。

## 6. STOP、终端与控制类：从局部算子到方程

取 T<∞，先在网格 t_n=nh、Nh=T 上定义一个明确的离散问题：

\[
V_h(T,z)=G_T(z),\qquad
V_h(t_n,z)=\max\{G(t_n,z),\sup_{u\in U(t_n,z)}Q_h^uV_h(t_n,z)\}.
\tag{17}
\]

G 和 G_T 是同一固定真实目标的公共 STOP/终端估值，不随当前求值函数或训练损失任意变化。T 时强制结算；为连续边界解可取 G(T,·)=G_T，并要求相应连续相容性。若 STOP 仍有未知 assessment、随机费用或后续时长，必须先声明其完整条件结算算子；不能把未公开的 realized outcome 直接放进 G。

用与(17)完全等价的标准化残差

\[
\min\left\{V_h-G,\frac{V_h-\sup_uQ_h^uV_h}{h}\right\}=0
\tag{18}
\]

代入光滑测试函数及(4)，得到

\[
\min\{V-G,\;-V_t-\sup_u[\mathcal L^uV-c^u-A(V)
-\beta(\sqrt{1+\Gamma^uV}-1)]\}=0,
\tag{19}
\]

即(6)。在继续区 V>G，继续表达式等于零；在停止区 V=G，该表达式不大于零。符号与“控制者最大化价值”一致。若 V 不光滑，(19)以触碰测试函数的黏性意义解释，不能对 STOP/action 切换面直接使用单一分支的普通 Hessian 或梯度。[R2]

由 A′≥ρ−λ>0，(19)的继续部分对值变量具有正确的 proper 单调方向；a 为半正定，负 trace 部分具有退化椭圆方向。这些结构有利于比较原理，但不代替具体状态约束、边界和系数条件的核验。

### 6.1 连续控制值的解释仍有额外前件

局部定理只对一步冻结 u 成立。若把 V 解释为允许任意公共适应控制和停止时间的最优值，还需：该递归目标的连续时间定义、动态规划原理、允许的公共策略可拼接，以及冻结网格动作/网格 STOP 对声明控制类的有效近似。步内根据新观察改变动作的策略，不由 §2 的单个冻结 u 展开直接涵盖。共用同一个神经 θ 的策略族也通常不允许逐状态任意拼接；无限制 HJB 值至多是该受限族的上界。

一个相容的固定策略连续递归候选，其平滑 Markov 解沿轨迹满足

\[
dV_s=\{A(V_s)+c_s+\beta(\sqrt{1+\|Q_s\|^2}-1)\}\,ds+Q_s\cdot dW_s,
\quad Q_s=\sigma_s^\top DV(s,Z_s).
\tag{20}
\]

若采用 BSDE 约定 dV=−f ds+Q dW，则 f=−A−c−β(√(1+||Q||²)−1)。这是由本稿符号推得的候选，不是现有离散叶已经实现的连续 BSDE，也不单独建立控制/反射 STOP 的存在定理。

### 6.2 边界必须是物理边界

预算 R 的可行性决定动作集合，deadline T 决定强制结算；两者都不能由 actor 自行重置。若 R=0 仅允许 STOP，就赋相应 STOP 边界。若仍允许零资源动作，必须保留这些真实动作。若扩散能到达受限状态边界，则需规定吸收、反射、退出结算或 viable/state-constraint 条件；各自的 PDE 边界不同。本文的内部展开没有证明它们等价。

### 6.3 纯 idle 与原有限步阈值一致

对不改变信息、物理状态、后续可行菜单或 terminal 的真正 idle，取常数 continuation v∈[−B,0]，Γ=0、L v=0。继续的一阶增量为 −c−A(v)。故全域不提高价值的充要条件仍为

\[
c\ge\max_{v\in[-B,0]}\{-A(v)\}
=\rho B-\lambda\log\cosh B.
\tag{21}
\]

最后一步来自 b↦ρb−λlogcosh b 严格递增。它与原离散逆的精确条件一致，不是另换成本单位。若等待改变成功率、披露信息、生成状态或 deadline 后继，它就不属于该纯 idle 类。有限 horizon 的 STOP 由(17)强制；收缩自身不证明某个无穷 horizon 问题会在有限时刻停止。

