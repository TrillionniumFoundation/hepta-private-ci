# 保存精确活动解的投影最优性与原约束误差界：独立数学复核

## 范围与来源

本记录只审核 ROOT 提出的代数推论，不重新读取原矩阵、求解线性系统、执行 QP、生成候选、运行神经头或重算支付分布。推论所需的构造、全行可行性和参数字验收，沿用已结束的唯一事件 `wsp0b80-b49-shared-head-exact-active-real-once-v1`。

该事件原 H 为 `1a29ebdb782-d253-bbe7`；完整总结果为 17,745 字节，SHA-256 `cbb629e515c1dabff54ec5b0189ab9c04fe0ffe5a0334d2fb6833c01964c579e`。执行核心 `exact_active_repair.py` 为 8,034 字节，SHA-256 `774a7d16ee3713ffaa5251430f41f1f82e956104a65d710507eec7b39a84c811`。

以下是条件成立时的数学证明。保存结果中的 `multipliers_nonnegative=true` 和完整行检查是既有核验记录；本短审不把重述这些字段说成另一次独立逐矩阵核验。ROOT 后续如从保存的精确标量计算数值界，应另存输入身份、公式和结果，不改原科学输出。

## 1. 固定保护余量问题的唯一最优性

令父参数为 \(\beta_0\in\mathbb R^{49}\)，原验收约束为 \(A\beta\ge b\)，原参数球为

\[
\|\beta-\beta_0\|^2\le\rho^2.
\]

本次唯一构造使用同一个正的存储保护余量 \(g\)，生成约束为 \(A\beta\ge b+g\mathbf1\)。原有严格动作条件已经包含在原始 \(b\) 中，此处并不删除或重新选择它们。令固定的 23 行有序子集为 \(I\)，\(C=A_I\)。已保存的精确构造为

\[
CC^\mathsf T\lambda=b_I+g\mathbf1-C\beta_0,
\qquad \beta_*=\beta_0+C^\mathsf T\lambda.
\]

如果完整精确检查确认

\[
A\beta_*\ge b+g\mathbf1,\qquad \lambda\ge0,
\]

把 \(\lambda\) 在非活动行扩展为零，记为 \(\widetilde\lambda\)。则：

1. 原始可行性成立。
2. 对偶可行性 \(\widetilde\lambda\ge0\) 成立。
3. 驻点条件 \(\beta_*-\beta_0=A^\mathsf T\widetilde\lambda\) 成立。
4. 活动行等式与其他行零乘子给出互补条件。

因此 \(\beta_*\) 满足

\[
\min_\beta\frac12\|\beta-\beta_0\|^2
\quad\text{s.t.}\quad A\beta\ge b+g\mathbf1
\]

的 KKT 条件。该目标严格凸、可行域凸，所以 \(\beta_*\) 是唯一全局最优点。这里不需要再求一个优化问题，也不需要把候选的数值求解器状态当作证明。

若同一个 \(\beta_*\) 已通过原参数球检查，则给上述问题再加入原球不会改变其最优点：它仍可行，而较小可行域中不存在比原全局最优值更小的点。这不要求球约束必须是松弛的。

## 2. 对原未增加保护余量问题的可计算下界

这里的“原问题”始终保留原 \(b\) 中的动作严格余量，只移除本次额外的 \(g\)。它不是移除全部严格条件的问题。

记

\[
P_*=\tfrac12\|\beta_*-\beta_0\|^2,
\qquad P_{\rm hat}=\tfrac12\|\widehat\beta-\beta_0\|^2,
\]

其中 \(\widehat\beta\) 是唯一一次 RN-even 序列化后的实际 binary64 参数，作为精确 dyadic 实数解释。对原约束 \(A\beta\ge b\)，采用拉格朗日函数

\[
L(\beta,\widetilde\lambda)
=\tfrac12\|\beta-\beta_0\|^2
 +\widetilde\lambda^\mathsf T(b-A\beta).
\]

同一非负乘子给出的对偶下界为

\[
D_0
=\widetilde\lambda^\mathsf T(b-A\beta_0)
 -\tfrac12\|A^\mathsf T\widetilde\lambda\|^2
=P_*-g\sum_{i\in I}\lambda_i.
\]

它对加入原参数球的原问题也有效，因为进一步限制原始可行域只可能提高最小值。\(D_0\) 不必非负；即使为负，它仍是合法下界。

记原行加原球的唯一最优值为 \(P_{0,\mathrm{opt}}\)。如果保存验收确认 \(\widehat\beta\) 通过全部原行与原球，则

\[
D_0\le P_{0,\mathrm{opt}}\le P_{\rm hat}.
\]

于是定义

\[
\Delta=P_{\rm hat}-P_*+g\sum_i\lambda_i
\]

便有

\[
0\le P_{\rm hat}-P_{0,\mathrm{opt}}\le\Delta.
\]

精确输入和前提一致时 \(\Delta\) 必须非负。若保存值判读得到负数，应拒绝该判读并检查绑定、符号或公式，不能截成零掩盖问题。

## 3. 到原连续最优点的距离界

令 \(\beta_{0,\mathrm{opt}}\) 表示原行加原球问题的最优点，避免与父参数 \(\beta_0\) 混淆。可行域闭且凸，平方距离目标为 1-强凸；投影的一阶变分不等式给出

\[
P_{\rm hat}-P_{0,\mathrm{opt}}
\ge\tfrac12\|\widehat\beta-\beta_{0,\mathrm{opt}}\|^2.
\]

因此

\[
\|\widehat\beta-\beta_{0,\mathrm{opt}}\|^2\le2\Delta.
\]

这个结论是连续参数空间中“最小改动”的最优性误差界，不是 NDU 最优性、支付最大化、所有 binary64 点中的离散最优性或概率校准证明。实际 F64 动作与教师一致、固定 own law 下支付分布可复用，来自已经单独完成的原 AST 生产者验收及支持匹配定理，不能由上述 KKT 推论替代。

## 结论

在完整精确构造、所有生成约束可行、原 23 乘子非负及序列化原行/球检查的既有前提下，ROOT 提出的三个公式和结论均成立。建议将任何后续精确数值代入标作“保存结果的事后代数判读”，与原唯一候选生成和实际头验收分开留存。
