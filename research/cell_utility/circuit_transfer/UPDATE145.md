# 01:59 UTC 增量复核，给直接编辑与组合路由选择合适对照

2026 年 12 月 27 日 01:59:26 至 01:59:34 UTC，较 [01:38 记录](UPDATE139.md) 重新分页清点 Hepta 5,910、Chain 434 个可见分支。分别有 7 和 4 条更新。没有发现增删或主干改变。比较得到 84+12 个提交、487+110 条路径和 58+19 篇变动文档，共 470,507 字节。次数按分支累加，含本研究线，不作全局去重。重点抽取 [18 份数表](source145.json) 验证。下面是对固定提交的独立复算，未重新加载该分支的 Qwen 权重、跑新用户会话或部署节点。

## 编辑确实改变了输出，首个 token 未改善

[Qwen3.5-0.8B 总表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/267355ee1dd8c2517fe6f1de113164dd553bd948/research/wsp-3331bda-20261226/qwen_full/README.zh.md)的两个记录具有相同底模、程序、任务和运行元数据。工程短测在 24 层、852,985,920 个独立参数上得到四个不同首步输出摘要，恢复底模状态后的输出摘要与最初一致。下表用四类各十题的准确数相加、损失等权平均，并逐组核对与底模的配对表。损失只在十个数字之间归一。

| 方案 | 复写 | 定位 | 加减 | 取个位 | 首位正确 | 负对数似然 |
|---|---:|---:|---:|---:|---:|---:|
| 原权重 | 10 | 2 | 10 | 0 | 22 | 1.495684 |
| 改第 15 层 | 10 | 2 | 9 | 0 | 21 | 1.481215 |
| 改第 19 层 | 10 | 2 | 9 | 0 | 21 | 1.523362 |
| 两处都改 | 10 | 2 | 9 | 0 | 21 | 1.510597 |

每种编辑相对底模新对零题、改错一题，全词表和仅数字都得到此计数。第 15 层单改改善了平均损失，但首位正确少一题。该结果只适用于关闭思考的首步，不能替代完整生成和同预算训练对照。

在另一个 1,004 段的动作任务中，[固定词证据的两参数搜索](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/action_transfer/ENVELOPE.md)两套原精度算法和量化表的最优整段数都为 181，允许各段分别选取时为 360。[跨来源两层统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/action_transfer/STACK.md)改变了表示和记忆，整段 188、真调用 1,317、误发 342。首轮八端上行相加 2,366,000 字节。删除词通道后只剩 13 段。撤回一个来源后完整重建 190 段，沿用其他方旧二层方程 188 段。第一层变化会改变其他来源输入，不能通过只减退出者原方程来保证重建等价。主方案仍低于该对照组 199 段的最高值，不具有同输入优势。

## 接入和耗时

[单流宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/host/stream30/README.md)共十种合成条件，一次学习、两次观察、一次重复、三次拒绝、两次取消和一次主动停止。退出后有效动作统计为空。2,560 个分片项目等于 896 个不同项与 1,664 次重试。[计时面板](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/host/stream30/timing/README.md)另有 256 次正式测量。有观察的各组合在 384 个后续位置正确 256、错误 64、未给出 64。正确且领先至少 1 毫秒为零。常规时序各组的中位领先在 0.347 至 0.386 毫秒之间，观察增加的配对中位时长在 6.534 至 8.356 毫秒之间。脚本模型时序无法直接预测真实服务表现。

[索引按需加载](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/neuro_joint/relay/direct_compose_lazy/README.md)的四端保留记录相加，航空从 13,332,984 到 119,105 字节，零售从 5,906,400 到 171,094。[按任务保留历史](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/neuro_joint/relay/direct_compose_history/README.md)中按载荷、头、回执、确认、提交、前序控制和重置往返八项重算，航空由 48,855 到 24,182 字节，零售由 193,992 到 79,583。前者计存储，后者计帧，不能把比例相乘。

