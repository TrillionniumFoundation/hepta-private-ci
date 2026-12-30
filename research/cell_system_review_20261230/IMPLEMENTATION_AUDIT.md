# Cell 实现审计：七族接线、状态继承与 population 学习入口

日期：2026-12-30（America/New_York）。源码基线：`adb081b28a1daa46552f022510e37db7a520270b`。
本文件保留初次审计和 population 阶段的实际状态。后续泛型 Worker、ObjectiveStart 材料与 head 数值依赖已在同目录的 integration 材料中继续推进；原 workspace 验证及最新开放项以 [README.md](README.md) 为入口。下文历史“尚未”不覆盖这些随后取得的增量。
本文件是全仓审计中的实现分报告，深入追踪 `hepta-types`、`hepta-neuron`、`hepta-runtime`、`hepta-learning-ledger`、`hepta-infer-core` 的 Cell 合同与调用链，并向 Agentd 和 infer-worker-host 查找实际消费者。下文 crate 短路径以 `codex-rs/` 为根。文件清单、关键路径阅读和局部测试不等于全仓逐行验证。外部学科研究与云端实验由本目录其他报告负责。

## 1. 当前判断与本轮实质修改

**现有骨架适合继续构建灵活的有状态 Cell 系统；当前源码尚不构成完整 RSI，也没有证明对现存 Agent 范式的全面优势。** 已有 typed/mixed kernel、持久 owner、角色绑定、有界更新提案、精确 Temporal V2 genesis、父冻结、冷恢复和独立学习证据合同。关键缺口是普通任务宿主消费、真实训练器、采用与后继请求消费，以及多代净收益证据。

本轮关闭一个真实的接口可达性缺口：`CellPopulationRunV1` 私有持有 journal，自身不实现 `CellStateOwnerV1<K>`，也没有学习提案入口。外部调用者即使拥有已经运行的 population，仍无法用其原 owner 调用已有 `propose_cell_update<K>`。新增 `propose_update` 只委托到已有合同，不复制状态、不暴露 journal、不新建学习器或采用器。证据：`codex-rs/hepta-neuron/src/cell_population.rs:45,229`；`codex-rs/hepta-neuron/src/cell_update.rs:70`。

## 2. 七族、十一角色与实际数值内核

七族的权威枚举和允许绑定分别在 `hepta-neuron/src/cell_role.rs:27,50`；十一角色枚举在 `hepta-types/src/cell_role.rs:26`。下表缩写用于研究表达，源码使用英文枚举。

|族|源码 family|专属角色|真实基础|尚不能据此宣称|
|---|---|---|---|---|
|PERC|Perception|Representation|有界多模态 projector、共享 encoder/feature、role binding|投影或角色名已经证明语义理解|
|MEM|Memory|MemoryRead|Temporal checkpoint、MemoryCellModel artifact/readout、来源绑定|衰减神经状态自动等于可撤回的精确事实库|
|PRED|Prediction|Predictor|Temporal V1/V2、prediction/calibration 与持久状态转换|Temporal 迹已经是训练完备的世界模型|
|CTRL|Control|Value、Decision、Planner、Router|合法候选、预算、成本、决策/提交边界|角色枚举本身提供规划和路由智能|
|VERIFY|Verification|Evaluator|角色 metric profile、当前证据检查、独立 evidence owner|候选通过结构检查就有未来任务收益|
|ACT|Action|ActionProposal|受约束 decision receipt、推理准入、精确重放|动作建议已经在外部世界执行|
|LEARN|Learning|Plasticity|时间信用、读出统计、受限权重编辑、泛型 update proposal|提案合同等于完整训练、采用或 RSI|

每族还可绑定 Communication。因此是 **7 families、11 roles、17 个合法 family-role 组合**，不是十七套算法，也不是额外第八通信族。`CellRoleKernelV1<K>` 包装原 kernel；`bind_role` 核对 generation、scope、bundle、state schema、metric profile 和 evidence owner，见 `hepta-neuron/src/cell_role.rs:106,128`。

