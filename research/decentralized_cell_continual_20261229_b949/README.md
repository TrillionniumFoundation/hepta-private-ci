# Hepta 去中心化 Cell 持续学习

当前入口为 [PROGRESS_20261231_ZH.md](PROGRESS_20261231_ZH.md)。本目录保存授权 agent/MCP 轨迹学习、
直接权重编辑、Cell Circuit、useful work 与基础模型路线的源码、推导、原始执行和剩余条件。

最新实际EWMA F32字段已通过固定332条训练约束，预算4内；原数值LP点的精确不可行残差保留。
bundle journal13项实际通过，最小生产接线已合入6e5fed6。外部Agentd27项原生PASS的原工作流解析失败保留，
parser修复后的独立fix/fmt收尾已启动。受控漂移参考已检查55,550个路径前缀；新原生16项仍需独立终态。

## 当前材料

| 材料 | 内容 |
| --- | --- |
| [PROGRESS_20261231_ZH.md](PROGRESS_20261231_ZH.md) | 当前源码、实际结果、主线增量和剩余blocker |
| [鲁棒EWMA实际结果](diagnostics/ewma_quantization_robust_20261231_v1/run1) | 一次LP、实际F32字段、332条原门与原始18文件 |
| [鲁棒字段根复核](diagnostics/ewma_quantization_robust_20261231_v1/run1/root_review/ROBUST_ROOT_REVIEW_ZH.md) | 实际字段、量化/读数误差、精确重建及数值LP局限 |
| [最新主线指定审阅](audit/latest_main_63013_20261231) | 365变化文件身份、指定数值重构和范围 |
| [任务条件独审](audits/main630_task_conditioning_20261231/AUDIT_ZH.md) | 强保护下界、条件数、belief与不同约束合同 |
| [后端扰动界](theory/backend_perturbation_20261230) | 两层归一化、ridge残差、simplex误差和11项实际控制 |
| [后端与主线根复核](audit/backend_and_main630_review_20261231/ROOT_REVIEW_ZH.md) | 原始33文件、实际日志和隐藏差异的有理上界 |
| [原生结果复核](audit/actual_results_followup_20261231/ROOT_REVIEW_ZH.md) | 原101件、journal13/Agentd27原日志、332初次失败 |
| [受控漂移实现](theory/controlled_drift_ledger_20261231/IMPLEMENTATION_AND_PROOF_ZH.md) | 非采样行更新、有限整数证明和实际参考结果 |
| [并发编辑稳定界](theory/stable_joint_circuit_edit_20261230) | 完整交叉项与事件排序算法 |
| [整体目标与Circuit理论](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md) | 共同目标、移动prior、重复轨迹和回路条件 |
| [自然文本原始对照](diagnostics/RESULTS_ZH.md) | 原四seed结果，含不利基线 |
| [权重编程方法审阅](DECEMBER_WEIGHT_PROGRAMMING_UPDATE_ZH.md) | 方法来源与适用条件 |

## 身份与范围

研究分支：[research/decentralized-cell-continual-20261229-b949](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/decentralized-cell-continual-20261229-b949)。
最新固定主线审计为63013c4，相对cfd765补齐Git compare截断后共365变化文件，全部原字节已核对；
语义审查逐项标明范围。历史文档的“当前/最新”按其原时点理解。

结果分别标明原始执行、独立回读、条件数学和未执行源码。失败与负对照保持原样。
测试数不等于自然任务数；局部直接求解和单算子速度不能推出完整训练优势。
原生测试后按仓库规则scoped fix/fmt，后处理身份单独记录，不声称格式后重测。

Git项目按Library存储例外随源码交付GitHub。UTC用于文件和日志，用户日期按America/New_York。

