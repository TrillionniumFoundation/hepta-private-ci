# Hepta 去中心化 Cell 持续学习

当前入口为 [PROGRESS_20261231_ZH.md](PROGRESS_20261231_ZH.md)。本目录持续保存授权 agent/MCP 轨迹学习、
直接权重编辑、Cell Circuit、useful work 与基础模型路线的源码、推导、原始执行和剩余条件。

本轮已独立核对外部Agentd的27项原生PASS、bundle日志的13项PASS与格式收尾，
并完成受控漂移整数模块和55,550路径前缀的实际参考控制。
Agentd原工作流最后的单数日志解析错误及未启动的fix/fmt保持原状态。
固定表示的强/弱保留实验均保留失败：HCSN预算受精确下界排除，EWMA的F32 margin仍需鲁棒求解。

## 当前材料

| 材料 | 内容 |
| --- | --- |
| [PROGRESS_20261231_ZH.md](PROGRESS_20261231_ZH.md) | 当前源码、实际结果、主线增量和剩余blocker |
| [本轮独立结果复核](audit/actual_results_followup_20261231/ROOT_REVIEW_ZH.md) | 101原件、13/27测试原日志、332约束精确重构 |
| [上一轮独立结果复核](audit/actual_results_root_review_20261231/ROOT_SAVED_RESULTS_REVIEW_ZH.md) | 100原件、354约束、PFT修复及原journal失败 |
| [受控漂移整数实现](theory/controlled_drift_ledger_20261231/IMPLEMENTATION_AND_PROOF_ZH.md) | 非采样行更新、有限整数证明、实际参考结果与待做原生资格 |
| [正确预测保留实验](diagnostics/task_training_correct_only_20261231_v1/run1/RESULTS_ZH.md) | 两次固定LP、精确预算下界、F32拒绝 |
| [并发编辑稳定界](theory/stable_joint_circuit_edit_20261230) | 完整交叉项与事件排序算法 |
| [整体目标与Circuit理论](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md) | 共同目标、移动prior、重复轨迹和电路条件 |
| [自然文本原始对照](diagnostics/RESULTS_ZH.md) | 原四seed结果，含不利基线 |
| [外部权重编程研究](DECEMBER_WEIGHT_PROGRAMMING_UPDATE_ZH.md) | 方法来源与适用条件，执行状态见当前进度页 |

## 身份与范围

研究分支：[research/decentralized-cell-continual-20261229-b949](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/decentralized-cell-continual-20261229-b949)。
最新固定主线审计为63013c4，相对cfd765补齐Git compare截断后共365变化文件，全量原字节已核对；
语义审查逐项标明范围。首次全仓清单与以前进度保留，历史文档的“当前/最新”按其原时点理解。

结果分别标明原始执行、独立回读、条件数学和未执行源码。失败与负对照保持原样。
测试数不等于自然任务数；局部直接求解和单算子速度不能推出完整训练优势。
原生测试后按仓库规则 scoped fix/fmt，后处理身份单独记录，不声称格式后重测。

Git项目按Library存储例外随源码交付GitHub。UTC用于文件和日志，用户日期按America/New_York。

