# 保留原能量的独立硬风险边界求解

2026-12-21。固定来源为 `ed2970a1f59e9e55323c51a4b20930cdede86fd9` 下 `continuation_20261220/path_probability_floor/functional_kl/COVARIANCE_QUALITY_GUARD_ZH.md` 第7节。该来源明确：风险度量投影不保证另一个原能量度量下降，双二次型问题仍需另行处理。本文补上该数学接口和等式边界参考实现。

## 1. 问题、范围与可行性

令更新为 \(U\in\mathbb R^{d\times q}\)，原能量度量 \(Q_0\succ0\)，风险矩阵 \(C=F^\top F\succeq0\)。定义

\[
E_0(U)=\tfrac12\operatorname{tr}(U^\top Q_0U),\quad R(U)=\tfrac12\|FU\|_F^2.
\]

本次实现解决

\[
\min_U E_0(U),\qquad AU=B,\qquad R(U)\le b.\tag{1}
\]

例如 \(A=[H;P]\)、\(B=[HU_{source};0]\)，固定已有候选的目标 logit 增量，同时严格保护 \(PU=0\)。固定特征实数模型下，目标 logits 与概率完全保留。它在同一个仿射边界内优化，不等于在全部满足路径概率 floor 的 logits 中求最优更新。后者的理论扩展在后文单列，当前程序只实现(1)。

等式可行当且仅当 \(AA^\dagger B=B\)。若(1)可行，其可行集闭凸，目标严格凸且强制有界，故最优解存在且唯一。允许 \(C\) 奇异和 \(A\) 冗余。

有限经验风险矩阵只提供该矩阵下的控制。只有事先成立的分布协方差上界才能接上人口损失保证。以下数学结论针对实数；源码为普通 float64 诊断，不提供区间算术包围。

## 2. 一次白化保留整个等式零空间

等式上的唯一最小能量解为

\[
U_0=Q_0^{-1}A^\top(AQ_0^{-1}A^\top)^\dagger B.
\]

取 \(V\) 为 \(\ker A\) 的 \(Q_0\)-正交基，满足 \(AV=0\)、\(V^\top Q_0V=I\)。最优性另给 \(V^\top Q_0U_0=0\)。全部等式可行更新唯一写为

\[
U=U_0+VZ,\qquad E_0(U)=E_0(U_0)+\tfrac12\|Z\|_F^2.\tag{2}
\]

实际构造取 Cholesky \(Q_0=LL^\top\)，对 \(\widetilde A=AL^{-\top}\) 做 SVD，令 \(Z_0=\widetilde A^\dagger B\)，\(N\) 为其标准正交零空间基。于是 \(U_0=L^{-\top}Z_0\)、\(V=L^{-\top}N\)，不形成逆矩阵或正规方程。

## 3. 最小风险、端点和有限乘子的闭式解

记 \(M=FV\)、\(D=FU_0\)。取仅含正奇异值的分解

\[
M=S\Sigma T^\top,\quad \Sigma=\operatorname{diag}(\sigma_j),\quad
J=S^\top D,\quad D_\perp=D-SJ.
\]

\(S^\top D_\perp=0\)，所以

\[
R(U_0+VZ)=\tfrac12\|\Sigma T^\top Z+J\|_F^2+\tfrac12\|D_\perp\|_F^2.\tag{3}
\]

最小可达风险为 \(b_{min}=\tfrac12\|D-SS^\top D\|_F^2\)。全部风险最小解满足 \(T^\top Z=-\Sigma^{-1}J\)，剩余 \(\ker M\) 分量增加(2)的能量。故该集合中的唯一最小原能量解为

\[
U_\infty=U_0-VT\Sigma^{-1}J.\tag{4}
\]

风险因子 SVD 避免形成 \(M^\top M\) 后条件数平方；风险残差形式避免两个大数相减。秩为零时 \(U_\infty=U_0\)，风险在等式集合上不变。

给定 \(\eta\ge0\)，最小化 \(E_0+\eta R\) 的逐奇异方向一阶条件给

\[
U_\eta=U_0-VT\operatorname{diag}\left(\frac{\eta\sigma_j}{1+\eta\sigma_j^2}\right)J.\tag{5}
\]

这等价于用 \(Q_\eta=Q_0+\eta C\) 重算等式最小能量解，但可复用一次白化和一次风险 SVD。记 \(a_j=\|J_{j,:}\|^2\)，则

\[
R_\eta=b_{min}+\tfrac12\sum_j\frac{a_j}{(1+\eta\sigma_j^2)^2},\quad
E_\eta=E_0(U_0)+\tfrac12\sum_j\frac{\eta^2\sigma_j^2a_j}{(1+\eta\sigma_j^2)^2}.\tag{6}
\]

\[
R'_\eta=-\sum_j\frac{\sigma_j^2a_j}{(1+\eta\sigma_j^2)^3},\qquad E'_\eta=-\eta R'_\eta.\tag{7}
\]

风险连续非增，原能量连续非减；若 \(R_0>b_{min}\)，风险严格递减。完整预算分支是：

