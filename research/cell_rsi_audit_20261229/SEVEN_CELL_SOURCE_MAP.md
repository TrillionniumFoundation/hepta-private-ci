# 七类 Cell 当前语义与运行路径 source map

核心源码基线：`2b59076f64d65e5068fddbbae5590b07c517368f`；已核对至固定主线 `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4`，本文件涉及的 neuron、agentd、intelligence、types、infer-worker-host 五个 crate 在这两点之间没有源码增量。研究进展按 `14f3088` 补充，尤其是第 2.1 节的持久上下文 C。本文件来自源码和调用点审查，不以旧报告中的 blocker 清单替代现态。`cell_sequence_*` 的泛型 bridge 修复属于本轮另外的提交；其测试结果另记，不能将本文件中的源码审计当作新增测试通过证据。

## 1. 精确分类：7 families、11 roles、17 个合法绑定

权威入口：`codex-rs/hepta-neuron/src/cell_role.rs`，`CellFamilyV1`（第 27 行起）、`CellFamilyV1::admits`（第 50 行起）。角色定义在 `codex-rs/hepta-types/src/cell_role.rs` 的 `CellRoleV1`。

| Family | 主要 role | 当前可核验实现 | 仍需独立验证的能力 |
| --- | --- | --- | --- |
| Perception | Representation | role seal、共同输入/状态/决策/持久化生命周期；共享特征、数值 head 和 sequence reader 可复用 | 感知 encoder 的学习质量与跨模态语义对齐；同 schema 不等于同语义 |
| Memory | MemoryRead | 独立 partition、checkpoint/history、scope/frontier 与重放边界 | 有选择的写入、检索、巩固、遗忘以及对后续任务收益的因果证据；其他 memory crate 的存在不能直接计作 MemoryRead cell 已接通 |
| Prediction | Predictor | Temporal V1/V2 真正的持续数值状态，V2 保留 Q61 小数；role 绑定 | trace 平滑与未来预测任务不同；需独立预测损失、时间跨度和校准评测；当前 scalar sequence readout 的 prediction channel 明确为零 |
| Control | Value / Decision / Planner / Router | 共同决策与 abstain；`CellCircuitRoutePolicyV1` 有真实数值 router/head 调用 | Planner/Value 的专门学习实现、不同任务中的规划收益、动态电路形成与采用 |
| Action | ActionProposal | 具有身份和成本的 proposal/decision receipt | 外部效应仍需既有执行和授权所有者；cell role 本身不发放效应权限 |
| Verification | Evaluator | role metric profile、结构/单位/证据绑定校验与 committed-decision join | 独立 evaluator 的实测质量、抗自评偏差、对 unseen future tasks 的接受准则；ID 不同不证明评估器独立 |
| Learning | Plasticity | typed immutable update proposal；credit/plasticity 与 Agentd proposal owner | 学习算法、候选比较、采用、回滚、下代再改进组成可重复的 live loop |

`Communication` 可以绑定任一具体 family，因此总数为 10 个主要 family-role 配对 + 7 个 Communication 配对 = 17。它不是第八类 cell，也不是重放时可以任意换 family 的通配符。

现有针对性测试入口：

- `cell_role_journal_tests.rs::all_17_bindings_commit_and_replay_distinct_requests_and_measurements`。
- `cell_role_journal_tests.rs::only_the_named_family_role_combinations_and_exact_input_contracts_join`。
- `cell_role_journal_tests.rs::pending_recovery_cannot_change_the_communication_family_or_reissue`。
- `cell_role_population_tests.rs::seven_partitions_share_one_witness_without_sharing_eligibility_or_reissuing`。

以上证明 role/ownership/replay 的工程行为，不证明七类专门认知能力已经分别训练完成。

## 2. 实际 kernel 清单与共同生命周期

`CellKernelV1` 在 `codex-rs/hepta-neuron/src/cell_kernel.rs:71`，带 associated checkpoint 且受 sealed trait 约束。当前实际实现如下。

