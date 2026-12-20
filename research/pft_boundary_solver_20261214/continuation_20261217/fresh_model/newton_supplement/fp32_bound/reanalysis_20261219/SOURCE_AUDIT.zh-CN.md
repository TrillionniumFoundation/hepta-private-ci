# Hepta 与 Chain 训练接口：固定提交来源审计

本页审阅训练相关代码、研究结果范围及产品状态声明。引用固定提交，使后续分支移动不会改变本页所依据的内容。本轮重新核对的主线仍为下列提交；本页不把源码存在、文档关闭或历史测试数当作当前系统的完整运行验收。

| 仓库或研究线 | 固定提交 |
|---|---|
| hepta-private-ci main | [47601b765ac1f6831bb0403a64cb42200729850b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/47601b765ac1f6831bb0403a64cb42200729850b) |
| Trillionnium-Chain main | [59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88) |
| 本次 FP32 诊断源的研究提交 | [8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d) |
| 本轮另行观察到的研究分支头部 | [a7b214f7d9ff2ee884c498b22f12f3d3704182e0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a7b214f7d9ff2ee884c498b22f12f3d3704182e0) |

研究分支已经继续推进；本 FP32 投影仍严格绑定上述既有诊断源。新增研究变更的结论需要引用其自己的执行证据。

## 已有实现及其边界

| 组件 | 已存在的实现或状态 | 尚需独立建立的结论 | 固定来源 |
|---|---|---|---|
| 冻结仿射输出头编辑 | twice-reorthogonalized row QR；数值秩及残差检查；特征维上限 256、输出上限 16、约束行上限 512 | 实际特征来源与解码器绑定、下游质量、全模型学习 | [codex-rs/hepta-neuron/src/weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47601b765ac1f6831bb0403a64cb42200729850b/codex-rs/hepta-neuron/src/weight_edit.rs) |
| PFT 候选交接 | 约束绑定、参数覆盖声明、预算、谱系及保留证据的检查 | admitted host 对线性 primal / metric-dual 及部署后非线性前向的独立验证；候选选择和激活资格 | [codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47601b765ac1f6831bb0403a64cb42200729850b/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) |
| 参数分片 | f32/f64 编码、每片至多 64 MiB、完整字节覆盖及读回检查 | 模型特定张量语义、未来可获取性、求解器数学结论 | [codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47601b765ac1f6831bb0403a64cb42200729850b/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) |
| NDU / FBSDE | 确定性策略绑定求值、偏好求解、协方差/反向回归数值支持及请求级只读调用链；随机/FBSDE 仍是单独资格化的候选设计和数值基础 | 生产调用与 writer 选用、独立语义/收敛接受、随机系数 profile 和 FBSDE 资格化 | [docs/modules/utility.ndu/STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47601b765ac1f6831bb0403a64cb42200729850b/docs/modules/utility.ndu/STATUS.md) |
| 算法文档闭合 | 文档状态为 closed；能力声明继续由单独证据治理 | 源码实现、实际激活、因果有效性、发布资格 | [docs/learning/ALGORITHM_STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47601b765ac1f6831bb0403a64cb42200729850b/docs/learning/ALGORITHM_STATUS.md) |
| Cell CE 研究参照 | 固定隐藏状态上的逻辑分片，CE / 梯度 / HVP 聚合参照；局部求和经全局样本数归一化后加一次正则项 | 真实网络多节点训练、故障与重试语义、完整通信和计算成本、独立最终质量 | [cell_ce_reference/README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d/research/pft_boundary_solver_20261214/continuation_20261217/decentralization/cell_ce_reference/README.zh-CN.md)；[cell_ce_reference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d/research/pft_boundary_solver_20261214/continuation_20261217/decentralization/cell_ce_reference/cell_ce_reference.py) |

## Chain 的实际训练业务范围

固定主线的训练业务读回是有界、只读的组合，使用原 completion reader 和原 Node paid-Task V3 导出，保持 `DENY_ALL / HOLD_NO_GO`。要求 HEPLCP02 预冻结评估 profile；声明来源一致不会建立执行来源认证。独立消费者原始收据仍缺失。文档明确把来源执行、独立性、物理安装、完整成本、settlement、FinalUse 和生产资格标志保持为 false。来源：[docs/development/CELL_LEARNING_BUSINESS_READBACK_V1.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/docs/development/CELL_LEARNING_BUSINESS_READBACK_V1.md)。

同一文档保留了历史真实模型实验的限制：评估曾暴露，所选候选在下一任务中的回答错误；后续 reader 测试不能替代新的独立训练与任务效果证据。

## 当前闭合与后续差距

本次公开投影闭合九组已有 FP32 安装产物的固定缓存目标误差诊断；原 Newton 最终留出结果保持未知，详见 [NEWTON_STATUS.zh-CN.md](NEWTON_STATUS.zh-CN.md)。这项数值工作没有新增全模型训练、实际分布式执行或 Chain 生产写入。

下一阶段需要分别建立：边界/场空间求解与原目标之间可检查的关系；部署后实际前向及独立留出效果；真实多参与者执行、通信、失败恢复与完整成本。主线已有的候选交接、分片和读回接口可承载证据，但它们的结构检查不能代替上述实验结论。
