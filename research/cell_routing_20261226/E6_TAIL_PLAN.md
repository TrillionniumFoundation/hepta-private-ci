# 固定 84 个尾计数的二次复核

来源为 Hepta main [731ae66e 的结构下界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/731ae66ebe30e5b4591a149c1204d91d143eb571/research/wsp_continuation_20261226_29b5/structural_bounds/STRUCTURAL_MODEL_BOUND.public.json)与[尾积分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/731ae66ebe30e5b4591a149c1204d91d143eb571/research/wsp_continuation_20261226_29b5/structural_bounds/LAYER_CAKE_MODEL_BOUND.public.json)。已看到计数。本页固定复核流程和两项新比较，属于事后分析。不能追认为原实验的预先检验。

1. 原结构下界使用联合上界保守逆推二项成功概率。先对两策略、两组、21 个阈值的全部整数参数、单调闭包、尾积分和极端分布逐项重算。保留原错误预算与原始失败的 42 个门。
2. 同一组单侧阈值事件，精确整数求二项上尾，二分网格步长 2⁻³⁶。取新下端点与原下界较大者。二者是同一个单调计数统计量，违反二者中较大者的事件仍为一个尾事件，可核对它沿用原坐标预算。比较尾积分。另求网格右端给出的数值误差上限。
3. 另从尾计数还原每组 512 个向下量化的非负节约量。参考[均值的投注推断](https://doi.org/10.1093/jrsssb/qkad009)，用 Beta(1/2,1/2) 混合、每条件 1/3000 共六条件作固定算法敏感性检验。先逐组，后对同一对世界的组平均做最不利匹配。后者另需跨对独立、同对来自正确联合分布，不能从各自边缘同分布推出。零阈值和整数相等单独核对。该项为新提出的方法，额外名义错误预算为 1/500。不能用观察结果后选择分析的过程冒充真实部署的错误率控制。

所有结论都以模型内提前终止和完整条件分布保护对每个世界成立为前提。这里不重算世界、不做参数写入、不改原晋升规则。任务调用次数不包括额外模型前向、分布计算和通信开销。另报告容许的额外成本，明确什么代价会吃掉条件下界。
