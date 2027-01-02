# 12 维目标与物理量口径

原构造器、规划器、检查器和其19项冻结保持原字。这份追加说明适用于新的私有 owner。

第 h 对后验列的四个权重为 row0=(-a_h/2,+a_h/2)、row1=(+a_h/2,-a_h/2)。令 S 为原父锚 RMS 权重，则 H_h=(S_even²+S_odd²)/2。后验部分物理加权 L2 平方为 ΣH_h a_h²。原检查器返回 objective_value=½ΣH_h a_h²，因此新结果明确命名 HALF_PHYSICAL_POSTERIOR_WEIGHTED_L2_SQUARED，并同时保存 2*objective_value。

全字段量还需加固定 old24 的加权 L2 平方常数；本轮不重新计算该常数，不把原 old_cost（加权 L1）当这个常数。此因子2不改变 argmin 或原 KKT 符号。LP 则直接报告后验加权 L1，whole_field_parent_weighted_l1=old_cost+objective_value。

本轮只给连续域规划和独立 KKT 核验。不会把有理点写成 F32 字段，不计算原双行 F64 点积，不评估终点标签、ACT/ESCALATE、收益或 NDU。原354保护行、原父预算和 old24 一直保留。原二维近锁死不能推出12维无解；迭代/位宽/工时耗尽也不能推出无解。
