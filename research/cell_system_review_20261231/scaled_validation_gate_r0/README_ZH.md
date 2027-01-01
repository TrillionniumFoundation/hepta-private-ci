# 大样本方向验收：冻结推导与原数学检查

本目录保留两层推导：完整 episode 混合先验的独立方向门，以及实现该门所需的有界缩放乘积。两份独立审阅均基于全文，未重跑拟合器、科学样本或 native。

`LEARNING_DIRECTION_THEORY_R0_ZH.md` 与其独立审阅保持冻结原稿字节；原稿末尾的“尚待审阅／执行为0”是写成时的快照。当前限定数学结论见配套审阅与[系统状态](../CURRENT_CELL_SYSTEM_STATUS_ZH.md)，不能将原稿历史状态覆盖成后来实验状态。

`SCALED_PRODUCT_GATE_THEORY_R0_ZH.md` 推导 `Ehat/C≤E`，C=1+2^-38。`check_scaled_gate_bounds.py` 的唯一原计算结果保存在 `SCALED_GATE_FIXED_BOUND_RESULT_R0.json`：10 项固定界、n=1…16384 的表达式树计数、实际每行最多26次乘法。独立审阅确认，树展开误差与实际操作次数必须区分。

本目录发布时，新的大样本 HIA 缩放乘积内核仍在开发。旧 D5 选择器的 n≤256 原生资格不能扩大为 n≤16384 验证门。训练／验证分离、归一化模型、完整 episode 的条件独立性，以及实际 owner 采用，仍须各自绑定真实证据。
