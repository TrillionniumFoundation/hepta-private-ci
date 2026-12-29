# h-scaled 连续 NDU：有界 BSDE 适定性与经典 HJB 验证

## 0. 精确结论

本稿研究固定有限时域的实数模型
\[
f(t,x,a,y,z)=\ell(t,x,a)-\beta(t,x,a)y-\kappa(t,x,a)y^3
-\nu(t,x,a)\sum_{j=1}^{m}\tanh^2(z_j).
\tag{0.1}
\]
在以下条件下，每个 admissible 控制有唯一 \(S^\infty\times H^2\) BSDE 解。若终值绝对值不超过 M、运行项绝对值不超过 L，则
\[
|Y_s|\le M+L(T-s).
\tag{0.2}
\]
证明使用保号 y 截断、显式压缩映射和确定性障碍，再用 Itô 与正的线性表示完成经典 HJB 上界和 admissible argmax 反馈等号。

这不是一般 DPP、粘性比较或经典解存在性的证明；不将硬 codec 终值假定为光滑，不改现有 F64 实验的系数、duration、费用或结果。无新模型/native/codec/目标/数值作业或 Git 写入。标准 Brownian 鞅表示、Itô、Novikov/Girsanov 是概率基础；Lipschitz BSDE 与比较的原始研究定位见 [R1,R2]，可测选择见 [R3]。下面写出该 driver 所需的完整应用证明。

## 1. 全部模型假设

固定 \(T>0\)，状态维 d、Brownian 维 m。对确定起点 \((t,x)\)，使用 \([t,T]\) 上 m 维 Brownian 增量的完备右连续自然滤过，起点增量为零。因此起始 σ-域除零测集外平凡，\(Y_t\) 有确定版本。

A 为非空紧度量空间。\(\mathcal A_t\) 包含所有 A 值渐进可测控制过程；不能预知未来噪声或终端随机量。给定 a，状态为
\[
X_s=x+\int_t^s b(r,X_r,a_r)dr+\int_t^s\sigma(r,X_r,a_r)dW_r.
\tag{1.1}
\]
b、σ 联合 Borel、对 \((x,a)\) 连续，统一有界，并对 x 一致 Lipschitz：
\[
|b|+\|\sigma\|_F\le B,\quad
|b(t,x,a)-b(t,x',a)|+\|\sigma(t,x,a)-\sigma(t,x',a)\|_F
\le K_X|x-x'|.
\tag{1.2}
\]
这些是足够而非最弱条件。对每个已给定的渐进 a，Picard 迭代的相邻均方上确界差满足
\(D_{n+1}(s)\le C\int_t^sD_n(r)dr\)（Doob 与 Cauchy–Schwarz），迭代产生阶乘分母。平方根误差可求和，得到连续强解；同一估计与 Gronwall 给唯一性。系数有界给二阶矩界。

\(g:\mathbb R^d\to\mathbb R\) Borel、\(|g|\le M\)。\(\ell,\beta,\kappa,\nu\) 联合 Borel、对 \((x,a)\) 连续，满足
\[
|\ell|\le L,\quad0\le\beta\le\bar\beta,\quad
0\le\kappa\le\bar\kappa,\quad0\le\nu\le\bar\nu<\infty.
\tag{1.3}
\]
它们是比较控制时固定的外生函数。状态/动作可经该固定函数改变系数，但不能自由重训评价函数后仍称同一问题。它们不再依赖未知 Y/Z，除了 (0.1) 明写的形式。

多维风险固定为分量和 \(\mathcal R(z)=\sum_j\tanh^2z_j\)，不是 \(\tanh^2\|z\|\) 或 \(\|\tanh z\|\)。它一般不具有 Brownian 坐标旋转不变性；噪声通道和 σ 的列坐标是模型的一部分，单给 \(\sigma\sigma^\top\) 未必确定该 driver。m=1 才与原标量风险完全一致。

记 \(f_s^a(y,z)=f(s,X_s,a_s,y,z)\)、\(\xi=g(X_T)\)。所求为
\[
Y_s=\xi+\int_s^Tf_r^a(Y_r,Z_r)dr-\int_s^TZ_r^\top dW_r.
\tag{1.4}
\]
\(S^\infty\) 指连续适应且有确定本质上界的 Y，\(H^2\) 指
\(\mathbb E\int_t^T\|Z_s\|^2ds<\infty\)。唯一性限于这个有界解类。

若应用只允许较小的观测滤过，须相应限制 \(\mathcal A_t\)。下述逐控制适定性与 HJB 上界仍成立；达到等号的状态反馈还须使用允许观测的 X 或已证明充分的滤波状态。本文不把隐藏目标加入控制可见信息。

