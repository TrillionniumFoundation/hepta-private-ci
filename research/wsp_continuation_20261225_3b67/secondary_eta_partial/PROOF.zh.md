# 保留对偶的 secondary η 精确转换

本协议只重用已有一组 U11 exact dual，不调用任何优化器，不生成候选、状态图或策略 PMF。原 U11/L11 实验、原失败和原科学结果保持不变。

## 输入证明与范围

原 396 节点、437 边公共 state/fee 图的两个 law 使用同一 Markov 策略；五个终端缺陷通过 15 个非负 z 变量保留。U11 是真实共同策略的外放松，1453 个 x 与 15 个 z 满足已证明的 `Σ(x,z)≤8`。401 等式、39 不等式、free τ 及原系数从已保存 15213363 B 二进制矩阵读取。本次不把终端微小残差置零。

原全 η 筛选及独立验收已证明：任何相对两个 law 各自根 SUBMIT_0 有严格正共同真 CVaR J 增益的策略，都能选择 primary 最优 η0=1。数值 unresolved 使用其原 Bellman 上界，不以 status=2 证明不可行。任意策略的终端损失支持包含在原 `S={fee−1,fee,fee+1}`，CVaR 的 η 最小值能取于 S。secondary 风险 cap 与 `Hη≥η` 将 276 个 S 值筛为 192 个，本次全部覆盖，按原 ordinal 0 至 191 固定顺序。

这些是继承的证明依赖，不是本次重新执行 Bellman/LP。源码重核原矩阵所有对偶列、RHS、dual 身份、secondary 原 posterior/fee/potential 与矩阵的四类系数，以及原 276 项 η 来源绑定。

## 每项转换

记原 verified dual 的 secondary risk/gain 权重为 `wR,wG≥0`，原矩阵精确 RHS 对偶值为 `Vdual`。必须使用原 dual 自身 RHS，不能换成另外的 clipped/min bound。定义 `c=20wR+5wG≥0`、`k=wR+wG/4≥0`。

终端局部 hinge 是 `h_j(t)=E_secondary[(loss−t)+|state,action]`。continuation 列的 h 和终端 reward 为 0，调用系数仍取原矩阵。secondary x 列乘子 `m_j=ρ(state)>0`，五个缺陷叶子的 z 列乘子 `m_j=−g_leaf<0`。

仅 secondary η 从 1 改成 t，对偶列精确变化为

`s_j(t)=s_j(1)+c*m_j*(h_j(t)−h_j(1))`。

risk RHS 变化 `−(t−1)`，gain RHS 变化 `−(t−1)/4`，故 RHS 对偶值变为 `Vdual−k(t−1)`。free τ 不变，仍须精确等于 1。

令 `r_t=max(0,−min_{0≤j<1468}s_j(t))`。向原质量行 dual 加 r_t，则非负变量各列都变成 `s_j(t)+r_t≥0`，free τ 不变，不等式 dual 仍非负。弱对偶给出

`Udual(1,t)=Vdual−k(t−1)+8r_t`。

源码逐列检查全部 1468 非负列和 free τ，保存验证列的有序二进制摘要、最坏列、repair、RHS、严格有理上界和 Q64 包围。摘要记录身份，不代替逐列检查。完成对偶检查之后，才与原 primary η0=1 gain 上界取 min。

根 baseline 未必对每个 t 的 fixed-hinge 预算可行，故逐点上界可以为负，不裁成 0。t=1 是预声明控制：r=0，转换值必须精确等于原 dual，最终 min 等于原 U11 上界。

## 三个预声明连续区间

只取 ordinal `[0,183]`、`[184,184]`、`[185,191]` 三组，不随结果调整。对 `[lo,hi]`，h 单调不增，所以 x 列最坏在 hi，z 列最坏在 lo，RHS 在 lo 最大。以两端逐列下包围构造统一 r，得到整个连续区间安全上界

`Uinterval=Vdual−k(lo−1)+8r`。

该包围可以很松。源码验证下包围列非负、free τ、以及覆盖每个已保存逐点上界；只复用五个已算端点，不增加新的 η/LP/PMF。

## 分类与全 η 结论

全部比较用 Fraction，浮点 display 不参与分类。

- `excluded_no_strict_common_gain`：逐点安全上界 ≤0，排除该 η 的严格正共同增益。
- `covered_by_existing_U11_upper`：上界 >0 但 ≤原 U11 fixed-(1,1) 上界，保留非零宽度。
- `retained_above_existing_U11_upper`：上界更大，作为未闭合项保留。

只有 192 项全部完成且所有输入/列检查通过，才形成全 η 真 CVaR 共同 gain 区间

`[0, max(0,max_t min(Udual(1,t), Uprimary(1)−Bprimary))]`。

其余 primary η 的严格正增益已经由原完整筛选排除；同一根 SUBMIT_0 策略给出可行下界 0。若上界为正，哪怕很小，也不写成精确 optimum=0。若部分失败，保存已写原件、失败和计数，不形成全 η 完成结论，也不自动重跑或修改 dual。

范围仅为固定 source world、原信息合同和两种已曝光 law。VaR tail cuts、更多 LP、新策略及跨世界泛化不在本协议内。后续权重优化或候选构造需要新的预声明，当前源码没有这些入口。
