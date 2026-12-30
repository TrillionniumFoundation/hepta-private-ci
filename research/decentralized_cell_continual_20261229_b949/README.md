# Hepta 去中心化 Cell 持续学习：交付索引

**2026-12-30 当前进展入口：[持续推进记录与原目标距离](PROGRESS_20261230_ZH.md)。** 该文件登记有限支持 1246 项实际检查、直接值界后继、当前原生源码和未知作业状态。下文保留 12 月 29 日首阶段交付与当时的执行范围。

本目录对应 2026-12-29 的双仓库研究任务：从授权 agent／MCP 轨迹进行在线学习，评估直接权重编辑、Cell Circuit、useful work 与长期 foundation model 路线。源码、数学条件、原始负结果、实际执行记录及剩余缺口分别保留。

**当前结论：**固定表示下的局部二次目标可以直接求解，并能按严格语义合并不同参与者的统计；完整持续学习系统仍需普通调用方、跨代目标、独立真实任务及表示学习接通。现有自然文本证据不支持全面替代 BP 的训练优势。

## 阅读入口

| 材料 | 内容 |
| --- | --- |
| [DECENTRALIZED_CELL_TRAINING_AUDIT_ZH.md](DECENTRALIZED_CELL_TRAINING_AUDIT_ZH.md) | 双仓库状态、架构、外部研究、改动、实验与未闭合项 |
| [MAIN_DELTA_62a978_ZH.md](MAIN_DELTA_62a978_ZH.md) | 最新 main 的 NDU、HCSN、WSP 增量；本轮原 95 项完整回归 |
| [PROVIDER_INTEGRATION_GAP_ZH.md](PROVIDER_INTEGRATION_GAP_ZH.md) | 普通入口调用链、现有窄终端学习流程与最小接通条件 |
| [CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md) | 移动 prior、重复数据、撤回、保留编辑可达性与电路条件 |
| [diagnostics/THEORY_ZH.md](diagnostics/THEORY_ZH.md) | 固定表示平方目标、经验碰撞与概率映射 |
| [diagnostics/RESULTS_ZH.md](diagnostics/RESULTS_ZH.md) | 四种子原始矩独立诊断和因果历史对照 |
| [validation/README.md](validation/README.md) | Rust 396 项实际测试、完整日志与整理前后源码身份 |
| [audit/hcsn_feedback_boundary/README_ZH.md](audit/hcsn_feedback_boundary/README_ZH.md) | 两个独立 Fraction 边界检查及固定上游源码 |
| [audit/wsp_original95_regression/README_ZH.md](audit/wsp_original95_regression/README_ZH.md) | 原 95 项控制在最新修复源上的独立重放 |
| [diagnostics/quadratic_lift_protocol/PROTOCOL_ZH.md](diagnostics/quadratic_lift_protocol/PROTOCOL_ZH.md) | 已定稿但未执行的单一二次读出诊断；原件与环境恢复条件 |

## 发布身份

Hepta 分支为 [research/decentralized-cell-continual-20261229-b949](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/research/decentralized-cell-continual-20261229-b949)，研究父版本为 dd0d046de9ec30a6dbf89d0e2887c33fd618ef69。以下四个阶段已实际推送并逐文件回读：

| 提交 | 内容 |
| --- | --- |
| [a24578f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a24578ffd8fb025fc6038276fb7156dab601469c) | 诊断实现、原始统计及实际输出 |
| [f72688c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f72688c5969d53f2234dddc1cc05c1ec37d6e4cb) | 双仓库审计、持续目标与电路理论、范围清单 |
| [4b69e67](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4b69e670969b55d77cdc793cd9a163088b118d27) | 原生来源统计窗口、6 项新增回归与 396 项实际测试记录 |
| [46b3a1e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/46b3a1ec57ff483e14ee595e246295e2142c13d3) | 最新主线增量、provider 接入复核、HCSN 边界与完整 95 项控制回归 |

第四阶段结束时已核对全部 63 个文件的 Git blob 身份和大小；本索引后续更新登记双仓库实际发布与下一项诊断的输入状态，精确提交可从上述分支查看。正常快进发布，没有改变 main 或部署状态。