| 实现 | 文件 / 符号 | 性质 |
| --- | --- | --- |
| Sparse | `cell_kernel.rs:115`，`impl CellKernelV1 for SparseConfig` | 原有默认数值核与 SparseCheckpoint |
| Temporal V1 | `temporal_trace.rs:119`，`TemporalTraceConfigV1` | Q24 temporal trace，与 V2 是不同历史类型 |
| Temporal V2 | `temporal_trace_v2.rs:135`，`TemporalTraceConfigV2` | Q61 内部 trace，Q24 输出；独立有界 codec 与重放校验 |
| Mixed | `cell_mixed.rs:146`，`CellMixedKernelV1` | 对上述三种已审计核的枚举 dispatch，不是第四种动力学 |
| Role wrapper | `cell_role.rs:200`，`CellRoleKernelV1<K>` | 保留 K 的 checkpoint 类型与 step，额外绑定 family/role/objective/scope；不是独立学习算法 |

共同执行链在 `cell.rs::{prepare_cell_step,enter_cell_step,decide_cell,commit_cell_step}` 与 `cell_population.rs::{step,recover_step}`。它覆盖输入编码、真实 inference/control、kernel step、校准、候选选择/abstain、成本与 journal commit。`CellDefinitionV1<K = SparseConfig>` / `CellPopulationRunV1<W,K = SparseConfig>` 已经泛型化；不应再报告为“整个 Cell runtime 只能 Sparse”。

相关 HCSN 实验和 serving 部件应分别描述：

- `hcsn_pen_phase.rs` 固定 `STEPS=8`、`WIDTH=24`；`HcsnPenPhaseV1::predict` 每次将 voltage/filtered/sum/output 初始化为零。它是 read-only 小型模型，不是已接入持久 CellKernelV1 的通用干细胞。
- `hcsn_shadow_readout.rs::HcsnShadowReadoutV1` 资格校验和预测七个固定 feature 的 ridge head；文件明确将 feature generation、candidate adoption、effect dispatch 留在 API 外。
- `hepta-intelligence/src/cell_circuit_route.rs::CellCircuitRoutePolicyV1` 是真实共享 encoder、固定 branch roster 的数值组合。schema digest 仅是合同，不证明独立 latent space 的语义等价；host 仍须记录 route 并授权后续效应。

### 2.1 新主线的持久上下文 C：真实内容和梯度已接通，owner/native 尚未接通

`14f3088` 已包含 [persistent_context_qualification_v1/README_ZH.md](../ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/README_ZH.md) 及冻结科学源码、原始运行和独立公共审阅。因此不能从上述 `HcsnPenPhaseV1::predict` 的清零行为，推导“项目中所有 HCSN 都没有持续内容状态”。这一研究实现也不能反向计作 `CellKernelV1` 或 MemoryRead cell 已安装的新 kernel。

该目录 `sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/context_stream.py` 是实际接线入口：`ContextHead`（第 33 行）把原 input projection 的有序输出经固定 32 维 Linear+tanh 编成 C；`ContextStream::encode_once`（第 128 行）只编码一次，`advance_one`（第 166 行）每步将同一 C 与持续快态送入原 `model.stem._forward_blocks`，`decode`（第 190 行）仅消费快态组成的原 latent，`reset_fast_preserving_context`（第 205 行）保留同一 C 并重置快态及 slot。图像每条 28 步、语音每条 64 步；语音无效后缀保持快态，实际 block 调用费用仍记录。这是真实模型接口和保持 autograd 图的状态路径，不是名称为 context 的空 schema。

原 [QUALIFICATION.json](../ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/actual_rog_v1/results/QUALIFICATION.json) 与 [独立公共审阅摘要](../ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/independent_review/SUMMARY.json) 的有限结论如下。本次 source map 更新只读取这些原件及源码，没有重跑模型、求根、反向或反序列化私有 Tensor。