- \(b<b_{min}\)：不可行。
- \(b=b_{min}\)：直接用(4)，不虚构有限乘子。
- \(b\ge R_0\)：用 \(U_0\)。
- \(b_{min}<b<R_0\)：唯一有限根 \(R_\eta=b\)，用带括号标量求根。

对最后一项，任一可行 \(W\) 满足 \(E_0(U_\eta)+\eta b\le E_0(W)+\eta R(W)\le E_0(W)+\eta b\)，从而 \(U_\eta\) 最优且由严格凸性唯一。乘子在最小风险端点附近可以无界；有限括号耗尽不能改写成不可行。

源码 `risk_floor` 是在原风险因子上重新计算的 float64 风险；更小预算返回 `below_computed_risk_floor`，不是严格实数不可行证明。数值秩模糊带拒绝、原坐标残差和输入范围同时报告。严格数学下界不能仅由一个浮点截断值替代。

## 4. 原坐标双乘子下界

任取 \(\eta\ge0\)、\(\Lambda\in\mathbb R^{m\times q}\)。把 \(E_0(U)+\eta(R(U)-b)+\langle\Lambda,AU-B\rangle\) 在原空间完成平方，得到

\[
d=-\tfrac12\operatorname{tr}[(A^\top\Lambda)^\top Q_\eta^{-1}A^\top\Lambda]
-\langle\Lambda,B\rangle-\eta b\le E_0^*.\tag{8}
\]

对候选 \(U\)，令 \(G=Q_\eta U+A^\top\Lambda\)，则同一下界等于

\[
d=E_0(U)+\eta(R(U)-b)+\langle\Lambda,AU-B\rangle-
\tfrac12\operatorname{tr}(G^\top Q_\eta^{-1}G).\tag{9}
\]

精确可行时 gap 为 \(E_0(U)-d=\tfrac12\operatorname{tr}(G^\top Q_\eta^{-1}G)+\eta(b-R(U))\)。一般候选还包含 \(-\langle\Lambda,AU-B\rangle\)，不能省略。有限乘子下可取 \(\Lambda=-(AQ_\eta^{-1}A^\top)^\dagger B\)，或用任意有限乘子作下界；冗余等式不影响结论。

若实际约束是 \(\|AU-B\|_\infty\le\tau\)，下界需减 \(\tau\|\Lambda\|_1\)。浮点容差可行不能自动提供严格等式问题上界。源码保留带符号 gap，容许明确数值门内的舍入，不裁为精确零。

最小风险端点可能没有有限最优风险乘子；用(2)–(4)证明最优。源码此时的 multiplier/lower-bound/gap 为 `None`，并检查风险最小二乘法方程，避免伪造有限对偶结果。

## 5. 固定原目标空间的精确反例

取 \(Q_0=I\)、\(C=\operatorname{diag}(0,1)\)、\(A=[1\ 1]\)、\(B=1\)。则 \(U_0=(1/2,1/2)^\top\)，\(R_0=1/8\)，

\[
U_\eta=((1+\eta)/(2+\eta),1/(2+\eta))^\top.
\]

预算 \(b=1/32\) 时最优为 \((3/4,1/4)^\top\)，\(\eta=2\)，原能量为 \(5/16\)。如果只保留原 \(Q_0\) 目标空间 \(\operatorname{span}(1,1)\)，等式仅允许 \((1/2,1/2)^\top\)，错误判为不可行。预算0时 \((1,0)^\top\) 精确可行且最优，但所有有限 \(\eta\) 都有正风险。

这个例子也可以写成二分类概率边界：父logits为0，目标logit为 \(u_1+u_2\)，\(\alpha=\log(1+e^{-1})\)。CE≤α等价于 \(u_1+u_2\ge1\)，上述最优解仍成立。

## 6. 真正路径概率边界的扩展定理

令 \(L(U)\) 为固定特征、完整词表的路径CE和，连续且凸。定义

\[
K=\{U:PU=0,L(U)\le\alpha\},\quad
U_\eta=\arg\min_{U\in K}\{E_0(U)+\eta R(U)\}.\tag{10}
\]

假设 \(K\ne\varnothing\)。每个有限 \(\eta\) 的解存在唯一；参数紧区间上的统一有界性、极限最优性和唯一性给 \(U_\eta\) 连续。对 \(\eta_2>\eta_1\)，两个最优性不等式相加给

\[
\eta_1(R_1-R_2)\le E_2-E_1\le\eta_2(R_1-R_2).\tag{11}
\]

故风险非增、原能量非减。令 \(r_* =\inf_{U\in K}R(U)\)，则 \(R(U_\eta)\to r_*\)：对任意 \(W\in K\)，有 \(R(U_\eta)\le R(W)+E_0(W)/\eta\)，取极限再对W取下确界即可。

