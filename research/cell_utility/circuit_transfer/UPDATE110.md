# 2026-12-27 00:00 UTC 两仓进度

接 [23:30](UPDATE105.md)。[分支记录](snap110.json) · [重建](scan110.json) · [22 份输入](source110.json) · [补丁复算](review_transfer.py) · [跨仓复核](review110.py) · [数值](review110.json)

| 仓库 | 分支 / 不同头 | 移动 | 提交 | 变更路径 | 更新或新增 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5,910 / 5,906 | 7 | 146 | 756 | 87 |
| Chain | 434 / 432 | 5 | 18 | 601 | 42 |

主干不变，没有增删分支。按各分支相加，跨分支可重复。文档共 2,708,498 字节。Chain 一条差异经 103 个树对象核对，从接口上限 300 项补为 323 项。仓库抓取时刻相差约八秒。以下均从指定提交的汇总文件复算，没有重新生成语言模型答案或重跑其他团队的原始构建。

## 同一补丁能不能迁移

[Qwen3.5-0.8B 公开判分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa14eadcbf8ab79f017fe9390f231e8869d11baf/research/wsp-3331bda-20261226/patch_transfer/README.md)含十个任务的 62 组分片、四种模型共 51,584 个判分，涉及 4,604 个任务内题目。核对直方图、每个版本的正确、截断和 token 总数，按题重算三个补丁相对原模型的胜平负。对另一组执行者在相同题目的结果重新计算逐题下界。来源为分组直方图，没有读到题面、原回答或逐回答终止标记。

对每一题，设两次的原模型正确条数为 a、c，补丁后为 b、d。允许每题独立选择记录，取较差的补丁和较好的原模型，下界是 min(b,d) − max(a,c)。再按 max(a,c) 是否为零拆开相加。表中零命中子集的大小以题计，其他增益以正确回答条数计。

| 任务与补丁 | 回答数 | 两次净增 | 原模型两次零命中题 | 该子集下界 | 其余题下界 | 合计下界 |
|---|---:|---:|---:|---:|---:|---:|
| MATH-500 p10c | 2,000 | 89、102 | 395 | 34 | −72 | −38 |
| MATH-500 p25c | 2,000 | 124、130 | 395 | 32 | −30 | 2 |
| MATH-500 p50c | 2,000 | 804、855 | 395 | 474 | 181 | 655 |
| GSM8K p50c | 2,638 | 1,405、1,456 | 924 | 853 | 215 | 1,068 |
| IFEval p50c | 1,082 | 447、428 | 283 | 232 | −10 | 222 |

**IFEval 的正下界集中在原模型从未命中的题上。** 未命中有多种原因，不能把这些题等同于被截断的题。两组同一题目的下界不约束未来样本。MMLU-Pro 上三份编辑合起来改变 392 题对错，原模型截断 289 题，所以至少 103 题原先已完成。不能从三者并集归因给任一补丁，也不能据此区分输出控制与增加了解题能力。[Ding 等](https://arxiv.org/abs/2612.25872)按基线输出能否解析分层，[Yang 等](https://arxiv.org/abs/2611.38097)增加不同解码对照。这两类对照应进入下一次独立采样试验。

## 连接、改派与有用性

* [局部探测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/74a211444ca4273c67e35e5fbde255b22a702999/research/cell_routing_20261226/LEARNED_LINK.md)与[静态删边上限](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ab45d3cad81cc0306371cc565050c49c2773a339/qualification/cell-routing-20261226/ROBUST_EDGE.md)。两域各 32 次得到 27、31 种图。从四教师重加九种方案，并核对十二条边。航空多请求 1,324 次，少对 21 次。零售多请求 538 次，多对 14 次，扣除每次 0.01 后增加 8.62。一次合并统计增加 112。核对每个保留预算对应的子集数，完整为 4,096。对方报告静态删边事后上限 86.74，未独立重算每个图的全部子集。
* [阶段拆分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6244a141eb5b058cf6db6a900554c5c439fb6af3/research/cell_utility/ticket/SELECT.md)、[一次切换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6244a141eb5b058cf6db6a900554c5c439fb6af3/research/cell_utility/ticket/ENTRY.md)及[反馈校准](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6244a141eb5b058cf6db6a900554c5c439fb6af3/research/cell_utility/ticket/GRID.md)。4,700 段上校准后完整正确 1,258、1,252、1,252，比八份单遍 BP 多 130、89、98。误发少 426、625、502。第一个起点新动作少 7 个，第三个超过旧段损失限额，仅第二个满足全部报告门槛。末端已经反复使用。
* [组别计价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/748625a91be5059235382352813868da419f854b/research/seven_cell_robust_credit/GROUP_CREDIT.md)的两个面板各有 288 个模型，都有 35,520 个重复记录。不能按总行数结算独立观测。[程序版本测量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/748625a91be5059235382352813868da419f854b/research/seven_cell_robust_credit/VERSION.md)测试表包含 24 个通过项，另列 1 个外部项。

## 原生接收与时限

[Hepta 二值统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6244a141eb5b058cf6db6a900554c5c439fb6af3/research/cell_utility/ticket/HSC.md)的产物摘要与[Chain 原生构建](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/688d2b1b220ba75b7a7bb8e85151c4401e1a3e8c/qualification/trajectory-useful-learning/hsc.md)相同，另一个计数实现的核对覆盖 24 个用例名。12 个文件阶段批次共 71,350 行、1,665,888 个非零输入，逐批按包格式复核长度。[本分支的 HIA](TALK_HIA.md)另测已训练权重的稀疏打分。

[集成调用修复](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ba590b41fc20fcf01237f7c2ff094ae1439e84cb/hia/qualification/integrated-native-caller-fixes-20261226/README.md)保存的第一次原生运行有 13/16 项通过。失败为 worker 诊断、节点初始化错误测试及联合 clippy。其中节点测试返回零但执行数为零。后续归档核对涉及 5,428 个来源和 49 个成员，TCP 两个成员的内容摘要一致。不能把首次执行的失败移到后续版本，也不能从归档相同推出已在新版本全量通过。

[配额切换](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/45cbce9a51dffc7137749b52c8870be3b161445a/tests/experiments/v10b_quota_handoff/README.md)两档配额各有 352 个连续发布。四分之一 CPU 在六秒和八秒限时均 352 个迟到，完整配额为 92、6。[保留本地历史](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/45cbce9a51dffc7137749b52c8870be3b161445a/tests/experiments/v10b_warm_entry/README.md)中 64 和 256 两档在已有 110、115 个块时两次都在六秒内处理积压，这只是在已测前缀中的最小值。[依赖查询](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/45cbce9a51dffc7137749b52c8870be3b161445a/tests/experiments/v10b_dependency_walk/README.md)核对高度 80 和 448 的每轮查询数为 403、2,243。[作用域](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/45cbce9a51dffc7137749b52c8870be3b161445a/tests/experiments/v10b_history_scope/README.md)每行接收和激活对应两次、一次历史验证，不能只看计算重合就合并读取。

按上次目录约定增加 recheck110。source110 的第四列为本地读取别名，解决同名文件。启用全部数据后 18 项测试通过。

~~~sh
python3 -B scan_tree.py snap110.json "$CHAIN_REPO" "$AUDIT_STEPS/recheck110"
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110
python3 -B review110.py "$AUDIT_STEPS"
SCAN82="$AUDIT_STEPS/recheck82" SCAN88="$AUDIT_STEPS/recheck88" python3 -B -m unittest test_scan110 test_scan105 test_scan99 test_scan94 test_scan88
~~~
