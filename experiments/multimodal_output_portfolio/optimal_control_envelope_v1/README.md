# 全局 NDU 最优控制包络

完整证明与独立复核见 PROOF_ZH.md、PEER_V1.original.json、PEER_V2.original.json。有限参考的首次原始执行已完成：17个预声明case、326项检查、6764个逻辑计数操作全部通过，0模型调用，原job rog/1a2c0186797-49c7-1161c退出0且双流完整。

## 实际覆盖

三个公共决策节点、每点两个动作、共享child的八个确定性策略，三个预先固定theta。条件律P、增长因子E和终端g同时依赖同一参数。Fraction/Dual策略枚举与独立显式Bellman方向递推逐点相等。另有九个归一化LSE检查，比较值域、传播误差B及确定性greedy真实策略价值；该部分使用固定1e-10绝对浮点容差。

在theta=0，根最优值精确为-612/263，普通梯度为-34974/69169。tau=1/2时近似greedy为[1,0,1]，与精确策略[1,1,1]不同，仍满足声明的损失界。近活动策略例中的真实一步增量为-1/16；保留epsilon后的下界为-3/16，去掉epsilon会给出错误的正改进。

## 文件

- REFERENCE.py、fraction_meter.py、SOURCE_FREEZE.json：被执行的精确源码与执行前冻结。其UNRUN文字保留冻结时状态，实际状态见本文件和原始证据。
- REFERENCE_DESIGN_ZH.md、RESOURCE_ZH.md：原模型、固定案例、工作口径及验收上限。
- ACTUAL.json：原身份、完整输出、双流及源身份，外层紧凑JSON，内嵌原文不变。
- RESULT.original.json：44199B原始参考输出，SHA256 fc13dc1ddfef60eea415c6437d7c8d5e4be395042dd5a8a2d39ff149e7c85c08。
- SOURCE_ENVELOPE.json：完整作者冻结包，含原AST记录；ROOT_REVIEW.json：Root结论及范围。

这是声明充分公共Markov状态、给定完整law、固定有限图的控制参考。合成clock factor不是生产P0，float检查不是区间证明，未进行真实四模态生成或全局非凸模型训练。查看结果不需要重跑已消费入口。
