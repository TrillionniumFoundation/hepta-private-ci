# 计算—执行控制补充：独立审阅协议 V1

本阶段仅冻结理论与纯stdlib/Fraction重算源码；没有导入候选、执行重算、求解NDU、运行模型或训练。现有完整费用负结果及所有owner/native门不变。

独审范围：

1. 同一个确定setup逆函数与同一生成问题的比较前提；严格整数条件的ceil(x)-1，精确binary64端点及原gap适用边界。
2. 当前416211与实际2313211的数学关系；旧holding0/0/199231只在其原问题内保留；不能把收费单位之比当CPU加速比。
3. 已付费用在最终报告中保留、在同一节点未来选择中作为共同项消去；失败W未知及失败owner不可免费恢复的限制。
4. 确定规划phase的identity计算边与一次旧setup g；不能给每个checkpoint多套g。随机compute另定义递归事件模型，不能偷换旧目标。
5. 有限充分可观测状态、严格消耗预算、全支持资源可行性、单调Bellman归纳及模型误差条件。执行权限仍在owner，不在数值求解器。
6. 元控制器自己的费用与状态/报价/审计接口；没有免费测试oracle、免费meta求解或未验证部分策略。

原件只读身份在 ACTUAL_INPUT_IDENTITIES_V1.json。derive_thresholds.py 逐件核原字节，对QUALIFICATION与VALUE_COMPARISON关系、共同profile/费用、27策略、固定最强基线及原负差再校验；只做有理数重算。它不模拟、重演或重跑原任务，也不写回源目录。

可选后续最小资格须在根代理独审后才执行：1CPU、128MiB、5秒，唯一调用 derive_thresholds.py --identities <原件身份表> --output <新的结果JSON>。预声明门为两个已选路径整数上界及包含原gap的必要上界均416211，原W2313211，净setup输入差与原完整差严格负；任一不符原样失败，不改样本/费用/阈值。该调用的真实资源回执与原结果另存。本候选没有RUN批准、没有实际重算结果。

本文对计算策略的(3)/(4)只给有限模型理论，不创建新native API或已训练meta-controller。新真实compute/execute实验须另行冻结算法catalog、计量、风险/信息、失败与完整payoff。
