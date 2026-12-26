# 完整 Actor 与新世界的结果

从[上一批](MAIN24_ZH.md)到 [113d455d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/113d455d8a9c2365f1a107788b589d474d428015)，所有变化均在 WSP 研究目录。新增 67 项，修改两项。重读 69 个文件对象的 1,136,837 字节，复算 Git 标识。[清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/research/wsp_continuation_20261225_3b67/MILESTONE_25_PUBLICATION.json)之外的 68 条路径、大小、Git 标识和 SHA256 全部相符。这里报告主线的试验回执，未重新生成世界。

固定三偏置候选已经在 1,386 个状态上完成原 Actor 与候选合计 2,772 次真实前向并逐字核对。随后[新留出试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/113d455d8a9c2365f1a107788b589d474d428015/research/wsp_continuation_20261225_3b67/e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)采集 1,024 对独立的同分布和分布外世界。主线按两个评价核重新计算统计边界。两个混合样本的 J 分别提高 0.00972048、0.00882194。增益来自尾部风险与调用下降，六组平均收益均下降。同分布组 J 也略降。两个混合组的 J 同时改善下界均为负，只有调用减少获得正下界。质量确认没有通过，候选未采用。

## 对本分支的影响

按状态给调度表增加停止选项，和对共享读出层作小幅修改，已经能在真实执行中对应起来。即使如此，调用节省、总体任务质量和加权总目标仍可能向不同方向变动。在[新多模态任务](../grid/DATA_ZH.md)上，应保留未经风险变换的文字正确率、声音与画面质量及资源量，并对每个组成部分的损失给出明确结论。WSP 的条件尾部损失与本分支的递归效用使用不同定义，两个 J 不作横向比较。
