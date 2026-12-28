# Parameter Field Theory 原文与输入—答案边界的对应

固定原文：hepta-papers / journal/jmlr，提交 8ff027649cbb557a27554eb40de5450cd34a3087。本轮直接核对了 FBSDE framework、feedback control、observation estimation 三节；此覆盖不等于全文逐行或全组织所有分支已经审完。

## 初始状态与终端条件

原文完整训练状态为 X_k=(U_k,M_k,C_k)，更新为 X_{k+1}=Ψ_k(X_k,T_k,ξ_{k+1})。U 是变化参数，M 是优化器记忆，C 包括上下文和抽样律；训练动作在下一 minibatch 抽样前选择。Prompt 不是此训练系统的完整初态。即使指定 U_0，momentum/Adam moments、更新规则和抽样机制仍需规定。

原文的可观测场是 Y_k^h=[H_k(X_k)-H_k(平均参考状态)]/√h。实验坐标包括规定 panel 的 token loss 及投影 momentum。低维观测场 Y 不能逐项当作全部权重。

Backward 价值采用成本约定：V_k 是终端成本 Φ(X_N) 加未来运行成本的条件期望，连续终端条件为 V_T=Φ(X_T)。已知答案能定义交叉熵或 margin 约束，却不直接给出 X_T、价值梯度或 backward 噪声系数 Z。可微情况下 Z=D_xv Σ；它与前向参数增量的扩散系数具有不同含义。

因此，FBSDE 仍需明确漂移、扩散、滤过、成本和动作空间。这里的无噪声积分器端点构造是明确指定的特殊控制问题；它没有自动识别任意 SGD/Adam 动力学。

## 原文已经保留的未观测方向

Feedback 一节保留 R_k=C_{k+1}A_k-F_kC_k 及更新中的 R_k Z_k^X。相同 loss 坐标可因 momentum 不同而产生不同下一步 loss。原文用增广状态和实际占用方向上的残差来度量缺口。

本轮单对边界的不可识别性结论与此一致。二次参数能量可以选出一个唯一最小能量端点；这个选择规则提供了观测以外的信息，不能被写成从原始 input/solution 恢复历史权重。完整解族和反例见 ONE_PAIR_BC_IDENTIFIABILITY_ZH.md。

## 本轮两个具体求解对象

| 对象 | 固定条件 | 实际可检验结论 |
|---|---|---|
| 共享完整 softmax 场 | parent logits、表示、任务权重、固定 parent KL、μ>0 | 指定强凸目标的唯一场与残差界 |
| 已知有限 token 序列的输出头 | backbone/head、目标前缀、有限保护 hidden、margin、参数度量 | 投影 hidden 满列秩时的 F64 等式构造，再核对实际 F32 head 和完整 greedy rollout |

第一项已经在 Pythia-14M 与文章任务上执行。解析梯度实现使用 L-BFGS-B；免除的是 backbone 反向传播，不能写成完全不使用梯度。实测自动微分基线更快，负结果保留。

第二项用矩阵分解构造头部补丁，仍支付 hidden 观测、分解、写入和验证成本。此文件创建时新八 token 实验尚未执行，不预写成功结果。

## 与原文已有算法接续

原文已有 field-dimension Riccati solve，把 backward factorization 放在 field 维度，每步代数成本 O(r³+mr²)。这以 field/intervention arrays 已构造为前提；观测、方向导数、参考过程与参数更新成本仍需统计。小矩阵求解不能单独代表全部训练速度。

原文还要求可逆坐标变化同时运输度量与反馈。本轮最小 Frobenius head 补丁是在固定 hidden 坐标下定义；更换表示坐标后需相应运输参数度量。

NDU 的连接需要同一完整状态、时间和成本单位。静态最差 k 任务风险可作为明确终端成本；动态时间一致性需要另给条件风险或递归效用合同。去中心化 owner 需要完整归一化、全局权重和参数版本一致。HIA 承担明确数值合同的执行；其 F64 能力缺口和 Q32 原生资格应分别记录。

## 固定来源

- [FBSDE Framework](https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/source/sections/02_framework.tex)
- [Feedback Control](https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/source/sections/05_feedback_control.tex)
- [Observation and Geometry](https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/source/sections/05_observation_estimation.tex)
