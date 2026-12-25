# 两仓进度与证据范围

2026-12-24。以下主线与独立研究分支分开核对。主线快照由 [audit_trees.py](audit_trees.py) 递归枚举路径。对 15 种指定后缀的常规文件按 Git 对象逐份核对原始字节，再查找学习、路由、接收和效用标识。完整目录数、源码大小、后缀、关键词命中、树标识和范围摘要在 [inventory.json](inventory.json)。重点路径另做源码、结果对照及本目录实验。

| 主线固定提交 | 跟踪路径 | 已核对及扫描的常规文件 | 已扫描字节 | Rust / Python |
| --- | ---: | ---: | ---: | ---: |
| [hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026) | 18,326 | 11,246 | 126,441,527 | 6,970 / 1,748 |
| [Trillionnium-Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) | 41,872 | 5,123 | 75,525,027 | 1,829 / 1,830 |
| 合计 | 60,198 | 16,369 | 201,966,554 | 8,799 / 3,578 |

范围包括 .rs、.py、.toml、.yaml、.yml、.hepta、.hia、.md、.sh、.ts、.tsx、.c、.h、.cpp、.lean。二进制、压缩包、日志及 JSON 默认只枚举路径，指定的实验、配置及证据另行检查。Chain 的 evidence 下有 36,222 条路径。字符串出现不代表路径可达或已启用。没有人工逐行审查每个文件，也没有遍历运行所有分支。复查时两仓分别列到 5,902、240 个远端分支，包含本次研究分支。项目仍有并行变更，以下提交固定观察范围。主线最近一批提交主要清理历史证据中的敏感信息，实验分支已带入以上两个主线快照。

## Hepta 主线的实际接口

| 工作环节 | 现有代码和责任边界 | 对本系统的意义 |
| --- | --- | --- |
| 外部会话 | [ExternalSessionObservationOwner](../../codex-rs/app-server/src/external_agent_migration/session_observation.rs) 由宿主安装，每次导入核对当前许可，普通运行时可缺席 | 会话可见、允许训练、允许共享统计量必须分开 |
| 轨迹 | [H7 存储](../../codex-rs/hepta-memory/src/h7_trajectory_store.rs) 有事件与限定写入边界 | 可以对齐结构事件。记录本身不发放策略、知识图谱或训练权限 |
| 神经元 | [执行说明](../../codex-rs/hepta-neuron/EXECUTION.md)、[Sparse](../../codex-rs/hepta-neuron/src/sparse.rs) 包含本地状态、资格迹、定点运算和恢复 | 需要校准。此次真正调用了状态更新，未装入真实守护进程 |
| 读出与编辑 | [共享编码](../../codex-rs/hepta-neuron/src/shared_encoder.rs)、[读出](../../codex-rs/hepta-neuron/src/cell_head.rs)、[统计契约](../../codex-rs/hepta-neuron/src/head_learning_contract.rs)、[仿射编辑](../../codex-rs/hepta-neuron/src/weight_edit.rs) | 有相同语义下的可合并数值接口。固定方向的残差和约束不能推出任务收益 |
| 路由与执行 | [CellCircuitRoutePolicyV1](../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs) 处理版本与子头选择。[Circuit V2](../../codex-rs/hepta-automation/src/circuit_v2.rs) 处理计划、恢复和外部效果。[Worker 桥](../../codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md) 限定分配后的执行 | 必须区分选择、持久记录、动作执行和外部确认。多头同代合批可免去重复编码 |
| 采纳和撤回 | [不可变参数所有者](../../codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs)、[录入 V3](../../codex-rs/hepta-learning-artifacts/src/admission_v3.rs)、[数据集撤回](../../codex-rs/hepta-learning-artifacts/src/dataset_revocation.rs) | 可按预期父版本发布或回退。使用前核对最新撤回位置。受影响后代需重建，磁盘与外部副本另算 |

## 近期独立开发线

下列是源代码、提交和原作者记录的核对。除本目录明确列出的复验外，没有把这些分支的通过项移植到本分支的测试计数。

