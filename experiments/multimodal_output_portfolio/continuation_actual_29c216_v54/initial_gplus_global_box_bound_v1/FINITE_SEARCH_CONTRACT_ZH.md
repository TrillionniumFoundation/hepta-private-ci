# 后继有限参数搜索的实现与验收合同

状态：数学/接口设计，source actual=null。没有修改 d2be，也没有运行新搜索。

## 冻结对象与新 driver

保留原四状态、十个实际 mixture 动作、K=2、硬终值/费用、h/β/α 及初始风险 U。旧 J 继续单列，不接 U 的全局 upper。新 θ 必须进入原 affine kernels 和 nu，不得只修改标签。

原 d2be driver 只安排既定 baseline/FD/正反候选，不支持凭空声明的新中心服务。后继 oracle driver 须新冻结身份；可原字继承值与独立平方比较核，新增中心输入/有限调度，另审资源和失败关闭。本文没有伪造该后继已实现或实际通过。

## 每个中心

保存精确 θ、真实 joint laws/nu、完整 optimal 值包络、已选策略及它自己的较低 rank 值、初始 U 区间、原 source/费率身份。独立消费者以原保存平方不等式证明上下值。未完成/未通过点不提供剪枝依据。

upper 取 optimal.U.upper；lower 取同 θ 的可行 deployed.U.lower。固定策略 upper 不能代替 optimal upper。只算固定策略的点最多增加全局 lower。

## 覆盖树及有限预算

根盒 [-1,1]³。节点有唯一完整路径；每次在一个轴的精确有理中点拆两个闭子盒。二者并集等于父盒，公共边界重叠允许。保留被剪枝叶的来源 upper 和当时 lower，输出可重建根到全部最终叶的有限树。

盒 upper=min(0,中心完整控制 upper+L×L1 半径)，L=206601/16000000。若使用别处已合格锚点，距离必须换成该盒内到锚点的最大 L1 距离，不能套用本盒中心半径。

预先固定最大点数/节点数、每点精度及绝对总 deadline。失败/预算耗尽时保存已完整验证前缀，返回 BUDGET_HOLD；禁止无限自动续算、改目标、删不利点或把未访问叶当已排除。

## 最终验收

所有最终叶有合法 upper，且覆盖原盒，才取 UB=max_leaf upper；LB=max_合格可行点 lower。记录 gap 和实现 LB 的完整 θ/策略。只有 gap≤预定 ε 可称此有限模型的 ε-全局最优可行部署。

新旧严格改善另按固定旧同目标的 lower-over-upper 门；HOLD 保留。该结论不迁移到真实 encoder、普通 paid J、改费率、无限 rank、任意 multimodal foundation model 或连续 QVI。
