# 原输入身份门执行器：第一阶段

本阶段加入真实原窗口/章节/ledger 逐段核对、原 checkpoint 严格加载与冻结状态检查、原 train/validation hidden cache 摘要检查、原矩逐字节复现，以及原 affine 验证摘要复现。该模块不拟合新 readout。

`score_head` 将同一次 score 计算用于 raw loss 与原 simplex/mixing/metric 函数；验证只保留逐目标结果，不保留 N×256 概率矩阵。`WorkBudget` 保留逐阶段 progress，记录原 840/900 秒上界与既有 provider 更紧边界。非 cache 数值存储暂以保守 80 MiB reservation 计入，完整 RSS 外部监督与四 seed 拟合主入口由下一阶段完成。

实际本地检查：原 8 项数值控制与新 6 项身份/评分/预算控制全部通过（14/14）；进程 wall 3.415156907 秒，框架 2.308 秒，最大 child RSS 54,456,320 bytes。正例读了全部四 seed 的真实原窗口和 ledger，并核对原 corpus；负例只改临时副本。没有执行 encoder，没有新自然文本拟合或评分。

当前环境为 Python 3.12.16 / NumPy 2.3.5，无 Torch。本阶段不宣称 checkpoint/hidden 原生身份门已经通过，也不是完整科学执行器的冻结点。实际 Colab 执行前将另行冻结完整 source bundle、输入 manifest 与监督计划，并在目标环境重新执行这些有限控制。
