# 第二十轮　何时允许新 Cell 接手

[两仓进度与分段发布核验](recheck/DEC26_2315.md) · [22:37 快照](recheck/DEC26_2237.md) · [SDK 增量复测](recheck/DELTA22.md) · [第十九轮](ROUND19.md)

**在公开样本上首次遇到新工具后移交控制，可以比每次重新选路完成更多混合任务。** 旧任务与混合任务总计也超过八份单遍 BP。但误调用、错误工具和逐步正确率仍有损失，不能据完整命中单项上升发放有用功奖励。以下“正确”均对应演示动作或模拟环境。没有真实购票、生产调用或链上结算。

## 从改一列权重到交接整个后续过程

|试验|得到了什么|仍缺什么|
|---|---|---|
|[冷启动](ticket/COLD.md)|17,681 段顺序到达时，持续重解后位置命中较初次重解多 193、553、311 次，完整段反少 51、18、35|按完整轨迹选择目标|
|[无调用偏置](ticket/INTERVAL.md)|增益 723、786、852 段，对照也校准后只剩 28、43、63|误发增加 5,958–7,361 次|
|[分组词和直接读出](ticket/SPARSE.md)|4,700 段上分组解得 583，反传最高 1,549|学习更好的表示|
|[软锚定](ticket/ANCHOR.md)和[新工具保护](ticket/GUARD.md)|首次出现的 1,238 次新动作，软锚定三次均零命中。单挂三列改派有 233、215、270 个命中|旧动作不适应新场景|
|[共同切点容量](ticket/OVERLAY.md)|586 段中有 404–410 段仅旧头错，60–65 段都错。24 组中只 1 组事后能增加 1 个完整命中|修复旧头和接手后的动作|
|[回送自身输出](ticket/RECURRENT.md)|出现新工具后用专用读出得到 39、66、52 个混合全对，完整历史单遍 BP 为 6、16、9|首个误触之后继续犯错|
|[不可逆交接](ticket/ENTRY.md)|按已知文本、转移和前一动作合并计数。三个起点均有 109 个混合段全对，总数 1,163、1,214、1,232|比八份 BP 多 35、51、78 段，却少答对 817、512、513 个位置|

旧头在 00–07 的纯旧段训练。交接用 08–13 逐份合并，14–15 校准，16–19 反复开发。模型不读本次行动标签。整段全对时自身历史和教师历史相同，第一次出错时二者也仍会作同一个错误决定。只比较整段会看不见之后的代价。[公开证明与构造测试](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2bade958ee8a891497f997b24537ec08585ce3b5/qualification/trajectory-useful-learning/first_transfer.md)把严格的首个切换位置和正确后续写成整段可用阈值的必要充分条件。

## 组织结构是否产生额外收益

[三进程反馈共享](neuro_joint/student_teacher_crossonline/README.md)在 128 个模拟活动、三种次序上，分别比本地学习多命中 282、274、257 次，却全部落后于冻结旧表。每种次序 196,608 个请求，同一批重排不能重复计独立样本。[分布上界](neuro_joint/student_teacher_crossquota/README.md)、[保守门控](neuro_joint/student_teacher_crossguard/README.md)与[同字节三来源比较](neuro_joint/student_teacher_crosscap/README.md)说明只靠更密集的反馈不能补回[被投影丢掉的词义](neuro_joint/student_teacher_crossfield/README.md)。对四种模拟分布，给出[词典](neuro_joint/student_teacher_crosslex/README.md)可把属性规则命中从 34.7124% 提到 45.0981%，放到另一已训练路由上却有害。[方向证据](neuro_joint/student_teacher_crossorient/README.md)还要扣除取数成本。

[四进程按需同步](neuro_joint/relay/direct_tick_skip/README.md)在零延迟 220 次派发中，以相同动作从 1,504 降到 456 字节。固定前五只需 286。[20 组询证结果](neuro_joint/relay/direct_poll_bound/README.md)达到相应后见下界，仍存在[五次派发反例](neuro_joint/relay/direct_poll_gap/README.md)。[变动可用性](neuro_joint/relay/direct_poll_price/README.md)给出局部最坏开销。[连续延迟](neuro_joint/relay/direct_poll_curve/README.md)下两种逐端询证次序费用相同。[对固定前五](neuro_joint/relay/direct_poll_value/README.md)若延迟未知，非负单价下不能保证全程净胜。在最有利延迟、不另传任务键和忽略档案费用下，逐端仍要求 166 倍字节价加 74 倍轮价小于 1.7 个成功单位。档案价格、延迟和实际反馈合同均会改变结果。

## 没有一笔通用的学习回执费

[替换来源](host/native_cell/journal/weights/cross/active/delivery/feedback/insertion/README.md)纠正 227 次，却破坏 271 次。[按费用分配](host/native_cell/journal/weights/cross/active/delivery/feedback/allocation/README.md)在教学上省 5 字节，服务反多 1 字节。[普通反馈](host/native_cell/journal/weights/cross/active/delivery/feedback/causal/README.md)在本地 SDK 和模拟任务中可少发 36 字节载荷，若单独收费确认则多付 10,890 字节。[联合编码](host/native_cell/journal/weights/cross/active/delivery/feedback/joint/README.md)能消除其中一些重复字段。[单路确认](host/native_cell/journal/weights/cross/active/delivery/feedback/solo/README.md)里，只核验成对业务可省 36 字节，另交复核人一份独立摘要会多 459 字节，要求交付原件能省 72 字节。三种情形都无法摊平首次额外登记 1,470 字节。

## 尚无独立证据的原目标

当前回路分工和交接规则由研究程序规定。还需证明在相同预算下，自动形成的邻接关系能持续优于固定分工和单端集中训练。公共演示数据和模拟标签无法替代授权外部用户反复使用、下游独立复验和撤销后重建。直接编辑展示了部分独立可加的分类权重，旧头仍来自 BP。原生 HIA 计算已有[上一轮基准](ticket/BLOCKED.md)，此处新增语言计数和回放采用 Python 数值库，尚无整条 HIA 路径更快的证据。两个仓库的研究提交均未改变主分支、资格门槛或奖励开关。
