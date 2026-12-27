# STOP、风险与 Continuation Q：承接已有结果

本轮检查仓库后确认，STOP 退化、终端风险公共偏置及固定全局阈值的主要推导已在 12 月 21–22 日完成。此前本轮报告没有充分说明这种承接，并把结构限制过早联系到实际收益不足；现已修正。以下来源链接统一固定到已实际读回的提交 `0173c6cc1e57dfd2761304a2bdb895bb41b46c3e`。

## 已有结果与本轮使用方式

| 既有研究 | 已完成的结果 | 本轮应承接的接口 |
|---|---|---|
| [STOP / Belief 风险几何](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0173c6cc1e57dfd2761304a2bdb895bb41b46c3e/research/wsp_action_geometry_risk_20261221_0b80/Hepta_STOP_Belief_Risk_Geometry_20261221_0b80_ZH.md) | 原终端反对称头的 STOP 条件；有限隐藏支持与 F64 平台的边界；独立风险公共偏置；固定全局阈值下的方向缩放与弃权区间 | 本轮的 `m±d` 写法是同一分解的重新记号。既有公共偏置为 `−ρ`，方向项为 `A(2p−1)`。不能把它算成首次推导。 |
| [动作间隔与收益风险证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0173c6cc1e57dfd2761304a2bdb895bb41b46c3e/research/wsp_action_geometry_risk_20261221_0b80/Hepta_Action_Margin_Reward_Risk_Proof_20261221_0b80_ZH.md) | DAG 性能差分恒等式、固定父阈值的安全动作条件、147 维仿射约束、隐藏状态别名与精确投影 | 保留分布占用、动作合法性、平局严格度及浮点执行检查；不能仅靠训练锚点间隔宣称端到端安全。 |
| [冻结路径的终端风险 LP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0173c6cc1e57dfd2761304a2bdb895bb41b46c3e/research/wsp_stop_terminal_risk_20261221_0b80/README.zh.md) | 在固定停止路径上，选择 Bayes 侧或 STOP；共享 CVaR 阈值后得到分数背包结构；16 个合成例的精确比较 | 该实验是终端有限分布资格，不是实际 E6 权重收益。可复用优化形式，无需重跑同一合成例。 |
| [完整 pooled NDU 精确 DP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0173c6cc1e57dfd2761304a2bdb895bb41b46c3e/research/wsp_exact_pooled_ndu_20261222_a467/README.zh.md) | 两个旧开发世界、每律分别优化；12 个设置，7,448 次完整 DP、144 次 PMF；费用扩展状态与全局阈值；默认目标可退化为立即 STOP | 完成率或任务约束必须明示；收益目标的数学最优不自动等于有用任务完成。 |
| [任务三约束 NDU](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0173c6cc1e57dfd2761304a2bdb895bb41b46c3e/research/wsp_task_constrained_ndu_20261222_a467/README.zh.md) | 均值不低于父、完成率不低于父、调用不多于父；12 设置、8,930 次 DP、11,321 次精确基检查 | 三约束还不能保证 CVaR 不增；不能只引用均值提高的混合策略。 |
| [四约束 NDU](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0173c6cc1e57dfd2761304a2bdb895bb41b46c3e/research/wsp_four_constraint_ndu_20261222_a467/README.zh.md) | 增加 CVaR 不高于父；12 设置、18,366 次 DP、151,390 次精确基检查；全部主对偶间隙小于 1e−9，最大约 1.97e−17 | 已得到旧有限世界上逐律的精确策略；还需实现同一共享权重、统一两律决策及新数据质量。 |

上述数字均是已有研究的执行量，本轮没有重新运行这些求解器，也不把它们计入本轮新增模型调用或实验收益。

## 与本轮风险分解的精确对应

原几何稿写的是提交相对 STOP 的 `A(2p−1)−ρ` 及其反向，其中 `ρ≥0`。本轮记 `K=λ/α`，三个正部为 `A₊=(c+1−η)₊`、`B₊=(c−1−η)₊`、`C₊=(c−η)₊`，则

\[
m=-\rho=-\frac K2(A_++B_+-2C_+),\qquad
d=(2p-1)\left[1+\frac K2(A_+-B_+)\right].
\]

因此 `V₄=m−d`、`V₅=m+d` 与已有式子相同。原稿也已有三角形公共惩罚、概率区间的端点式和 Continuation Q 的基线对齐要求。全局 η 必须对同一目标混合和完整策略共同使用；逐状态条件 CVaR 或每个世界各选 η 都不能替代它。

## 本轮确实补充了什么

本轮新增的是对已保存的 256 个完整 Actor 文件、5,620 条 F64 前向记录的只读扫描，以及关于仿射 logit 在开域上精确保留终端强度时只能整体保持或整体反号的命题整理。后者明确限于实数、未裁剪 sigmoid 与开集假设，不覆盖实际 F64 舍入平台，也不把参数表示唯一性强加给较低维隐藏流形。

本轮 16 个一步终端分布、80 个分解实例和 9 个区间实例是小规模精确算术复核。它们没有加载模型、产生新世界或改权重，更不能替代已存在的完整 DP。新报告同时澄清了原三臂 Direct/Adam 与后续 BallDirect/BallAdam 的身份差别、当前调用成本的基线，以及自身 Belief 与真实后验的区别。

## 不能从 STOP 结构推断出的实际原因

5,620 条保存记录中未选择 STOP，能说明这批实际输出遵循原头的可表示性限制；763 条 deadline 记录的自身 Belief 位于 `(3/8,5/8)`，也只是输出分布的描述。没有真实后验及完整占用对照，不能把它们记为应当 STOP 的状态或实际遗憾。

更直接的旧证据是：上述 STOP 几何稿记录的 `development_174` 最坏状态 18，损失来自 continuation 动作 `1→2`；该反例的终端遗憾为零、调用差也为零。这说明至少该已知失败需要继续价值与动作边界的修复，不能归因于 STOP 不可表示。

## 下一阶段的具体缺口

已有逐律最优解和根部一次随机混合，尚未构成一个可部署的共享权重网络。需要检查实际隐藏表示对目标动作或价值的可实现性、是否存在相同特征却要求冲突动作、统一两律目标的规则，以及在实际 F64 算子下的完整动作间隔。随后再把解析终端偏置、Continuation Q 对齐和共享权重编辑分别形成冻结候选，进行独立质量验证。

当前 32,768 新 OOD 研究验证的是初始终端保护图，其通过结果不替代上述全状态实现问题。源码来源校正也不改变该研究的模型、门槛、样本、统计预算或原始结果。