实际基础 `CellKernelV1` 是 Sparse、TemporalTrace V1/V2；Mixed 是分派包装，Role 是身份与约束包装。证据：`cell_kernel.rs:71,115`、`temporal_trace.rs:119`、`temporal_trace_v2.rs:135`、`cell_mixed.rs:146`。

HCSN 研究已有真实计算，但不能合并成“完整干细胞运行时”：`HcsnPenPhaseV1::predict` 每次从零态开始（`hcsn_pen_phase.rs:60,140`）；`HcsnClockCheckpointV1` 保存时钟和 backend state digest，不保存 tensors（`continuous_time.rs:116`）；`hcsn_qvi.rs` 有真实状态转换和科学重放，但不是 `CellKernelV1` 的完整持久 owner adapter。

进一步定位各族基础：

- PERC：`hepta-neuron/src/multimodal_stem.rs:258,344`；`hepta-infer-core/src/stem_feature_binding.rs` 的 immutable feature 与逐次访问检查。
- MEM：`hepta-neuron/src/memory_model.rs:68,149,214,270`。
- CTRL/ACT：`hepta-neuron/src/cell_population.rs:130` 依次执行 enter/infer/decide/commit，返回 decision receipt。
- VERIFY：`hepta-types/src/cell_role_gates/metric_kind.rs:226`；`hepta-neuron/src/cell_population.rs:259,270` 的当前角色证据和 metrics。
- LEARN：`hepta-neuron/src/head_learning_contract.rs:120,180`、`plasticity/real_time_credit.rs:185`、`plasticity/temporal_credit.rs:206,508`、`weight_edit.rs`。这些组件各自有计算边界，不能省略真实训练材料和采用评价。

## 3. 哪些旧 blocker 已经被后续实现覆盖

`research/cell_system_review_20261229/BLOCKERS.md`、早期 `continuation_7ecbb/TYPED_SPLIT_PLAN.md` 以及 `ARCHITECTURE_AND_PLAN_ZH.md` 中“尚无 typed genesis”的迁移段落是历史状态。当前应以源码和后续验证记录为准。

|能力|当前真实状态|代码/测试证据（hepta-neuron/src）|
|---|---|---|
|泛型学习提案|已有 `propose_cell_update<K>`，不是 sparse-only|`cell_update.rs:70`；`cell_update_typed_journal_tests.rs`|
|InferenceOnly|在 learner 调用前拒绝|`cell_update.rs:92`|
|V2 全精度继承|当前 witnessed checkpoint→完整 Q61 genesis→普通 population step|`cell_split_typed.rs`；`cell_journal_genesis.rs`；`cell_population_genesis.rs:51,71`|
|冷恢复|保留原材料和 witness 后 reopen，恢复普通步骤历史|`cell_population_genesis.rs:91`；`cell_temporal_split_process_tests.rs`|
|父细胞冻结|持久 fence，写前和回放复验，限制后续推进与更新|`cell_owner_fence.rs:25,79`；`cell_journal_fence.rs`；`cell_parent_fence_process_tests.rs`|

历史证据顺序是 genesis 的 **380 项**，随后 parent fence 的 **391 项**，见 `continuation_7ecbb/genesis_validation/README.md:29` 和 `parent_fence_validation/README.md:7`。它们是历史记录，不是本轮新测数字。完整精度继承仍以相同 tau、对应的实际 normalized drive、相同时差为前提；role/mixed 包装、事件 reset、学习规则状态和生产路由切换必须另行满足合同。`TYPED_GENESIS_DERIVATION.md` 已区分精确坐标延续、输出行为与生产切流。

## 4. 实际调用链与未接通部分

### 4.1 已有 inference bridge，尚未找到普通启动消费

`hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs:66,158` 实现 `dispatch_prepared_cell` 和 `recover_cell_step`，连接原 population staged pending、DurableInferenceControl、异步材料获取与原 readback/commit。这是真实非测试源码，签名使用默认 Sparse 的 `CellPopulationRunV1<W>`，不是通用 typed/mixed。

全 `codex-rs` 调用搜索显示 `dispatch_prepared_cell` 只由 `cell_sequence_bridge_behavior_tests.rs` 调用；`recover_cell_step` 除桥内部 self 调用外也只有该测试。准确状态是“已有桥与行为测试，未找到普通宿主启动消费”，不能写成完全没有桥或已经完成生产闭环。

