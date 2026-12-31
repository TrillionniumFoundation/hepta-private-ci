# Typed Cell 学习信号到现有 Sparse adapter 的最小桥接

固定审计基线：`8e5869608ec18e94b997001865ef5b191c901176`。原owner的Sparse历史eligibility提取API已实现、完成410项hepta-neuron回归，并以最终13文件发布于`a9b8126b09d74db2e1088917d577de129f082508`；发布字节与测试字节一致。Agentd来源适配、真实outcome/credit、shared frontier与后继采用仍是待组合接口。本轮没有开放IndependentModulatorV1构造器，也没有给Temporal/HCSN状态赋予未定义的eligibility语义。证据汇总见[VALIDATION.md](VALIDATION.md)。

## 1. 可直接复用的部分

现有 Agentd 产品路径已经由 AgentdState 的 submit_parameter_plasticity_v1 经 AgentdLearningPlasticityProducerV1 和 PlasticityRuntimeHandleV1 进入 PlasticityRuntimeOwnerV1。独立 Generator/Observer/Evaluator、proposal registry、external anchor 和选择/采用边界应继续复用。

plasticity_owner_evidence.rs 的 dynamic resolver 已经真实核验 NDU selected projection、immutable broadcast policy、anchored SparseJournal 与具体 parameter signal。可复用的是 NDU/broadcast、Q24→Q32 的 checked *256、weighted_modulator、现有 parameter signal digest 和 proposal generation；不是把任意 typed state 填进 SparseCheckpoint。

| Typed source | 数值桥接 | 首轮是否可支持 |
| --- | --- | --- |
| CellOwnerJournal<SparseConfig> | checkpoint 本身是 SparseCheckpoint，eligibility 原值 | 可，需新 Cell 来源绑定 |
| CellRoleKernel<SparseConfig> | Checkpoint 仍是底层 SparseCheckpoint；角色身份在 definition | 可，必须保留角色/definition identity |
| CellMixedKernel 的 Sparse partition | CellCheckpointV1::into_sparse_checkpoint 只解包原 Sparse variant，无数值转换 | 可，必须核对原 admitted variant |
| Temporal V1/V2 或对应 role/mixed partition | trace 是状态，不是已定义的 parameter eligibility；into_sparse_checkpoint 返回 IncompatibleBundle | 拒绝，不能默认为梯度或 eligibility |
| ProgramCellConfigV1（主线 cd0a 新增） | 离散 threshold-matrix checkpoint，没有 Sparse eligibility；不进入旧数值信号合同 | 已有真实journal拒绝测试，纳入最终410项回归 |
| HCSN | 当前尚无完整 durable CellKernel 实现；PenDigits predictor 每次从零状态开始 | 需独立 state、parameter、eligibility、event/reset 合同 |

源码：[cell_kernel.rs](../../codex-rs/hepta-neuron/src/cell_kernel.rs)、[cell_mixed.rs](../../codex-rs/hepta-neuron/src/cell_mixed.rs)、[cell_role.rs](../../codex-rs/hepta-neuron/src/cell_role.rs)、[plasticity_owner_evidence.rs](../../codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs)。

## 2. 两种 journal anchor 不可互换

现有 Sparse adapter 构造时检查 current SparseCheckpoint.digest 等于 acknowledged_neuron_anchor.checkpoint_digest；current_eligibility 再验证原 anchor 仍在 SparseJournal 中。

CellWitnessedCheckpointV1 的 shared_frame_anchor 是整个 Cell journal 的 frame chain，包含其他 partition、admission、pending 等；它明确不是目标 partition 的 numerical checkpoint identity。因此不能把 Cell shared anchor 塞入旧 acknowledged_neuron_anchor，也不能把新的 observed checkpoint 包装成 Neuron V2 journal witness。

该 current shared head 也不必等于目标动作的原 commit_frame_anchor：另一 partition 可在目标 checkpoint 未变时推进共享 head。必须由原 owner 在 fresh commit 边界保留精确帧，或通过同一 owner 的有界历史重放派生；retry/recovery 复用原映射，不能事后用当前 head 补造原动作身份。

最小适配需保留独立来源身份：Cell journal header、shared acknowledged head、scope、definition/role、source frontier、writer epoch、revision、原 operation/request、receipt.checkpoint_after 与 typed checkpoint。数值 eligibility 可以保持旧 Q24 语义；新增来源证据使用单独版本/domain，不改变 legacy Sparse evidence 的历史字节。

## 3. 从实际 owner 取证，不能接受裸 observation 为授权

cell_journal_export.rs 明确 CellWitnessedCheckpointV1 所有 public fields 都可复制或伪造，它是数据，不是签名或 capability。不能新增 from_witnessed(snapshot) 公共 constructor 就当成已认证 owner evidence。

建议在现有 Agentd composition 内增加私有 Cell-Sparse 来源适配器；它持有原 Cell owner 的有界 query handle，或在该 owner 的现有序列化借用中执行查询。构造必须来自实际已安装 owner，不能通过公开 closure/裸 digest 任意声明 owner。

