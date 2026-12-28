# 实际权重结构、解析算子与优化目标

本节把本轮最新文件读取与此前已保存、仍由相同模型身份绑定的结构实验分开。历史完整审计为 [Hepta_Weight_Space_Programming_Audit_20261217_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-774ad7bc940c8191bc4f4b8051e95b74_8da960a3c0b48191a74898256d846263&account_id=personal)。以下未重复运行历史干预。

## 当前 pocket4：PRICE+ACT 的稀疏适配器

本轮重新读取的latest adapter有6个F32张量、2,379个因子标量；parent文件有4个张量、2,313个标量。完整基座含321,908,998个标量。适配器因子数、可改变的有效矩阵坐标数、参数秩与完整模型规模是不同量。

| 当前层 | 因子形状 A/B | 未缩放 B A 的形状 | 秩上界 | 本轮 B A 的F64 Frobenius范数 |
|---|---|---|---:|---:|
| scorer.1 | 2×768 / 4×2 | 4×768 | 2 | 0.006451160664 |
| scorer.3 | 1×768 / 1×1 | 1×768 | 1 | 0.002225649953 |
| act_head.2 | 1×64 / 2×1 | 2×64 | 1 | 0.001376527637 |

两层scorer的B A相对parent差范数分别约0.006038993和0.001952419。parent文件没有ACT因子，本次没有为它伪造初始化数组再计算差值。实际wrapper的初始化行为由源码另行描述。

ACT的B两项是精确相反的F32数。因此在固定原hidden、原映射和实数运算下，该未缩放低秩增量对两ACT logits的公共方向为零，只改变其差值。这是实际参数的代数结构，不是从参数大小猜测其语义；没有宣称浮点dot/softmax逐位等价，也没有由此宣称动作质量提高。

上述几何复核只读已曝光快照，0模型forward、0候选、0训练、0新评价行。未在本轮由完整基座重新验证每层或全局relative-norm预算。源码、数值和完整文件SHA保存在 `checkpoint_factor_geometry.py`、`CHECKPOINT_FACTOR_GEOMETRY.json`、`ACT_CONTRAST_GEOMETRY.json`。

## Fit53：解析核正确与策略正确是两个层次

此前同身份Fit53结构实验保留了原85→48→4 Actor、4,324个网络参数和8个解析核raw参数。12张部署transition与重算exp(dtQ)最大差约2.465×10⁻¹⁴，First-Passage出口概率和误差≤1.89×10⁻¹⁵，Reset归一误差≤1.11×10⁻¹⁶。它们排除了具体导出/守恒故障，没有证明拟合物理参数等于真实环境。

8个raw坐标只有7个可辨识方向：在有效范围内，将boundary b、diffusion σ、gain g、drift μ同时乘c，标准化转移率和reset分箱不变。历史Jacobian最小方向与解析尺度方向余弦约0.9999999999999998。直接按raw欧氏范数编辑会把这种等价变化误计为功能改变，应固定尺度规范或使用可辨识坐标。

这里的四个神经输出是3个Continuation Q和1个Belief logit z；两个提交分数为1−2sigmoid(z)和2sigmoid(z)−1。Call/Put共享一个方向变量。它们不能作为两条独立可任意改写的head，也不同于当前Laya的ACT/ESCALATE。

## 已验证的结构偏差及负例

历史Fit53任务采用从当前时刻开始的线性净效用，已付费用不进入未来utility-to-go。相同相关状态的40个等价类中，父网络仍随charges变化：Belief最大跨度约0.001902，合法Q最大跨度约0.009274。

把W1的charges列48个权重直接归零，完全消除了该依赖，却把一个有价值的最后读取改成WAIT，损害该状态约0.346。固定同范数随机列干预没有恢复不变性，却在该旧world改善一些状态；两者根收益都不变。这表明结构定位、参数修复、局部价值和根收益必须分别验证。

补偿147维Continuation Q后，该旧world实现全状态不退步并改善一个状态，根仍不变。严格复刻所有旧动作反而不可行：删除charges后两个状态变成相同最终score输入与legal mask，却要求相反的READ/WAIT排序；已有两条相反线性约束给出精确矛盾。保留真正价值所需的共同安全动作可以实现，所以不应把复刻旧动作误当成保值的必要条件。

后续本轮共享196求解又允许Belief与Q联合修复；再经过F32完整文件失败、稳健margin修复、新128世界和真实BP比较。这些阶段使用独立冻结对象，不能把最初一个旧world的成功推广到未见环境。

## 已保存的严格消融与本轮实验的衔接

此前已经冻结并执行16 train、16 validation、32 test世界的八臂比较；32测试世界含14,885完整状态，使用原Actor和两套law。下表沿用已保存的independent law描述性均值，本轮未重跑、未将其计作新测试。OOD沿用原任务标签，编辑器的train/validation也包含该域，所以它不是对编辑器完全未见的域。

| 既有比较臂 | IID根均增益 | OOD根均增益 | 根退步/32 | 状态退步/14,885 |
|---|---:|---:|---:|---:|
| no-edit | 0 | 0 | 0 | 0 |
| exact | +0.046764 | −0.003471 | 7 | 564 |
| validation-gated exact | +0.046764 | −0.003471 | 7 | 564 |
| projected-gradient2048 | +0.046764 | −0.003471 | 7 | 564 |
| upstream-nullspace | +0.006899 | 0 | 0 | 115 |
| same-norm-random | +0.015322 | −0.007550 | 2 | 139 |
| Q-only | +0.047719 | −0.017212 | 9 | 590 |
| Belief-only | +0.000783 | +0.000322 | 3 | 314 |

验证门在当时通过，raw与gated是同一份权重，因此八个名称只有七种权重。exact与projected-gradient选到相同λ，全部动作和状态价值相同；解析法替代了同一代理目标的迭代求解，没有提高该比较中的模型质量。两者八候选拟合CPU分别约0.0164秒与0.1709秒，全实验外层wall约68.043秒，不能把内核比值称作全流程加速。

Q-only与Belief-only的分数改动可以线性相加，策略价值却不能：110个状态在单独编辑时都不改动作，联合编辑才翻转。末期7552个tick6状态中继续动作非法，固定Belief时147个Q参数不能修复提交方向。这直接支持本轮196维联合修复、完整F32检验和真实autograd对照的必要性。

原证据保存在 [fresh_results](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/fresh_results/) 与 [posthoc_mechanism](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/posthoc_mechanism/)。本轮另做的33设计世界与新128世界使用自己的冻结和计数，不混入上表。

## 当前 NDU 的前向依赖

当前pocket4 PRICE Brier NDU取决于PRICE子图及绑定数据。固定它们时，单独编辑ACT不改变该NDU。PRICE输出的置信特征又进入ACT，所以编辑scorer后必须重算PRICE、ACT输入和后续价值。detach截断梯度，不消除这条前向依赖。

正确的全局优化需先明确实际对象：改进PRICE概率、改进ACT决策、减少读取成本、提高线性任务收益或提高一般递归NDU。以其中一项为目标而只测另一项，无法证明模型能力提升。具体权重方案应由计算图、激活、干预与完整任务值共同约束。