## 2. 截断后的存在性

\[
0\le\mathcal R(z)\le m,\qquad
|2\tanh z_j\,\operatorname{sech}^2z_j|\le4/(3\sqrt3).
\]
因此风险项对 Euclidean z 全局 Lipschitz，常数
\[
L_z=4\bar\nu\sqrt m/(3\sqrt3).
\tag{2.1}
\]
而 \(\partial_yf=-\beta-3\kappa y^2\le0\)。tanh 的平方仍有界、全局 Lipschitz，不是无界 quadratic-z driver。

令 \(K=M+LT\)，取 \(R>K\)，保号截断
\(\pi_R(y)=\max(-R,\min(R,y))\)。定义
\[
f_s^R(y,z)=\ell_s-\beta_s\pi_R(y)-\kappa_s\pi_R(y)^3-\nu_s\mathcal R(z).
\tag{2.2}
\]
它对 y 非增，Lipschitz 常数 \(L_y=\bar\beta+3\bar\kappa R^2\)，且
\[
|f_s^R(y,z)|\le C_R=L+\bar\beta R+\bar\kappa R^3+m\bar\nu.
\tag{2.3}
\]

在加权 \(H^2\times H^2\) 空间，对输入 (u,v) 用鞅表示定义
\[
M_s=\mathbb E_s[\xi+\int_t^Tf_r^R(u_r,v_r)dr]
=M_t+\int_t^sZ_r^\top dW_r,\quad
Y_s=M_s-\int_t^sf_r^R(u_r,v_r)dr.
\tag{2.4}
\]
终端随机变量有界，故映射 \(\Phi(u,v)=(Y,Z)\) 有定义且输出 Y 连续、属于 \(S^2\)。对两输入的差，终端 \(\Delta Y_T=0\)。Itô 于 \(e^{\lambda s}|\Delta Y_s|^2\)，丢去非负初值项并用 Young 不等式，得到
\[
\mathbb E\int_t^Te^{\lambda s}
[(\lambda/2)|\Delta Y_s|^2+\|\Delta Z_s\|^2]ds
\le{2\over\lambda}\mathbb E\int_t^Te^{\lambda s}|\Delta f_s|^2ds
\]
\[
\le{4L_0^2\over\lambda}\mathbb E\int_t^Te^{\lambda s}
(|\Delta u_s|^2+\|\Delta v_s\|^2)ds,\qquad L_0=\max(L_y,L_z).
\tag{2.5}
\]
取 \(\lambda\ge2,\lambda>8L_0^2\)，收缩系数小于 1/2。Banach 定理给唯一固定点，取 (2.4) 的连续版本即为截断 BSDE 的 \(S^2\times H^2\) 解。

由 (2.3) 与 BSDE 条件期望，先得到粗界
\[
|Y_s^R|\le M+C_R(T-t).
\tag{2.6}
\]
所以后面的比较首先用于已知有界的过程，不循环依赖最终障碍界。

## 3. 正的比较表示与解除截断

### 3.1 线性化引理

设两个有界过程的差满足
\[
D_s=\zeta+\int_s^T(\alpha_rD_r+\theta_r^\top H_r+r_r)dr
-\int_s^TH_r^\top dW_r,
\tag{3.1}
\]
其中 α、θ、r 有界可预见、\(\alpha\le0\)，H 局部平方可积。y 差商给 α；z 差可写成
\[
\theta={f(y,z_1)-f(y,z_2)\over\|z_1-z_2\|^2}(z_1-z_2)
\]
（相等时取零），故 \(\|\theta\|\le L_z\)。

有界 θ 满足 Novikov。以
\(\mathcal E(\int_t^T\theta_r^\top dW_r)\) 定义等价测度 Q，
\(W^Q=W-\int\theta dr\) 为 Brownian。令
\(A_{s,r}=\exp(\int_s^r\alpha_u du)\in(0,1]\)。乘积分并局部化给
\[
D_s=\mathbb E_Q[
A_{s,T}\zeta+\int_s^TA_{s,r}r_rdr\mid\mathcal F_s].
\tag{3.2}
\]
不需预先假设 H 在 Q 下为 \(H^2\)：局部化后的
\(A_{s,r}D_r+\int_s^rA_{s,u}r_udu\) 有界，故为一致可积鞅，可去掉停止。特别地 \(\zeta,r\ge0\) 推出 \(D\ge0\)。z 风险不需逐坐标单调。

### 3.2 确定性障碍

