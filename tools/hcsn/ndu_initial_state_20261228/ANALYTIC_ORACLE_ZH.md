# Fresh解析oracle的种子推导与固定对照

这是SOURCE_ONLY推导。没有执行oracle_math或任何模型。

令每context的21个停止代价为C_v，g_v=-C_v，5个决策节点有实际actor logits z_v。
depth2的16节点强制Stop。其余Q_v0=g_v，Q_v,a=Phi_E(V_child)，E=exp(1/16)。
Jπ取sum_a pi_va Q_va；S取tau(logsumexp(Q/tau)-log5)，tau=1/8。

标量oracle先用Python math逐节点计算values/weights，再正向传播根cotangent：
每context eta_root=1/B；Stop终值seed += eta_v w_v0；
child eta += eta_v w_va *16E/[4+(1-E)V_child]^2。
depth2的g_seed += incoming eta。传给原costs的seed是负g_seed。
Jπ另有z_seed_va=eta_v pi_va (Q_va-J_v)；S没有z_seed输入。

因此对原fresh模型一次autograd.backward的总参数导数为
sum_v (-g_seed_v) dC_v + sum_va z_seed_va dz_va，
这恰为同一theta通过quality/state/readout和actor law的全部路径。
多个outputs共享同一内部state或parameter时autograd累计其cotangents；不手工重复encoder项。

原costs的预测/损失分支不通过actor logits决定state；它完整枚举同一21前缀。
因此Jπ的cost seed与actor-logit seed是两条独立直接依赖，必须同时给；漏后者会丢policy参数及policy经state的路径。
原S只通过costs依赖theta，给零actor seed会人为制造present-but-zero梯度，故明确禁止。

模型/源码相同但对象、参数storage和forward图均fresh；oracle不调用target.root、target.backward或target旧图。
target与oracle初始参数的数值pin须一致，不能以模型对象相同代替新图。
浮点scalar与Tensor计算顺序不同，比较用明确容差；这种匹配不证明math.exp/log正确舍入或body clamp分支的普通实数导数。

B=4的根平均已在eta_root=1/4内，后续不再平均梯度。actor_rows明确为[batch][decision node][5 actions]；回Torch时转成五个[B,5]seed。
21索引依原PATHS，child(i,a)=5+4*(i-1)+a (i=1..4,a=0..3)；root child=1..4。
路径logits使用原forward的5个输出；不从目标标签、row ID或旧报告重建控制law。

固定对照包含Jπ与S各一target/一fresh oracle；候选一步另占新模型/new forward，且不回传。
所有完整正常计数为6init/6F/4B；本文件不替实际断言结果填值。