| 已完成的固定资格 | 原始证据及其边界 |
| --- | --- |
| 内容和状态接线 | image、speech 各 4 条固定训练输入，原 checkpoint 的 CPU FP64 副本与冻结随机 context head；同 C 逐步/整段参考、reset、terminal/poison 门通过 |
| NDU 与梯度 | 38 次 NDU forward、2 次 implicit backward、2 次显式 chain backward；AD/chain 的公开逐组差为 0；16 组方向差分通过，0 弱信号；这些是有限样例的可微路径证据 |
| 接口与实际费用 | 45 个固定拒绝、2 个额外终点守卫；3,870 次完成的原 block 调用与 125,575,168 dense forward MAC；非线性、反向、求根及宿主费用不包含在该 MAC 数中 |
| 独立公共复核 | 63,669 项公开身份、FD 数值、调用/费用和归档关联检查通过；新增模型/求根/反向调用为 0，私有 Tensor 反序列化为 0，不把公共摘要复核冒称私有数值重算 |
| 未实施的能力 | 原结果明确 `optimizer_steps=0`、`native_calls=0`、`owner_or_native_memory_integration_claim=false`；没有由此证明学习质量、任意输入可恢复性、整个网络收缩或跨模态语义对齐 |

下一步的真实有限缺口是：把这一明确的 C/快态/slot 语义接入已拥有者化的 checkpoint、重开/重放和 native 执行合同，再对新任务与训练后保真度作独立实验。当前受信单线程 Python API 的对象版本检查不是并发隔离、owner 持久化或任意角色的迁移协议。此前 Initial54 的语音弱信号和失败，以及既有质量/完整 setup 成本负结果，均不能被此新状态接线的资格改写。

## 3. 应纠正的旧 blocker

### Typed update 并非当前缺失

`cell_update.rs:70` 的 `propose_cell_update<K: CellKernelV1>` 已泛型化；第 92 行起对 role-bound `CellUpdateModeV1::InferenceOnly` 拒绝提案。函数只提出 immutable candidate，不修改 live weights、不采用版本。`cell_update_typed_journal_tests.rs` 已覆盖 typed/role/mixed update。不能继续把“generic update 不存在”或“只能靠调用方遵守 InferenceOnly”列作现态。

### Temporal V2 exact split/genesis 和 parent fence 已存在

- `cell_split_typed.rs::CellTemporalSplitGenesisV1` 从源 journal 当前 witnessed checkpoint 生成精确 split material，保存 Q61，而非先投影回 Q24。
- `cell_population_genesis.rs` 对 `CellPopulationRunV1<W,TemporalTraceConfigV2>` 实现 `prepare_split_genesis`、`fence_split_genesis`、`open_with_split_genesis`、`reopen_with_split_genesis`、`parent_fence_receipt`。
- `cell_journal_genesis.rs` / `cell_journal_fence.rs` / `cell_owner_fence.rs` 持久化 child genesis 和 parent writable fence。
- `temporal_trace_v2_codec.rs` 有有界精确编码与 split source 检查。
- `cell_parent_fence_population_tests.rs::population_can_fence_a_genesis_source_and_cold_retry_after_its_sibling_advances` 等测试覆盖共享 journal 中 sibling advancing 后的冷恢复。

这项能力的实际边界仍是 **bare TemporalTraceConfigV2**。不能扩张为 role-bound/mixed split 已完成、任意核迁移已完成、HCSN genotype 可分化、真实生产 route cutover 已安装，或整个 RSI 已闭合。此前的验证报告位于 `research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/README.md`；其 391 项记录属于当时 source 的既有证据，不是本轮重跑或可与其他报告相加的总数。

### 当前新发现的 typed worker bridge 缺口

基线 `hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` 的 dispatch payload、`dispatch_prepared_cell` 和 `recover_cell_step` 参数默认锁定 Sparse；reader 的 `validate_prepared` 和 `CellInputEncoderV1` 实现也锁定 Sparse。因此 typed core 的存在不能推出真实 SequenceReaderHostV2 worker path 支持 Temporal/role/mixed。

