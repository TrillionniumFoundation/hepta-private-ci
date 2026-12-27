# 01:25 UTC 复核与修正

相对 [01:17](UPDATE130.md)，在 12 月 27 日 01:24:47 至 01:24:58 完成两个分页列表，主干均未变动。Hepta 5,910 个可见分支，6 个移动，56 次比较提交、372 个变动路径和 34 篇新增或修改的 Markdown。Chain 434 个分支，2 个移动，5 次比较提交、75 个路径和 9 篇文档。文档按版本核对共 250,433 字节。另读 [10 份数据](source133.json) 复算下列关系。分支间可能重复。资料来自并行研究分支，本轮未重新训练其模型。

## 复用正规方程后，解析拟合的速度结论变了

[分块版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5249429808a851acf95d52e8ead023e167db1f7b/research/cell_utility/action_transfer/FACTORED.md)把第一次形成的 XᵀX、XᵀY 保留，只追加 HᵀH、HᵀX、HᵀY 和所需转置。必须使用相同的记录、特征和权重。若来源退出会改变隐层 H，不能只扣最后一个读出块。逐种子核对六个方法的轮换位置、预热剔除后的三次墙钟中位数、训练差异和两列测试差异。

| 种子 | 旧解析 ms | 分块解析 ms | 普通八遍 BP ms | 旁路八遍 BP ms | 分块解析与普通 BP 的整段命中数 |
|---|---:|---:|---:|---:|---:|
| 41 | 1,687 | 827 | 1,299 | 2,828 | 128 / 181 |
| 83 | 1,692 | 764 | 2,565 | 3,110 | 124 / 187 |
| 127 | 1,400 | 1,218 | 1,900 | 3,013 | 120 / 183 |

在本轮轮换计时下分块方法均比两组 BP 快。相对旧解析实现提速 2.04、2.22、1.15 倍。对称打包及跨项复用使双向矩阵载荷从 31,553,792 降到 10,717,760 字节。这是单进程的逻辑字节数，不是实测链路流量。共同读取和编码约 13.91 秒另计。三个分块解析完整命中数保持不变。

[两阶段阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5249429808a851acf95d52e8ead023e167db1f7b/research/cell_utility/action_transfer/THRESHOLD.md)的事后最优是 147、147、149，仍低于普通 BP 原始最低的 181。每次有调用时必须在非空类别中已排第一。否则只调是否出手不能修复。若动作已排第一，按分数差作一条上下界约束。整段全对时首次错误前的真实历史和学生历史相同，沿示范计算这些区间才有效。区间相交或分第一次调用前后取矩形，不覆盖改变动作排序的算法。

## 选择和交付

- [Qwen3 首步](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6de27b1a6528b28464d29e8ff7d659552bb88e69/research/cell_routing_20261226/OPEN_POSITION_Q.md)在 142 项上点名终止符的五种布局分别停止 125、142、142、133、139 次。换成中性布局为 86、62、142、122、124。示范不足受到提示格式影响。
- [候选终态路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5249429808a851acf95d52e8ead023e167db1f7b/research/cell_utility/neuro_joint/relay/direct_compose_rank/README.md)在通过状态复核的航空、零售组分别答对 44/68 和 111/148。先避错再按终态多数为 43 和 112。若两者合并总分相同，分域优劣仍相反。[四种去重](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5249429808a851acf95d52e8ead023e167db1f7b/research/cell_utility/neuro_joint/relay/direct_compose_prune/README.md)未改变任何选路成功数。[非单调映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5249429808a851acf95d52e8ead023e167db1f7b/research/cell_utility/neuro_joint/student_teacher_crossinformation/README.md)放宽给双方后仍未获得异域教师全面占优的证据。
- [两机先观察后评分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4b22d88cf45803b5f65981764c240b5aa819d0fb/research/seven_cell_robust_credit/SETTLE_OBSERVED.md)记录八次采用中的六次收益，八次保持中七次行为相同。其余一次拒掉了会在下一题命中的候选。只核对后续城市的十二个年度来源键，未计入其成绩。
- [父子缓存复用](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/639f2d3341a4ff2552c728f393d6f72c87b97649/tests/experiments/cell_v10b_warm_successor/README.md)记录 360 种次序完成。[重启恢复](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/639f2d3341a4ff2552c728f393d6f72c87b97649/tests/experiments/v10b_parent_replay/README.md)八个本机服务均达到六秒启动与调度条件，一次绑定耗时 1.101 秒超过一秒。[固定交付清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/639f2d3341a4ff2552c728f393d6f72c87b97649/tests/experiments/v10b_fixed_receipt_plan/README.md)的二十个试验分为八项绑定超时、七项只满足有限门槛、五项开启或门槛不足。维持研究状态。

[清单](snap133.json) · [扫描结果](scan133.json) · [汇总](review133.json) · [测试](test_scan133.py)。复核命令沿用此前保存的版本目录。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 124 130 133 | cmp - scan133.json
python3 -B review133.py "$AUDIT_STEPS" | cmp - review133.json
python3 -B -m unittest test_scan133
```