取
\[
U_s=M+L(T-s),\quad D_s=-M-L(T-s),\quad Z^U=Z^D=0.
\tag{3.3}
\]
它们终端为 ±M、driver 为 ±L。保号截断与非负 β、κ 给
\[
f_s^R(U_s,0)\le L,\qquad f_s^R(D_s,0)\ge-L.
\tag{3.4}
\]
风险项在 z=0 恰为零。

对 \(U-Y^R\)，残差 \(L-f^R(U,0)\ge0\)、终端 \(M-\xi\ge0\)；
对 \(Y^R-D\)，残差 \(f^R(D,0)+L\ge0\)、终端 \(\xi+M\ge0\)。
两者 y 差商非正、z 差商有界，用 (3.2) 得
\[
-M-L(T-s)\le Y_s^R\le M+L(T-s).
\tag{3.5}
\]
连续版本令该不等式对所有时刻同时几乎必然成立。右侧绝对值至多 K<R，截断不活跃，故所得解直接解原 (1.4)，无需 R→∞。

这里不必额外把 \(m\bar\nu\) 加进障碍；依据是 (3.4)，不是删除风险项。ν 有界及 z-Lipschitz 仍是存在与比较的条件。

## 4. 唯一性、积分界与控制值

任意两个 \(S^\infty\times H^2\) 原解都解取足够大 R 的同一截断方程，故唯一。直接比较时 y 差商恰为
\[
\alpha=-\beta-\kappa[(Y^1)^2+Y^1Y^2+(Y^2)^2]\le0.
\tag{4.1}
\]
同终值、零残差的 (3.2) 给 Y 相同，鞅表示唯一性再给 Z 相同。

令 \(C_K=L+\bar\beta K+\bar\kappa K^3+m\bar\nu\)。对任意停止时刻 τ，Itô 于 \(Y^2\) 并条件期望给
\[
\mathbb E_\tau\int_\tau^T\|Z_s\|^2ds
=\mathbb E_\tau[\xi^2-Y_\tau^2+2\int_\tau^TY_sf_s(Y_s,Z_s)ds]
\le M^2+2KC_K(T-\tau).
\tag{4.2}
\]
先停止后用 Y 有界及已有 \(H^2\) 去掉停止即可。这给统一平方可积界及 \(Z\cdot W\) 的 BMO 界。

因此可定义有限的控制效用与值
\[
J(t,x;a)=Y_t^{t,x;a},\qquad
\mathcal V(t,x)=\sup_{a\in\mathcal A_t}J(t,x;a).
\tag{4.3}
\]
它们有界；此定义不预设一般 DPP 或值函数光滑性。

## 5. 经典 HJB 上界验证

现在**另加**假设：给定有界经典 V，且
\(V\in C^{1,2}([0,T]\times\mathbb R^d)\)，
\(V,V_t,D_xV,D_x^2V\) 一致有界。也可在 T 以前经典、具有同样统一界并连续达到终值，此时先停在 \(T-\varepsilon\) 再取极限。
本稿不证明 V 必然存在；一般 bounded Borel 硬终值并不满足这类经典假设。

定义
\[
\mathcal L^aV=b(t,x,a)\cdot D_xV+
\tfrac12\operatorname{tr}[\sigma\sigma^\top(t,x,a)D_x^2V],
\quad z^a[V]=\sigma(t,x,a)^\top D_xV.
\]
假设 V 满足
\[
V_t+\sup_{a\in A}\{\mathcal L^aV+\ell-\beta V-\kappa V^3
-\nu\sum_{j=1}^m\tanh^2(z_j^a[V])\}=0,\qquad V(T,x)=g(x).
\tag{5.1}
\]
z 中的 σ 必须与前向 SDE 相同，动作进入实际 drift/diffusion 和 driver。

固定任意 admissible a，沿其 X 置
\[
\widehat Y_s=V(s,X_s),\quad
\widehat Z_s=\sigma(s,X_s,a_s)^\top D_xV(s,X_s),
\]
\[
r_s^a=-[V_t+\mathcal L^{a_s}V+
f(s,X_s,a_s,V,\widehat Z_s)]\ge0.
\tag{5.2}
\]
系数与 V 的导数界使这些量可测、有界，\(\widehat Z\in H^2\)。
Itô 直接给
\[
\widehat Y_s=g(X_T)+\int_s^T
[f_r^a(\widehat Y_r,\widehat Z_r)+r_r^a]dr
-\int_s^T\widehat Z_r^\top dW_r.
\tag{5.3}
\]

