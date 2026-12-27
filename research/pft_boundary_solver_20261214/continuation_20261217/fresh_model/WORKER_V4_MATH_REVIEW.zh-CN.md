# Parent-centered CE 增量独立数学审阅

审阅对象：natural_objectives.py Git blob b4490ef702726a75fc4a426f0df0b1efbc3d032b，测试源码 a326b71c7d51af55b33a59890171395a263b6265。基线为异常语义已修复的 19be07763f7966298f03627a7004c8817e3d5cd8。本次实际读取新 objectives 全部 CE 代码和新增 centered/full 值及梯度对照；没有运行这些测试或新的模型观测。

结论：目标值的精确等价式成立，内部范围的梯度正确；有一处确切边界依赖应消除：safe 对 |update|=40 仍选 clamp 路径，某些新版 PyTorch 的 scalar clamp 在边界返回零导数，会使该点的梯度不同于原光滑 CE。最小修复是把 <=40 改为 <40，让等号进入原 logsumexp fallback。其余目标、保护、正则、网格、预算和最终指标不变。

## 1. 等价恒等式

设 \(u=H\Delta\)，父模型完整词表概率为 \(p_j=e^{z_j}/Z_0\)，可写行为 \(C\)，且真实标签 \(y\in C\)。由于其他词表行固定，
\[
\frac{Z_\Delta}{Z_0}
=1+\sum_{j\in C}p_j(e^{u_j}-1).
\]
所以逐例 NLL 改变量恰为
\[
\log\!\left(1+\sum_{j\in C}p_j\operatorname{expm1}(u_j)\right)-u_y.
\]
代码的 parent_class_probability 使用含词表补集的 parent_normalizer。因此 optimization_loss 等于原 \(J_B(\Delta)\) 减去父模型平均 NLL，而非只在可写行内重新归一化的分类损失。保护与正则项原样加回；减常数不改变精确目标的梯度、强凸性、极小点或 Wolfe 条件。

对任一可写坐标 \(j\)，导数为
\[
\frac{p_j e^{u_j}}
 {1+\sum_{\ell\in C}p_\ell(e^{u_\ell}-1)}
-\mathbf1_{\{j=y\}},
\]
正是完整词表 softmax 梯度的该分量。链式左乘 \(H^\top/N\) 后得到同一 Delta 梯度。

## 2. clamp 和 fallback 没有剪裁真实目标

代码仅在一行所有 \(|u_j|\le40\) 且 relative_change \(>-1/2\) 时使用 expm1/log1p 路径。在该选中区域，update 的 clamp 不改变值，log1p 前的下界 clamp 也不改变值。

其他整行通过索引赋值替换为
\[
\operatorname{logaddexp}
 (r,\operatorname{logsumexp}(z_C+u))
-\log Z_0,
\]
随后减 \(u_y\)。这里用的是未剪裁的 update，因此两个分支在实数中是同一个函数。被替换行的旧 normalized_change 不再影响输出梯度；其内部 expm1 输入预先限幅、log1p 参数预先远离 -1，也避免了常见“未选中分支仍产生无穷导数再乘零”的问题。

**必须处理的精确边界：** \(|u|=40\) 目前仍被 safe 选中。虽然 clamp 在此处保持数值，自动微分的边界次梯度未必为 1。PyTorch 官方 PR #191142 的已合并变更明确把 scalar generic clamp 的活跃边界导数改为零；因此不能仅凭旧版本习惯对所有受支持环境断言梯度等价。

官方原始依据（本次已实际核读，合并标记为 2026-08-03）：
https://github.com/pytorch/pytorch/pull/191142
合并提交为 3a978f1。本文不假定当前执行机已使用该变更，只指出现有源的版本敏感边界。

建议把 safe 的 \(\max|u_j|\le40\) 改为严格 \(<40\)，等号整行走原 logsumexp fallback。这样所有选中 clamp 分支都严格位于光滑内区，完全无需依赖 clamp 的边界次梯度。relative_change=-1/2 已经使用 fallback，无需改变。两个分支在实数中代表同一个光滑目标，所以改变分支归属不改变科学目标。

可检验反例：单个可写类、父概率 1/2、真实标签就是该类、u=40。正确归一化项对 u 的导数接近 1；若 clamp 边界导数取 0，centered 梯度少了约 1。值比较可能仍通过，故只比较值不足以发现此问题。应增加 exact +40（及临近两侧）的 full/centered 梯度检查；该检查属于这一具体分支风险的回归，不是另加候选或调参。

非有限 update 不在等价性的有限输入假设内，仍由既有 objective/gradient failure 路径拒绝。

## 3. 零点、报告与实际停止规则

零更新时 expm1(0)=0，centered loss 在当前表达式中为零；新增 oracle 进一步将其梯度与父模型完整词表手算梯度比较。

closure 改用 optimization_loss，独立 initial/final evaluate、所有 JD/JB 诊断、原 full CE 及其梯度仍保持原定义。报告明示 original_full_vocabulary_JB_minus_parent_NLL_constant。原外部 Frobenius 1e-7 门、异常不接受规则、9996+2+2 的全局预算均未改变。因此修改若改善数值停止表现，属于同一目标的稳定求值，不是用不同指标掩盖原来的未收敛。

测试增量在原完整词表值/梯度 oracle 上增加 centered 加回 baseline 的值比较以及 centered/full 梯度比较。实际 19 项是否通过必须由执行代理的新回执证明。本审阅不把旧 14/15 结果改写成成功，也不因为数学恒等就宣称 L-BFGS 已达标。

由于 parent probabilities、原 logits 和 log-normalizer 仍是 FP64 表示，两个表达式的有限精度值和梯度可能有舍入差异；稳定表达式不等于区间证书。其最终效果需要实际资格测试，且运行时仍以原完整目标的独立外部梯度检查为准。

本稿取代尚未向根代理交付的草稿 blob 9701a732aa4fa2d6018551b890c48d906e881376；草稿对 clamp 边界沿用了旧实现直觉。最终稿根据已实际核读的官方变更纠正此点，未覆盖或删除旧字节。
