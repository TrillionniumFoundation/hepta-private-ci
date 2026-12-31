# 扩展到未命名为 HCSN 的其余源码

[原有严格及历史并集](STRICT_ZH.md)之外，去掉[相关名称组](CENSUS_ZH.md)以后，按既定后缀优先级再取全部程序对象。共 122,373 份、1,807,188,332 字节，122,372 份通过 UTF-8 无零字节检查，59,288 份命中至少一个主题。前 32,500 份与余下 89,873 份分别按对象名固定，均有原始内容核验、独立记录摘要及对象名串摘要。分组扫描和两端处理条件见 [STRICT_ZH](STRICT_ZH.md)。

1,553 个不同版本出现 HCSN 或旧称，分布在 969 条代表路径。代表路径由目录图广度遍历后确定，优先 HCSN 路径，再按长度、路径、根树排序。一个对象只取一个位置。程序目录里出现这个名字不等于定义了新架构。

|同一份程序包含的额外术语|出现份数|
|---|---:|
|HIA 或定点|349|
|owner 或运行时类型|242|
|直接编辑或闭式计算|145|
|以上直接编辑与 owner 同时出现|121|
|迁移或留出|98|
|参数场|24|
|自编辑或递归|16|
|theta|7|

在 145 份直接编辑交集中，114 份对应 codex-rs/hepta-neuron/src/lib.rs。逐项取回并检查另 31 份的命中位置，有导入、打包脚本和发表脚本，也有闭式策略计算及多个 lib.rs 存档。不能将它们全部列为新模型。以下固定入口对本轮设计最有影响。

- [SmallHCSN 语义清点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/357e173e1f50a89c414fa8ec36d82de52909609a/qualification/wsp_20261128/late_information/semantic_inventory/semantic_inventory.py)把源张量与可用的路径分开。[线索衰减定位](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/stem_aliasing/causal_trace.py)和[诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/stem_aliasing/diagnostic.py)区分真实 F32 路径与反事实编辑。编辑若改变了消费合同，必须给出实际新物件和读者。本分支的旧版、物理新页、独立盘读与原生端因此分开列证。
- [Pen 数据拟合器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/137a4b39375ec319a3325fee4b00cd190c2ab4bb/research/wsp_weight_edit_20261230_9b72/v6/pen_objective/run_fit.py)与[读头消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/137a4b39375ec319a3325fee4b00cd190c2ab4bb/research/wsp_weight_edit_20261230_9b72/v6/pen_ablation/run_ablations.py)区分构造、筛选、机制诊断及外部资格。[顺序改权比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4712ffcd52c2452f6e502592cf0e6f03acaa945/research/cell_utility/edit_benchmark.py)还要求计入求解及保护检查。单个逻辑权重的成本与直接覆写整张 F32 成本不同。
- [普通文本对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d4cce9be2c5c9cfa4b766970a77e988fb06d6ce8/research/decentralized_cell_20261229/natural_text_zero_bp_results/NATURAL_TEXT_RESULTS_ZH.md)在同一部书上有四组初始值及匹配窗口。零反传随机冻结表示加 ridge 的均值为 32.314% 正确、2.874576 nats/byte，匹配二元模型 34.102%、2.318031，BP-Brier 为 36.296%、2.625358，BP-CE 为 34.354%、2.432912。原报告指出章节在旧试验中已使用，属于探索比较。这是反对把廉价闭式读出直接等同于文本表征学习的具体证据。这些数字来自原报告，本次清点没有重新训练这些基线。
- [分布式消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/daa2c6ab73f9d89bf11d73fccb08154979c9ac23/qualification/decentralized-cell-learning-20261209-4379/fixed_epoch_aggregation/consumer_v2/prepare_recorded_inputs.py)记录了已有学习规则，[失败检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/446d13f04462858e0136720574533212edd27e15/qualification/decentralized-cell-learning-20261209-4379/fixed_epoch_aggregation/inspect_original_failure.py)核查调用与预留。诊断、规则名和直接改权代码分别只是证据的一部分。参数装入、实测净收益、回滚以及真实用户使用仍需分开验收。

[统计](OTHER_CODE.json)为本次源码分组和代表路径计数。在冻结裸库运行 census.py 的 names 与 other_sources 后，可用下列命令复核。程序只核检查过的内容记录和目录映射，重新取原字节需按 census.py 运行。

```sh
python3 -IB other_code.py "$BARE" | cmp - OTHER_CODE.json
```
