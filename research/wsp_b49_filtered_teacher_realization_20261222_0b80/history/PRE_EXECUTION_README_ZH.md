# Belief49 固定过滤教师：权重实现前的数学与源码核对

**固定教师动作可以写成每状态一个终末共享分数 g 的开/闭区间；在理想 clipped sigmoid 模型下，它进一步对应 49 维线性 logit 约束。当前没有新的 B49 候选或数值实现结果。**

教师固定为已封存 `filtered_direct_belief49`。既存保存 PMF 检查已在 177 个曝光 own-law 世界全部通过全阈值止损顺序，但那是带解析动作过滤的控制器，不能当作 49 个静态权重已经实现该策略。Q147 的盒内不可行证明不覆盖这个不同教师和不同参数族。

本轮直接读原 `NumpyPolicy`、`OwnTableLaw`、`joint_task` 和过滤评价源，确认候选 Belief 不参与冻结 own-law 的转移、观测核或实际终点支付。保护 W1、解析核心、147 个其它头字及完整任务语义后，若实际机器动作在教师自身正概率可达支持上完全匹配，就能通过路径归纳复用原教师 PMF。该结论不自动覆盖独立法的额外支持、不同实际计价或概率校准。

## 本次交付

- `MATHEMATICS_ZH.md`：六动作 first-index 严格端点、clip 四种逆像、参数族与证明范围、费用别名条件、实际 F64 门及分布复用条件。
- `terminal_action_interval.py`：只操作调用者提供的精确固定评分、legal 和教师动作的接口草案。未导入或执行，没有新资格结果。
- `PRECHECK_PROTOCOL_DRAFT.json`、`PRECHECK_SCOPE_AND_COST_ZH.md`：下一项最小保存值预检提案。完整 reader、runner、终态绑定及小资格仍待完成与审阅，当前不可派发。
- `SOURCE_IDENTITY.json`：本轮已读原源码及既存结果报告的长度/SHA。
- `prepare_precheck_metadata.py`：已执行的元数据选择器，只读取原 manifest、CASE_INDEX 与源/报告。它没有打开 H48、动作、Q、world/own 载荷。

已选择下一预检的 708 个原对象、28,397,531 B，固定 177/76,984 轴；完整 `INPUT_INDEX_DRAFT.json` 保存在工作区，其 237,851 B/SHA 为 `a716601b8a2593d6bd30ee2550cb383fb84a61a0f1595568d1687ac18b37249c`。公开仓库只保存其身份摘要，不含这些科学载荷。

## 为什么先做区间／同 H 预检

在固定 Q0–Q3、同 H 确定同一个 g 的架构下，组内区间空交比 LP 失败更直接：任何相同 H 终末读出都不能复现那些固定要求。非空只说明已声明组未发现冲突，不能称 49 维权重可实现。旧费用零通道证据还没有替代当前教师的支持检查。

拟议预检明确计入 177 次新正概率支持遍历；它不算占用概率、PMF、DP、sigmoid 或 LP。当前这些遍历也都尚未执行。只有 ROOT 审完整源码并冻结后才会进行一次新的保存值检查。

原 H/Profile 身份不能单独证明任何 buffer 布局下的浮点行为相同。后续若进入权重实现，原机器实际动作与保护分数门仍不可省略。任何失败或 UNKNOWN 都不以换 key 或放宽约束重放。

## 既存事实来源

[原七臂过滤结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2ffcf44091713cbf6e426c88d7a48e8f487b9fb6/research/wsp_old196_joint_filter_177_20261221_0b80)；[全阈值保存 PMF 检查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/97c48b96c4c7e7f1475b106fcae248497fce3c96/research/wsp_filtered177_stoploss_order_20261222_0b80)。两者都不是本次新运行。