因此 \(\widehat Y\) 是同一 controlled BSDE 的 supersolution。对
\(\widehat Y-Y^a\) 使用 (4.1) 的 α 和有界 z 差商 θ，终端差为零，(3.2) 给精确表示
\[
V(s,X_s)-Y_s^a
=\mathbb E_{Q^a}\left[
\int_s^T\exp\!\left(\int_s^r\alpha_u du\right)r_r^a dr
\mid\mathcal F_s\right]\ge0.
\tag{5.4}
\]
从而
\[
\boxed{J(t,x;a)\le V(t,x)\text{ 对所有 }a\in\mathcal A_t,\qquad
\mathcal V(t,x)\le V(t,x).}
\tag{5.5}
\]
这是直接验证，不以最优控制存在或一般 DPP 为前提。

## 6. 可测 argmax 与可容许反馈等号

### 6.1 Borel 选择

把 (5.1) 大括号记为 \(H_V(t,x,a)\)。它联合 Borel、对 a 连续；A 紧使最大值存在。取 A 的可数稠密集 \(\{a_n\}\)，则
\[
h_V(t,x)=\max_aH_V(t,x,a)=\sup_nH_V(t,x,a_n)
\]
Borel 可测。关系
\[
E=\{((t,x),a):H_V(t,x,a)=h_V(t,x)\}
\tag{6.1}
\]
为 Borel，每条截面非空且紧。[R3] 的定理 1 给 Borel 选择
\(a^*(t,x)\in\arg\max_aH_V(t,x,a)\)。
若 A 有限，固定顺序的第一个最大者也直接是 Borel。终端时刻动作任取固定元素，不影响积分。

### 6.2 可测选择不自动产生闭环强解

原 b、σ 对 x 一致 Lipschitz 不保证
\(b(t,x,a^*(t,x))\)、\(\sigma(t,x,a^*(t,x))\) 仍 Lipschitz。故等号必须再要求：

**反馈可容许条件 F：** 该选择的闭环 SDE 在指定 Brownian 空间上有连续适应解 \(X^*\)，且
\(a_s^*=a^*(s,X_s^*)\) 属于任务允许的控制类。
两闭环系数有界且对 x 一致 Lipschitz，是一个明确的充分条件。

