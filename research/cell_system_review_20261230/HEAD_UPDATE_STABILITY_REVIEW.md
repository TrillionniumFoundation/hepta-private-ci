# 单坐标 head 更新与严格小增益条件

日期：2026-12-30。对象为本轮 `cell_head_candidate.rs`、`cell_head_coordinate.rs`、`cell_head_coordinate_evaluation.rs`；固定来源及身份见 [numeric_head_integration](numeric_head_integration/)。本文是源码语义和条件数学分析，没有新增模型、优化器或 native 执行。

## 1. 实际保留的坐标

`materialize_cell_head_candidate_v1` 复制 base 的完整 weights/bias，只修改列明的 typed address。`propose_cell_head_coordinate_v1` 只接受一个 Action weight/bias；Value、Uncertainty 和其他未选择坐标保持原数值。NoSignal、NoChange、SurrogateNotImproved 不产生下一代候选。

materializer 本身允许 Value/Uncertainty 地址；上述限制属于 **coordinate solver**，不是整个候选库永久禁止这些行。generation/digest 变化是材料身份变化，不表示全部数值参数变化。

## 2. 完整可变参数域上的 p 下界

令 G 表示合法数值参数 theta 到候选参数或保留参数的映射。每个 theta 必须具有由原 owner 正确绑定的 digest、generation 与合同；不能固定旧 digest 后改参数，把拒绝请求当作数值映射。以下只讨论两份均通过该数值路径的材料，且调用方只采用给出的候选或保持原参数。

假设共同域内存在两个合法 theta、theta'，仅在该更新路径不修改的坐标 j 上不同。对参数最大范数、正权重最大范数，或矩阵最大行和与 bias 最大范数的 max 组合，有

\[
G_j(\theta)-G_j(\theta')=\theta_j-\theta_j',
\qquad
\|G(\theta)-G(\theta')\|\ge\|\theta-\theta'\|.
\]

输入差只集中在 j，输出仍完整保留该差，所以任何统一参数 Lipschitz 上界都必须满足 **p≥1**。本次 coordinate 路径不更新 Value/Uncertainty；共同域须在其他数值坐标、同一状态 s 及行材料不变的截面上，允许该 held 坐标独立取两个合法值。仅有两个 held 值不同但其他坐标也被耦合改变的域点，不足以使用上述单坐标范数论证。固定所选地址时其他 held 坐标也适用。若域完全冻结全部 held 坐标、仅在活动子空间度量，本论证不适用，须另证该子空间增益。

在 `||G(s,theta)-G(s',theta')|| <= beta ||s-s'|| + p ||theta-theta'||` 中取同一 s，仍有该下界。这里没有得到 p 的有限上界；量化、选择切换或其他坐标可能更敏感。

**这不是不稳定性结论。** 有意保持参数是知识继承的一部分。严格二维小增益判据要求 p<1，因此不能作为这种完整参数保持路径的通用准入规则。HOLD 的恒等映射是直接例子。

这里讨论 head 参数。本轮 HCSN 参数推导的对象是 drive/time/gate/out block，两者不可混同，checkpoint 的 alpha/gamma 不能直接移用。开放输入且 head 不反馈到 recurrent state 时，单纯 head 编辑不改变该状态方程；动作/环境反馈必须另行纳入。

## 3. 参数保持时的合理状态界

若对应参数空间和共同范数已经独立给出 `e_(n+1) <= gamma e_n + alpha d_theta`，其中 0≤gamma<1、alpha≥0，两条运行保持各自固定参数、差为 d_theta，则

\[
e_n\le\gamma^n e_0+
\alpha\frac{1-\gamma^n}{1-\gamma}d_\theta.
\]

这给出瞬态和最终误差上界。d_theta=0 时状态差趋零；不同合法参数保留不同功能是允许的。时变外部输入下它不保证误差收敛到某个常数，只约束 limsup。加权范数转换到普通范数时仍须保留转换系数 C。

下一阶段更合适的目标是同参数恢复一致、参数变化时输出扰动可界、合法域保持、独立任务收益与知识保持，而不是要求全部参数差都指数遗忘。

## 4. 整数 loss 的有限下降条件

`evaluate_cell_head_coordinate_rows_v1` 使用原始顺序行、两份真实 generation-bound batch 和实际 `head.evaluate`，返回 trunc0 读出的整数平方损失。`strictly_improves_provided_rows` 只比较损失，不执行采用。

固定同一 action、真实目标行和相同数值特征，若未来调用方只接受实际整数 loss 严格下降的候选，且每轮评估成功，则每次接受至少下降一个整数单位。接受次数不超过初始原始整数损失 L0；若数值参数集合也有限，还可用集合大小减一界定无重复下降路径。generation/digest 不属于这个数值参数集合。

这是拟议接受策略的成功采用次数上界，不单独证明调用方循环终止：无改善后仍无限尝试的循环可以始终不再采用。只有再规定有限搜索预算，或无改善时停止等明确规则，才能据此讨论该循环终止。当前生产尚未安装这项策略，它也不是实用复杂度保证，L0 可能很大。数据、目标、action 或 encoder 改变后不能延用同一计数；跨 action 共同损失需要真实完整目标，不能给未观察回报补零。

surrogate 改善不能替代实际 trunc0 loss，训练行改善不能替代独立任务收益，停止更新也不能证明全局最优。现有 Proposed、数值 loss、artifact 发布与 adoption 的边界应继续保留。

## 5. 实现含义

1. 持久/未更新坐标采用保持和扰动分析，不强求完整空间 p<1。
2. 多坐标周期更新须声明活动子空间、完整周期、数据与真实执行顺序，再证明周期映射；不能从单步直接推完整周期收缩。
3. 真实 HCSN block 学习单独取得域保持及增益，不从 head 求解器反推 beta/p。
4. 先接真实材料、坐标映射、成本、工件与采用，再选择适合对象的稳定性目标，不为通过 guard 修改数据或单位。

本文补充 [HCSN_PARAMETER_GAIN_DERIVATION.md](HCSN_PARAMETER_GAIN_DERIVATION.md) 与 [CELL_UPDATE_ADAPTER_AUDIT.md](CELL_UPDATE_ADAPTER_AUDIT.md)，未将生产 G、默认采用或 RSI 效率计为闭合。
