# 固定包含区间算子的边界审阅

本目录的 interval_math.py 按固定 Git blob 原字节复制；冻结时核验 Git blob、SHA256，并仅作 AST/compile 检查。此时没有执行该模块或新求解器。

## 已核读的事实

- 固定 BITS=160，区间端点是整数除以 2^160；ratio、乘、除、整除向外取整。
- 除法要求整个分母区间的下界严格为正；不能把下界为零的 eta 区间解释成可除。
- exp 的完整输入区间必须包含于 [-32,32]。先除以 1024，取 48 个非常数 Taylor 项，加固定尾界，再平方 10 次。
- 缩放后真实自变量绝对值至多 1/32；尾界 2/(32^49*49!) 充分覆盖剩余级数。平方前要求下界为正。
- log 要求输入下界严格正；逐端点按 2 的幂缩到 [1,2]，用 128 项 atanh 级数及固定正尾界。
- atanh 的真实 z 在 [0,1/3]；区间端点可略超出 1/3，有限和仍用区间计算，尾界针对被包含的真实 z。
- log2 是同一固定级数构造的缓存区间。全程不清零 COUNTS，不重建精度；缓存对费用的影响按实际顺序记录。
- vendor 的 ce(moment) 固定除以 5，不能代替任意 Native eta。本参考只调用 exp/log/Interval 原语，并显式除以正 eta 区间。
- 原码的 bounded-exact codec 也完整保留，但新求解器不调用其大整数递归编码器。

## 使用条件和失败

eta 从 Native 相同的 F64 位串取精确有理数，再向外包含；奖励来自 FixedQ32 raw/2^32；联合概率直接使用 count/sample_count。不存在 Q32 概率近似的二次引入。

用各联合结果区间下界的最小值作精确 dyadic 中心 c，计算：
Q = c - log(sum_j count_j exp(-eta*(R_j+V_j-c))/N)/eta。
若只有一个联合原子，CE 恒等于 R+V；若所有联合结果均为同一精确点，也直接返回该点。这两个恒等式不使用未声明浮点近似。
其余结果可与全部联合结果的包围范围相交，因为正概率 entropic CE 必在最小/最大结果之间。

任何 exp 域外、非正 log 下界、非正除数下界或预算耗尽，都保留未解决状态及已完成子节点记录；不扩大域、不换精度、不改 eta、不重启实验。
预定 eta=64 反例用于验证域外拒绝；它不是图不可行，也不是 Native 算子必定失败的证据。

## 证明范围

单个区间算子包含真实标量结果；对有限 DAG 按 rank 升序归纳，child 值包含式、CE 的逐坐标单调性和 max 的包含式共同给出每状态 V* 的区间。
这里没有浮点 exp/log 提供的误差界。区间宽度是固定原语和递推所产生的计算包围宽度，不是统计置信区间。
F64 导出字值的舍入误差另行给出；Native 实际 exp/ln_1p、加法和选择阈值的误差并未因此闭合。

原始区间文件身份见 SOURCE_BINDINGS.json。对应固定提交：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbea3ae77d96a7b8338ce6124cfb4fde50958189/research/ndu_completion_20261219/usps_root_aggregation_20261222/v1/references/interval_math.py
