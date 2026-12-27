# 第二十四轮　四端训练的传输成本和实际收益

[双仓全分支复核](recheck/DEC27_0234.md) · [上一轮](ROUND23.md) · [公开侧复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/47679b9896d9dcdc631a13128061d9d37068865d)

**可以把已验收的宽表示发到四端，各端独立求解后保留原决策。仍未证明增加接入用户会自动提高能力或产生可结算收益。** 当前的 83 条通过示范都能由两位 Qwen 教师提供。第三位没有再增加通过行。向其他端明文分享可逆的教学特征和标签只适用于本次合成场景。

## 哪些成本真的降了

[四端重建](recheck/WIDE.md)实测两轮，每端分别恢复九个模型状态。最终 18,432 组动作的36 份批次摘要都对上，三源答对 191/512。原上游窄读出为 60/512。各端通过位图交集与计数计算小型双精度对偶系统。以下皆为同一大词表、同一教学内容。

|方案|有向应用帧 B|十二次进出 B|复算动作|
|---|---:|---:|---:|
|原包|23235|195081|一致|
|[按置位数编号](recheck/WIDE_RANK.md)|11481|198040|一致|
|[整帧 zlib](recheck/WIDE_Z.md)|9971|155576|一致|

第一种改法只降低应用帧，脚本变长抵消节约。第二种同时降低两个口径。未测底层网络吞吐。教师集合缩小的本机重算不能证明全部副本已撤销。

## 直接训练、BP 与 HIA

* [相同输入](action_transfer/MATCHED.md)采用 769 个特征，在已见的 1,004 段对话上，普通 BP 的三个起点完成 207、213、193 段，单次岭 193 段。[第二次闭式投影](action_transfer/LOG_PROJECTION.md)主法 195 段，真调用 1,378，误发 432。拟合中位 1.378 秒，普通 BP 的 83 起点为 2.231 秒。统一调整主法门槛仍达不到旧三项要求。不能据此宣称直接法可以普遍取代 BP。
* [E6 端点](recheck/ENDPOINT_MIXTURE.md)的直接法和 Adam 在 18 组有限样本判据中均未取得通过证据。证明了在这些经验分布内，独立于具体任务抽取两个子策略，任何非零比例均拉低父策略的均值。按任务选择还须验证选择和收益之间的相关程度。
* [原生 HIA](action_transfer/HIA_PRICE.md)从训练校准曲线准确重选 7/7 门槛，速度胜出 0/7。验证了有界整数比较和拒绝条件。早期一个全负用例期望值遗漏整段项，已改正重跑。

## 接入与撤回

[宿主实际消费](host/stream30/consume/README.md)的 1,920 次工具执行全部获独立验算，但简单方案更便宜。[本机索引](host/stream30/lookup/README.md)没有收回首批教学费用。[八批累计](host/stream30/amortize/README.md)的有利条件下，预制少等约 107 ms，却多花约 264 ms CPU。[目录发生共同变化](host/stream30/shift/README.md)时，普通反馈让错猜由 30 降到 5，但主档总墙钟和 CPU 都增加。这里使用真实 SDK 和脚本模型，合成授权与复放不代表独立用户。

[新增示范端](neuro_joint/student_teacher_crosscoalition/README.md)在部分部署产生负边际。[重复登记](neuro_joint/student_teacher_crossrepeat/README.md)能改变分摊，按原报告合并才保持幂等。[证据索引](neuro_joint/student_teacher_crossrepeat/INDEX.md)列出既有任务复用范围。[按位编辑](neuro_joint/student_teacher_crossedits/README.md)重建一致，未稳定胜过全部对照。[分片撤回](neuro_joint/student_teacher_crossshards/README.md)若共享一个存在位会错删，[半批编号](neuro_joint/student_teacher_crossnotice/README.md)可消除本轮歧义。[同步缺口](neuro_joint/student_teacher_crosssync/README.md)若不暂停，有 107,669 个重放组合会决策不同。[空槽提示](neuro_joint/student_teacher_crossvacancy/README.md)另省 314,496 B，墙钟没变快。

## 条件回路何时值得续问

航空[只读模拟](neuro_joint/relay/direct_cancel_read/README.md)里早停比学习排序少查三次。[分支 Cell](neuro_joint/relay/direct_cancel_cells/README.md)在 1,376 组概率上与集中表精确等价。分支由人为指定。[按价值询证](neuro_joint/relay/direct_cancel_value/README.md)用 80 次保住查 688 次时的 685 个命中。[更换第二目标](neuro_joint/relay/direct_cancel_tail/README.md)有理论优势例，但回放没有严格提高模型期望价值。

[逐笔保本](neuro_joint/relay/direct_cancel_guard/README.md)与[抽样期望](neuro_joint/relay/direct_cancel_coin/README.md)的前提不同。[单次询证](neuro_joint/relay/direct_cancel_dual/README.md)和[两次询证](neuro_joint/relay/direct_cancel_pair/README.md)分别求得上界与可行策略。[首问后续购](neuro_joint/relay/direct_cancel_gate/README.md)需以已知回复重新核算剩余成本。模拟收益不能直接作为支付、链上确认或自动接管的依据。

本轮没有真实用户内容接入、生产权限更改或资金操作。未见任务的多教师互补、长期跨端自发组织、可独立生成的基础模型、授权撤回后外部副本处置及独立使用方的持续净收益仍待验证。
