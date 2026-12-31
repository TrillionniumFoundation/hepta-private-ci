# 任意 κ 存储界：合成资格与范围

本轮一次受限子进程执行 22 个独立控制，22 个全部通过。共有 19 次 bound API 调用：8 次成功、11 次预期拒绝；8 个微型合成流水线点由独立整数/Fraction IEEE 最近偶数 oracle 逐步计算。新正范数区间另外检查 11 个精确幂/非平方值，包含最小 F64 次正规数量级。

核心 identity 控制将逐步舍入公式直接展开，精确验证 β+ρVK 及 β 展开式，保留全部高阶与 subnormal 项。非正交抵消、parent 舍入吞掉更新（真实存储能量为零但理想能量非零）、非 binary64 κ 的入口舍入、F32 次正规父值、极小 v/w、巨大有限 v 配小 κ、有效全域正下界和 selector 下界不能扩张的反例均有独立控制。拒绝测试覆盖域标签、零方向、输入类型/维度、不可表示 u、负能量、矛盾下界、位数上限与 trace 重用。

Whole-child wall 0.1231047290002607 s；user CPU 0.060509 s；system CPU 0.016138 s；peak RSS 8832 KiB。限制为 1 CPU、1 thread、512 MiB address space、30 s CPU、40 s wall。内部时间嵌套于外层，不相加。规范 Fraction 接受的最大位数为 5589；预期超限输入另外记录更大的 observed 位数。源码前后逐字节 SHA 一致。

先前另有 1 次 synthetic smoke API 调用，记录于 PREQUALIFICATION_SMOKE.json；未量取其独立 whole-process 成本，保留 null，不将其虚计入本次进程成本或抹除。没有旧大型资格重跑。真实 NPZ 读取、模型 forward、真实 candidate 构造、优化器调用均为 0。

这些控制证明参考实现与所列合成 oracle 的一致性，并不替代任意维度的数学证明或实际来源绑定。接口当前要求 ||v||>0、||w||>0；v=0 的理论简化已写明但未实现。它接受经独立证明的任意全可行理想下界来源，包括有效的加性修正；不会从字符串范围标签验证证明，也不会把旧 selector 下界扩张。当前尚未执行实际 all-κ 存储下界实例化。

公开 aggregate 原始文件已核实包含六个 exact squared norms、候选 U、binary64 u 和同源身份记录。接线记录见 AGGREGATE_INPUT_REUSE.json；后续可以在审阅后只读公开 JSON，不重新读 NPZ。