若 \(r_*<b<R(U_0)\)，连续性保证存在有限 \(\eta\) 使风险等于预算，用第3节相同比较证明原双约束最优。风险平台可以使乘子不唯一，但严格凸性保证同一平台给相同更新。\(b<r_*\) 不可行，\(b>r_*\) 可行；\(b=r_*\) 还需要下确界达到，一般半正定C与非紧K下不能默认。如果C在kerP上正定，则风险强制有界且达到。若风险最小值达到，\(U_\eta\) 收敛到其集合中唯一最小原能量解；以该解比较得统一能量上界，再用紧性与唯一性即证。

内层概率求解必须另外验收。有限外层预算耗尽不是不可行证明；当前 `dual_risk.py` 不实现本节的概率内层迭代。

### 6.1 原坐标两不等式乘子的下界

任取 \(\mu,\eta\ge0\) 和保护乘子 \(\Xi\)，定义

\[
\mathcal L(U)=E_0(U)+\mu(L(U)-\alpha)+\eta(R(U)-b)+\langle\Xi,PU\rangle,
\]

\[
G=(Q_0+\eta C)U+\mu\nabla L(U)+P^\top\Xi.
\]

因为该Lagrangian的Hessian至少为 \(Q_0+\eta C\)，完成强凸切线的平方给

\[
d_{lb}=\mathcal L(U)-\tfrac12\operatorname{tr}\{G^\top(Q_0+\eta C)^{-1}G\}\le E_0^*.\tag{12}
\]

该下界不依赖近似数值零空间。保护容差问题仍需减去 \(\tau\|\Xi\|_1\)。路径概率、风险预算、保护条件、乘子非负及原坐标下界必须分别检查。

### 6.2 概率熵对偶及陈旧概率的作用

取任意各行位于概率单纯形的矩阵Q，Y为目标one-hot，Z₀为父logits，S为可写集合。令

\[
B_Q=\mu H^\top(Q_S-Y_S)+P^\top\Xi,\qquad M_\eta=Q_0+\eta C.
\]

log-sum-exp的负熵共轭给原坐标下界

\[
d_Q=\mu[\langle Q-Y,Z_0\rangle-\sum_{tj}Q_{tj}\log Q_{tj}-\alpha]
-\eta b-\tfrac12\operatorname{tr}(B_Q^\top M_\eta^{-1}B_Q).\tag{13}
\]

令 \(p_U=softmax(Z_0+HUE_S^\top)\)，有精确恒等式

\[
\mathcal L(U)-d_Q=\mu\sum_t KL(Q_t\|p_{U,t})+
\tfrac12\|U+M_\eta^{-1}B_Q\|_{M_\eta}^2.\tag{14}
\]

证明：使用 \(L(U)=\sum_t[LSE(z_t)-Y_t^\top z_t]\)，加入减去 \(Q_t^\top z_t\)，第一部分为KL；其余线性项与两个二次项完成平方。约定0log0=0，\(\mu=0\)时概率项为0。

任意旧迭代概率Q仍是同一个固定问题的合法对偶点，因此其陈旧性不破坏下界。但当前候选的primal评估、特征/父logits/目标、分片完整性与归一化仍需一致。新backbone上沿用旧H、Z₀计算出的下界属于旧问题，不能移作新问题验收。取Q=pU时KL为0，(13)与(12)相同。

使用已有不可写词表bucket时保留它的精确常数，尤其目标位于冻结集合时，不能丢弃真实目标logit与bucket log-sum-exp的差。本节是解析扩展，未把熵对偶表述当作新的模型实验。

## 7. 分片接口与HIA范围

当Q₀和C按参数owner同时块对角时，Qη也块对角。各owner贡献 \(G_j(\eta)=A_jQ_{\eta,j}^{-1}A_j^\top\)，聚合G后求共同dual，再回拉 \(U_j=Q_{\eta,j}^{-1}A_j^\top G^\dagger B\)。原能量和风险分别加和；保护抵消由完整A保留，不应强制每个owner的局部保护都为零。

完整C有跨owner项时必须保留交叉作用或使用已有低秩Woodbury协议。采用保守块上界意味着更严格的预算问题，需要如实说明。HIA可以承载稳定分解、标量求根、原坐标残差与原子写回；语言实现或小矩阵降维不自动构成模型训练速度收益。

## 8. 来源、增量与数值声明

凸二次优化、Lagrange对偶及负熵共轭是已有基础工具，参见Boyd与Vandenberghe，*Convex Optimization*（Cambridge University Press，2004），第3、5章及附录B：[作者公开版本](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf)。本推导给出当前PFT硬风险缺口的明确构造、端点与验收，不主张数学历史首创。

本次增量为：保留Q₀的独立硬风险问题；风险因子一次分解；最小风险端点和有限乘子区间的区分；原空间下界；固定原目标空间的反例；概率边界的双乘子扩展。等式求解的唯一性不等于原模型历史权重可识别，数值矩阵结果不等于真实质量改善或端到端训练提速。

源实现无metric jitter；模糊数值秩带拒绝；低于计算风险floor返回未接纳；原空间风险要求不超过预算。原等式、stationarity与gap使用明确float64诊断门。所谓“最小风险”与“最优”作为数学定理和数值诊断必须区分，严格浮点包围需另加有效误差分析。
