# ACT rank-one 数值界独立静态审查

审查对象为冻结 `DERIVATION.zh.md`（925c74bd…）、`bound.py`（f630d5d6…）、`qualify.py`（90c86a83…）和 `PROTOCOL.json`。仅阅读与代数核对，没有运行资格程序、读取新 checkpoint、执行模型或改变原协议。

## 静态结论

未发现阻断本条件命题的代数或实现错误。两轮合并舍入到 rank-one 范数的转换、含渐进下溢的未合并前向界、目标 0/1 不同的严格性，以及 Fraction 向外计算均一致。这不是对实际 Torch 后端已经满足算术前提的证明，也不建立实际候选的预算或模型质量。

令 `D=baᵀ`，`T=RN(D)`，`E=RN(W+T)−W`。逐项有

`|E−D| ≤ (u|D|+σ) + u(|W|+(1+u)|D|+σ)+σ`

`= u|W| + u(2+u)|D| + (2+u)σ`。

Frobenius 三角不等式、128 项以内常数误差的 Euclidean 范数，以及 `1−u(2+u)>0`，给出原式的 `R`。rank-one 恒等式 `||baᵀ||F=||b||2||a||2` 是覆盖任意有限因子缩放的关键；不能把它直接推广到存在因子相消的 rank-two。

最多 `n=2d` 个通常乘加/加法舍入节点时，每个节点的绝对下溢误差在后继节点中受到至多 `1/(1−nu)` 的传播上界，故 `nσ/(1−nu)` 保守覆盖逐项、反向、树形归约及减少节点数的 FMA。再由 Cauchy–Schwarz 得到原式的点积界。

固定实际 base logit `sᵢ` 后，`qᵢ=RN(sᵢ+RN(bᵢt))` 满足

`|qᵢ−sᵢ| ≤ (1+u)² |bᵢt| + u|sᵢ| + (2+u)σ`。

两行相加，并使用 `||b||1≤√2||b||2`，恰好产生实现中的四项：rank-one 与 dot 相对误差、由 B 放大的 dot 下溢绝对误差、base logit 加法误差、两行外层绝对舍入误差。即使有效矩阵更新很小，也不能删除后两项或假定因子缩放没有数值效应。

最低索引平分规则下，`m+M≤0` 确实排除目标 ESCALATE=1；`m−M>0` 才能排除目标 ACT=0。后一条件不能改为非严格。实现的两个布尔判断保持这一差别。

## Fraction 实现与合成资格源码

`f32_words` 对 normal/subnormal 的幂指数、符号及非有限拒绝正确。`FMAX=(2²⁴−1)2¹⁰⁴` 正确；零符号不影响本绝对误差命题。`sqrt_upper` 使用整数平方比较决定是否加一，返回确切不小于根的 Q80 数，不依赖浮点 sqrt。各项只做正数乘加/除法，调用这些向上根界仍向外。

合成资格的独立 RN 通过有序 binary32 格点二分、最近距离及偶数最低位选择实现，包含 subnormal、halfway 和有限溢出边界。四个显式构造与 64 个固定 seed 构造分别比较四种 dot 算序。`merged_zero_unmerged_nonzero` 例说明 merged F32 更新可为零、未合并原始分数仍非零，能够发现把理想实数半径误当完整机器证明的错误。

这些只构成预定合成资格设计的静态检查。此审查没有替代该一次资格结果，也没有把合成精确 RN 当作实际 Torch 调用的后端资格。

## 应用到 Pocket4 之前必须绑定的材料

1. **预算中心。** 当前 `ResidentDecisionCell.restore_parent` 在恢复父参数后重新记录 `parent_effective`。下一代编辑的约束中心可能是当前 child，不能直接用 `0.005||W_base||` 当累计到原基座的半径。若已证明 `||W_new−W_ref||≤r_edit`，须先向外形成 `r_total=r_edit+||W_ref−W_base||`，再作为本函数相对基座的 `merged_radius`。
2. **精确预算。** `norm_report` 的 F64 范数、除法和显示小数本身不自动建立实数半径。需要对绑定 F32 merged 原字的差、平方和及阈值使用精确/向外计算，并包含接受谓词的容差；不能遗漏代际锚点、其他列或合同中额外 allowance。
3. **分数来源。** 本函数的 `base_logits` 必须是固定基座线性层实际输出的 F32 原字。现有 child 的 `action_logits` 已含 child adapter，不能直接替换 `s`。若只有 child logits，需要额外恢复真正 base 分支输出，或另推以 child 为参照、包含两次机器分支差的界。
4. **激活与映射。** 特征是 ACT2 的 256 维真实输入中的前 64 列，与 `MaskedActionLinear.col_index` 一致。保持上游、scorer、PRICE 置信特征、偏置与输入不变；若同时编辑 scorer，ACT 上游输入会改变，本固定激活界不直接适用。
5. **后端算序。** 需要 IEEE F32、nearest-even、渐进下溢、没有 TF32/FTZ/DAZ、有限中间量，以及冻结的节点数和未合并算序。CPU profile 的旧声明与新解释器不能无条件互换；特定候选 head replay 应先证实 NOOP 原字一致。
6. **家族范围。** 固定当前 A 只改 B 的可达方向是一维；反对称 rank-one 的完整 64 维 margin 方向族更宽。前者失败不能证明后者不可分，后者被本机器界排除也只针对该半径/激活/算术合同。

正共同温度不改变理想 raw argmax，却会改变实际 v2 的概率、5/6 研究推荐和 `|margin|>10T` 的 OOD abstain。不能从温度较大单独推断 Adam 失效，也不能把 parent-correctness 的 ACT/ESCALATE 诊断成本称为买卖或 NDU 收益。
