# 共享头代理目标双界的独立数学审阅

对象为 `belief_joint_interval_analysis/exact_fit_bound.py`。此分析器只读取已冻结矩阵、候选和 solver 建议的对偶量，不重新训练或修改候选。以下针对存储 F64 数值代表的实数仿射系统，系数按冻结数学目标的有理数定义解释，不声称训练程序每一步浮点 loss 与该目标逐 bit 相等。

参数变化为 δ，坐标约束 `|δ_j|≤B=1/16`。目标为

\[
f(\delta)=\frac1n\|\Phi\delta-t\|_1+
\frac{100}{m}\sum_k\max(0,(A\delta-b)_k)
+\frac{1}{10^6d}\|\delta\|_1.
\]

任取满足 `|u_i|≤1/n`、`0≤v_k≤100/m`、`|z_j|≤1/(10^6d)` 的向量，由绝对值和正部函数的支撑表示，

\[
f(\delta)\ge\delta^\top(\Phi^\top u+A^\top v+z)-u^\top t-v^\top b.
\]

在 box 内对右侧求最小值，得到

\[
f^\star\ge L=-u^\top t-v^\top b-B\|\Phi^\top u+A^\top v+z\|_1.
\]

目标非负，所以 `max(0,L)` 仍是有效下界。结论不要求对偶建议最优或满足 stationarity，只要求三个坐标界。把 solver 输出转为精确 Fraction 后逐坐标 clipping，能在建议不精确时保持下界有效。审阅代码的 HiGHS marginal 符号转换与 epigraph 约束顺序一致。

实际候选以 `Fraction(new_word)-Fraction(parent_word)` 形成真实参数差；精确验证 box，再计算 f，得到可行上界 U。因此 `U-L` 是该候选对这个凸代理问题的次优差上界。数值小应称为相应精度内的最优性证据，不能把非零 gap 写成精确全局最优。

仅取 v 项并除以 100，得到 mean-hinge 下界

\[
H_{\rm lb}=\max\left(0,\frac{-v^\top b-B\|A^\top v\|_1}{100}\right).
\]

若严格为正，实数 box 内无法同时满足全部仿射不等式；若为零，只表示本证书未证明不可行，不能反推可行。浮点 LP 的 infeasible 状态不能代替此证书。

**边界：** 此证据只覆盖固定仿射/logit 代理系统，不直接覆盖重新计算的 tanh、sigmoid、浮点 matmul、动作 tie-break、未见状态或生产 NDU。完整 Actor 与独立 payoff/CVaR 验证仍需保留。对偶分析器的这一边界恰当；没有发现下界公式的数学错误。
