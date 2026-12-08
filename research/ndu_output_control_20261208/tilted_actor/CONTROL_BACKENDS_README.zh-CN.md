# 新控制后端：证明、完整参考结果与实现边界

本组新增四个独立阶段。所有数学参考均是已声明有限 law 的精确枚举或解析计算，完整结果随源代码保留；它们没有神经模型、随机采样或 optimizer 调用。实现候选的通过范围分别列明，不能合并成原生训练资格。

| 阶段 | 已完成 | 尚不能据此声称 |
|---|---|---|
| 一般 beta | `i=1-beta` 的递归 Bernoulli factory、期望与二阶成本界；时间确定 floor 的归一化；小步 HJB 的形式一致性 | 任意动作相关偏好的同一 factory、现有固定步长 Hepta kernel 的连续极限 |
| 全局 root success | 同根 X/D 可相关时，接受 Bernoulli(X) 后 `-D/X` 估计 log-H 梯度；cap 的明确多项式目标；原 H 梯度所需独立几何乘子 | 平均逐目标 CE 等于全局 CE、正流递归 NDU 自动保持 proper 分布学习、非凸神经训练全局收敛 |
| Bernoulli tilted engine | `i=beta=1/2`、固定 STOP 的 callback 控制流；六项针对性轨迹测试由 root 与独立审员分别实际执行通过 | 隐含环境 posterior、真实 native 条件 oracle、actor score 或原生计算成本已资格通过 |
| 固定日程 D4 接口 | 完整源码审查、独立审查与两项执行前修复；复用已资格的 D4 数据/梯度源码，明确 all-root 成本与 None/zero 语义 | 新 root-success native 实验已运行、该接口包含动态 actor、原 H 梯度或正流递归控制 |

一般 beta 参考在同一个两步模型上，检查 beta=0.9 与 1 的 K/primitive 共 12 项 PGF 行，以及必要的标量反例；root 实际独立重跑与原结果逐字一致。不能把这解释为一般连续时间定理的数值验证。

root-success 精确参考仅有一个两点 law、五个 cap outcome。它专门检查 X 与 D、成本相关时的接受除法和 renewal：正确 log-H 梯度为 2/3，漏掉除法会得到 1；正确全根期望成本为 202/3，错误地将成功条件成本乘尝试次数会得到 136/3。N=K=2 时的 cap log-H 梯度为 5/8，独立几何乘子得到的 H 多项式梯度为 25/32。独立运行完整结果 SHA256 为 `2822101d132d0b6671aad59b88ad94164165c775232b613cc2ec3dc69b5cabcf`。

原始 D4 接口两项修改分别是：接受前独立重算四个 canonical X 的均值，以及用固定 stride 12 隔离不同 estimate 的 counter。旧稿、diff、说明均在 `root_success/preexecution_review/issue-001-mean-and-counter/`，没有修改已封存 qualification 或三臂训练实验。

动态 last-layer actor 的原生 pair 与接受采样接口正在另行静审及准备资格协议，不在本次“已执行”范围。后续结果需绑定自己的源代码、数据 law、数值环境、资源预算及原始执行账本。
