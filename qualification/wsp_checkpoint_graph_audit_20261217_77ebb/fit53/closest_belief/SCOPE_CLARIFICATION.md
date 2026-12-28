# 固定正余量 QP 的范围

此结果是在冻结 5290 个 signed-hidden 行上，约束 `A b >= 4m` 的特定凸 QP 的近最优可行解。提交动作的必要符号条件是 `A b > 0`；`4m` 是为了确保指定 score margin 而额外采用的更强充分阈值。约 2.968e-12 的精确 primal-dual gap 上界只对应此固定 QP，不能推广为整个安全策略族的全局最小 Belief 编辑或 NDU 全局最优。

向量的二进制浮点坐标及 frozen hidden 作为精确有理系数检查；实际浮点 dot、sigmoid/tanh 和 argmax 仍须后续原 Actor 逐状态复核。本步骤没有 Actor 调用，没有 Brier 改善或完整策略可行的结论。