- [先前的轨迹学习研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ad642686249cbee49a773fece20fd96e58cd25e/experiments/trace_useful_learning_v2/SYSTEM_AUDIT_AND_RESEARCH_20261221_ZH.md)已有来源行、决策回放、跨代离线迁移和受约束的读出候选。此次增加跨模型公开轨迹、原生分支执行、统计量撤回及两个仓库对同一面板的复算。两次工作没有共享独立盲测资格。
- [#8781 的平台记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd610d1850443ba2823a09a347143cd705bcbbe0/research/cell_system_audit_20261223/platform_snapshot_v20/README.md)保留原 V4 作业退出 1 以及平台未全部完成的事实。工程收档不能改变科学失败。[#8788](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8788)涉及时间状态和稀疏恢复，[#8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)涉及 Agentd 消费，[#8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)把信用与完整父版本关联并依赖前一开发线。[#8791](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8791)是独立 HIA 集成工作。均没有作为这份主线的生产能力。
- [七个 HIA 角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/de0f614fc43a3ae82d21c7c686ce71c3a8b3e1ae/research/seven_cell_20261224/live_roles.json)在顺序研究模拟器中已做到反馈回放、冷读、纠正与空效应对照。[传输故障记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/de0f614fc43a3ae82d21c7c686ce71c3a8b3e1ae/research/seven_cell_20261224/bridge_faults.json)有 3 个保留返回但未确认、6 个未决。端口保留输出不等于 Rust 所有者确认，角色预设也不能作为自发组织的证据。
- [多模态 HCSN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8592ce43f7c26cd1a6dc9b75a8708f88de401173/tools/hcsn/hx_strip_20261224/FUSION.md)在 16 位新演员上的配对实验显示画面有贡献，真实配对的同参数 Transformer 仍高 2.22 个百分点。另一个演员面板需要遵循其[冻结方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8592ce43f7c26cd1a6dc9b75a8708f88de401173/tools/hcsn/hx_strip_20261224/HOLDOUT.md)。[联合反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1258cf9d97be12601be24945cb8a9c28832b1df/experiments/multimodal_output_portfolio/joint_feedback_20261224/ATTRIBUTION.md)分离特征、覆盖与风险项，重复划分有依赖。
- [NDU 主线证明范围](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8ff72549f6972c29fa4466e1b77be918ad353b83)是条件规划。[V11 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ccf4e8537baa3dd09277bcf1f75c8628eda28fde/research/ndu_completion_20261219/OUTPUT_PORTFOLIO_PROGRESS_V11_ZH.md)记录 24 个混合 96 维字值校验、20 项数值边界、115 项组件资格，真实模型端点收益在该快照尚未执行，旧 TRACE 缺失。[#8790](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8790)的 466 状态约束在特定 49 维固定读出上只容许零编辑。[#8794](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8794)处理路径质量，不能从路径完整性推出外部收益。

## Chain 主线和研究接口

[主线配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json)仍将运行时实现、工作资格、生产共识、公开测试网、发布标为 false。[同一业务操作读回](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/CELL_LEARNING_BUSINESS_READBACK_V1.md)保留 DENY_ALL 和 HOLD_NO_GO。任务服务费、模型的贡献奖金、区块共识三者要独立判断。履行合格服务且模型没有改善，仍可能有服务费，没有据此增发学习奖励的依据。

- [#1107](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1107)的固定版本 f1c354e8 包含 HRV1、V2 门、暴露历史和持久所有者。本次 Chain 分支在这条线上叠加主线历史证据撤回。[#1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103)、[#1098](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1098)与 [#1089](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1089) 属于另一条统计或持久化开发线。不能假定多个 PR 自动具备联调效果。
- [原生 Cell](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b14c7bec6f36fa0cbbd248134f8f9319bfc27d2d/trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)的固定 257 维、三类及批量上限 64 与本实验动作接口不同。[交接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b14c7bec6f36fa0cbbd248134f8f9319bfc27d2d/trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)核对版本、快照和权限。这次通过的是离线面板及数值复算，未装载真实交接结果。
- [原生 HIA 独立分支宿主记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3c6d6da586a1bad0d72612fc9495b2b8ea934548/hia/qualification/service-budget-fixed-parent-v5-readback-20261224-dot/observation.json)的 5 个 Linux 观测均未取得指定宿主资格。4 秒、16 请求目标尚不能由另一台机器的微基准代替。
- [本次面板复算与统计推导](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b14c7bec6f36fa0cbbd248134f8f9319bfc27d2d/qualification/trajectory-useful-learning/CELL_PANEL.md)把固定来源集合的并集移出逐组循环。16,384 个训练来源、1,024 个挑战组的中位准入时间从 1,777.114 降到 187.645 毫秒。16 个训练来源时没有加速。这个 9.47 倍只对应准入函数。
- [选中子集重算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b14c7bec6f36fa0cbbd248134f8f9319bfc27d2d/formal/pon-nakamoto-v1/ADOPTED_ATTRIBUTION.md)核对实际声明的子集和候选，按子集重新算有符号贡献。一个反例的两项为 15/16 和 −1/16，直接把负数截零会从净增 875,000 虚增至 937,500。新程序以上限和来源组配额约束诊断分。外部受益人和真实采纳仍不由该程序认证。

## 检查覆盖

Hepta 研究目录以四个独立 Rust 入口和 Python 测试运行，详见[复现说明](REPRODUCE.md)。没有改默认运行时或整个 codex-rs 工作区。两仓主线 Actions 的本次读回仍有排队或等待项。对本次研究分支查询 push 工作流未取得通过记录。

Chain 所选子集、归因、服务结算和预算共 94/94，新增面板及情景 21/21，来源与项目边界 59/59。另在固定历史材料上验证 202 项 useful_cell。两个 checkpoint 包的严格 Clippy 和工作区格式通过。Rust checkpoint 通过 61/77，余 16 项涉及套接字、服务退出或未出现端点。轨迹 Python 目录通过 73/111，含前述 21 项，余 38 项原生进程绑定 Unix 套接字时返回 EPERM。独立接收包还缺离线 serde 1.0.230。没有全工作区绿灯或发布结论。

对 [Chain 交付树](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/b14c7bec6f36fa0cbbd248134f8f9319bfc27d2d)另做新克隆，树标识为 282b50a21e731c5b407a584d8f42d96adfd97c76。按仓内规则检查 1,259 个 Markdown 文件、9,326 个相对链接。改动的三份文档 37/37 通过，另有 558 个原有失效目标，全部位于 shared_history_v1_20261221/package/source/ 归档副本，对照 f1c354e8 均已缺失。未改写历史包。
