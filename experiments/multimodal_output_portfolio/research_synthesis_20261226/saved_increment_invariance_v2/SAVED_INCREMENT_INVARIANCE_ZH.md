# 保留增量上的单调性、值域不变性与固定控制压缩

## 1. 固定对象与适用范围

本文是条件实数分析，没有执行新模型、C0、codec 或 target 求值。源码固定在提交 e139aa0fad580285bd70b843691b594236b22029：

- [native_weighted_adapter.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e139aa0fad580285bd70b843691b594236b22029/experiments/multimodal_output_portfolio/walsh_native_ndu_real_tree_20261226/finite_parameter_endpoints_v1/source/vendor_c0/research/native_weighted_adapter.py)
- [ndu_weighted_driver.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e139aa0fad580285bd70b843691b594236b22029/experiments/multimodal_output_portfolio/walsh_native_ndu_real_tree_20261226/finite_parameter_endpoints_v1/source/vendor_c0/legacy/ndu_weighted_driver.py)
- [natural400_objective_walsh_native.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e139aa0fad580285bd70b843691b594236b22029/experiments/multimodal_output_portfolio/walsh_native_ndu_real_tree_20261226/finite_parameter_endpoints_v1/source/research/natural400_objective_walsh_native.py)

固定一个模型版本下的物理状态、可行动作、后继映射、创新 law、效用系数及动作 log mass；随后改变的是 continuation value 函数。这里分析节点内部、扣逐动作费用后的 pre-entry value。根部另扣的 base/setup/copy/extra 费用不属于值域不变性结论；外层最终净值须单列。

设保存的正 raw weights 为 \(w_-,w_+\)，保存增量为 \(x_-<x_+\)，定义
\[
p_*=\frac{w_+}{w_-+w_+},\quad q_*=\frac{w_-}{w_-+w_+},\quad d=x_+-x_->0.
\]
对两个子值，
\[
m=q_*v_-+p_*v_+,\quad Z=(v_+-v_-)/d,\quad
(1+\rho)u+\kappa u^3=m-A\tanh^2 Z.
\]
所有字按其精确实数含义解释，不用理想 \(d^{-1}=\sqrt{p_*q_*}\) 替换实际增量。

公共区间取 \(I=[-7/20,1]\)、宽 \(R=27/20\)，系数满足
\[
\rho\ge1/20,\quad \kappa\ge0,\quad 0\le A\le1/4.
\]
保存的 binary64 下端 \(-0.35\) 略大于 \(-7/20\)，所以有理区间是保守扩展。本文讨论方程的该扩展；原数值入口仍遵守原保存字的准入门。

## 2. 精确整盒单调性充分条件

每个 refine action 若满足
\[
\boxed{\min(p_*,q_*)d^2>2A_{\max}R},\qquad A_{\max}=1/4,
\tag{M}
\]
就能用保存字的 Fraction 值严格验证这一门，不需要求解新树。

设 \(\tau(z)=2\tanh z\,\operatorname{sech}^2z\)。由于
\(|\tanh z|\le|z|\) 且 \(\operatorname{sech}^2z\le1\)，
\[
|A\tau(Z)/d|\le 2A_{\max}R/d^2<\min(p_*,q_*).
\]
隐式方程对 \(u\) 的导数 \(D=1+\rho+3\kappa u^2\ge21/20\)。因此整个 \(I^2\) 上
\[
\partial_{v_-}u=(q_*+A\tau(Z)/d)/D>0,\quad
\partial_{v_+}u=(p_*-A\tau(Z)/d)/D>0.
\]
两偏导之和为 \(1/D\le20/21\)。沿公共矩形内的线段积分，得到
\[
|u(v)-u(\tilde v)|\le(20/21)\|v-\tilde v\|_\infty.
\tag{L}
\]

(M) 是充分条件。未通过它不等于已经证明不单调，可以另求更紧的整盒界；单个已算端点偏导为正也不能替代整个公共盒的条件。

## 3. 原逐动作费用下的值域不变性

进一步假设固定 Emit gross payoff \(G_E\in[0,1]\)。先按名义有理费用
\(c_E^0=9/2000,\ c_R^0=9/1000\) 推导，再显式加入实现保存字的舍入项。

单调性使 refine 最小、最大值位于两个子值同为下端、上端的角点。角点的 \(Z=0\)。下端唯一根满足 \(u(-7/20,-7/20)\ge-1/3\)：对负根，非负 cubic 项与正线性项共同承担负右端，提高 \(\rho\) 或 \(\kappa\) 只会减小根的绝对值。上端根满足 \(u(1,1)\le20/21\)。故
\[
Q_R\in[-1/3-9/1000,\ 20/21-9/1000],\quad
Q_E\in[-9/2000,\ 1991/2000].
\]
所有动作值都在
\[
J=[-1027/3000,\ 1991/2000]\subset I,
\]
两侧余量分别为 \(23/3000\) 和 \(9/2000\)。

