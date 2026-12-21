# 共享 Q147：唯一1000步 Adam 对照

冻结训练完整结束，但唯一末点未通过原合同。实际128b43/session12109→b07ecf，parent/child exit0，1 child、1000更新、1个RN32候选。科学status为TRAINING_FINAL_POINT_EXACT_CONTRACT_REJECTED。

完整46686门：旧19959比较中1072条失败，新10322比较中537条失败。这里是比较行数，不是不同状态数或交易数。常量、固定B trust、非Q字段、147提升字/196存储重读和原R4门通过。唯一失败模型SHA ca9681a1c899e9b4f2a724225123426d46c158c49615d99d42820d29fc39fa00，保留原件，不部署或重跑。

平均loss由0.5451574675764542降至0.37735867038138143；没有best-iterate选择。下降没有带来完整比较约束通过，不能据此推断实际NDU收益或泛化质量。该loss也不同于历史直接LP的L-infinity目标或native的L2目标；不能由一次固定1000步负结果泛称训练普遍优劣，也不能称原问题不可行。

训练CPU2.033710879秒。worker whole-process CPU快照5.270771384秒；父wait得到child user4.770724秒、system0.546741秒、wall5.393739378秒。父START后CPU0.059234139秒，wrapper wall5.440575398秒。完整rusage起止保留；最后流哈希/回执写入在快照之后。共享编译和metadata成本另列。

实际1001 Aq、1000转置梯度、147000盒投影、147 RN32；后验8727个Q形式/427623乘积，全部原门覆盖。没有新的common编译、Belief点积、Actor/argmax/sigmoid/body/DP/solver或新标签。guard拒绝Popen的记录保留，不能标成新child成功。metadata v1 exit152及0..1未知前缀保留，不声称历史只执行一次metadata。

完整原件含实际tool终态、输入/源码/协议、父封套、25 worker产物、唯一失败checkpoint和ROOT独审。实际Actor、NDU/root、OOS、部署资格均false。私有checkpoint/参数/输入只放完整Library，公开目录提供代码、准确结果和原件pins。
