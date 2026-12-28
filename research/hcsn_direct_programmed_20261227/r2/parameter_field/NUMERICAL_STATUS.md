# PFT 参数场编辑器数值状态

## v1 的信任域声明已撤回

独立审计发现，已发布 `graph_edit.py`（SHA-256 `0b314e259d08d7b6a659e2e625e890c7c22869fafd589f578697761abfc90585`）在其 API 接受的输入范围内存在三个数值缺口。普通尺度的 27 组 KKT 对照、162 个 owner 排列及实际 provider 价格联动仍是有效的有限测试；这些测试不足以支持完整输入域上的信任半径和可达性保证。

| 问题 | 实际反例 | 对声明的影响 |
| --- | --- | --- |
| 先检查增量，再物化权重 | 接受半径 `1.2e-8`，返回数组的实际改变量范数为 `1.666000468656264e-8` | 已返回权重可能超出信任半径 |
| 二次型下溢 | `metric=1e-300`、目标 `1e-20`、半径 `1e-180`；报告范数为 0，真实范数约为半径的 `1e10` 倍 | 浮点零值不能用作半径通过依据 |
| 绝对秩阈值 | `1e-8 × theta = 1e-8` 被拒绝，等价的 `theta=1` 被接受 | 数值秩判断不能解释为数学不可达证明 |

完整输入、原 solver 响应、真实返回数组及独立 Fraction 二次型保存在 [independent_review_v1/qualification_v1/REVIEW.json](independent_review_v1/qualification_v1/REVIEW.json)。[独立审阅](independent_review_v1/REVIEW_ZH.md)和[复现程序](independent_review_v1/review_graph.py)一起保留。v1 源码和原资格证据保持原字节，便于复核缺陷。

新版必须对即将发布的实际数组进行精确半径检查，区分数值 profile 拒绝与约束不兼容，并重跑这三个反例、原正常尺度用例及 provider 采用／回滚链。新版完成前，不应把 v1 的 `accepted` 当作已保证整个 API 输入域的信任半径。