- 当前一步更新：调用原 owner witnessed_checkpoint，绑定 exact scope/operation/request，拒绝 target pending、旧 receipt、initial/reset 无 decision、witness 漂移。
- 延迟反馈：调用原owner的witnessed_history，查询指定Cell commit的frame anchor、scope/operation/request；检查全journal后缀与当前witness。历史checkpoint是当时Cell状态，不冒充current。若要绑定外部action，另须核验action-owner回执、dispatch/commit/反馈时间与该Cell操作的对应关系。
- 不新开同一路径第二 writer，不 clone writer 的 file description，不为求 eligibility 重放模型。
- 本轮新增 readback 持 shared file lock，排斥 active exclusive writer。它适合原 writer 退出后的独立只读核对；不自动构成 live producer。在线取证应经同一个原 owner 的串行 query 边界。

后续私有 resolver 必须先核验原 Cell/action 来源，再只对真实 Sparse variant 读取 eligibility_q24，复用精确 Q24→Q32 和 parameter group/broadcast 映射。现有 V1 query/receipt 没有 action 或 Cell source 字段，不能只改变 owner_store_head_digest 的解释就宣称接通；需要显式 V2 source kind、原动作关系与 canonical evidence-set 域，使 Generator coverage、Observer/Evaluator 签名覆盖完整来源。独立 owner allowlist 和最终 admission 检查不放宽。

源码：[cell_journal_export.rs](../../codex-rs/hepta-neuron/src/cell_journal_export.rs)、[cell_journal_history.rs](../../codex-rs/hepta-neuron/src/cell_journal_history.rs)、[plasticity_host.rs](../../codex-rs/hepta-agentd/src/plasticity_host.rs)。

## 4. Temporal/HCSN 的第一条合理学习路线

最小实验先冻结底层动力学，训练一个明确的 affine head。HeadLearningContractV1 已绑定 encoder、feature schema、normalization、target units、objective、prior、generation 和 action IDs；HeadStatisticsV1 计算 exact Q48 moments，weight_edit.rs 有有限 row-QR candidate 方法。它们是研究边界，不认证 teacher/outcome，也不负责采用。

新实验必须固定实际模型使用的特征变换及量化，不能把 Q61→Q24 的损失称为无损。若 head 真消费 Q24 特征，则 action-time feature 与实际 head input 必须逐值一致；若使用更高精度另设 profile/version。

若选择三因子 head 更新，先数学定义每个 parameter 的 eligibility 与 loss/modulator 单位，再由真实 owner 从 action-time 特征、原 head 参数和独立 outcome 生成。不得把 state trace 直接当资格信号。若要学习 native tau/HCSN dynamics，须另行处理递归依赖、定点舍入、阈值/reset 与 event-time 敏感性；当前 typed wrapper 本身不提供这些导数或信用。

已有 temporal_credit/real_time_credit 是 pure research comparator，头部明确 owner-attested source/feedback gate 未实现。其 causal cutoff、training/evaluation 分离可以复用，不能把声明 digest 当 owner attestation。

源码：[head_learning_contract.rs](../../codex-rs/hepta-neuron/src/head_learning_contract.rs)、[weight_edit.rs](../../codex-rs/hepta-neuron/src/weight_edit.rs)、[temporal_credit.rs](../../codex-rs/hepta-neuron/src/plasticity/temporal_credit.rs)、[real_time_credit.rs](../../codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs)。

## 5. 已完成来源API与剩余桥接验收

已发布的来源API仅支持原Cell-Sparse、role-Sparse、mixed-Sparse的真实owner历史；legacy SparseJournal路径与golden digests保持。它不改变CellKernelV1 trait，也不提供通用“任意checkpoint转eligibility”。下列条件同时列出来源层已验证的拒绝语义与后续Agentd组合仍需完成的验收，不能把来源层通过当作整条学习路径通过。

必要验收：

1. 三种合法 Sparse 包装读取同一 numerical eligibility，保留各自定义/角色/variant 来源；同数值不同 scope/role/operation/anchor 不混同。
2. Temporal V1/V2、mixed Temporal、无 checkpoint 与 pending target 拒绝，且文件/witness/proposal registry 不变。
3. witness 回退、source frontier/writer epoch/role drift、过期 owner、错误 action/parameter mapping 拒绝。
4. 按目标Cell commit读取原历史checkpoint，更新后的current不替代过去eligibility；若接入外部action的延迟反馈，再核验独立action-owner身份和时钟映射；future/evaluation label不进入训练。
5. NDU projection/broadcast 改变、错误 modulator 值、Q24→Q32 溢出与错误 bounds 拒绝。
6. 成功仅形成既有受约束 proposal；独立 evaluator、selection、实际 payload 安装和 cold next-use 继续是单独阶段。

## 6. 与普通学习组合的另一处实际边界

