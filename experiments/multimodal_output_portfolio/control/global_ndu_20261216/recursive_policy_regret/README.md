# 递归 NDU 中从阶段估计误差到控制策略 regret

本文给出一个有明确前提的有限时域接口：将 controlled CE 的截断和有限样本误差、模型误差、critic 残差与 action 求解误差，转换成最终执行策略相对同一离散控制目标的 value regret。证明使用精确 action-value 算子的稳定性，允许有限样本近似算子自身不收缩。

这属于经典近似动态规划的性能误差分析在本仓接口中的应用，不是通用全局优化算法。已有单步 U-statistic、Fisher 或梯度方差结论均保留其原有条件。本稿不以梯度估计精度代替策略的全局求解误差。

## 1. 声明的离散控制目标

固定已训练生成器的参数、有限时域 \(H\)、充分状态 \(s\)、终端 value \(g_H\) 及可行 action 集 \(\mathcal A_k(s)\)。状态需包含后续决策使用的预算、已生成输出、模式及必要历史信息。STOP 可以作为显式吸收 action；可行集允许 idle 和未花完的预算。

这里 **\(Q_k(V)(s,a)\) 是 action-value**，而 **\(T_kV(s)=\sup_aQ_k(V)(s,a)\) 才是 Bellman backup**。选择以下离散 specialization：

\[
Q_k(V)(s,a)
=G_k\!\left(s,a,
\operatorname{CE}_{\eta_k,P_k(\cdot\mid s,a)}
 [\,Y_k(s,a,\xi;V)\,]\right).
\tag{1}
\]

\(\eta_k\ge0\) 固定，\(P_k\) 是完整条件联合 law；同一 latent 的四个输出头不是四个独立 law。要求对相关有界 continuation 类：

\[
V\le W\Longrightarrow Y_k(V)\le Y_k(W),\qquad
|Y_k(V)-Y_k(W)|\le\beta_k\|V-W\|_\infty,
\]

且 \(G_k\) 单调、对最后一个参数 \(\alpha_k\)-Lipschitz，\(\alpha_k,\beta_k\ge0\)。精确 CE 单调、平移等变且在 sup 范数下非扩张，故

\[
\|Q_k(V)-Q_k(W)\|_{\infty,s,a}
\le L_k\|V-W\|_\infty,\qquad L_k:=\alpha_k\beta_k.
\tag{2}
\]

例子是 \(G_k(z)=c_k+d_kz\)、\(Y_k(V)=V(S')\)，对应仓内条件 CE profile。另一个例子是 \(\eta_k=0,G_k(z)=z,Y_k(V)=\Psi_k(V(S'))\)，其中 \(\Psi_k(y)=y+\Delta_kg_k(y)\) 满足 \(0\le1+\Delta_kg_{k,y}\le\beta_k\)。

这些都是声明后的离散递归目标。\(E\Psi(V)\)、\(\Psi(EV)\) 以及加入 CE 的目标不能在冻结协议后互换。本稿不把式 (1) 宣称为唯一 canonical NDU，也不据标量条件推断一般依赖 \(Z,\Sigma\) 的 FBSDE 离散已稳定。连续 NDU 极限、reset 边界和物理时间网格的一致性另行处理。

假设可行 action 图和用到的函数可测，精确与近似 backup 均有所需的可测、可实施近似 greedy selector，并对声明的递归目标成立 Bellman 动态规划原理。有限状态/action 下固定 tie-break 即可；紧 action 加适当连续性和可测性是另一充分条件。令

\[
V_H^*=V_H^\pi=g_H,\quad
V_k^*=T_kV_{k+1}^*,\quad
V_k^\pi(s)=Q_k(V_{k+1}^\pi)(s,\pi_k(s)).
\tag{3}
\]

递归效用及其单调性在同一可行策略类下定义控制目标，因此 \(V_k^*\ge V_k^\pi\)。预算非法动作、遗漏状态或换了目标的结果不属于这个比较。

## 2. 一个可核对的局部误差账本

