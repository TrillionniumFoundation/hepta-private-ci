# 完整 same12 DIRECT / BP 两字段的原消费者验证

本包固定消费完成于原作业 1a2d6070b88-2493-14ee 的两个384字节F32字段，
不重做优化、128次反传/投影、F32路径或379个精确约束。
原生产结果18804字节，SHA256
08bad8248f0629a42c337bfc9ee329464e7c06a427ae4ebb9f13e094bb722d74。
两字段来源及完整外层状态已从固定Git原件独立读回；实际输入字节仍须新staging和worker核验。

新增1408次字面原NumPy C.score：两字段各384 TRAIN +64流程×5设计=704。
三条既存HCSN parent/current/mixed基线共2112条仅复用保存值，baseline评分0，
不重做旧1920个parity比较。448个唯一标签是384 TRAIN及64已曝光流程，
不是448个新holdout；曝光流程只有32个独立seed/mirror pair。

主比较为DIRECT对BP的ORIGINAL_JOINT；两字段各对三基线也全部报告。
两族×五设计×五方法=50个方法摘要；七比较×五设计×两族=70个配对族摘要，
每族16个pair，共1120个pair-delta条目。所有退步、保护动作不一致均保留。
708个保护动作观察不被称为新的379约束资格。

原NumPy2.3.5和C.score严格有限数、score>0动作+1，否则含±0动作−1保持。
原五个reader/score/metric模块全字不变。两字段所有预测共同封存后才解析标签及旧分数。
完整source/runtime前后身份、失败前缀、WNOWAIT持有leader清理/reap保留。
科学预算仍为已审selected704的300秒外层/240秒工作/250秒worker，
没有因为这次换成两字段而提高预算，也不保证它完成。
byte-only staging单独90秒；原namespace与任何旧失败不重放。

这是一项固定字段原始Z探针消费。它不衡量Pocket ACT/ESCALATE、
金融收益或完整NDU，不采用任何字段，不生成新数据，不从质量结果再选候选。
模板全部保持未准入，由Root完成fresh metadata和唯一科学派发。
