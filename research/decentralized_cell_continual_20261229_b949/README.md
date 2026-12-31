# Hepta 去中心化 Cell 持续学习

当前进展见 [PROGRESS_20261230_ZH.md](PROGRESS_20261230_ZH.md)。本目录保存授权 agent/MCP 轨迹学习、直接权重编辑、Cell Circuit、useful work 和基础模型路线的源码、推导、原始实验与剩余条件。

已落地来源分块的统计与撤回、完整请求绑定的 Native capture/Replay、两份 selected 权重实际读入、双整数目标下降门，以及有限 belief、风险收益校准和并发编辑交叉项的有界验证。CI11已结束：1082 Rust通过、5失败；后继组件原7项Rust全部通过，同源CLI已核对，slow日志解析修复已通过12项控制。独立外部MCP初版实际CI继续，采用/第二请求及model-only控制修正仍待新组合执行。固定表示可以直接求解；自然文本与最新 HCSN 审计均未证明全面替代 BP 的质量优势。

## 当前入口

| 材料 | 内容 |
| --- | --- |
| [PROGRESS_20261230_ZH.md](PROGRESS_20261230_ZH.md) | 当前源码、实际运行、质量与剩余 blocker |
| [audit/latest_hcsn_b336_20261230/LATEST_RESEARCH_AUDIT_ZH.md](audit/latest_hcsn_b336_20261230/LATEST_RESEARCH_AUDIT_ZH.md) | 主线六目录、89 文件身份及真实训练方法 |
| [audit/latest_hcsn_50e_20261230/LATEST_DELTA_AUDIT_ZH.md](audit/latest_hcsn_50e_20261230/LATEST_DELTA_AUDIT_ZH.md) | 最新85文件增量与原始轨迹独立复核 |
| [theory/joint_edit_interference_20261230/THEORY_ZH.md](theory/joint_edit_interference_20261230/THEORY_ZH.md) | 交叉项、整数子集、共同成本与原 9 项控制 |
| [integration/finite_belief_runtime_v2_20261230](integration/finite_belief_runtime_v2_20261230) | 固定 28 例的 Runtime 原件 |
| [integration/quadratic_readonly_recovery_20261230](integration/quadratic_readonly_recovery_20261230) | 原 Colab 运输失败与 runtime 终态 |
| [CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md) | 固定目标、移动 prior、重复轨迹与电路条件 |
| [diagnostics/RESULTS_ZH.md](diagnostics/RESULTS_ZH.md) | 原四 seed 自然文本和不利对照 |
| [DECENTRALIZED_CELL_TRAINING_AUDIT_ZH.md](DECENTRALIZED_CELL_TRAINING_AUDIT_ZH.md) | 首阶段审计；“最新”按原时点理解 |
| [DECEMBER_WEIGHT_PROGRAMMING_UPDATE_ZH.md](DECEMBER_WEIGHT_PROGRAMMING_UPDATE_ZH.md) | 外部方法源码与适用条件；执行状态以当前进度页为准 |

## 发布身份

研究分支：[research/decentralized-cell-continual-20261229-b949](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/decentralized-cell-continual-20261229-b949)。CI11 固定源 `1526946ea08eeb388925e570ac286d2c4ae7acb2` 的[运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52884739967)已得到1082 Rust通过、5失败、2跳过及13 Python通过，fix/fmt因失败未执行。CI9 的 1070 Rust/12 Python 通过、CI10 的 695 Rust 通过和后续编译失败分别保留，不转贴给后继。

ParameterFlow 实数输入修复：[fix/hcsn-real-input-20261230-b949](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fix/hcsn-real-input-20261230-b949)，源码 [b0d0a40](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b0d0a40e65fd3ad8640fbdf51b5cc0b180e2e45b)。四处 guard、八行新增；六项控制和原 `just fmt` 实际通过，金融核及反向算法未变。

Chain 早期分区修复已沿指定通道推送 [04a8c60](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/04a8c60c89644175c3341a8e7015af863f75b568)。本轮 V2 实际 18 pass/3 native skip；V27已由原Mac Git/hooks发布为[264ee8849](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/264ee88493062598a507d50c68f8c590554a4cf8)，根独立回读一致；生产/完整native资格仍为HOLD。

组件原 [run 52898434824](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52898434824) 结论仍为failure，原7PASS与失败的日志解析分别保留；后验未重写原结果，fix/fmt未启动。完整原件和最小修复见 [component_qualification_42ca_r2](integration_20261230/component_qualification_42ca_r2)。ROG固定环境与双线程预检已成功；四seed科学尚未开始，监督器的异常清理窗口正在修复。

## 证据与范围

结果分别标明原始执行、独立回读或条件数学，保留失败及负对照。测试计数不等于独立自然任务数，事件身份不建立独立性。原生测试后按仓库规则 scoped fix/fmt，补丁另记身份，未声称收尾后重测。

首次清单为 Hepta 6,317 head、Chain 544 head，见 [audit/SCOPE.json](audit/SCOPE.json) 与原 CSV。关键学习与 useful-learning 路径进行了语义审查；b336六子树及50e新增85文件另有逐文件身份。清单不等于所有分支逐行全审。

用户日期为 America/New_York，日志保留 UTC。既有 Git 项目按 Library 存储例外随源码交付到 GitHub；定时续研、等待和实验时长不计作研究成果。