Agentd 的 invocation provider 是可注入 trait，默认 None：`hepta-agentd/src/intelligence_ingress.rs:128`、`config.rs:221,552`、`runtime.rs:82`。本次全源码搜索未找到具体实现。外部嵌入者能够提供实现，不等于仓库普通启动已经提供实现。`hepta-neuron/src/bin/hepta-cell-population/main.rs:1` 还明确限定该 CLI 是 stateless affine reference consumer，也不能用它替代 typed population/Agentd 激活证据。

### 4.2 ledger 已实现，真实 learner 尚缺

`hepta-learning-ledger` 已有真实 decision/outcome/credit/dataset freeze/revoke 与 lineage。`production.rs:324,370,425,591,641` 提供 writer 的决策、结果、信用、数据集复验与冻结；`ledger.rs:550` 管理结果修正链；`causal_v2.rs:58`、`signed_evidence.rs:349` 等核对独立角色。这是应继续复用的记录与证据底座。

全 `codex-rs` 的 `CellUpdatePortV1 for` 实现目前只出现在 `cell_tests.rs`、`cell_parent_fence_tests.rs`、`cell_update_typed_journal_tests.rs`。缺少连接真实 frozen dataset、训练 job、参数 artifact 与后继采用的生产 learner。本轮只关闭“原 population owner 到提案合同不可达”的局部缺口。

### 4.3 migration owner 已实现，实际切流 ports 尚缺

`hepta-runtime/src/cell_split.rs:208,469,645` 有真实 candidate-only migration owner，已实现原 OrganStateMigrationV1 和 runtime migration trait；`topology_execution.rs:83,92` 绑定被接受的 topology 请求和迁移 owner，不能把这层误写为只有 mock。

另一层 Agentd 的 `CellSplitExecutionPortsV1`（`hepta-agentd/src/cell_split_owner.rs:229`）搜索到的唯一实现是 `cell_split_owner_tests.rs:89` 的 MockOwners。因此父冻结与 typed genesis 测试还不能单独证明真实 source/route owner handoff、子代激活与失败后流量恢复。

## 5. 新方法保持哪些合同，新增测试证明什么

`CellPopulationRunV1::propose_update` 共 12 行（含 doc comment），由完整 scope 取得原 admission definition，传给原 journal 与原 `propose_cell_update`。原检查继续覆盖：owner 可写性与 scope；定义/bundle/generation 和恰好下一代；live snapshot 的 frontier；update mode；数据集/参数 mask/预算；返回后 owner 一致性；Candidate 的身份、参数子集、成本和无权限属性。关键源码在 `cell_update.rs:76,89,93,122,131`。

`&self` 不改写版本表、checkpoint、journal 或 witness；Candidate 不会自动采用。四项测试在独立 `cell_population_update_tests.rs`，模块接入原 typed update fixture：

|测试|真实路径|观察|
|---|---|---|
|population_update_uses_frozen_mixed_definitions_without_adopting_candidates|Sparse、Temporal V1/V2 同一 journal，各自真实 step；NoUpdate/Candidate；冷 reopen|原请求精确传递；crossed bundle 与未知 scope 在 learner 前拒绝；snapshot/version/journal/witness 保持|
|population_role_update_mode_survives_cold_reopen|绑定 Predictor 的 V2，四种 update mode，两步后冷 reopen|InferenceOnly 在调用前拒绝；其他模式接受有界 Candidate；状态/字节保持|
|population_parent_fence_blocks_updates_after_restart|真实 V2 step→prepare genesis→durable fence→冷 reopen|PartitionFenced，learner 零调用，状态/字节保持|
|population_updates_follow_the_live_frontier_after_reset_and_restart|真实 step→reset frontier/epoch 2→沿原 admission spec 冷 reopen|旧 frontier 返回 StaleSource 且 learner 零调用；新 frontier Candidate 成功；版本/状态/字节保持|

journal、witness、数值内核、重开与检查是真实实现；RecordingLearner 是核对请求和调用次数的测试端口，不是实际训练 job。这些测试不能计为新训练收益或生产端到端学习实验。独立代理复核了最小委托及 reset 后 stale-specs 风险，未发现新增语义缺陷。