Chain 修复已由仓库指定的 HeptaRuntime／Mac／ProfHepta 通道正常提交并推送：[04a8c60c89644175c3341a8e7015af863f75b568](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/04a8c60c89644175c3341a8e7015af863f75b568)，分支为 [fix/chain-evaluation-partition-isolation-20261229-b949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/fix/chain-evaluation-partition-isolation-20261229-b949)。远端 parent 为 660e56ddb933c9a30740599d86ea932d07dc6f5e，tree 为 3724ff98f54f89966d586f794252a881ccc7ab81，11 个 blob 全部与已测试组件一致。原 dev、staged、实际 pre-commit 和 pre-push 检查均通过，6 个 guard/hook 文件未变。发布核验见 [CHAIN_PUBLICATION.json](audit/CHAIN_PUBLICATION.json)；测试与原始反例见 [Chain README.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/04a8c60c89644175c3341a8e7015af863f75b568/qualification/trajectory-useful-learning/evaluation-partition-isolation-20261229/README.md)。这是组件发布，不是 main 合并或 PR #1120 的新 source qualification。

## 代码与执行

新增 [head_statistics_window.rs](../../codex-rs/hepta-neuron/src/head_statistics_window.rs) 与 [独立回归](../../codex-rs/hepta-neuron/src/head_statistics_window_tests.rs)。窗口支持来源分块、父 revision 检查、精确撤出、同次替换、样本去重及失败原子性；调用既有精确统计合并与真实 CellHead 求解。它有界重建相同 encoder／归一化／目标／prior／generation 下的统计，未提供跨代目标或完整模型遗忘。

Chain 修复校准／评估分区 task ID 与来源内容身份的实际交集检查。四个原始控制均记录了 producer 拒绝而 evaluator 接受；修复后均在模型推理前拒绝。该问题不涉及固定摘要被替换，也没有证明支付绕过。

| 本轮实际执行 | 结果与含义 |
| --- | --- |
| 原生 Cell crate | 396/396，7 个 binary，0 skipped；包含 6 项新增窗口检查 |
| Chain 相关 formal suite | 152 项通过，30.254 秒；原始失败记录保留 |
| 诊断代数／数据契约 | 8 项通过；恢复原始矩后实际运行 |
| 持续目标 Fraction 检查 | 6 组通过；代码及条件在理论正文 |
| HCSN 独立边界检查 | 2 组通过；未重跑上游 1,859 项 |
| WSP 原 95 项完整回归 | 95/95 matched，约 0.112 秒；实际市场行数为 0 |

Rust 测试之后按仓库要求进行了 scoped fix 与 fmt。实现及导出字节与受测版本一致；测试文件的注释／布局及等价 clone 清理另存前后身份，没有声称整理后又重跑测试。Bazel、整个 Rust workspace、完整 hosted integration 及生产部署不在本轮通过项内。

最新主线自身的 NDU 123 项测试、72 次 native 调用、HCSN 1,859 项检查，以及原自然文本和 Looped WSP 结果，明确标作上游证据，没有重复计成本轮新实验。

## 范围与剩余目标

第一阶段完整远端 head 清单冻结在 2026-12-29 20:37 EST：Hepta 6,317 个、Chain 544 个，见 [audit/SCOPE.json](audit/SCOPE.json) 及两个 CSV。关键学习、轨迹、Cell、Circuit、owner 和 useful-learning 路径进行了语义审查；没有把数千个分支逐行审计完毕。

最新主线复核冻结在同日 20:58:25 America/New_York 的 62a978739b5d64685309c4c3f2dfed6d117d64a9。相对第一阶段 main 的完整 806 路径差异见 [audit/MAIN_DELTA_62a978.json](audit/MAIN_DELTA_62a978.json)。此次增量没有 hepta-neuron／hepta-agentd 源码改动。

普通入口 provider、g→g+1→g+2 持续目标与撤回、独立用户新任务收益、表示／路由学习、全成本评估及规模增长下的组合泛化，仍需实际实现与实验。新窗口和校验修复不等于整个研究目标完成。

额外二次读出诊断固定为原四 seed、原 51,200 次曝光、32 维同一 hidden 的 560 维二次 lift、单一 λ=10⁻⁶、validation-only。12 月 29 日封存时因缺少原件而未执行；12 月 30 日已恢复准入并按固定请求键提交一次，最后可见状态为 **RECONCILIATION_REQUIRED / outcome unknown**。当前没有可用终态、artifact 或新成绩，未重投替代作业。原始输入身份、停止条件与最新状态见 [持续推进记录](PROGRESS_20261230_ZH.md)。

日志中的 UTC 身份按原执行保留；面向用户的日期使用 America/New_York。现有 Git 项目是 Library 默认保存规则的例外，完整材料随源码进入 GitHub。本轮没有创建定时续研任务，没有用长后台训练代替研究，也没有声称已经完成 20 小时连续工作。
