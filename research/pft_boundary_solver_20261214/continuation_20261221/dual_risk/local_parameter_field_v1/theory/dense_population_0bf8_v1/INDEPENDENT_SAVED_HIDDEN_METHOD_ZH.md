# 保存 hidden 的独立支撑复算方法

本文件是静态方法准备，不启动模型、不读取新语料或抽样，也不表示总体实验已经完成。它补充单次 dense G18 总体试验的后验数据核验，不替代原运行身份、模型调用记录及算术假设。

## 完整覆盖与身份

复算应绑定最终冻结源清单、PROTOCOL、SAMPLES、POSITIONS_LABELS.npz、ROWS，以及 HIDDEN/ACTIVE/DISTANCES2/GAIN/GATES.npy 与结果/执行回执，不允许读取旧 5092 行或已观察 dense future64 后改记为本轮数据。成功状态要求本轮完整 5391 行，原有序位置表的所有重复都保留。对每一行交叉检查 draw 编号、位置、标签、active cell、完成标记和对应 hidden；不按行抽样，也不去重后再计样本量。

从完整归档逐字核验全部文件 SHA256、数组形状、dtype 和有限性，并核验 ROWS 中每个已记录的逐行数组 SHA256；文件哈希与裸数组哈希须保持区分，未保存的原裸数组哈希不能补造。hidden 必须为 F32 的 5391×128；centers/radii 必须来自已冻结 FIELD.npz（SHA256 `14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c`）。重复位置应对应同一确定性运行时函数；若保存 hidden 不同，须报告，不可悄悄去重或挑选一次。

## 原生支撑复算

独立实现只读取 hidden、centers 和 radii，不导入运行器或 field 的 active 函数。将有限 F32 hidden 与 centers 精确转换到 F64，按声明计算图计算差分、平方、128 项和，再以严格 `< radii2` 判定。完整覆盖 5391×33=177,903 个行/单元对，共 22,771,584 个坐标差平方项；可分块以控制内存，不能遗漏任一行或词表事件。

检查每行至多一个激活单元，与 ROWS/ACTIVE.npy 中的原生 active 标记逐项一致，并重算总命中数。active 事件不能由 gain 非零、candidate 与 parent 不同、NLL 变化非零等事件代替；原生支持命中即使最终舍入不改输出也必须计数。

这一步不需要加载模型，也不需要重新计算 50,304 列完整头。若本轮存在命中，则另外核验保存的该行父/候选完整 logits 和路由数组；完整词表 NLL 只能作为描述量，不能删掉命中后补抽到零。

## 独立的非命中舍入余量证书

单纯在同平台重算距离，可以发现实现或记录错误，但不等于任意后端的算术证明。可以额外使用已有 G18 证明的同一最近偶数普通 F64 计算合同，给保存 hidden 的全部非命中加一个精确有理余量检查。

记 exact D=||h−c||²，u=2^-53，γ=130u/(1−130u)。已有距离界为

    (1−γ)D ≤ D_native ≤ (1+γ)D。

独立普通 F64 距离 D_check 满足同样的界。设 r² 为精确读取的保存 F64 半径平方，q_check=fl(D_check/r²)，m 为全部 177,903 个有限正 q_check 的最小值。若这些比值处于正常数范围，则

    D_native/r² ≥ [m/(1+u)]·[(1−γ)/(1+γ)]。

把保存 m 当作其精确二进制有理数，用 Fraction 精确计算

    L = Fraction(float(m))·(1−260u)/(1+u)。

这里 (1−γ)/(1+γ)=1−260u 是精确代数等式。若 L>1，则全部已保存 hidden 在任一满足该归约误差合同的原生计算下均不能命中；严格 `<` 的边界条件没有被改为带容差比较。若 L≤1，这个额外充分证书不通过，不能用近似的“差不多在球外”替代。应保留涉及边界的行/单元对，并明确区分原生实现的实际复算结果与额外证书的失败；必要时对歧义对用精确 dyadic 整数平方和细查。

该余量证书只针对保存的 finite F32 hidden，依然条件于声明算术合同；它不证明未抽中位置的 backbone 输出有限，不证明任意硬件或 fast-math 图满足合同，也不证明相同 token 位置在另一 backbone/runtime 下会得到相同 hidden。

## 统计及证据边界

精确核验 20·1799^5391≤1800^5391 且 20·1799^5390>1800^5390。全部 5391 个有放回 IID 位置、原生零命中、不可变身份、完整执行计数和失败处理都满足时，才可结合全总体逐点条件包络 |ΔNLL|≤18S，报告本轮固定有限分布的条件错误率至多 1/20、风险预算 1/100。保存 hidden 的复算没有重新证明抽样器独立性或全总体算术包络。

若没有保存每个未命中行的完整父/候选 logits，独立读回只能重新核验支撑和原日志的 alias/位比较记录；不能声称在读回阶段逐字重做了所有历史 logits 比较。原运行的 model/field started/completed 计数是记录一致性，不是独立重复模型执行。源/参数不变性、熵源、原始调用顺序和业务效果须保留各自来源。

本方法不增加采样列表或置信预算，不把旧 scalar G=17 的 1/1700 乘上 G=18 后继续宣称 0.01，不以观测到的最大改变量替换全总体 G，也不作语言泛化、自由生成风险、训练收益或去中心化效率保证。

## 已读取来源

上述算术合同来自固定 Git commit `5a2bee2f68a8856541198d034a680ea313cf9aad` 的 [dense G18 证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/theory/dense_field_amplitude_v1/PROOF_ZH.md)与 [scalar v2 总体风险证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a2bee2f68a8856541198d034a680ea313cf9aad/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/theory/population_risk_v2/PROOF_ZH.md)。本轮位置分布和 5391 的设计见 [PROTOCOL.json](PROTOCOL.json) 与 [DESIGN_ZH.md](DESIGN_ZH.md)。这些文件提供推理与冻结身份，不能代替本轮实际完成证据。
