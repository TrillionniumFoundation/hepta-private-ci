# 后续消费者评价边界（本轮不执行）

本轮12维优化只减少与原父锚的物理改动预算，不把该目标当Brier、分类准确率或NDU。原354条约束出自384条既定TRAIN记录，角色、行号、sign和required margin全部原字保留；剩余30条不因未受保护就变成独立holdout。

若后续在完整原C.score双行F64语义下证明这354条的原action sign不变，则这些行的离散正确/错误状态逐行不变。Brier或margin仍可能变化。保留原错误不能称为价值修复。应在另行冻结的评价中同时报告protected354/unprotected30/all384、各原role、原错误数和新错误数；在本轮不查看新评价标签、不用它们反选tau或方向。

后续固定候选包括原parent、原current、已冻结BP候选及已实际产生的两条F32 anchor候选，具体输入来源须新协议逐SHA绑定。评价后不得回改本次tau=1/2或重新择优。原已暴露64流只能诊断，fresh holdout=0；需要新盲测时另冻数据来源/种子/时间隔离。终点Z probe不自动等于Pocket ACT/ESCALATE或真实金融收益。

允许的消费者只复用已冻结C.score的F64两行点积与 score>0 判+1，否则−1；不得调用C.summarize/bootstrap或任何RNG。该后续计划此时没有执行许可，不读取标签或数组。