本轮最小修复贯通 K，不更改数值算法、既有授权/control/WAL/clock 边界。原 `dispatch_prepared_cell<W>` / `recover_cell_step<W>` 保留为 Sparse wrapper（包括显式 `::<W>` 调用），typed cohort 使用新增的 `*_with_kernel<W,K>`；默认 encoder 调用也保留 `checkpoint: None` 的类型推断。新增 `cell_sequence_bridge_typed_tests.rs` 使用真实 Unix test issuer、数值 worker、两份原始数值 WAL 和 Cell journal；覆盖非零 Q61 低位、pending/cold recovery、completed retry，以及同一 mixed journal 中实际 TemporalV2 + Sparse checkpoint。最终结果以 `worker_bridge_validation/README.md` 的分阶段运行证据为准。

兼容性注意：`CellSequenceReadoutV1::new` 将 reader/input 的源码字节纳入 readout digest；本次修改因而有意改变新 binary 的模型 identity。既有冻结定义与 journal 必须保留其原始 binary/profile/table；这不是 wire schema 变化，也不能把旧 profile 静默解释成新 profile。

## 4. Agentd 默认组合与实际 live loop 的缺口

已核实的具体入口：

- `hepta-agentd/src/config.rs:221`：默认 `intelligence_invocation_provider: None`；显式安装入口 `with_intelligence_invocation_provider` 在第 552 行起。
- `hepta-agentd/src/runtime.rs:82` 取 provider；第 111 行起仅在 `Some` 时安装 product runner 与 invocation provider。
- `hepta-agentd/src/state.rs:633`：`canonical_intelligence_enabled` 要求 product 和 invocation 两个 OnceLock 都有值。
- 同文件 `start_canonical_intelligence`（第 650 行起）首先执行 host configuration gate；缺失/不一致组合不产生完整 canonical invocation。
- `hepta-agentd/src/plasticity_runtime.rs` 实际持有长期、bounded 的 parameter/topology proposal owner；模块明确没有 selection、model installation、topology application、promotion、release authority。它不是仅有 schema，但也不是 adoption loop。
- `hepta-agentd/src/cell_split_owner.rs::{CellSplitExecutionOwnerV1,drive}` 有阶段化 durable owner 与外部 ports；当前其实例化和 drive 的源码调用证据在测试中，不能据此声称 ordinary Agentd 已部署 split cutover。

针对 `codex-rs` 非测试 `.rs` 的符号搜索中，`CellPopulationRunV1` 的使用落在 neuron 自身定义/实现和 worker bridge；未找到 ordinary Agentd 创建此 population 的实际调用点。`propose_cell_update` 的非测试引用亦未形成该 daemon 的自训练/自采用调用链。此结论是当前仓库的静态组合边界，不推断用户机器上任何仓库外宿主的状态。

所需闭环还应具体到：真实 RunStart / admitted source → frozen cell cohort → worker execution → 独立 future-task metrics → bounded candidate/update/split → acceptance/rollback policy → new-run adoption → successor 再次提出有效改进。只有逐段的 durable primitive 或 role 名字，不能替代整条链在新任务上的反复实验证据。

## 5. 本轮审计判断

当前 framework 已有可复用的 typed 状态、持久化、身份、成本和 proposal 基础，不宜把这些资产推倒重写。需要沿已有边界补上 typed worker、role/mixed migration、专门状态/学习机制、真实 host composition 和独立连续评估，再用实验决定哪些协议应扩展。

七类可继续作为职责分类；不应把分类数当作细胞动力学种类的固定上限，或将七类标签视为七个脑区的生物等价物。可测试的进展指标应是持续状态/恢复正确性、单位资源上的未来任务收益、分化/合并净收益以及 successor generation 的可重复改进，而非增加枚举或合计历史测试数量。
