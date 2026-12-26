# 12 月 26 日 22:00 UTC 两仓增量复核

[21:28 的起点](UPDATE82.md) · [全分支差值和正文](snap88.json) · [分支复算](scan88.json) · [补充材料位置](source88.json) · [跨文件复算](review88.json)

GitHub 分页读完的时间为 Hepta 22:00:08 和 Chain 22:00:00。两条主干仍是 [26eb2d6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) 和 [660e56d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。未发现删除。比较旧分支及新分支与已知父链交点的变动，逐份读取非删除 Markdown 并核对 Git 对象。历史与路径按区间分别相加，可重复。每轮分页都可能跨越并行推送。

| 仓库 | 分支 | 不同头提交 | 前移 | 新增 | 区间提交 | 变动路径 | Markdown | 字节 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hepta | 5,910 | 5,906 | 7 | 3 | 195 | 928 | 92 | 594,226 |
| Chain | 434 | 432 | 2 | 0 | 12 | 146 | 10 | 59,013 |

## 本次实际重算

* **两条独立清单。** 以 21:12 清单重建 21:28 基点再逐项替换到 22:00，两个全表的排序摘要都与当次分页记录一致。与[另一研究线的 21:53 TSV](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7026b1336b89b2f751ab4b3a4c77d960a794c1a/research/cell_utility/recheck/DEC26_2153.md)逐名核对，分支名集合完全相同，分别有 6、2 个提交不同。另核对 14 个固定对象中的引用差值、计数分组、分片与评分。21:53 选包中 11 类声明均齐的头从 471 到 474，匹配的观察实现仍为四个 FixtureOwner。该线报告全库 348,823 个不同文件内容。Chain [434k 归属记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3f01e2f4b101e1d823199158fd884ee0e19fbcf1/qualification/trajectory-useful-learning/public_fit_434k.json)的最后快照为 327,513 个路径与内容对，与另一个汇总的原面板最大匹配上界同为 31。相对上一次材料，新增匹配为零。该记录没有打开候选源码正文。这里未重新遍历全部历史源码或重做来源确权。
* **同一材料如何解释直接法。** [TicketTalk](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7026b1336b89b2f751ab4b3a4c77d960a794c1a/research/cell_utility/ticket/README.md) 的 4,700 个去重自然对话，三种种子的直接表示分别整段正确 702、688、725 个，线性岭均为 287，完整 BP 为 1,326、1,322、1,327。对[15 项诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7026b1336b89b2f751ab4b3a4c77d960a794c1a/research/cell_utility/ticket/DIAGNOSIS.md)逐个将来源小计和总体对上，原 BP 和直接法的正常和屏蔽历史均与原评分相同。用 BP 表示再直接求读出分别为 1,335、1,323、1,323，先前的 BP 成本仍要算。可与[本分支不同领域的 16 维学习](LATENT.md)对照。本项只重算评分关系。
* **哪些统计能支撑收益。** 重加[航空和零售的联合计数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7026b1336b89b2f751ab4b3a4c77d960a794c1a/research/cell_utility/recheck/JOINT_COUNTS.md)每组系数，核对[四个树深的计数与奇偶差](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3f01e2f4b101e1d823199158fd884ee0e19fbcf1/qualification/trajectory-useful-learning/route_moments.md)。航空测试汇总和分教师均需 14 个非恒定项，零售测试汇总需 7 个、分教师需 8 个。仅看整体会漏掉一个效应相互抵消的节点。每次会话内抽整张图且抽样独立于试次的假设，不能移用到按已见反馈改图的情况。
* **核验本身花多少钱。** 在[计价试验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3f01e2f4b101e1d823199158fd884ee0e19fbcf1/qualification/trajectory-useful-learning/priced_trials.md)中将五份分片重加，八个条件各 640 组，三种安排合计 15,360 次条件回放，组内配对。按一次终局 1、代理 0.01、同步 250 逐行复算成本与同步收支阈值。强正向时密集复核、按上界选、增加一次中间核验的均价依次是 13,384.45、15,170.15、12,985.38。漂移时中间安排的均价较低，却在 549 组更贵、仅 91 组更便宜，误判组由 3 增到 5。不可信同源核验三种均 640 组全错，不能按模拟成本给它结算。

## 阅读到的工程进展与限制

下列结论限各自文档报告的环境，未在本轮重跑这些程序。

* [脚本工单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8229203bd3b8c5f947b3e103d45fc24c7cbf7196/research/cell_routing_20261226/TICKET.md)中每源 64 次示范，成对直接解在 256 项长组合全部成功，BP 投票为零。其[匹配对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8229203bd3b8c5f947b3e103d45fc24c7cbf7196/research/cell_routing_20261226/TICKET_MATCH.md)还显示一个训练未激活的系数可反转 256 项。用外部绑定器和结构化目标完成工单不能替代自然对话测试。前缀动作命中更不能替代独立终态验证。
* 新分支用[原生 HIA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb2acd5ccefefa6a0a4bfb33717138cfac4a99e9/research/wsp-3331bda-20261226/native_e6_extra/README.zh.md)生成两个改变的 F64 权重字并按拒绝决定恢复父文件。另一次[共享 E6 编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb2acd5ccefefa6a0a4bfb33717138cfac4a99e9/research/wsp-3331bda-20261226/static_e6/README.md)在拟合保护集无违规，却在 4,096 个确认世界里有 73 个实际可达违规切换。保留运行时保护。[缓存确认](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb2acd5ccefefa6a0a4bfb33717138cfac4a99e9/research/wsp-3331bda-20261226/neuron_evidence/fresh_confirmation.md)对应 1,024 对模拟场景，未拟合权重。
* [采购控制状态合并](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7026b1336b89b2f751ab4b3a4c77d960a794c1a/research/cell_utility/neuro_joint/relay/direct_flight_fsm/README.md)把 3,765 个历史节点并成 100 个状态，分发从 8,244 字节降到 160 字节。[按户拟合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0dc1ebd2db4010c4fc541cf56e89f7a4d89c55b7/research/seven_cell_robust_credit/EXCHANGEABLE.md)只在 18/30 组严格胜出，低于预定 24。[评分恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0dc1ebd2db4010c4fc541cf56e89f7a4d89c55b7/research/seven_cell_robust_credit/SETTLE_REPLAY.md)显示，48 次中断仍可结算 136 条，但 A 收费 24 次、实际读 32 次。应分别记录成功结算和资源开销。
* Chain 的[本地版本交接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d3618fb06565e71870a2e5576d277904362b1800/tests/experiments/cell_v10b_catalog_handoff/README.md)结算 174 个普通任务，跨 90 个高度完成 92 次冷读。[双机被动副本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d3618fb06565e71870a2e5576d277904362b1800/tests/experiments/cell_v10b_passive_replica/README.md)在一个操作者下走文件传输，普通缓存首次失败，改用 tmpfs 成功。[追赶同步](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d3618fb06565e71870a2e5576d277904362b1800/tests/experiments/v10b_rolling_catchup/README.md)有新进程消费后续区块。未据此推断存在独立的生产消费、公开网络协商或本分支模型的正式支付。

## 重现本次复核

按[前轮说明](UPDATE82.md)准备 SCAN82，按 snap88 的 changes 和 new 中的 to 及 docs 从各仓取对象，存到 SCAN88 指向目录的 delta／提交／原路径。再按 source88 中两组 commit、files 放入同一目录。可另用当时独立取得的 refs 列表 list0、list1 检查分页摘要。默认无列表会跳过该项。本次带两份列表共五项通过。

```sh
python3 -B scan88.py "$SCAN82" "$SCAN88"
python3 -B review88.py "$SCAN82" "$SCAN88"
python3 -B -m unittest test_scan88
```