## 来源是否真的互补

[两个开源模型的投票](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2346eeb1106dc49fff7cb39d0724c3fe670d8faa/research/cell_routing_20261226/BALLOT.md)用正反问差筛选 64 条训练任务，SmolLM2 通过零条，Qwen3 通过五条。合并后的接收编号、参数和逐组分数与只用 Qwen3 一致。按八组相加后和工具回放再比较，在 512 题上岭模型正确 8 次、调用 104 次，反传正确 20 次、调用 839 次。提供全部 64 条真值时分别 113 次和 100 次。上游训练信号不同会改变优劣关系。[长历史匹配](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e2bbaaf84e03bce2536c2e01765f1fa4158a1b8/research/cell_utility/neuro_joint/student_teacher_crosslongest/README.md)每域 234 种混合配置下，主规则航空净省 0.08518，零售 −0.004012。部署配置反复使用同一批任务，不具备独立用户分母。

[Chain 路由训练](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/43650fc66b5a3ca7488916244203a466753448ae/tests/experiments/v10b_routed_training/README.md)的消费面板，指定方案按文件等权正确率 82.1784%，三个自身专家分别为 80.4154%、80.5794%、78.5042%。从七组共 21 个单专家里事后取最大是 82.6330%。[路由可达界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/43650fc66b5a3ca7488916244203a466753448ae/tests/experiments/v10b_routed_training/CEILING.md)和[补充专家覆盖](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/43650fc66b5a3ca7488916244203a466753448ae/tests/experiments/v10b_expert_coverage/README.md)的第二轮表可交叉核对。

| 固定主基准 | 可改对的文件 旧→新 | 可改对的行 旧→新 | 实际赢 / 输 旧→新 |
|---|---:|---:|---:|
| A | 5 → 9 | 79 → 52 | 4 / 1 → 6 / 1 |
| B | 7 → 10 | 41 → 49 | 5 / 2 → 6 / 3 |
| 消费 | 6 → 6 | 75 → 47 | 6 / 1 → 5 / 1 |

对每个文件，基准正确 h、路由器正确 b、至少一个专家正确 c、可修正基准错误 f，则 b−h 等于新增减退步。若基准即其中一位专家，c=h+f。若校准对照来自外部，h+f−c 是必然失去的正确数。第三轮循环有个 13 行文件，外部对照答对 5 行，三个专家合计覆盖零行，强行使用前一个等式会误判。复算用每个文件的正确数差除以文件行数再等权平均，逐一核对六组得分和每个分母。六组主评分全部为零。第一轮路由的 21 个单专家不能直接当作第二轮不同训练预算的对照。

[并存读句柄](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/43650fc66b5a3ca7488916244203a466753448ae/tests/experiments/v10b_reader_overlap/README.md)在 20 处切换均有时间重叠，串行组 20 处均有间隔。两个条件同时达标的流为 2/4 和 3/4。[可持续供给](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/43650fc66b5a3ca7488916244203a466753448ae/tests/experiments/cell_v10b_sustainable_supply/README.md)按周期关系独立复算，可达状态数在耗尽例为 1、2、0，在可补给例为 1、2、2、2、2。[有限总体的提前判断](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ddee525b91560876fc778aaa3454931f25746d1e/qualification/cell-routing-20261226/PAIRED_PATHS.md)中正负各 20 项的 137,846,528,820 种次序有 8,046,097 种提前判断为通过，最终平局。提前通过与完整判定需要分别报告。没有据此获得独立采用或支付资格。

[分支快照](snap145.json) · [差量核对](scan145.json) · [算术检查](review145.py) · [复算结果](review145.json) · [变动拒绝测试](test_scan145.py)

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 124 130 133 139 145 | cmp - scan145.json
python3 -B review145.py "$AUDIT_STEPS" | cmp - review145.json
python3 -B -m unittest test_scan139 test_scan145
```
