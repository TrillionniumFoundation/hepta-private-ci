# 2026-12-27 01:00 UTC 两仓更新

[上次](UPDATE115.md) · [固定分支差分](snap124.json) · [名单重建](scan124.json) · [33 份结果输入](source124.json) · [复算](review124.py) · [汇总](review124.json)

| 仓库 | 分支 / 不同头 | 移动 | 提交 | 变更路径 | 新增或更新 Markdown |
|---|---:|---:|---:|---:|---:|
| Hepta | 5,910 / 5,906 | 8 | 221 | 2,969 | 524 |
| Chain | 434 / 432 | 3 | 14 | 192 | 12 |

两个主干都没动，无分支增删。分页结果完成时刻相差约 16 秒。文档计 3,171,112 字节。rewrite/hia-native 的比较接口只列 300 条，展开并核验两端 344 个树对象后重建为 2,260 条路径，补取 340 篇 Markdown。按分支计，允许跨分支重复。33 份数表按固定版本验证，以下区分独立复算和原作者发布的实测。本次没有重新生成各分支的网络、原始模型或用户记录。

## 什么时候直接编辑可以省时

[WeightBench 电路移植](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1a6141e9547a3d0a0234961bd019f140be678e21/research/wsp-3331bda-20261226/wb_graft/README.zh.md)是当下较强的正例。已知查询标记、注意力结构、可用的空闲单元和供体坐标。模型共 67,658 个参数，主编辑改 1,021 个。四个宿主、每个两项查询、每项遍历 10,000 种输入，静态法与同稀疏接口 BP 都全对。原 QA 的静态输出分数没有变化。核对各方法宿主、供体和增量对应关系，分别统计两类存储精度。两次种子间只有一份新 L2；同种子跨难度复用供体。已知生成器、参考方法和目标，不是外部盲测。

| 宿主 | 静态设计 CPU 秒 | 同接口 BP 秒 | 直接存原增量 FP16 / BF16 的 QB 命中 | 低范数版本 FP16 / BF16 | 重新定中心后两种格式 |
|---|---:|---:|---:|---:|---:|
| 0 L0 | 0.289 | 0.840 | 1,000 / 1,000 | 9,600 / 1,500 | 各 10,000 |
| 0 L1 | 0.227 | 0.807 | 900 / 1,300 | 9,700 / 2,000 | 各 10,000 |
| 0 L2 | 0.243 | 1.367 | 1,100 / 1,000 | 10,000 / 3,400 | 各 10,000 |
| 1 L2 | 0.244 | 0.920 | 1,900 / 800 | 10,000 / 2,600 | 各 10,000 |

原始移植与后续存储校正分开计。表中重新定中心版本用独立的同字节对照，逐项值保留在汇总，不能用原存储列代替同字节对照。编辑和优化均仅计局部一次，不含训练教师、生成宿主和端到端验证。[另外三种结算时钟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1a6141e9547a3d0a0234961bd019f140be678e21/research/wsp-3331bda-20261226/wb_control/README.zh.md)的 64 种子表中，静态法均有 64 次达到目标，全参梯度为 54、64、64。该任务显式给定转移与收益结构。

[TensorCell 的同目标比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/575f341c5ba3891dcdc078ee8898649c6aa74ab5/research/cell_utility/recheck/OWNER_STOP.md)包含检查点和导出。各丢弃预热、重算六轮中位数。纠错后的语义任务，直接 8.595 ms、第一次全对即停的 Adam 44.506 ms。技能任务 7.232 和 29.963 ms。分别快 5.18、4.14 倍。改为事后已知停止步数时为 5.12、3.74 倍。两任务原始和纠错四组，三种方法留出地址的完整命中全部为零。[撤回与外积](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/575f341c5ba3891dcdc078ee8898649c6aa74ab5/research/cell_utility/recheck/OWNER_UPDATE.md)四份增量表均列出 8 次单撤和 28 次双撤。[Chain 复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8e745579d711d0a45630364a533364851075f34e/qualification/trajectory-useful-learning/minimum_readout.md)只覆盖已知标签和特征的固定读出。

## 多端能和集中结果一致，仍需检查选择价值

[原生 16 Cell 和集中岭回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/961d860d70cd8ba155eb1b6cf9c1c8a382f6907e/research/cell_routing_20261226/NATIVE_RIDGE.md)经一次复核对齐，两个来源状态共 5,276 个请求、21,104 个动作决定。三条标记中一条实际改变选择。按原生和 SDK 记录的版本对齐，合并两来源的三块结果依次为 20/78、196/512、1,948/2,048。合并计题为 82.03%，先按目标再按面板等权为 55.97%。[六方联盟](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0c5c39bb11e3d05c153e6076caebd2dc87360846/qualification/cell-routing-20261226/RIDGE_CREDIT.md)独立核对全部 64 行，按 720 种加入顺序精确重算六个 Shapley 值，均为正。192 条相邻加入边里 72 条至少一个面板下降，其中 42 条平均分反而上升。事后只保留视图 0、2 和两个来源可达 24、204、1,956，不能据此事前指定最佳图。

[七 Cell 切换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/505346065332eabff0be64948ed53aeed4028417/research/seven_cell_robust_credit/CONTRAST_GATE.md)两组相对 E 的损失增加 852,997、512,599，少命中 30、32。核对三期合计与同窗总数差。[扩大候选深度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/505346065332eabff0be64948ed53aeed4028417/research/seven_cell_robust_credit/CONTRAST_DEPTH.md)后固定深度的事后可赢组数从 20 到 24，另一组从 20、22 到 24。候选覆盖只决定可能性。

## 链侧与执行状态

[依赖优化](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/20cdfdda42d4e3f8d89980a192fb24e3458fb3fd/tests/experiments/v10b_dependency_profile/README.md)两边均有 10,240 次在六秒内，但接纳和激活时间只降 1.704%，进程 CPU 只降 0.915%，未过 5% 和 3% 两个门槛。另核对 [保留读者](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/20cdfdda42d4e3f8d89980a192fb24e3458fb3fd/tests/experiments/v10b_retained_stream/README.md)、[四分之一核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/20cdfdda42d4e3f8d89980a192fb24e3458fb3fd/tests/experiments/v10b_capacity_service/README.md)和[突发序列](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/20cdfdda42d4e3f8d89980a192fb24e3458fb3fd/tests/experiments/v10b_burst_envelope/README.md)仍为 HOLD_NO_GO。机器上成功试次与周期回放无法代替真实跨用户交付。

[Colab 分支报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1aa73af0cf980d9318939260b29d978001d47cfb/research/wsp_continuation_20261225_3b67/e6_bias_threshold_colab_v1/RESULTS.zh.md)记载实际 TRAIN 中 128 个世界、1,386 个状态的门槛计算。[另一份半径检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1aa73af0cf980d9318939260b29d978001d47cfb/research/wsp_continuation_20261225_3b67/e6_bias_radius_frontier_qualification_v1/RESULTS.zh.md)只测固定算术。[递归后继](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d419b714800921d8de9c07d1ca59c6fdd075009/research/ndu_completion_20261219/english384_reference_training_20261222/complete_program_fit_cost_audit_v1/FROZEN_SCIENCE_PROOF.md)仍限拟合费用和接口。以上三项仅按发布说明区分执行阶段，未作为新模型获益证据。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 124 | cmp - scan124.json
python3 -B review124.py "$AUDIT_STEPS" | cmp - review124.json
python3 -B -m unittest test_scan124
```
