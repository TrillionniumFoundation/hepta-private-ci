# 与原 GC/critic 的接入契约

## 固定表入口

`solve_ratio(Problem(weights,costs,constraints), ratios)` 接收 exact int/Fraction，最多2个context、同支持最多5动作、四个全局quality门，ratio每行一个。`Problem/Constraint/rational/linear_solve` 原字继承根的已保存 LP 源；不调用其旧资格。具体数学定义与资源限界见 THEORY、PROTOCOL。

成本行是 A=exp[-eta(u−c)]，不是 critic 的预测值或 raw logits。四门的 coefficients 是 B=E_event exp[-eta*q_m]，upper 是 exp[-eta*h_m]。caller 必须给同一次实际端点/同generator/同event-law/同偏好/同费用/同支持的来源；当前库不读取这些实际文件，不将有理系数声明当真实来源批准。

`robust_ratio_bounds` 组合已给出的 A/B/d/R 区间。内问题用较小ratio，外问题用较大ratio。上下区间必须由合法严格计算或独立证明产生，不能以 F64 exp 直接标成包含。接口返回完整两次 solver 原返回、有限成本界与比值；没有隐藏 exp/log 或对原raw J的转换。

## 必要的实际 source/identity 字段

后续 adapter 至少固定：producer与reader source MF、两实际normal/完整档、owner/生成与评分来源、context权重、动作索引/允许support、每个child的physical/raw/output/cache/budget身份、C0/event/时间词、终端四hard值、原终端/当前/动态/critic/preparation费用位置、routing log归一化定义、eta与actor alpha分开、baseline/候选身份和目标曝光状态。

本片不直接承诺某个既存N2 bundle包含所有这些新证明需要的字段；必须按实际旧读回接口补绑定。没有调用 emit/score/codec，不产生新protected music或任何模型输出。不能把旧返回中的scalar joint分数拆成四质量列。

## 相同观测与共享参数

`collapse_identical_features` 要求 caller 给 exact 有理特征行，返回合并后的 Problem record、ratio、原行→组映射及完整原特征。`lift_policy` 只把组概率还原原行。没有调用 encoder，也不从哈希相同之外猜测语义充分性。

当前实际 `visible_modal_critic.forward` 用22坐标，附bias后共享115词，所有权重/bias在[-4,4]。相同完整输入/支持/owner必须同策略，合并严格落实这一项。不同特征行仍可能因共享线性权重、sigmoid范围或box不能实现任意LP解；完整 log/logit+共享box可行性只在THEORY给出准确判据，未实现。

将LP解distill进critic是新提案；实际更新后的 π 与生成结果必须重新准入。小的拟合loss不等于原quality门自动满足。若只改critic，生成器/law/C0/费用仍须确认未变；若也改generator或encoder，必须重建对应表，不能把旧A/B的全局最优原样沿用。

## 递归应用和端点验收

每状态独立求出的策略只有在真正可实现、同固定有限预算图、共同单调域、每节点Bellman/四质量条件都成立时，才能用反向归纳推出根改善。旧 H50/J90 或仅初始根表的门不提供这些状态条件。global4质量门在一层固定表上合法，不自动变成多层time-consistent逐状态质量限制。

另外可用近似LP/五列梯度提出任意候选，再以独立严格实际端点做 J/H 接受；无需先取得全局Hessian界。两条路线的目标、law、费用及actual owner必须相同，质量下限仅在任务要求时启用。

本包没有 sampler、logit拟合更新、梯度或HIA代码。固定支持动作彩票并不节省已实际计算的candidate，也不是连续gain/clock资源配置；原预算状态和真实收费不能随概率缩小而省略。
