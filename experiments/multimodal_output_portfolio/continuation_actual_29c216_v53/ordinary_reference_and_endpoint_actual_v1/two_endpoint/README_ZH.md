# Stage18 七模式的两端点实数定理

这份独立补充给出了 Stage18 未使用的额外结构：六组阈值严格先 row0 三组、后 row1 三组；完整18个 joint(i−a) 保存差为 row0 九负、row1 九正。原八个 C0 的共同盒严格坐标单调，原 raw CE 保持其完整质量项并严格坐标单调，所以在固定实数提升下，七模式满足 J0>J1>J2>J3<J4<J5<J6，最大值只需比较全a和全i。

`THEORY_ZH.md` 给出完整推导、原 paid 费用位置、Stop 的同头变化、舍入模式边界和 IEEE 不保证。`SAVED_RELATIONS.json` 给出18个实际差、六阈值、32个 child 角、八个单调裕量和全部原件 pins。`check_saved_relations.py` 仅用标准库和 Fraction 核保存关系；已实际执行一次 exit0，执行返回保存在 `SAVED_ARITHMETIC_EXECUTION.original.json`，未调用任何项目函数或新目标。

四个输入原字与九件原报告/源码共13件完整保留，准确出处见 `READSET.json`。源码放在 provenance 中仅供静读，不导入。已冻结原 B/e032、Stage18、A、旧 reader 和所有 actual 均不改。

本包没有普通 B 实际运行，未选择端点赢家，未给 IEEE 全盒最优，未闭合普通 B 的完整 payload/target/payoff 来源桥。它缩小的是固定来源、固定有限实数族的最优候选集合，不是多模态大模型或动态训练的全局最优证明。

复核路径为：先完整读理论与 readset，再审 checker 的纯保存运算，最后读现成结果。不需要重跑模型、codec、native、CE 或 J，也不需要为了读取现有结果再次运行 checker。若另做保存算术复核，应使用新的输出目录；本次输出创建式写入，重复运行不会覆盖。