算法先得到下一阶段的同一 critic \(W_{k+1}\)，并构造函数 \(\widehat Q_k(s,a)\)。在某个同时有效的事件 \(\mathcal E\) 上，要求

\[
\sup_{s,a}|\widehat Q_k(s,a)-Q_k(W_{k+1})(s,a)|\le b_k.
\tag{4}
\]

这里的 \(b_k\) 是 **value 单位**的统一误差。对 fixed bounded CE 和本文的接口，可以拆成

\[
b_k=\alpha_k\!\left(B_{d_k,k}+s_k\right)
+e_{{\rm model},k}+e_{{\rm num},k}.
\tag{5}
\]

- \(B_{d_k,k}\)：固定多项式的总体截断误差。
- \(s_k\)：同一固定 continuation 下，样本 U-statistic 相对该总体多项式的统一误差。
- \(e_{{\rm model},k}\)：learned joint law、payoff、状态压缩或 aggregator 相对声明目标的误差，已经以最终 action-value 单位定义。
- \(e_{{\rm num},k}\)：浮点、近似 kernel 或其他计算偏差，同样是最终 action-value 单位。

外层 \(\alpha_k\) 不能遗漏。训练 loss、参数欧氏距离、经验 Fisher 或 gradient MSE 都不是式 (4) 本身。

模型项的一种可用充分条件是：同一固定 continuation 和观测空间上，payoff 差至多 \(\epsilon_Y\)、两 law 的 TV 距离至多 \(\tau\)，原 payoff 幅宽为 \(D\)，同一 \(\eta>0\)。已有 fixed-gap 扰动证明给出

\[
e_{\rm model}\le\epsilon_G+\alpha
\left[\epsilon_Y+\eta^{-1}\log\{1+\tau(e^{\eta D}-1)\}\right].
\tag{6}
\]

