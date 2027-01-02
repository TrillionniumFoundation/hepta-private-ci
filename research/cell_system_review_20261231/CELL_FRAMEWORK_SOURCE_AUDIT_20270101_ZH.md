# Cell 框架源码审计：已实现机制、真实接线与下一阶段验收

日期：2027-01-01。固定源码：[`8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1)。

本文件固定原源码判断；后续Circuit修复、Gaussian worker合入和PhasePair复合核见 [CELL_RSI_CONCURRENT_MAIN_UPDATE_20270101_ZH.md](CELL_RSI_CONCURRENT_MAIN_UPDATE_20270101_ZH.md) 与 [2027-01-01 历史审计原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a180e11f7aae1f5790260139a742a8349aced123/research/cell_system_review_20261231/CELL_RSI_AUDIT_AND_ROADMAP_20270101_ZH.md)。

本文件是固定版本的源码审查，不是新的全局开发计划，也不是新实验成绩。下列生产源码相对路径均指该提交；后续分支同名文件发生变化时，应使用 `git show 8403ecd72bcc57559ac3b1a6cea24184d46dd1c1:<仓库路径>` 复核。测试文件作为行为规格和覆盖位置引用，本次未执行Rust测试或科学实验。历史研究分支、旧TECHNICAL中的待办、新工作区补丁均不自动计入这个固定版本。

## 1. 总体判断

框架已经有可复用的Cell执行边界：类型化kernel/checkpoint、冻结定义表、持久推理intent、策略和状态一同提交、独立witness、因果历史读取、参数版本、artifact选择和生命周期接口。它也已有真实Agentd进程中的可选plasticity/shared-terminal owner。不能将这些能力描述为仅有role名称或尚无持久化。

同时，通用CellPopulation进入普通任务的接线、独立选择后下一真实任务的采用、全Circuit累计资源核算、生产split外部ports，以及同预算跨代净收益，仍缺少统一的端到端验收证据。类型、模块、可调用方法、资格测试和生产采用是不同证据层次；当前源码不能直接证明“真正RSI”或全面超过其他agent范式。

架构选择应以现有owner为骨架增量整合。共享的“干细胞”宜定义为受约束的Cell执行与学习合同；具体数值kernel、role和实际模型参数是分别版本化的维度，不应硬合成一个包办所有认知活动的状态机。依据见下述映射、内核和owner实现。

## 2. 七个family、十一个role、十七种合法绑定

权威定义是 [hepta-types/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-types/src/cell_role.rs) 的 `CellRoleV1`，以及 [hepta-neuron/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_role.rs) 的 `CellFamilyV1::admits`、`CellDefinitionV1::bind_role`。

| Family | 专属或固定归属的role | 允许的Communication绑定 | 合法绑定数 |
|---|---|---|---:|
| Perception | Representation | Perception × Communication | 2 |
| Memory | MemoryRead | Memory × Communication | 2 |
| Prediction | Predictor | Prediction × Communication | 2 |
| Control | Value、Decision、Planner、Router | Control × Communication | 5 |
| Action | ActionProposal | Action × Communication | 2 |
| Verification | Evaluator | Verification × Communication | 2 |
| Learning | Plasticity | Learning × Communication | 2 |
| 合计 | 10个固定归属role | 同一个Communication role的7种family绑定 | **17** |

十一种role及稳定tag分别是：Representation=0、MemoryRead=1、Predictor=2、Value=3、Decision=4、Evaluator=5、Planner=6、Router=7、ActionProposal=8、Plasticity=9、Communication=10。Communication不构成第八个family，也不是回放时可随意替换family的通配符；family进入绑定后的定义摘要。

`bind_role` 将原执行定义与 `CellDefinitionV2`、metric profile连接，核对Cell、generation、scope、parameter bundle、state schema、objective和评价profile，拒绝重复role包装及owner/evidence owner相同的配置。宿主仍须认证配置、解析ports与budget；摘要一致不能替代这些动作。

[cell_role_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_role_journal_tests.rs) 的 `MAP` 明确列出17种组合，`all_17_bindings_commit_and_replay_distinct_requests_and_measurements` 检查它们进入不同的定义/request/measurement身份并冷回放原receipt。本次只审阅该测试源码，未新增一次“17种生产角色均已合格”的运行结论。

[hepta-cell-roles/src/role_mapping.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-cell-roles/src/role_mapping.rs) 的 `default_owner_module` 是稳定责任映射。`CellCapabilityProfileV1`、`CellDefinitionV2`、`CellStepReceiptV1` 均明确拒绝authority grant；映射到某owner名称不等于该owner已安装、可执行effect或已获得采用权限。

## 3. 五个具体kernel版本，另有组合与role包装

[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_kernel.rs) 中 `CellKernelV1` 具有关联checkpoint类型，提供 `validate_runtime`、`validate_frontier`、`step`；kernel与checkpoint均sealed。新增任意宿主代码不能自行实现未审计的回放语义。`CellKernelTickV1` 沿用原tick编码，并不要求所有checkpoint采用Sparse布局。

| 具体配置 | checkpoint | 当前实际语义 | 限定与源码 |
|---|---|---|---|
| SparseConfig | SparseCheckpoint | 原稀疏状态、阈值/抑制/eligibility机制，`CellKernelV1` 委托既有 `sparse_tick` | [sparse.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/sparse.rs)、[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_kernel.rs)；不能把其他核投影伪装成Sparse资格轨迹 |
| TemporalTraceConfigV1 | TemporalTraceCheckpointV1 | 使用真实时间差的隐式Euler低通迹，Q24状态、向零除法 | [temporal_trace.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/temporal_trace.rs)；源码明确不声称精确连续动力学或时间分割不变性 |
| TemporalTraceConfigV2 | TemporalTraceCheckpointV2 | 同类离散积分，权威状态增加37位小数，保存Q61的i128向量；Q24只是只读投影 | [temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)；不把V1 checkpoint转换成V2历史，所述舍入界只对指定离散递推成立 |
| ProgramCellConfigV1 | ProgramCellCheckpointV1 | 有界整数阈值矩阵，固定首个匹配规则优先级，完整离散bit状态 | [program_cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/program_cell.rs)；只解析数值权重，不执行任意程序文本，不属于连续时间renewal kernel |
| PhaseBeliefConfigV1 | PhaseBeliefCheckpointV1 | 双传感器、四隐相位Erlang-2 belief，保存观察时刻posterior，forecast不推进保存posterior | [phase_belief_cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/phase_belief_cell.rs)；绑定runtime及clock epoch，同binary/platform回放边界；Rust与HIA后端有不同配置身份 |

[cell_mixed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_mixed.rs) 的 `CellMixedKernelV1` / `CellMixedCheckpointV1` 枚举上述五种具体版本，进行类型匹配的分派；不是第六种数值动力学。`CellRoleKernelV1<K>` 增加不可变role seal，也不是新数值核。混合表在run开始前冻结，同一partition不能逐步更换kernel。

五个内核版本、十一个职责和具体训练模型不一一对应。例如四相belief是Prediction职责的一种实现；TemporalTrace低通本身并不能证明世界模型预测能力。role接口的存在也不证明该职责已有受训、独立评价并真实采用的模型。

相关行为规格包括 [cell_kernel_compat_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_kernel_compat_tests.rs)、[cell_temporal_v2_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_temporal_v2_journal_tests.rs)、[cell_program_mixed_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_program_mixed_journal_tests.rs)、[cell_phase_mixed_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_phase_mixed_journal_tests.rs)。

## 4. owner与执行：哪些机制已经实现

### 4.1 通用Cell执行和journal

[cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_types.rs) 的 `CellDefinitionV1<K>` 冻结bundle、state schema、runtime、候选集合及输入/队列/内存上限。`CellScopeV1` 隔离principal、agent、cell与run；`CellInferenceAdmissionV1` 保存外部模型派发前的完整回放绑定。`CellStateOwnerV1` 要求在owner边界核对source frontier及定义，并同时保存策略receipt与checkpoint。

[cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell.rs) 的 `enter_cell_step` / `prepare_cell_step` → [cell_inference.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_inference.rs) 的 `infer_cell_with_clock` → `decide_cell` → `commit_cell_step` 已形成执行路径。[cell_journal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_journal.rs) 的 `CellOwnerJournalV1` 将intent、真实host queue测量、提交和reset纳入独立witness约束的journal。

完成操作的exact replay返回原receipt；pending推理通过原readback恢复，不能用另一次模型调用替代未知结果。相关故障规格在 [cell_inference_clock_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_inference_clock_journal_tests.rs)、[cell_queue_cost_journal_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_queue_cost_journal_tests.rs)。

[cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_population.rs) 的 `CellPopulationRunV1::open_with_kernel` 持有完整定义表和一个journal，记录version vector，限制最多1024个partition。新参数采用只对新打开的run可见；旧run必须用原完整表重开，没有latest-tag回退。`step`、`recover_step`、`recover_journal`、`reset_at_frontier` 已实现，但该模块明确不自行选择、晋升、采用参数或激活普通Agentd。

### 4.2 五类learned role的持久状态owner

[learned_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/learned_owner.rs) 的 `DurableLearnedRoleOwnerV1` 服务Representation、Predictor、Value、Decision、Evaluator。它通过 `StateCheckpointOwnerV1` 绑定确切状态bytes与typed step，支持seed、commit、reopen、rollback、tombstone；persisted变体先持久化候选owner，再替换内存head，避免文件失败后出现已确认但未落盘状态。

它不调用模型、不选择artifact、不激活路由，也不制造host/observer证据。[qualification_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/qualification_owner.rs) 的 `ProductionRoleQualificationOwnerV1<E>` 已将真实CAS文件、签名写receipt、调用者提供的runtime和上述state owner连成资格桥；其名称中的Production不等于已经接入日常任务，也不把仓库资格运行升级成目标宿主witness。测试位置为 [learned_owner_persisted_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/learned_owner_persisted_tests.rs)、[qualification_owner_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/qualification_owner_tests.rs)。

这套signed state owner与Cell数值journal各有现存合同；整合时要明确由谁持有哪种权威状态和转换证据，不能因二者均称owner而重复提交同一状态。

### 4.3 参数bundle、选择与加载

[cell_parameter_bundle_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs) 的 `CellParameterBundleOwnerV1` 已提供current-head CAS、不可变记录、exact operation replay、`snapshot_wire` / `reopen_wire` 和新generation的回滚。`rollback_to_old_bundle` 创建继承旧内容的新后继，不将旧head重新冒充当前head。snapshot digest必须由外部可信owner独立保留。

该结构自身管理CAS状态和可回放snapshot；调用 `publish` 不等于宿主已自动完成文件持久化、当前选择或生产切换。

[selection.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/selection.rs) 的 `ArtifactSelectionVerifierV1`、`SignedArtifactSelectionV1` 将独立selector与已认证CURRENT registry view相接。验证后允许确切不可变加载，不授予route activation、canary、promotion、provider/tool或effect权限。因此“artifact已发布”“selector已选中”“下一任务已使用”必须分别有证据。

### 4.4 学习七阶段与真实next-use

[learning_iteration.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs) 的 `LearningIterationCoordinatorV1` 已实现Experience、Dataset、Training、Evaluation、Proposal、Selection、NextUse七阶段。它校验不同owner身份、前驱head、时间、deadline、dataset/train/artifact预算、bundle谱系及冻结update scope。失败保持checkpoint不变，exact末条receipt回放不产生新工作。

`NoUpdate`或`NoAdmissibleUpdate`不会直接结束采用链：仍需独立Selection和原模型的真实下一任务使用。`NextUse`要求新run、已提交step及state cutover；`RetainedModelNextUse`要求保留bundle、另一run、已提交step及task-owner publication。只有这两类终态使disposition成为 `UsedByNextTask`。

[learning_iteration_snapshot.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-learning-artifacts/src/learning_iteration_snapshot.rs) 提供快照保存/读取合同；独立owner仍必须认证当前head和rollback floor。[retained_selection.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/retained_selection.rs) 的 `recheck_retained_selection_v1` / `read_retained_selection_v1` 是已实现的Agentd只读桥：重验checkpoint、原scope、selector attestation和CURRENT selection，成功仍返回等待下一任务，不推进iteration、不安装模型、不授权使用。

本次检索未建立普通Agentd对完整七阶段的生产执行闭环。不能以研究文档里提到另一分支的 `AgentdLearningOwnerV1` 代替固定主树中的实现。

### 4.5 原Cell动作与plasticity已存在接线

[cell_journal_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_journal_history.rs) 的 `CellHistoricalCheckpointQueryV1` 带commit frame anchor、scope、operation和semantic request。`witnessed_history` 在独立witness约束下重放完整原后缀，而不是从当前状态猜测历史。

[cell_journal_plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_journal_plasticity.rs) 的 `witnessed_plasticity_action` 已绑定动作时刻的Sparse eligibility、原operation、checkpoint、有效weights及generation。后续动作可以存在，但reset、frontier/definition变更或parent fence阻止它被挪到别的lineage。

Agentd的 [plasticity_process_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs) 已有可选 `cell_history` 描述符。[plasticity_owner_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/plasticity_owner_bootstrap.rs) 的 `selected` 要求legacy `neuron` 与 `cell_history` 恰有一个；`open_dynamic` 的Cell分支调用 [plasticity_cell_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/plasticity_cell_bootstrap.rs) 的 `open_cell_history`。

[plasticity_cell_source.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/plasticity_cell_source.rs) 的 `new_with_cell_history` 读取真实原Cell owner，并在后续提案准入时重新读取原动作，核对subject、eligibility、objective、weights和generation。NDU必须事先保留该确切动作subject的projection；不能换成最新shared head。

因此旧版本“bootstrap只能读SparseJournal、缺Cell action历史”的结论不适用于本固定基线。当前Cell来源仍只接受实际Sparse checkpoint及其typed wrapper；Temporal/Program/PhaseBelief的读出没有被伪装成Sparse eligibility。通用CellPopulation的活跃owner与此descriptor恢复路径如何在普通run中交接，仍需独立集成验收。

### 4.6 Shared replay已有真实daemon生命周期，但不等于自动采用

真实入口为：

1. [main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/main.rs) 调用 `load_shared_terminal_process_bootstrap_v1`，随后配置 `with_shared_terminal_process_bootstrap`。
2. [config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/config.rs) 默认各bootstrap为None，显式安装并拒绝冲突profile。
3. [runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/runtime.rs) 将已经打开的本地Memory owner交给 `SharedTerminalProcessBootstrapV1::compose`，由同一 `RuntimeTasks` 启动required `shared-terminal-owner`。
4. [shared_terminal_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 使用生产intuition sink的同一ledger writer，在live generation/readiness及cancellation约束下处理Decision、Outcome、Credit、Freeze、Train、Publish、Load、Predict等typed请求。

[shared_terminal_process_bootstrap.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/shared_terminal_process_bootstrap.rs) 的activation只移交runtime handle，不产生readiness、source permission或selection。main中返回activation绑定为 `_activation`；所读CLI入口没有据此建立一个自动触发学习/采用的普通任务worker。嵌入式调用者可显式保留handle，不能将“owner已运行”误写为“每个任务已自动使用它”。

[shared_terminal_retrieval_publication_history.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/shared_terminal_retrieval_publication_history.rs) 已实现有界历史publication输入、原训练重建与原ACK读取；恢复不重新publish、select、activate，也不恢复旧cache handle。`SharedTerminalRuntimeBootstrapV1::with_retrieval_history` 是显式选择；恢复与加载仍须独立typed请求。相关源码规格包括 [shared_terminal_retrieval_publication_restore_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/shared_terminal_retrieval_publication_restore_tests.rs)、[shared_terminal_retrieval_history_process_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/shared_terminal_retrieval_history_process_tests.rs)。

不能再把candidate/publication历史恢复笼统列为“尚未实现”；仍待验收的是具体普通调用者、当前权限重验、真实下一任务消费和独立效果。

## 5. Circuit V2、worker桥与资源边界

### 5.1 Circuit V2已有持久执行，不是只有设计草图

[hepta-automation/src/circuit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-automation/src/circuit_v2.rs) 已有 `CircuitDefinitionV2`、typed ports及schema核对、delay反馈边、Fleet lease、run/activation状态、claim/complete与独立completion receipt。SQLite结构见 [0021_neural_circuit_v2.sql](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-automation/migrations/0021_neural_circuit_v2.sql)。

但当前 `CircuitNodeCompletionV2::validate` 要求非出口恰好选择一条edge，`CircuitAdvanceV2::next_activation` 是一个Option；每次完成最多建立一个后继activation。`Join` 核对调用者提供的至少两个有界receipt及重复source，不等于已有任意并行frontier上的all/any/quorum聚合调度。

已发现调用者包括 [qualification/cell_circuit_route_20261208/native_driver.rs](../../qualification/cell_circuit_route_20261208/native_driver.rs) 和Circuit集成测试；本次没有建立普通Agentd主动claim/complete这套V2 API的调用链。资格driver不是生产任务采用证据。

固定8403ecd中的claim及新completion只检查lease等约束，未在所有写入路径拒绝早于run/activation更新时间的 `now_ms`；这与恢复路径的时间floor不一致。本会话另有小范围修复与对应测试改动，未作为本固定源码审计的既成行为；其编译、测试和发布状态应由独立验证记录说明。exact completed replay应继续只读，不应因现在的时钟/过期lease而制造新写入。

### 5.2 真实worker桥已存在，其支持范围必须保留

[cell_sequence_bridge_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs) 的 `SequenceReaderHostV2::dispatch_prepared_cell` 已把Cell pending、原Assigned `DurableInferenceControl`、异步source acquisition、worker执行、真实queue采样及原readback/commit连接起来。取消发生于await时保留原pending和durable fence；丢失queue测量不在恢复时伪造。对应 `recover_cell_step` 只消费原control/worker事实。

该API签名使用默认Sparse的 `CellPopulationRunV1<W>`；不能仅因通用Cell本体支持五内核，就宣称这个具体桥已覆盖全部mixed/role配置。它也明确不创建普通reservation/source admission/authority；本次同名调用检索只发现实现、测试和文档，未建立普通Agentd入口对它的调用。

### 5.3 已有局部预算与生命周期；全Circuit成本尚需统一

[intelligence_invocation_budget.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/intelligence_invocation_budget.rs) 的 `AgentdInvocationBudgetV1::reserve` 在provider工作之前获得worker permit并启动deadline；`constrain` 只能缩短原deadline。调用者超时后blocking worker仍持有permit，直到实际工作结束，避免超时被解释为释放真实容量。

[runtime_service_generations.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/runtime_service_generations.rs) 已有compiled ABI核对、optional service generation、前驱retirement确认和身份保留。这里的generation是宿主本地执行fence，不是durable writer lease、独立selection或跨进程recovery checkpoint。

Cell的队列/内存/延时限制、Circuit的round/activation上限和resource profile摘要已存在。它们尚不构成跨派发、等待、失败重试、恢复、评价、迁移和发布的统一累计费用账。已有全成本条件数值参考见 [full_cost_risk_gate_r0/INDEPENDENT_REVIEW_ZH.md](full_cost_risk_gate_r0/INDEPENDENT_REVIEW_ZH.md)，不应把该参考的数值通过当成生产资源或采用权限。

## 6. Split已实现的层次与未安装的ports

[cell_split_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/cell_split_owner.rs) 的 `CellSplitExecutionOwnerV1` 已实现有锁的receipt ledger、独立恢复anchor、operation key和严格七步：

`ArtifactCas → StateMigration → ShadowChild → IndependentSelection → FinalUseReady → SupervisorFence → CnsRouteCutover`。

`CellSplitExecutionPortsV1` 要求实际owner执行artifact发布、状态迁移、shadow、fence和route CAS，并在真实effect边界消费原独立Final-use grant。未知commit不能被当作Missing而重做。源码明确这些ports未在Agentd启动时安装；[cell_split_owner_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-agentd/src/cell_split_owner_tests.rs) 的mock owners验证编排，不替代真实外部owner。

数值迁移也并非空白：[cell_split_typed.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_split_typed.rs)、[temporal_trace_v2_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs) 提供Temporal V2完整i128坐标的typed split genesis；[cell_journal_fence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/cell_journal_fence.rs) 保留parent fence；[phase_belief_clone.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/phase_belief_clone.rs)、[phase_belief_forecast.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/codex-rs/hepta-neuron/src/phase_belief_forecast.rs) 有各自受约束的clone/forecast谱系。

这些机制不证明任意kernel可相互迁移、任意细胞分裂提高能力、或旧writer已经在生产被切断。每种状态映射仍需原语义、identity、资源和真实owner联合验收。

## 7. 实际调用链检索范围

本次对固定HEAD读取/检索了Agentd的 `lib.rs`、`main.rs`、`config.rs`、`runtime.rs`、`state.rs`、`runtime_tasks.rs`、`runtime_service_generations.rs`，plasticity process/owner/Cell bootstrap与Cell source，retained selection，以及shared-terminal process/runtime/publication-history模块。核心定义和测试取自hepta-neuron、hepta-types、hepta-learning-artifacts、hepta-automation、hepta-infer-worker-host、hepta-cell-roles。

另以GitHub仓库代码索引检索下列精确符号；本次返回URL均落在8403ecd，结果条数低于请求上限。结果只用于定位，再阅读相应固定源码；未将research或fixture副本当生产实现。

| 查询 | 返回文件数 | 可支持的限定结论 |
|---|---:|---|
| claim_next_circuit_activation_v2 | 6 | owner实现、qualification driver及4个测试文件；未发现普通Agentd调用者 |
| CellPopulationRunV1 | 30 | 数值owner、staged/genesis、worker bridge、测试/历史副本/文档；没有据此证明普通Agentd激活 |
| dispatch_prepared_cell | 5 | worker桥实现、测试和文档；未建立普通任务触发链 |
| LearningIterationCoordinatorV1 | 16 | 协调core、scope/snapshot/wait、Agentd只读retained selection及测试/文档 |
| AgentdLearningOwnerV1 | 1 | 仅旧研究审阅中提到另一分支，不能算固定主树生产owner |
| RetainedModelNextUse | 7 | observation类型、验证/codec及测试；未发现实际Agentd生产记录调用 |
| DurableLearnedRoleOwnerV1 | 6 | 状态owner、qualification桥、导出及测试 |
| CellSplitExecutionOwnerV1 | 3 | owner、mock测试及研究文档；与源码“启动未安装ports”一致 |
| new_with_cell_history | 5 | Cell source实现、真实process bootstrap、测试和文档；该接线已存在 |

符号检索不是形式化全程序可达性证明，也不能排除动态装配或其他命名的等价路径。这里的“未建立/未发现”限于这些源码和索引；关闭接线blocker需要实际入口、真实owner产物和下一任务证据，不能仅依赖负搜索。

## 8. 建议的增量架构

| 层 | 复用的现有组件 | 下一步边界 |
|---|---|---|
| Cell定义与职责 | CellDefinitionV1/V2、CellRoleKernel、capability/metric profile | 明确观察、输出、状态、端口ABI与认证责任；不把role名称解释为权限 |
| 数值与状态 | sealed CellKernel、五种checkpoint、CellOwnerJournal | 每一新增kernel独立版本、数值误差/状态不变量/回放资格；离散facts/program保持原语义 |
| Run执行 | CellPopulationRun、现有inference.control及sequence bridge | 以原RunStart/Objective材料构造冻结表，贯通原reservation、source、deadline、effect owner |
| Circuit与调度 | Circuit V2、RuntimeTasks、service generation | 逐步增加有界并行frontier和join；所有等待/重试复用原预算与operation身份 |
| 参数与生命周期 | artifact owner、selection、split owner、Supervisor/CNS | 新generation独立选择、真实迁移/shadow/fence/final-use/cutover；旧run保留原表 |
| 学习与评估 | LearningIterationCoordinator、ledger、shared replay、NDU | 将实际阶段证据写回既有协调core；独立未来评价与真实NextUse分开验证 |

最小可交付纵向切片应先选择一个职责、一个实际任务入口和一种kernel，贯穿原artifact选择、真实推理、状态提交、Outcome、独立评价、一次参数变更或明确NoUpdate，以及新run的冷加载使用。记录普通入口中的全部失败、资源和恢复路径；达到这一验收后再扩展多核和并行细胞数量。

## 9. 五组blocker及完成证据

### B1：通用Cell在普通任务入口的接线

已有基础：CellPopulation、原worker控制桥、真实Agentd runtime及若干opt-in owner。缺口：没有建立从普通已接纳任务到冻结Cell表、指定kernel、实际模型调用、策略采用及原effect owner的完整可达链。

验收：提供固定版本调用路径；生产入口启动实际owner；每条request绑定RunStart/Objective、Cell/role/kernel/bundle、source frontier及clock epoch；实际worker/effect回执可读回；取消、超时、冷恢复不重复执行；证明新版本只进入指定新run。typed DTO构造和资格driver不计为完成。

### B2：七阶段学习与独立选择、下一任务使用

已有基础：LearningIterationCoordinator、durable state、artifact选择、retained-selection只读桥、历史动作到plasticity resolver。缺口：这些组件尚未形成普通任务的统一持久阶段owner及被观察的NextUse闭环。

验收：Experience到NextUse逐阶段消费真实既有owner receipt；trainer/evaluator/selector/observer职责独立；每阶段持久化及外部rollback floor可恢复；Selection后由新run从确切artifact bytes冷加载；提交实际step和cutover或retained task publication；NoUpdate同样完成真实下一任务使用。不得用caller标记或非零digest替代外部事实。

### B3：Circuit调度、时间单调性与累计成本

已有基础：V2持久run/activation、单后继路由、局部Cell预算、provider开始前的permit/deadline、宿主service generation。缺口：普通dispatcher接线、有界多activation frontier及join、跨层资源总账；固定基线另有新写入时间倒退边界。

验收：按既有SQL owner实现可声明的调度语义；并发claim、join、失去ACK、旧fence、lease过期和时钟倒退均有精确恢复/拒绝行为；exact replay只读。整个run的reserve/charge/reconcile覆盖等待、失败、重试、恢复及验证，deadline不可重置，实际占用未结束不可虚假释放。时间修复的源码diff与真实Rust测试产物单列，不能用Python镜像替代。

### B4：分裂/迁移的实际owner采用

已有基础：七步split ledger、typed Temporal V2迁移、parent fence、受限Phase clone/forecast。缺口：生产外部ports安装和每个迁移种类的真实语义资格。

验收：真实CAS发布和checkpoint迁移、真实shadow运行、独立selection、effect时刻Final-use消费、旧writer fence及CNS route CAS；每个阶段的不确定结果必须通过原owner查询消歧；恢复anchor独立保存。完整Q61状态不能被Q24读出替换；跨kernel转换须单独证明不变量或明确冷启动策略。只验证mock编排不能关闭该项。

### B5：角色净收益与自改进能力的因果证据

已有基础：角色metric contracts、可执行研究参考、明确成本/风险域的条件数值门。缺口：真实任务的独立未来风险证据、所有候选与失败搜索成本、生产采用收益，以及改进器自身迭代带来的可复现优势。

验收：预先固定任务分布、训练/评价隔离、资源预算、强基线和完整负结果；核对成本单位及实际未来使用；比较旧/新模型与旧/新改进器的交叉组合，在同预算未来任务中观察收益和回退。报告参数改良、调度改良与改进器改良各自贡献；局部误差界、拟合似然、程序编译、比较器通过或一次长运行都不能替代这些证据。

本文件只固定源码所支持的边界和验收对象，不将上述blocker标为已闭合。下一步实现应附对应真实产物更新开发计划和状态索引，保留本固定版本审查作为可追溯记录。
