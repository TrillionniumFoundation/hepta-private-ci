# 增量对象核查与后续取舍

从 [上一批](main_39.json) 的 7a242b9fdd3ae9b951d96ab7c6a69ffdb7aa9cea 到 [本次默认分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7be73a1a568d69be55ba3c08cd2f752304312306)，[逐件清单](main_40.json) 包含 82 个路径。79 个新增，3 个变更，总计 881,840 字节。每个新对象逐件读取，核验 Git 对象、长度、SHA256。23 个位于 tools/hcsn，59 个为 NDU 研究包，含 35 个漂移记录对象、24 个 HIA 累加对象。变更路径是自由边界编辑器和两个任务预算守卫。该计数只适用于指定区间。内容进入清单不等于其中每个实验都已独立实现。

- [受保护边际](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7be73a1a568d69be55ba3c08cd2f752304312306/tools/hcsn/task_margin_edit_20261230_r3) 的单一额外信念分数把修复成本降下来，两个 25 维解均通过 354 行，但预算 4 仍被精确下界排除。该结论与本支 [单分量和两分量比较](direct24/belief/BELIEF_ZH.md) 相容。预算入口在转浮点之前显式拒绝复数。旧记录为实数 4.0，修订不等于撤销旧实验结论。
- [有限首达复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7be73a1a568d69be55ba3c08cd2f752304312306/tools/hcsn/first_passage_refractory_20261230_r2) 增加了对固定结果的算术核验。另见本分支 [跨实现检查](reset/CROSS_ZH.md)。
- [窗口网络](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7be73a1a568d69be55ba3c08cd2f752304312306/tools/hcsn/free_boundary_renewal_network_20261230_r2) 增加模型、资格核与固定漂移下长期率的数学分析。实际基准漂移符号决定哪些目标有区分力，本次单独使用直接参数写入验证。
- [NDU 变更](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7be73a1a568d69be55ba3c08cd2f752304312306/research/ndu_portfolio_continuation_20261229) 的控制漂移与 HIA 数值累加值得用于审查证据记录和溢出。不同对象的概率界与数值域不自动适用于当前神经任务，未将该分支成绩计入 RSI 验收。