PlasticityRuntimeOwnerV1 当前按值保存 ArtifactRegistry 与独占 DurableLedger；命令只有 Parameter/Topology，run 中未刷新外部 artifact owner 的 CURRENT。ArtifactRegistry 在 registry.rs 是 Vec/BTreeMap 的深拷贝结构，并非共享 live handle。Concrete resolver 同样持构造时 dataset receipt 与 registry 值。

因此“重新计算 current frontier”严格指这些持有 store 的当前值，不能扩大为已接入另一个持续变更的 production artifact/ledger owner。与普通任务共享同一 learning sink 时，需要既有设计所述 shared-owner frontier 组合：真实 owner 的只读 query/current view、每轮 dataset/resolver，保留唯一 ledger/proposal writer。不能通过第二次打开同一 ledger 或复制 registry 来宣称实时统一。

源码：[plasticity_runtime.rs](../../codex-rs/hepta-agentd/src/plasticity_runtime.rs)、[registry.rs](../../codex-rs/hepta-learning-artifacts/src/registry.rs)。

这是仍待完成的接线与生命周期约束，不属于已发布readback API的修改范围。原DEVELOPMENT规划的只读memory retrieval ranking→真实outcome→delayed correction适合作第一条窄切片；该闭环验收后再扩展跨家族长时学习和RSI。

## 7. 已发布实现与实际验证

已发布CellOwnerJournalV1::witnessed_sparse_eligibility_history调用原witnessed_history，返回私有字段的CellWitnessedEligibilityHistoryV1与逐operation的CellHistoricalEligibilityV1；每项保留原typed source、checkpoint_monotonic_micros与原Sparse EligibilityTraceSampleV1。这个时间是原Cell tick输入时间，不是外部effect dispatch、commit或反馈可用时间，不能替代真实action-owner时钟。query仍须绑定原commit frame。接口没有从public snapshot构造的入口，没有把Cell帧锚点转换成Sparse数值锚点，也没有增加训练或采用权限。

该实现完成原owner历史身份对齐与Sparse数值提取。Agentd dynamic resolver、真实outcome/credit生产者、shared frontier与采用尚未因这一局部API接通。最终实现叠加于`cd0a961152013bdd93da42261c04750ce4fcb0ea`，保留新增ProgramCell；真实文件测试覆盖Sparse/role-Sparse/mixed-Sparse、旧Cell operation经后续commit/pending后的历史读取与冷重开、Temporal/role/mixed Temporal和ProgramCell拒绝、数值digest冒充帧锚点及witness漂移拒绝。

Mac原生Rust验证在精确三crate源码投影中运行hepta-neuron全crate回归，结果为410/410 passed、0 skipped，rustc 1.96.0；13文件测试前后SHA一致。只调整workspace成员、无关patch项和未选包的nextest override，已选包的timeout/retry/group语义保持。全workspace、Agentd和其他下游没有运行，不能据此声称生产桥接已闭合。见[FINAL_SOURCE_MANIFEST.json](FINAL_SOURCE_MANIFEST.json)、[FINAL_SOURCE_INDEPENDENT_CHECK.json](FINAL_SOURCE_INDEPENDENT_CHECK.json)和[投影验证](rust_readback_validation/PROJECTION_VERIFICATION.json)。

发布提交`a9b8126b09d74db2e1088917d577de129f082508`中的13文件已全部从GitHub读回并逐字节匹配上述测试源码，见[PUBLISHED_SOURCE_READBACK.json](PUBLISHED_SOURCE_READBACK.json)。

## 8. Phase4 实际构造链的结论

固定 `babf43ee70f29270bc89db8b8c0dc7796c5d0bf3` 的实际 loader 只构造 Sparse journal 来源；descriptor 缺 Cell header/scope/operation/request/commit frame/action relation。dynamic resolver 的 current_eligibility 读取当前 checkpoint，V1 owner query 不包含 action。CellPopulationRun 的 journal 是私有按值字段，普通运行路径没有将它接入该 resolver。

普通 Decision/Outcome 的唯一 LedgerWriter 已有 snapshot、witness_frontier、verify_active_decision_binding、read_dataset_records、revalidate_dataset_snapshot、freeze_dataset；下一 admission 版本应在原 IntuitionPolicyLearningSink::with_writer 的短同步借用中使用它。旧 plasticity_host 仍要求 &DurableLedger，不能为适配而暴露 writer backend、另 open 同一文件或使用另一目录的 ledger。ArtifactRegistry 深拷贝只反映所持 registry 的 head/eligible 状态，当前所选模型必须由原选择 owner 提供。

下一次真实改动先建立原 Cell commit 与真实 Decision/action/Outcome 的可核验关系，再接上述共享 owner 读视图和 V2 CellSparseHistory resolver。完整字段、生成与核验责任、四类时钟及必要负例见 [PHASE4_AGENTD_OWNER_BINDING_ZH.md](PHASE4_AGENTD_OWNER_BINDING_ZH.md) 与 [PHASE4_SOURCE_INDEX.json](PHASE4_SOURCE_INDEX.json)。没有发布只增加 delegation 的伪完整 Phase4。


