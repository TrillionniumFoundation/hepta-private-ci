# 联合策略改动与神经权重的可实现性

在[前次核对](MAIN_ZH.md)之后，主线至 [1ff17972](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1ff179725961c5d5ddff85e402868ece00ecab0e) 增加 100 条路径，修改 2 条，均属于 WSP。逐个读回 98 个不同 blob 共 1,717,599 字节，按 Git 对象头和内容核对标识。除发布清单自身，101 项的路径、对象号、字节数及 SHA256 都与[清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/MILESTONE_19_PUBLICATION.json)一致。以下报告引用保存的研究，未重跑 WSP 作业。该次主线变更不修改这里的神经元和媒体会话。

## 联合改动有效，原结构无法完全实现

[跨时点组合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/e6_saved_train_multitick_v1/RESULTS.zh.md)在 128 个训练世界的七个时点同时替换 377 项。原试验的 pooled NDU 从 −0.132768 提高到 −0.069599，期望调用从 6.445 降到 4.600。这个增益由候选策略的实际占用和完整重算得到。其目标含全局尾损失，数值与本研究的递归 J 不能合并。

[目标排序诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/e6_train_terminal_hidden_diagnostic_v1/RESULTS.zh.md)说明 286 个终止目标中有 23 个与冻结的终端排序冲突。在这个限制下完整复现已有反证。另 91 个继续目标产生的 364 条理想仿射必要约束仍待求解。单独满足这部分不能挽回终端冲突。即使所有训练动作都可实现，还需检查训练世界之外的政策与内容。

对输出组合有三个直接影响。

1. 初始候选、两步生成和修订都须保留到达关系。换了第一个采购动作，后继的内容、状态、可读信号及费用都要按新路径重算。未到达分支的分数不能加到实际收益里。
2. 对共享生成器，调度器能挑选或保留已有版本，却不能制造头部从未提供的内容。[实际文字决策和连续代理的差异](transfer/RESULTS_ZH.md)须从生成器训练端单独处理。对可用性风险的[新训练](reserve/TRAIN_ZH.md)对根预测显式反传，并分别重放立即和正常交付。
3. 在 [F64 偏置反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/e6_monotone_stopping_bias_v1/RESULTS.zh.md)中，相同的拟议变化在写回后只有一个分量实际改变，调用数可以增加。故停止规则的等价性须绑定实际数值、量化和平局次序。[事件扫描](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/e6_stopping_event_sweep_v1/RESULTS.zh.md)通过 35 次直接前向和 41 次尾积分的合成对照。[NORM159](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/native_norm159_v1/RESULTS.zh.md)的 26 组数据、两个角色各跑一遍，共 52 次 Core 和 52 次原生执行。二者分别支持特定算法和内核，均未度量全模态服务延迟或泛化。
