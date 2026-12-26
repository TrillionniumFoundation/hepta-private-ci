# 159 readout regret：低开销保存诊断设计

状态：设计，不执行；不改当前新LS包的解析fixture、TRAIN、selection、TEST样本或计数。任何新增数值核验均须另行冻结与授权。

## 1. 当前已有与缺少的材料

已读代码确认拟保存每world hidden49、parent4、phi53、target残差3、合法mask、exact fee keys、learned law、teacher root/rounding诊断。两臂fit只消费共同G/b/c。该计划足以支撑后续字节层的目标/推理误差分析，不需重跑encoder。

但目前exact.restricted_teacher返回的精确值仅有root与最大目标舍入误差，没有全部节点V*；exact.pmf内部有student occupancy，但当前返回值未包含它。不能将这两个“内部计算过”视为已有保存向量。没有实际score字节也不能声称已测推理误差。

## 2. 优先的纯保存模式

若原计划调用本来就产生这些值，可在未来明确冻结的版本中，固定首个TRAIN world的原序号0，额外保存：
- 增广节点key、合法mask、T_i及t_i、A_i；
- teacher已计算的V*向量（或每合法action的精确q*残差）；
- 两个最终候选原actor返回的全部F64 score词与action；
- 已计划PMF传递时本来计算的student occupancy；
- 原root值、完整PMF/scalar、输入与候选字节身份。

必须事先锁定world序号、两个候选身份、max nodes/bytes/rational bits；超限仅记诊断不可用，不换另一个“更好”world。不得新增teacher查询用于拟合或selection，也不得根据regret更改候选。写入/校验成本应列为新增I/O，不能当作零成本。

此模式只有在上述actor与PMF调用原本就在已批准计划中时才是0新增forward/传播。若本来没有对TRAIN候选调用它们，则不能用“保存模式”掩盖新增调用；需要下一节的独立协议。

## 3. 已保存数据的最低核验层

在所有原字节身份/节点顺序对齐后：
- 将实际F64 scores、parent、目标词解析为精确有理数；
- 每节点计算 hat_ε=max|s−p−bar_y|+ρ_world；
- 从原同law occupancy计算 B=Σ2μ_i A_i hat_ε_i；
- 若已保存V*或q*，逐行动计算精确gap并验证Σμ gap=V*root−Vπroot；
- 若没有这些精确向量，只报告B及其理论条件，不冒称已逐行重算exact performance-difference identity。

有完整实际scores时，可精确验证argmax/最低索引tie与T_i固定终端语义。若仅有理想θφ，不称实际F64策略资格。所有visited且有continuation的节点都须在误差支持中；未匹配节点立即使全局证书未闭合。

## 4. 若原记录不足，需要独立、有界的新协议

可单独研究固定TRAIN world0、两个已冻结候选，复用encoder缓存，至多两个全节点readout计算和两个occupancy传播。它们应明确计为新head调用/新策略occupancy pass，虽然没有新encoder、fit或完整奖励PMF枚举。没有授权之前不执行。

只用目标F64词与ρ_max即可给上述保守误差上界；不必重新运行teacher DP。若要独立核验严格identity但缺V*，评估保存teacher行动的backward value pass也是新增科学计算，须单列并先获授权，不能称零DP。

可直接从occupancy和terminal U汇总fixed-η surrogate值，避免完整CVaR PMF传播；但这只给J_η，不提供mean/CVaR/calls三预算整体资格。原selection/TEST的完整PMF质量门仍不可省略。

## 5. MSE与编译目标的诊断字段

报告应分别给：
- 编译F64二次型目标/近最优证书；
- 对已保存bar_y的逐行实际score误差；
- 精确teacher的目标舍入上界ρ；
- occupancy加权B、K与C常数，或未覆盖状态清单；
- 受限/自由终端teacher root gap；
- J_η与真实J、三预算的独立门。

不要求为了补κ_R全矩阵误差而重做训练Gram。若没有κ_R，只把谱解与Adam比较限定为相同编译目标，实际策略质量另用保存PMF指标。训练世界诊断是已曝光支持上的机制分析，不构成新holdout泛化结论。