该条件不可省略。例如 A=[0,1]、b=a、σ=0，g、ell、beta、kappa、nu 全为零，则 V=0 使所有动作都是 argmax。Borel 选择 \(a^*(x)=1_{\{x=0\}}\) 从 x=0 给
\(x'=1_{\{x=0\}}\)，没有绝对连续解：若始终零则导数矛盾；若离开零，之后导数为零，又无法连续产生正值。此例可以另选常量零达到最优，但证明了“任意可测 argmax 自动 admissible”错误。

一个可检查的充分子类是：A 为欧氏空间的紧凸集，
\(H_V(t,x,\cdot)\) 可微且一致 μ-强凹，
\(\nabla_aH_V\) 对 x 一致 \(K_H\)-Lipschitz，
b、σ 对 (x,a) 一致 Lipschitz。最大者唯一，两个最大点的变分不等式相减给
\[
0\le[\nabla_aH_V(t,x,a^*(x))-\nabla_aH_V(t,x',a^*(x'))]
\cdot\Delta a
\le-\mu|\Delta a|^2+K_H|x-x'|\,|\Delta a|.
\]
所以
\[
|a^*(t,x)-a^*(t,x')|\le(K_H/\mu)|x-x'|.
\tag{6.2}
\]
闭环系数因而 Lipschitz，F 成立。这是一个充分子类，不宣称当前 neural actuator 的 Hamiltonian 强凹。

### 6.3 等号与沿轨迹的必要条件

若 F 成立，沿 \(X^*\) 有 \(r_s^{a^*}=0\)，\(ds\,dP\)-几乎处处。(5.3) 因此就是原 BSDE；唯一性或 (5.4) 给
\[
V(s,X_s^*)=Y_s^{a^*},\qquad
\boxed{V(t,x)=\mathcal V(t,x)=J(t,x;a^*).}
\tag{6.3}
\]
更一般地，一个 admissible 开环控制若沿自己的真实轨迹实现 argmax 几乎处处，也达到等号。

反之，对固定起点，若某 a 达到 (5.5) 等号，(5.4) 被积项非负、指数权严格正、Q 与 P 等价，因此
\(r_s^a=0\)，\(ds\,dP\)-几乎处处。这个必要条件只沿它的实际轨迹，不要求未到达状态上的选择也最优。

## 7. 有明确前提的近似控制界

在确切经典 V 已给定时，若某 admissible 控制有确定性缺陷界
\(0\le r_s^a\le\varepsilon(s)\)，则 (5.4) 与 \(\alpha\le0\) 给
\[
0\le V(t,x)-J(t,x;a)\le\int_t^T\varepsilon(s)ds.
\tag{7.1}
\]
若还知道 \(\beta\ge\beta_0>0\)，则右端可改为
\(\int_t^Te^{-\beta_0(s-t)}\varepsilon(s)ds\)，因为 (4.1) 中 \(\alpha\le-\beta_0\)。

ε 是实际 Hamiltonian 缺陷的有效界，不能用训练 MSE、有限样本、普通 FD 或未经验证的 critic 区间替代。若 ε 未知，本式仍是条件结论。controller/encoder 的真实费用必须已进入模型相应位置；不能靠本不等式抹去。

## 8. 与 h-scaled C0、费用和当前实验的关系

当 m=1，用对称创新 \(\pm\sqrt h\)，(0.1) 对应隐式时间步
\[
(1+\beta h)y+\kappa h y^3
=\tfrac12(v_++v_-)+h\ell-\nu h\tanh^2
\left({v_+-v_-\over2\sqrt h}\right).
\tag{8.1}
\]
这承接已审 time-scaling 文稿。连续 BSDE 的有界适定性对任意有限 T 成立，不要求数值 CFL 条件；离散全子值单调性仍另需
\(\nu^2h\le27/16\)，二者不可混同。

只有同时满足该文稿的统一光滑导数、确切实数 C0、无空间插值、正确最大化与步长条件，并满足本稿 admissible 最优反馈条件时，其时间离散 \(O(h)\) 才可解释为对连续控制值 \(\mathcal V\) 的条件逼近。
这个直接承接限于对应的一维噪声方案；一个两点 law 在 m>1 不会自动给满秩创新。本文多维 BSDE 定理未提供一个已证明一致单调的多维离散实现。

运行成本率可以进入 ell；一次终端费可以进入 g；encoder/controller 等入口一次性支出在相应入口只发生一次。旧实现的当前费若在 cubic 外部，有限 h 下不能把它代数移入 cubic 并称完全相同。费用按 h 缩放的一阶极限和有限步原字相等是不同命题。

HJB 的 sup 是 admissible 动作优化。固定 policy 的 action CE 不是同一 max 算子；它的平移等变不自动产生 sup Hamiltonian。动作随机化、事件 law、连续四通道资源及其生成元必须各自明定。

本文未证明一般 DPP、粘性解比较/存在唯一、经典解存在、硬 codec 终值的光滑性、提前停止自由边界/反射 BSDE、隐状态压缩充分性、实际网络全域误差、固定 F64 图收敛或新 actuator 的正净收益。实际生成仍须遵守原来源、预算、完整硬输出和目标释放合同。

## 9. 原始研究来源

- **[R1]** E. Pardoux and S. G. Peng, “Adapted solution of a backward stochastic differential equation,” Systems & Control Letters 14(1), 55–61 (1990). DOI: https://doi.org/10.1016/0167-6911(90)90082-6 。出版社元数据已核；本次出版社全文入口读取失败。全文定理位置由 [R2] 核实，不冒称已取得 [R1] 全文。
- **[R2]** N. El Karoui, S. Peng, M. C. Quenez, “Backward Stochastic Differential Equations in Finance,” Mathematical Finance 7(1), 1–71 (1997). DOI: https://doi.org/10.1111/1467-9965.00022 。原论文 PDF: https://idengyf.github.io/teaching/KPQ.pdf 。已读 Theorem 2.1、Proposition 2.2、Theorem 2.2 及相应证明（印刷页18、20–24）。用于 Lipschitz 基础、线性正表示、标量比较的来源定位，不移植金融实证结论。
- **[R3]** L. D. Brown and R. Purves, “Measurable Selections of Extrema,” Annals of Statistics 1(5), 902–912 (1973). 作者站原论文扫描: https://faculty.wharton.upenn.edu/wp-content/uploads/2012/04/Measurable-selections-of-extrema.pdf 。已视觉读取的相同原论文副本: https://web.stanford.edu/class/stats300a/REFS/brown1973measurable.pdf ，Theorem 1，印刷页903–904。只使用 Borel 关系非空紧截面的选择结果。
- 项目承接文件：root_ndu_time_scaling_v1/TIME_SCALING_AND_MONOTONICITY_ZH.md，已读版本7183 B，SHA256 d3329c12e4a971596c9d502e5fffec4e037d31cb2a1f9c4f078826eb33a4a58a。原文保持不变。

本稿的截断常数、确定性障碍、多维风险约定、反馈可容许条件与具体 HJB 链由上述步骤逐项推导。原论文提供指明的基础，不替代这些模型条件。