实现中的 \(\widehat c_E=9\,\mathrm{fl}(1/2000)\)、\(\widehat c_R=18\,\mathrm{fl}(1/2000)\) 还各有乘法舍入，最终保存字的精确值是
\[
\widehat c_E=\frac{1297036692682703}{288230376151711744},\qquad
\widehat c_R=\frac{1297036692682703}{144115188075855872}.
\]
它们与名义费用的差分别为
\(19/36028797018963968000\) 和 \(19/18014398509481984000\)，均非负且小于
\(\epsilon_c=2^{-59}\)。因此保存费用字的实数解释满足更保守的
\[
Q_a\in[-1027/3000-\epsilon_c,\ 1991/2000]\subset I.
\]
下侧余量改为 \(23/3000-\epsilon_c>0\)，上侧余量仍至少 \(9/2000\)。上述 exact word 差由显式 IEEE754 解码和整数有理运算核对；不把浮点费用默认为名义有理数，也没有将实际浮点 cubic 的全计算图误称为实数解。

归一化正动作概率的 entropic CE 位于动作值的最小值与最大值之间，因此把 \(I\) 映回自身。这一步使用真实 CE，不把它替换成概率加权均值。

## 4. 保存 log mass 的常数偏移

实现使用
\[
C_{\eta,\ell}(Q)=-\eta^{-1}\log\sum_a e^{\ell_a-\eta Q_a},\quad\eta=4.
\]
令 \(M=\sum_a e^{\ell_a}>0,\ \bar\pi_a=e^{\ell_a}/M\)，则
\[
C_{\eta,\ell}(Q)=C_{\eta,\bar\pi}(Q)-\eta^{-1}\log M.
\]
固定 \(\ell\) 时，偏移不改变单调性、平移等变性或关于 \(Q\) 的 1-Lipschitz 性；它会影响值域和跨候选比较，须完整保留。

一个保守充分条件是
\[
99/100\le M\le101/100. \tag{N}
\]
利用 \(\log(1+x)\le x\) 与 \(-\log(1-x)\le x/(1-x)\)，
\[
-1/400\le-\tfrac14\log M\le1/396.
\]
加入偏移后的下、上余量，对名义有理费用分别为 \(31/6000>0\)、\(391/198000>0\)；对实现保存的费用字则至少为 \(31/6000-2^{-59}>0\)、\(391/198000>0\)。因此 raw saved-log-mass CE 也保持 \(I\)。

(N) 指真实指数和作用于保存 log 字的实数 \(M\)。普通浮点 exp/sum 通过数值区间检查，不自动提供向外舍入证明；数值诊断和条件实数结论的等级须分开。

## 5. 固定控制 Bellman 映射

考虑固定有限状态集合 \(\mathcal S\) 上的 pre-entry 映射 \(\mathcal T\)。refine 读取两个固定后继值，经上述 C0 并减逐动作费用；Emit 是固定值；随后使用固定动作 log mass 聚合。若所有状态/动作统一满足 (M)、Emit gross 范围，以及归一化质量或 (N)，则
\[
\mathcal T:I^{\mathcal S}\to I^{\mathcal S},\quad
\|\mathcal TV-\mathcal TW\|_\infty\le\gamma\|V-W\|_\infty,\quad
\gamma=20/21<1.
\]
Emit 的 continuation 导数为零，其他动作的敏感度至多 \(\gamma\)；CE 对动作值的正导数之和为 1。该界无需从先验 Emit floor 推出未验证的 posterior floor。

迭代 \(V_{n+1}=\mathcal TV_n\) 的相邻差值由几何级数控制，因此形成一致 Cauchy 列，极限是固定点，而且
\[
\|V_n-V_*\|_\infty\le\frac{\gamma^n}{1-\gamma}\|V_1-V_0\|_\infty.
\]
两个固定点之差至多是其自身的 \(\gamma\) 倍，故唯一。对一族固定可行动作/profile 逐点取 supremum，只要每个成员保有相同不变区间和统一 \(\gamma\)，同一压缩界仍成立；没有紧性或可测选择条件时，不附加最优动作一定达到的结论。

对本次预定参考 \(\rho=3/32,\kappa=1/32,A=3/16\)，局部常数可以收紧为 \(32/35\)。两层有限树可以直接后向计算；这里的固定点结论解释递归 critic 的条件稳定性，不把有限树实测升级为无限时域实验。

## 6. 与实际研究的衔接

共同参考重估可在保存的四棵树上检查 (M)，分别记录原系数和参考系数的全盒裕量；同时保留实际 gross 范围、费用位置、log mass、增量、law 以及原菜单。该检查不要求增加树或 native C0 次数。任何未通过条件须如实记录。

本文没有证明参数训练全局收敛、encoder 信息充分性、硬 codec 目标可微或自然输入质量提高。参数变化会改变状态、law、系数和策略；一般连续时间 HJB/QVI 的一致性也需要独立的时间、边界和数值分析。

## 7. 交叉复核

ndu_theory 已独立手核第 2–5 节的条件链及四个有理余量，并要求明确两点：不变区间仅针对根部 setup/copy/extra 费用之前的节点值；raw log mass 条件指真实指数和，普通数值 mass 检查不能替代严格区间验证。两项均已纳入本文。

根进一步核对了实际费用字，并加入第 3–4 节的精确舍入修正。原先名义有理费用的四个余量不能直接冒充实现保存字的原值界；修正后仍严格为正。参见 FEE_WORD_CHECKS.json。

ndu_theory 另行复核费用项：PRICE=1152921504606847/2^61；两次乘法的 round-to-nearest-ties-to-even 给出以上两字，差分别为 (38/125)·2^-59 与 (76/125)·2^-59。保存费用修正后的 lower/upper 余量仍严格为正。
