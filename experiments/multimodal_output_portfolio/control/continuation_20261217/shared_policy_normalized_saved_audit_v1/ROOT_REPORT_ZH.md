# 两组共享策略训练的独立保存数据核验

ROOT 已执行已冻结的 615 行 reader，正常退出 0。REPORT.json 为 326,181 B，SHA256 b74d294782652a6914b686c111ffeb16020d8f640b8749d13453be402e297084；150,785 项检查完成，出版前 CPU 1.551485874 秒、wall 1.552218638 秒。原训练结果未改动。

## 实质结论

两种约束单位、两个效用训练目标各有 97 个已保存迭代，全部没有满足原数值选择门的候选。raw 的两个最终整数策略各违约 3 项；range-normalized 的 mean/implicit 策略分别违约 11/8 项。对应最差连续原质量余量 raw 约 −1.664e−6，normalized 约 −3.54e−6。归一化没有在本次固定训练菜单中解决可行性。两组均未触 dual cap 或 gradient clip，不能把失败归因为这些截断发生。

独立核验从原 16 件 ZIP 恢复完整八棵树、584 个叶、72 个节点和 32 项原 κ。保存 probability F32 原词重新精确分配 Hamilton counts，再重建 73 叶完整物理 law 并精确计算质量余量。32 个范围及中心化系数完全核对，原 incumbent 原 32 项质量约束满足。

四个诊断候选都损害原 incumbent 某些零余量约束，因此与该 incumbent 做统一整回合混合时，其最大许可权重精确为 0。这只是这四个候选和这一混合方案的结论。既不能据此判定 shared115 参数类为空，也不能把占用 measure 可行性当成共享参数可行性。

## 证据边界

raw 两 profile 的全部 6,144 个 dual 转换和 194 个 L 汇总可由保存 raw margins 重算。normalized 每 profile 3,072 个转换中只有 792 个可用已保存 Cn 或常数行独立重放，剩余 2,280 个缺失原 centered residual；每 profile 97 个 L 中只有初始与选定两点可独立汇总。反推浮点舍入区间只是必要兼容条件，不能补回缺失的物理 mass。报告保留该缺口，没有运行原训练补造历史。

本 reader 不重新运行 θ 前向、递归效用、Adam、Torch、encoder、generator 或 codec；梯度检查仅核已保存差值与门。正常原训练终态由各自 ROOT_NORMAL.json 提供，不能由结果 JSON 自证。当前结果不采用新 checkpoint。下一步应分别研究严格余量的外松弛和实际 shared115 表示条件。
