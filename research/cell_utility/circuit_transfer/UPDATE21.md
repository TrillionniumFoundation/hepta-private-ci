# 2026-12-26 07:29 UTC 上游增量

[第 21 次主线树核对](main21.json) · [上一轮](REFRESH.md) · [上游合并记录](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/702ac320c106ad03c19a03aef0370b80bd9ebb7d)

Hepta 主线新增 74 项、改动 2 项，均在 research，下有 19,865 条主线非目录路径。对[上一轮目录树](main20.json)应用此次变更，独立重算全部 Git 目录对象并复核根 e71f77ce4dbd2694886dc94b32d4564d5e63529f。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。

[Hepta 的第 21 节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/702ac320c106ad03c19a03aef0370b80bd9ebb7d/research/wsp_continuation_20261225_3b67/README.zh.md)报告受限三偏置写入通过 30 份参考、60 次 Core 与 60 次原生比较，三组逆向恢复 32 字节，事件适配与精确半径各有单独的资格测试。上游记录 Colab 任务状态完成，正在回收结果。状态和本地数值比较均不足以证明 Pocket4 实际生产收益。

[Chain 的公开归档查询](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a3684edd0792526e173d4a03278b8ab2e641f24d/qualification/trajectory-useful-learning/public_fit_dispatch.md)完成了上轮预案的正序和逆序重跑。消费分区 430 条，动态专家共请求 654 次，单专家 650 次，固定频次 731 次，完整目录 430 次。动态专家首选多命中两条，补查后成本更高。三分区均未达到上游全部对照条件。这是上游报告数字。它和本分支的[公开模拟计价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/689dfd0c117cb8756d19d70f319355cb42aed477/qualification/trajectory-useful-learning/circuit_transfer/PRICE.md)共同提示最终有效结果与为它付出的完整成本须分开记账。

[并行的 HIA 绝对编码工作](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/893fb7b3aa1fbdc2ac259f87e7e934e042f941d7/research/cell_utility/neuro_joint/relay/direct_absolute/PROOF.md)和本分支的[训练边消息](WIRE.md)目标不同。前者讨论给定域的整数编码正确性，后者允许有损表示并检验最后动作。两种消息的字节数不能直接相减。