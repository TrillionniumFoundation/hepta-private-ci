# 核对可逆偏置写回与精确半径

从[前一次核对](MAIN20_ZH.md)到 [702ac320](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/702ac320c106ad03c19a03aef0370b80bd9ebb7d)，新增 74 个路径，另改 2 个路径，全部在 WSP 研究目录。读回 76 个不同文件对象，共 882,411 字节，按 Git 格式重算对象标识。除[清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/702ac320c106ad03c19a03aef0370b80bd9ebb7d/research/wsp_continuation_20261225_3b67/MILESTONE_21_PUBLICATION.json)自身，75 项的路径、对象、长度和 SHA256 全部一致。

- [三偏置写回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/702ac320c106ad03c19a03aef0370b80bd9ebb7d/research/wsp_continuation_20261225_3b67/native_bias3_patch_v1/RESULTS.zh.md)有 30 例参考、60 次 Core 和 60 次原生运行。父向量完整核对，半径合规时只写前三项，保留第四项。原有结果使用固定输入，没有修改实际模型。
- [半径内的最优选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/702ac320c106ad03c19a03aef0370b80bd9ebb7d/research/wsp_continuation_20261225_3b67/e6_bias_radius_frontier_qualification_v1/RESULTS.zh.md)核对了 17 组精确三偏置距离，测试含舍入后不变和越过半径边界。资格测试未接入真实模型。
- [事件排序和计价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/702ac320c106ad03c19a03aef0370b80bd9ebb7d/research/wsp_continuation_20261225_3b67/e6_event_sweep_adapter_v1/RESULTS.zh.md)验证先池化再取 CVaR 的小例子。本文用条件分格的嵌套效用，不能沿用该例子的数值排序。

这些条目来自对主线记录的读取。[新四句预测器](../continuation/process.py)有 4 个末端偏置，也适合试用同一原生半径门。此时第四项的语义是第四个文字类别，不能将其解释为原 WSP 模型的信念量。完整模型、读出语义、允许改动的范围、实际文件和保留模型的可回退性均需另行核对。