其中 \(\epsilon_G\) 是 aggregator 自身的统一变化。eta 为零时，方括号改为 \(\epsilon_Y+D\tau\)。这些误差需对用到的 continuation 类一致成立；状态转移变化引起的 \(W(S')\) 变化必须计入 \(\epsilon_Y\)。若只有物理参数误差，可以在合法参数路径上另用 Fisher/Hellinger 界控制 \(\tau\)，不能跳过 payoff 重构 \(V=b-U\)。

## 3. 两条 value 递推与策略 regret 定理

策略和本阶段 critic 满足

\[
\sup_a\widehat Q_k(s,a)-\widehat Q_k(s,\widehat\pi_k(s))
\le\varepsilon_k,\qquad
\|W_k-\widehat Q_k(\cdot,\widehat\pi_k(\cdot))\|_\infty\le\zeta_k,
\tag{7}
\]

以及 \(\|W_H-g_H\|_\infty\le\delta_H\)。\(\varepsilon_k\) 是相对于原可行 action 集的求解误差；\(\zeta_k\) 是同一 chosen-action target 的 critic 拟合/投影残差。若实现拟合的是近似 max target，须将它转换成式 (7) 的实际残差，避免重复或漏记优化误差。

定义空积为 1，\(w_0=1,\ w_k=\prod_{j=0}^{k-1}L_j\)。在事件 \(\mathcal E\) 上：

\[
\boxed{
0\le V_0^*(s)-V_0^{\widehat\pi}(s)
\le
2w_H\delta_H+
\sum_{k=0}^{H-1}w_k(2b_k+2\zeta_k+\varepsilon_k).
}
\tag{8}
\]

该结论对所有已覆盖的初始状态同时成立。高概率是针对构建 critic 和 action 估计时的数据；\(V^{\widehat\pi}\) 已按声明的递归目标积分未来生成 law，并非单个输出样本的质量保证。

**证明。** 先用同一个 \(W\) 分别比较两个 value：

\[
e_k^*=\|W_k-V_k^*\|_\infty,\qquad
e_k^\pi=\|W_k-V_k^{\widehat\pi}\|_\infty.
\]

式 (4) 和 (7) 说明 \(\widehat Q_k(s,\widehat\pi_k(s))\) 与 \(T_kW_{k+1}(s)\) 的差位于 \([-(b_k+\varepsilon_k),b_k]\)。因此

\[
e_k^*\le L_ke_{k+1}^*+b_k+\varepsilon_k+\zeta_k.
\tag{9}
\]

而与同一已选策略比较时，没有额外的 greedy 求解项：

\[
\begin{aligned}
e_k^\pi
&\le\|W_k-\widehat Q_k^{\widehat\pi}\|_\infty
+\|\widehat Q_k^{\widehat\pi}-Q_k(W_{k+1})^{\widehat\pi}\|_\infty\\
&\quad+\|Q_k(W_{k+1})^{\widehat\pi}
-Q_k(V_{k+1}^{\widehat\pi})^{\widehat\pi}\|_\infty\\
&\le \zeta_k+b_k+L_ke_{k+1}^\pi.
\end{aligned}
\tag{10}
\]

两个终端误差都至多 \(\delta_H\)。逐步展开后，\(V_0^*-V_0^{\widehat\pi}\le e_0^*+e_0^\pi\) 给出式 (8)。

这条证明使用精确 \(Q_k\) 的 \(L_k\)，不要求单次 U-statistic 或拟合后的 \(\widehat Q_k\) 单调、非扩张或平移等变。若改为先用 \(e^*\) 控制每一步 greedy regret，再重复展开 \(e^*\)，容易得到一个多余的三角重求和；在式 (7) 的一致 critic 合同下无须这样做。

## 4. Controlled CE 的有限样本半径

本节给式 (5) 的 \(B_d,s\)，不重复已有 gradient 方差定理。条件于本阶段之前的数据，固定同一个 continuation、模型参数、reward 域 \([\ell^R,u^R]\)、eta 和 degree。设 \(D=u^R-\ell^R\)，\(\eta>0\)，

\[
r=\tanh(\eta D/2)<1,\quad
Z=e^{-\eta(R-m)}/\cosh(\eta D/2)-1,\quad m=(\ell^R+u^R)/2.
\]

对于 \(M\ge d\ge1\) 个条件 IID 完整联合副本，用 distinct-index moments \(U_j\) 构造 \(\widehat C_d=c_0+\sum_{j=1}^dc_jU_j\)。其中 \(c_j=(-1)^j/(\eta j)\)，\(|Z_i|\le r\)。固定 \(Z_{-i}\) 时，

\[
\left|\frac{\partial\widehat C_d}{\partial Z_i}\right|
\le\frac{1}{\eta M}\sum_{j=0}^{d-1}r^j
=:\frac{A_d(r)}{\eta M}.
\tag{11}
\]

故替换单个副本最多改变 \(2rA_d(r)/(\eta M)\)。McDiarmid 不等式与 union bound 给 \(N\) 个事先声明的查询：

\[
\boxed{
s(M,d,\delta,N)=
\frac{rA_d(r)}{\eta}
\sqrt{\frac{2\log(2N/\delta)}{M}}.
}
\tag{12}
\]

以至少 \(1-\delta\) 的条件概率，所有这些查询的样本误差同时不超过 \(s\)。不同 action 的样本可以使用共同随机数；union bound 不要求查询之间独立，但每个 U-statistic 内部仍需条件 IID。

已有实数 Taylor 界为

\[
B_d=\frac{r^{d+1}}{\eta(d+1)(1-r)}.
\tag{13}
\]

因此式 (12)–(13) 直接进入式 (5)。eta 为零时有效 degree 为 1、截断误差为零，并单独使用 Hoeffding：

\[
s_0=D\sqrt{\frac{\log(2N/\delta)}{2M}}.
\tag{14}
\]

它与 eta 趋零时式 (12) 的极限一致；代码中不需要除以零。

若 \(N_k\) 覆盖阶段 \(k\) 全部所需 state/action 查询，按阶段分配 \(\delta_k\)，并采用下面的条件采样合同，则式 (8) 以至少 \(1-\sum_k\delta_k\) 的概率成立。critic 残差、模型项及数值项若也由统计事件控制，需要把它们的失败概率一并计入。

## 5. 取值域、覆盖与自适应复用

**先固定 continuation，再获取对应的新 batch。** 一个可审计方案是向后构造：先固定 \(W_H\)；在阶段 \(k\) 的采样之前，固定 \(W_{k+1}\)、当前 joint law、常数和查询集合；用新的条件 IID 副本构造所有 \(\widehat Q_k\)，然后选 action 和拟合 \(W_k\)。条件概率界逐层有效，不必额外要求所有阶段相互无条件独立。

查询也可对已有历史可测，但必须在自己使用的新 batch 到达前确定；\(M,d,N,\delta\) 也需在该 batch 前固定或可预测。依据当前样本结果决定停止采样，需要另一个同时覆盖停止时间的界。用同一批数据拟合 action、critic、eta、degree 或 reward bounds 后，只按最终被选中的一个查询取 \(N=1\)，不满足式 (12)。若复用数据，需预先覆盖整个候选类的统一界、独立验证样本或适用的自适应数据分析结论。

对有限状态/动作表，可以取 \(N_k=\sum_s|\mathcal A_k(s)|\)。对连续状态，仅审查训练集上的有限点不会给出式 (4) 的 sup 界。需要覆盖网及一致连续性、明确函数类的统计复杂度，或另做带 occupancy/concentrability 的性能分析。风险倾斜的 occupancy 不自动等于原采样 law；普通期望下的 Fisher 矩也不直接给出所有状态的统一保证。

若只在合法 action 网格 \(\mathcal A_k^{\rm grid}(s)\) 上评估，不假造网格外的 \(\widehat Q\)。要求网格上的统一 \(b_k\)、网格近似 greedy gap \(\varepsilon_k^{\rm opt}\)，以及

\[
\sup_{s}\left[T_kW_{k+1}(s)-\max_{a\in\mathcal A_k^{\rm grid}(s)}Q_k(W_{k+1})(s,a)\right]
\le\delta_k^{\rm grid}.
\]

此时 \(\widehat Q_k^{\widehat\pi}\ge T_kW_{k+1}-b_k-\varepsilon_k^{\rm opt}-\delta_k^{\rm grid}\)，故相同证明将式 (8) 的 \(\varepsilon_k\) 换成 \(\varepsilon_k^{\rm opt}+\delta_k^{\rm grid}\)。已证的 action 连续模量可用于控制 \(\delta_k^{\rm grid}\)。自适应查询集合仍需单独证明这种覆盖；改变可行集合或遗漏 STOP 不能直接当作小误差。满足原 action feasibility 是式 (3) 的前提。

**Cross-fitting 的目标需要一致。** 一个 fold 的 critic 若完全排除该 fold，其独立验证 U-statistic 可在条件于这个 critic 后无偏。但不同 fold 的 critic 通常不同，平均结果针对各自目标的平均，而不是自动等于最后全数据 critic 的 \(Q\)。把互相依赖的 fold 样本拼成一个大 U-statistic 也不自动恢复 IID。可用统一的独立 critic，或将 fold critic 到同一目标 critic 的稳定性误差显式计入式 (4)/(7)。

**共同取值域必须重新检查。** 本批 reward 在区间内，不代表得到的近似 \(W_k\) 仍在下一层使用的共同域中。具体地，对 \(\eta>0,d=1\) 且全部 \(R_i=\ell^R\)：

\[
P_1-\ell^R=
\frac{t-\log\cosh t-\tanh t}{\eta}<0,\qquad t=\eta D/2>0.
\]

因为分子在 0 为零，导数为 \(r(r-1)<0\)。这个例子甚至不需要随机采样。若采用预声明的 critic 投影，投影相对 chosen-action target 的偏移需进入 \(\zeta_k\)；这只改变近似 value 算法，不能用 clipping 改掉原始 reset 概率律。投影后的非线性链也不自动保持原 U-statistic 的无偏梯度。

## 6. 时域、样本数与控制求解精度

若 \(L_k\le\gamma\)、\(b_k\le\bar b,\zeta_k\le\bar\zeta,\varepsilon_k\le\bar\varepsilon\)，式 (8) 给出

\[
\operatorname{Regret}_0
\le 2\gamma^H\delta_H+
(2\bar b+2\bar\zeta+\bar\varepsilon)
\sum_{k=0}^{H-1}\gamma^k.
\tag{15}
\]

\(\gamma<1\) 时误差权重几何可和；\(\gamma=1\) 时为 \(H\)；\(\gamma>1\) 时可能指数增长。若 \(L_k=1+O(\Delta_k)\)，固定物理时域的乘积可以保持有界，但累计阶段误差仍需随网格缩细相应减小，才有连续极限意义。

给定单查询误差预算 \(s>0\)，式 (12) 的充分样本数是

\[
M\ge
2\left(\frac{rA_d(r)}{\eta s}\right)^2\log(2N/\delta),
\qquad M\ge d.
\tag{16}
\]

固定 \(r<1\) 时，截断精度可以用对数增长的 degree 获得。对于未折扣的 \(H\) 阶问题，若要求总 regret 固定而令每阶段误差预算为 \(O(1/H)\)，单查询 \(M\) 通常要随 \(H^2\) 增长，再乘查询数量和生成完整副本的成本。DP kernel 的低内存实现不会消除这些统计和递归采样成本。

**梯度精度与 \(\varepsilon_k\) 的关系。** 既有 \(K_2\) 定理针对固定参数和正确 law/path estimator 的梯度；它可辅助优化器的误差分析，不直接给式 (7) 的全局 greedy gap。一个额外可用情形是 \(Q(s,\cdot)\) 在凸可行集上凹、集合直径为 \(D_A\)，且梯度误差至多 \(\delta_g\)。若计算到估计梯度的全局线性 oracle gap \(\widehat g_{\rm FW}\)，则

\[
\sup_aQ(s,a)-Q(s,\widehat a)
\le\widehat g_{\rm FW}+D_A\delta_g.
\tag{17}
\]

这是凹函数切线界。Gaussian/Merton 的严格凹 QP 可以满足这类条件；一般 neural/reset 多模态控制不能默认具有它们。零梯度或小 gradient MSE 在非凹问题中只说明相应局部信息。

固定 law 的条件在自适应训练中同样重要：每次查询的新样本必须来自该参数对应的 law；复用旧 law 样本需正确的 importance correction 和额外的权重矩/支持条件。原始 \(K_2\) 或 bounded-\(Z\) 常数不能直接沿用到无界重要性权重。

对 Hepta reset，score 继续固定 \((N,U)\) 坐标，并要求相应支配测度、合法 active gap、微分与积分交换、完整 Jacobian 加权矩和 payoff 偏导矩。参数相关的硬 STOP 边界不能从 score 中省略。式 (8) 的 value 比较本身不需要参数微分；这不意味着用 score 训练该硬控制器的梯度接口已自动正确。

## 7. 独立有限 oracle 与反例

verify_policy_regret.py 在执行前固定以下七组工程检查：

1. 17 个有限控制配置，涵盖 \(H=0,1,2,3,4\)、零稳定性因子、折扣、未折扣、扩张及异质 \(L_k\)。两状态/两动作，使用 eta=0 的仿射递归 specialization，精确 Fraction 完整枚举 action-value，逐层核对式 (9)–(10) 和式 (8)。它们验证一般误差接口的有限例子，不冒充非线性 CE 树或神经控制执行。
2. 单阶段 \(2b\)、下一层 \(2L\zeta\)、终端 \(2L\delta_H\)、控制 \(\varepsilon\) 的达到等号例子。并不假设这些常数能无条件改善。
3. \(M=4,d=1,2,3,4,r=1/3,\eta=7/10\) 的所有 cube vertices 与单坐标替换，精确检查式 (11) 的 bounded difference；每个 degree 有 64 次比较。
4. 两个 Rademacher 样本上选 \(a=\operatorname{sign}(\bar X)\)。同批 value 估计 \(a\bar X=|\bar X|\) 的期望为 \(1/2\)，条件 fresh target 为 0；独立 holdout 的条件期望恢复为 0。
5. 两个 action 的估计各自无偏，精确 empirical greedy 的期望真 regret 仍为 \(1/4\)。不能把“平均无偏”当作 \(b_k=0\)。
6. \(Q(a)=2a^4-a^2,\ a\in[-1,1]\)：\(a=0\) 的真梯度为 0、二阶导数为负，梯度估计 MSE 为 0，但全局控制 regret 为 1。
7. 全部 reward 为 0、域 \([0,1]\)、eta 为 1、degree 为 1 的 CE 取值域反例，Decimal 80 位显示；严格负号由上一节解析证明保证。

这些是确定性有限代数及接口验证，没有随机实验、训练更新、真实模态质量评测或 reset-law 执行。有限枚举核对声明的例子，一般定理依赖前面的证明和覆盖条件。

## 8. 来源与承接关系

- 仓内 [MONOTONE_NDU_RECURSION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f5b452f70d6f20cecd12348161e61e59272f42d/experiments/multimodal_output_portfolio/control_20261214/MONOTONE_NDU_RECURSION_ZH.md)：原条件 CE profile、单调性与目标限定。
- 已冻结 controlled CE approximation README，blob e021d70cfe80a63e9393fd70005617fdb1b57c14：Taylor 误差与总体/单样本稳定性区别。
- 已冻结 controlled CE variance README，blob 228b56a146323bef5d1a50d13f70cd091a382dd9：固定联合 law 下的梯度二阶矩条件。
- 本轮 [reset Fisher moments README](../reset_fisher_moments/README.md)：不截断负状态尾部的加权 Jacobian/Fisher 接口。
- [Bertsekas, 2011](https://www.mit.edu/~dimitrib/Bertsekas_ApproximatePolicyIteration_2011.pdf)：近似动态规划中的 value 评价、policy 改进及性能误差分析背景。本稿的有限时域证明在式 (9)–(10) 完整给出。
- [McDiarmid, 1989](https://doi.org/10.1017/CBO9781107359949.008)：bounded differences 不等式；此处已独立推导其在当前 U-statistic 上的替换常数。
- [Russo and Zou, 2016](https://proceedings.mlr.press/v51/russo16.html)：自适应复用数据与选择偏差；[Rainforth et al., 2018](https://proceedings.mlr.press/v80/rainforth18a.html)：嵌套 Monte Carlo 的偏差和一致性条件。二者不替代本仓具体 joint-law、critic 覆盖或控制求解合同。



## 9. 冻结源码与实际工程回执

源码在执行前冻结为 Git blob b6a0867ad69c5c0eb12b38e1b33e89740f11d55f，11,290 字节，SHA256 d5af82d1ea8336b9f922e91a716c9fae404451f498ee676b6f62e23a55d6a947。主审与独立审先核对两条递推、网格误差、统计常数和全部预声明 oracle；源码随后仅执行一次。

实际 Python 3.12.16 标准库运行，单 CPU affinity、256 MiB 地址空间、9 秒 CPU 与 10 秒外部超时。7 组全部通过；17 个有限控制配置、256 次 U-statistic 替换核验及全部反例均保留。oracle 约 0.0268 秒，含启动的外层约 0.0781 秒，child peak RSS 为 13,568 KiB。没有随机采样、reset law 调用、模型 forward、训练更新或科学试验。

完整 verification.json 为 127,942 字节，SHA256 71722cf951d5ec3f30f2e697ca5f6c5330a9a95a078ebe83aa57ebdfcb2babb8。engineering_run_receipt.json 保存命令、资源限额、源码和原始结果身份、退出码及 stdout/stderr 哈希。工作文件保存在独立 /tmp 目录；没有为腾空间删除其他任务数据。

这些执行结果核对声明的有限实例。真实大模型的共同 reward 域、连续状态覆盖、critic 残差、模型偏差与全局控制求解 gap 仍需要各自可审计的证据，不能用本 oracle 的 pass 替代。