## 6. 验证范围与执行记录

完整 workspace 已尝试 `just test -p codex-hepta-neuron --locked`。离线解析缺 crossterm 固定 Git revision；联网后拉取无关 workspace 的 rules_rust/runfiles 时磁盘不足，两次均未完成目标 crate 测试，不能标为通过。

限定验证 workspace 包含 hepta-neuron、hepta-types、hepta-infer-core 三个原包，保留全部源码/fixtures、原 package manifests、justfile、run-nextest.py 以及 workspace package/dependency/lint/profile 设置。仅投影 workspace 成员并移除 nextest 匹配缺席包的 overrides；原仓库 manifests、Cargo.lock 和 nextest 配置没有修改。

第一次 generate-lockfile 发生 registry 版本漂移，394 项诊断运行通过；明确不当作原锁资格证据。随后从原锁执行 `cargo update --workspace --offline` 投影，24 个 registry 包的 name/version/source/checksum 全部与原锁一致，254 个源码和包文件逐字节一致。原锁首轮编译的 rustc lib-test 被 SIGKILL，无语义错误诊断；原因未能由不可用的 cgroup 计数器确认。仅清理本任务 526,720,447 字节生成的 incremental cache，改用单 build job、禁用增量，继续同一原锁测试。

**最终原锁限定验证：395 tests run，395 passed，0 skipped，exit 0。** Nextest 阶段 43.667 秒；一项原有训练模型预测测试被标 slow，在 40.335 秒通过。四项新回归均逐项通过。完整命令是 `CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 just test -p codex-hepta-neuron --locked --offline --retries 0`，运行于上述三 crate harness。日志及精确命令见 [rust_validation/RESULT.json](rust_validation/RESULT.json) 和 [original-lock-test.log](rust_validation/original-lock-test.log)。另两 crate 作为依赖编译，其独立测试套件不在此次请求范围。

随后 `just fix -p codex-hepta-neuron --locked --offline --allow-no-vcs` 在限定 harness exit 0，保留已有测试 lint warnings，没有改动源码；原仓库 `codex-rs` 下 `just fmt` exit 0，也没有改动源码。最终 254 文件仍与测试源码逐字节一致。遵守 AGENTS.md，fix/fmt 后没有重跑测试。见 [POST_TEST.json](rust_validation/POST_TEST.json)、[FINAL_SOURCE_IDENTITY.json](rust_validation/FINAL_SOURCE_IDENTITY.json) 和 [验证说明](rust_validation/README.md)。**此限定资格仍不代表完整原 workspace 的正式测试已通过，也不是无 warning 的 lint 结果。**

## 7. 下一步架构与开发的依赖关系

建议采用共同 Cell 生命周期合同，数值内核按任务分化。以现有 Sparse/Temporal V2 状态与恢复合同作为可执行基线，为选定 HCSN profile 补齐完整状态、时钟、参数、trap、checkpoint 和迁移 ABI。七族用于职责划分，不把族数当作生物学常数；新增族应由独立职责、状态域、接口和评价需求驱动。

需要重构的是已有 owner 之间的接线；继续保留单 writer、scope、generation、journal/witness、独立 outcome 和采用机制。下一步按依赖推进：

1. 将已有宿主 bridge 接进普通请求，并真正消费选定 typed kernel。
2. 把同一任务的观察、动作、独立 outcome 写入原 ledger，冻结可审计训练材料。
3. 用本轮可达的 population proposal seam 接入受真实资源预算约束的 learner。
4. 在与训练材料分离的采用选择集评价，经已有 artifact/adoption owner 发布下一代，并证明下一次普通请求使用所选 bundle。
5. 实现真实 split ports，完成源冻结、完整继承、路由切换与恢复。
6. 在未参与训练/选择的未来任务上比较多代净收益、保持、成本和改进器变化。

每一步都有不同完成证据。局部数学不变量、接口合同、模型推理、工作流接线和多代收益不能互相替代。延长实验时长不会自动把未接通接口变成 RSI；必须证明完整任务回路产生可继承、扣除成本后的改进。
