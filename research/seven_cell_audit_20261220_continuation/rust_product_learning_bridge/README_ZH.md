# 从固定 HIA 产品算术到 Rust LEARN 参数候选：最小接线审计

日期：2026-12-20。状态：**源码接口审计及分阶段设计；没有编译、模型执行、原生调用、新数据或新评价结果。**

## 1. 结论和建议的第一切片

第一切片应当是一个真正实现 `CellUpdatePortV1` 的、范围严格固定的 **HIA Q24 信用增量 → 不可变 Q24 affine head 工件**适配器。它读取 owner 已保留的源参数和完整观察集合，调用既有 HIA 时间信用算术，把返回的真实整数增量应用到明确登记的参数坐标，保留完整原始回执，再交给既有 learning-artifacts 发布 owner。第一切片只闭合“实际计算 → 实际参数字节 → 候选”，不把它称作部署或 RSI。

后续沿已有独立评价、工件选择、feature V2 worker 和 `CellPopulationRunV1` 的新 run 路径接线；不要给 `AgentdNeuronOwner` 塞一个可变权重指针，也不要建立第二套 Python owner。真正的 daemon 后续请求使用仍要有单独的选择、加载和冷恢复验收。

选择 Q24 affine head 是为了保持原生增量与参数字节的精确对应。已有 `CellHeadV1` 提供真实参数 getter、规范 digest 和整数前向；只允许 action rows 中预先登记的坐标变化，固定 value、uncertainty、bias、encoder 和读出合同。`CellHeadV1` 的输出是 action logits/value/uncertainty，**不是** `NeuronFeatureObservationV1` 的 drive/prediction；后续 backend 必须事先声明新的读出 profile，不能直接重贴旧回执。[M03, M14]

另一个可行终点是已经存在的 `MemoryCellModelPortV1`。它消费 HMCELL3 的 Q12/int16 参数，产品 HIA 分支已有对应原生前向。因此它能少写一段数值模型，但从 Q24 增量落到 Q12 参数会增加量化合同。当前最小候选切片先选 Q24 head；如果产品负责人优先指定 memory profile，应另固定 Q24→Q12 量化、训练坐标和真实 forward 评价，不可声称是原 Q24 更新的逐字节直传。[M13, H03]

## 2. 固定源和审计范围

- main 基线：`9b849ab60cb26677831b3fcac409317093e9585e`。复用此前已取回的 49 个直接 hepta crates 的 Git blobs；本次只提取有接口依赖的文件，没有再次全仓扫描。
- HIA product 基线：`e20ab931d1ebe5c4facf218a1e08df998b90c58c`。部分旧临时源码已消失；本次按旧 `FETCH_INDEX.json` 的精确 Git blob 取回必要 native wrapper，并另外按固定 commit 读取接口文件。
- `CellUpdatePortV1` 所在文件、`AgentdNeuronOwner` 所在文件和 `CellHeadV1` 所在文件，在上述两条基线上 **Git blob 完全一致**。这三条接口可以直接作类型比较，不需要猜测分支差异。
- 全部提取字节另存 `SOURCE_EXTRACT.json` / `PRODUCT_SOURCE_EXTRACT.json`；每份有 SHA256、Git blob SHA1、原路径、行数。`TARGETED_REFERENCE_COMMANDS.json` 保留有限 crates 的精确符号查询。符号出现次数只用于寻找调用者，不能单独证明宏、泛型或其他未审 crate 中不存在调用。
- 此文没有重读所有 12,636 个 tracked 文件，也没有把先前的自动 AST 清点说成人工逐行审计。

## 3. 已有的真实接线雏形

| 源码和入口 | 当前实际行为 | 可以复用什么 | 不能据此宣称什么 |
|---|---|---|---|
| `hepta-agentd/src/objective_runtime.rs` 的 `frozen_credit_preview_v1` 分支；`objective_frozen_credit.rs::propose` | 认证签名 objective body 后，在 feature 开关开启时把显式 rows 转为 sparse eligibility/action-feedback，再调用 `accumulate_frozen_temporal_credit_q24`；返回两方向 Q24 预览 | 已有真实调用点、可见反馈 cutoff、原生时间信用接口 | 此函数没有编辑或发布参数；它内部为每个声明的 signed drive 计算新 sparse tick，不能称为从已提交生产 NeuronRuntime 日志读取历史 checkpoint [M04] |
| `hepta-neuron/src/plasticity.rs` 及 HIA `plasticity_native.rs` / `temporal_credit_native.rs` | feature 开关下调用 `codex_utils_hia_native`，解码真实 ABI 输出并核形状/范围；返回无权限的 group deltas | 原生计算、整数域、因果前缀与 typed receipt | 算术输出不是已验证的 owner 数据来源，也不是候选权重文件、评价或采纳 [H01] |
| `hepta-agentd/src/plasticity_learning_producer.rs` → `PlasticityRuntimeHandleV1` → `PlasticityRuntimeOwnerV1::run` | 真实非 test façade、bounded channel、长期持有 proposal writer/anchor/evidence resolver；当前 readiness 后进入原 host gate | daemon 生命周期、独立 owner 解析、持久提案的未知提交恢复 | façade 自身不训练、不从 checkpoint 计算统计、不选择或安装模型；目标引用查询中普通源只见内部提交方法，不能把 test 调用算作常规任务触发 [M05] |
| `hepta-learning-artifacts/src/hcsn_candidate.rs::prepare_hcsn_publication_v1` | 从实际固定格式 worker handoff 解码，核 admitted binding、完整 receipt bytes、candidate payload、dataset/runtime/lineage，返回只能经原 owner 发布的 prepared 对象 | **已经存在的 worker → 原发布 owner 适配模板** | 它硬性只接受 `TaskLossBackpropagation`，且检查完整多 cell BP 数量；不能借枚举里其他名字把 LMS、LS、局部 credit 冒充 BP [M06] |
| `hepta-infer-worker-host/src/sequence_reader_provider_v1.rs` | 真实非 test `NeuronFeatureBackendV2`，读取 immutable sequence/head，执行 `evaluate_sequence_heads_v3` 并保留实际输出、runtime 和成本 | 实际模型/参数加载、feature V2 plan、FinalUse worker | 这是已有 Reader profile；不能把本轮 λ/ω 或另一个 head 直接换进去而不改 profile [M07] |
| `cell_sequence_reader_v1.rs` / `cell_sequence_bridge_v1.rs` | 明确 scalar-axis/zero-prediction profile；实际 A Cell pending → B 授权 worker → C 数值前向 → 原 readback/commit；失败保持 pending，重试读原回执 | **已经存在的 Cell owner 与真实 worker 交接结构**，包括 async acquisition 与原单调时钟 | reader profile 不是通用七类 cell，也没有学习参数的选择切换；普通 Agentd 是否实际安装该 consumer 仍需产品启动验收 [M08] |
| `hepta-cell-population` CLI | 已有 `IdentityEncoder: SharedEncoderDriver`、真实整数 `CellHeadV1::evaluate`、journal 和旧新 request cohort pin | 本地 Rust 参数字节/冷加载功能对照 | 文件开头明说是 reference consumer，Install 不是学习资格、无普通 Agentd 激活、纯 evaluate 可重复 [M09] |

## 4. 三个 owner/port 的真实边界

### 4.1 CellUpdatePortV1 是候选接口

`propose_cell_update` 先核 definition、源 bundle、scope、source frontier、owner epoch、generation 恰加一、预算和 ordered trainable mask，再调用 `learner.propose`。候选必须精确回显请求身份，变更参数必须唯一且属于许可集，真实执行成本在预算内，权限保持 DENY_ALL。[M01]

它没有读取 dataset bytes、解析真实参数位置、持久拟合 intent、原始回执存储、独立 EVAL、artifact publication、选择、采纳或下一请求。`CellUpdateOutcomeV1::NoUpdate` 没有成本字段，因此新端口必须另外保留 attempt 完整回执，不能让一次花费了算力的 NoUpdate 在总账消失。

首版字段迁移应当逐项固定，而不是只带一个总摘要：

| CellUpdate 字段 | 实际来源与迁移规则 |
|---|---|
| `proposal_id` | owner 先持久化的 fit operation；超时恢复复用同值，不生成新 id 重算 |
| `scope` / `source_frontier` | 原 Cell scope 与真实源 owner frontier；principal 的 Digest32 与 artifact partition 的 StableId 需经既有身份绑定转换，不能拿同名字符串代替 |
| `base_bundle_digest` | 所选完整兼容 bundle 的 digest；另保留实际 source head/payload digest，三者不是一个值 |
| `dataset_digest` / `dataset_bytes` | 实际 owner 已保留、因果可见的完整 rows/receipt manifest 和确切序列化长度；追加观察、撤回或源 epoch 改变必须产生新 fit key |
| `credit_profile_digest` | 全部 TemporalCreditContract、数值规则、更新规则及 group→parameter 映射；不能仅哈希展示名称 |
| `trainable_parameters` / `trainable_mask_digest` | 原有 ordered StableId 列表及原 `hepta.cell.trainable-mask.v1` 编码；不得静默排序后借用旧 pin |
| `from_generation` / `candidate_generation` | 原 owner config generation 和恰好 +1；head/feature 的 generation binding 一并更新，新 generation 不复用旧 SharedFeatureBatch |
| `changed_parameters` | 由实际源与 candidate 参数字节逐坐标比较得出；不是照抄许可集。纯 metadata/generation 变化不算参数更新 |
| `executed_steps` | 预先定义为实际处理的可见训练配对数；native ABI 调用数、验证行、折叠行和最终 projection 另列，不能混成一类成本 |
| `elapsed_micros` / `peak_working_bytes` | 原调用实际计时与已声明内存计量合同；NoUpdate、拒绝和未知提交也进完整 attempt 账，不用 native_ns 冒充完整 elapsed |
| `candidate_artifact_digest` | 完整新 payload bytes 的 digest；head semantic digest、训练 receipt digest、发布 ACK digest 全部另存 |
| `authority` | 原 DENY_ALL；评价、选择、运行授权各由原 owner 出具自己的实际回执 |

该映射只证明类型与来源可接，不证明 eligibility 是这个 affine head 的正确梯度。首版应明确称三因子局部信用更新；数学梯度或任务收益另行证明和评价。

该 wrapper 的调用后检查只比较 scope/definition/frontier/writer_epoch，并不比较 revision/checkpoint。不可据此宣称得到训练与活跃推理状态间的全事务隔离；新 fit attempt 要固定 source 身份/epoch、完整观察 manifest、训练实现/library/ABI，并由现有 owner 的序列化边界接纳。

### 4.2 CellPopulationRunV1 已有正确的新旧 run 模型

`CellPopulationRunV1::open` 读取完整、顺序固定的 `CellJournalPartitionV1` 表；journal header 绑定该表，重新打开必须仍为原表。旧 run 始终持有原 definition/参数身份；新的选择只影响新 run。`reset_at_frontier` 是源失效后的 state reset，**不会**替换 definition，不是参数采纳函数。[M10]

因此最小部署方式是 **下一 run cutover + 显式 reset**。保持原 run 的 artifacts、clock epoch、journal、witness 和 pending；新 run 使用独立选中的完整 definition 表及新 journal/witness。不要改旧 journal header、不要用新创建的文件冒充旧 run 恢复、不要在已有 pending 请求中改权重。

### 4.3 AgentdNeuronOwner 不是 CellUpdate owner

`AgentdNeuronOwner<W,P>` 只持有 `NeuronRuntime<W>` 与 `NeuronInferenceControlPort`，`tick` 构造 `InferenceControlModelPort` 并调用既有 runtime；另有 journal rollover/recover。它没有 `CellStateOwnerV1` 实现，也没有 learner、candidate 或 deploy API。其模块注释明确构造该类型不会启动 daemon 路径。[M02]

目标是先让真正的 `CellUpdatePortV1` 与现有产品 producer/发布 owner 接通，再让新选择的真实 backend 进入原推理路径。不能写一个 `impl CellUpdatePortV1 for AgentdNeuronOwner` 把两个不同状态模型混为一体。

## 5. 必须先固定的数值与工件迁移

| 当前输出 | 消费侧输入 | 结论与最小迁移 |
|---|---|---|
| `FrozenTemporalCreditProposalV1.group_deltas: Vec<TemporalGroupDeltaV1>`，Q24 | `CellUpdateCandidateV1.candidate_artifact_digest` | 需要真实坐标映射、实际源参数校验和新 payload；receipt digest 不能当模型 payload digest |
| HIA plasticity Q24，乘法 nearest ties-even，group/global 投影已完成 | GeneratorV3 的 `ParameterPlasticitySignalV3` + Q32 toward-zero 三因子重算 | **不是同一更新法。** 不能将 final delta 改名 eligibility，再补单位 modulator/rate，使旧 generator 看似能验证 [H01, M11] |
| 真实 Q24 affine 参数增量 | `CellHeadV1` 的 i64 Q24 参数 | 参数值可直接 checked-add；必须绑定真实坐标、源 head digest、保持非许可坐标不变，并通过完整 constructor/range checks [M03] |
| 真实 Q24 affine head | `NeuronFeatureObservationV1` 的 drive/prediction | 需要独立固定并哈希 readout profile；不把 action/value/uncertainty 回执直接重命名。按照现有 scalar-axis adapter 的方式，从实际计算结果生成新 profile 的 observation [M08, M14] |
| Q24 增量 | HMCELL3 Q12/int16 tensor | 需要单独确定是否拒绝不可表示增量、或用确定舍入产生新方法；重新核 int16、偏置、matrix order 和实际前向。不能拿本轮 Q24 界证明 Q12 部署等价 [M13] |
| 本轮 typed λ/ω 工件、二维 BE 状态 | `SparseConfig` / `SparseCheckpoint` / `NeuronRuntimeConfigV1` | 不是 head 别名；当前 SparseConfig 没有该 λ/ω 模型状态合同。需要新的 typed temporal engine/checkpoint/journal profile，不能包装成假 CellCompatibilityBundle/head 后宣称接入 |
| raw fit `NoUpdate` | `LearningIterationCoordinatorV1` | coordinator 的 Training 阶段要求实际 successor candidate；其 NoUpdate 来自独立 Evaluation 或 Proposal disposition。要增加明确的版本化 TrainingNoUpdate 语义，或保留在 fit owner 的单独 attempt 账中，不能伪造候选满足旧状态机 [M12] |

一个纯算术反例足以说明 Q24/Q32 不是简单改位宽。令资格迹的 Q24 整数为 1、modulator 为 1/2、学习率为 1，未触及投影。HIA 的最后 Q24 乘积为半个整数格，ties-even 得 0；将三个数精确提升到 Q32 后，GeneratorV3 得到 raw Q32 的 128，仍是非零数。此处没有运行新样本或原生程序，只按已读算术合同作代数代入。[M11, H01]

`CellParameterBundleV1` 也不能作为万能包：它固定要求 shared_base/adapter/head 三份真实 CAS references，`CellParameterBundleOwnerV1` 当前是有界内存 owner。将两个 λ/ω 数字填到 head_digest 并不能获得它没有提供的持久性和模型语义。[M15]

## 6. 可实施的具名分阶段切片

以下文件是**建议新增/改动目标，不是本轮已实现功能**。每个逻辑模块保持小于 500 行，每阶段控制在可独立审阅的约 800 行以内；生产 HIA branch 此轮没有修改。

### A. 真实候选生成：先闭合一个 port

1. 新增 `codex-rs/hepta-neuron/src/cell_head_candidate_v1.rs`。
   - `prepare_q24_head_candidate_v1(source, source_pin, next_generation, parameter_map, native_deltas)`。
   - 输入是真实 `CellHeadV1`、其完整 payload pin、固定参数 StableId→row/column 映射及原生返回的 Q24 增量。
   - 首版限制 input width≤64、action width≤16、变更坐标≤256；只允许 action weights。bias/value/uncertainty/encoder/abstain profile 不变。参数域继续按既有 constructor 检查，不静默裁剪。
   - 输出必须含完整、确定序列化的 successor payload，payload digest 与 semantic head digest 分开；没有实际参数变化则 NoUpdate，源对象不变。
   - 重新调用 `CellHeadV1::new` 和规范 digest，不自行复制一份 head 前向实现。

2. 新增 `codex-rs/hepta-agentd/src/cell_credit_update_port_v1.rs`。
   - `HiaCellCreditUpdatePortV1::propose` 实现现有 `CellUpdatePortV1`。
   - 只消费 owner 已解析的源参数、causal observation manifest 和预先固定 `TemporalCreditContractV1`；调用原 `accumulate_frozen_temporal_credit_q24`，HIA feature 下自然进入现有 native wrapper。
   - 坐标映射绑定完整 mask、真实参数层/位置、readout/numeric profile；不把调用者提供的裸 dataset digest 当来源认证。
   - fit attempt 先持久化，再 dispatch；完整 outcome/cost/失败/NoUpdate 回执保留。已完成同 key 重试回原结果，unknown/pending 只 reconcile。评价 profile 不进入“可复用评价资格”的暗示。
   - 该端口不签评价、不得调用 selector、不自动 deploy。它的 `candidate_artifact_digest` 指向真实 payload，而非 receipt。

3. 新增 `codex-rs/hepta-learning-artifacts/src/hia_local_candidate_v1.rs`。
   - `prepare_hia_local_publication_v1(expected_binding, handoff_bytes, receipt_bytes, publish_request)`，结构复用 HCSN prepared publication，但使用**新规则标签和新版本的精确 handoff**。
   - 必须匹配 source bundle/head、dataset、parameter map、native source/library/ABI、数值 profile、完整 costs、candidate bytes、generation、update rule、owner operation。
   - `PreparedHiaLocalPublicationV1::publish` 只调用 `LearningArtifactOwnerService::publish`；重用 withdrawal/current-head/lease/recovery gate。
   - published Candidate 不等于独立评价通过或被选中。

**A 的验收出口：**真实 Rust port 生成真实、可重新解码的参数工件；source immutable；NoUpdate 和失败成本保留；publication uncertain 重试不重新拟合。A 不要求激活普通 daemon，也不能以 A 通过宣称已闭合最终产品循环。

### B. 独立评价与 governed proposal：保留原角色分离

- evaluator 读取 A 的固定 candidate payload，以同一真实 backend 比较 source/candidate；在新数据产生前固定评价协议。指标、退化门槛、成本及失败记录完整保留。
- 如果继续通过已有 `ParameterPlasticityProductRequestV1`，必须为“原生精确增量集合”增加新的版本化 generator family，并在 `plasticity_product.rs` 对该 family 验证其完整候选集合、typed mutation allowlist 和原始 native receipt。复用原独立 Generator/Observer/Evaluator、owner-frontier、coverage 和 anchor 流程；**不能绕开 V3 的重算 gate 去调用裸 append_v2**。
- 首版新 family 固定为一份真实更新候选加显式 NoChange，完整性仅针对这份预先固定单步方法。现有产品 gate 要求每个 update candidate 都有合格独立评价；更新候选失败时保留 HOLD，不能删除失败候选再把缩小后的集合称为原完整集合。
- 若选择保留 V3，则 A 必须另定义为 Q32 三因子更新方法，并证明 native 只是它声明的上游统计；不能声称保留了 HIA Q24 final-delta 方法。二者择一，不能运行后挑解释。
- `LearningIterationCoordinatorV1` 保留为收集原 owners 的真实回执，不让 coordinator 自己制造 Evaluation、Selection 或 NextUse；TrainingNoUpdate 的缺口用显式版本化分支解决。

### C. 真正参数消费器与新旧 run

- 新增 `codex-rs/hepta-infer-worker-host/src/cell_head_provider_v1.rs`，按 `SequenceReaderProviderV1` 的模式：从已选择不可变 payload 加载，冻结真实 runtime tuple，执行 `CellHeadV1`，按预先固定 readout profile 构造 drive/prediction，返回实际 observation。
- 使用现有 `NeuronFeaturePlanV2`、`NeuronMicrobatchWorkerV1::run_authorized_feature_v2` 和原 inference.control journal，保持现有 FinalUse/lease/freshness/deadline 合同。不能在 `NeuronInferenceControlPort` 内直接返回手填成功 receipt。
- 对异步 acquisition 复用 `cell_sequence_bridge_v1.rs` 已明确的职责边界：Cell pending 后取授权、原 Cell 时钟在数值前向前采样、真实 worker/control readback、原 commit。可提取其中与 Reader 无关的结构；不要复制一份“简化成功路径”。
- 真实 selector 使用 `ArtifactSelectionVerifierV1::verify` / `record_verified_selection` / `load_selected_candidate`。这些 API 只给精确加载资格，不能代替执行权限。[M16]
- daemon run-start host 在当前选中 cohort 上保存完整新定义表，创建新 run 的 `CellPopulationRunV1`；旧 run 继续原表。若用 `AgentdNeuronOwner`，则通过 `NeuronRuntimeBindingV2::new` 与 `bootstrap_bound_v2` 新建完整新 generation，绝不原地改旧 binding；它与 CellPopulationRun 是两个入口，首版应选一条，不双建状态 owner。[M02, M10, M17]
- successor 改变 head 时 `CellBundleCutoverPlanV1` 的 Preserve 条件不成立；使用显式 Reset。Migrate 需要另有真实 transform/qualification，不从旧模型资格继承。[M18]

### D. 最终产品验收，不提前宣称完成

必须在实际 Rust binary / Agentd 被显式组成的路径中保留以下证据：源数据 owner commit → 原生 fit → 实际 candidate bytes → 独立 EVAL → 原 proposal/selector → 新 run 读取候选 → 真正新进程恢复并前向。至少同时保留 ADOPT、独立 EVAL 失败 HOLD、无实际增量 NoUpdate、未知 fit/reconcile、旧 pending 请求未被改写、旧新 run 回放各自身份。验收必须计入全部实际原生调用、输入验证/折叠行、生成目标及失败成本。

## 7. 为什么本轮不提交一份“看似接通”的 Rust adapter

目前已经证明可直接复用的边界是：Q24 参数坐标编辑、CellUpdate 候选回显、原 immutable artifact publication、既有实际 feature worker、旧新 run 版本 pin。尚未固定的产品选择是 native-Q24 candidate family 的独立 admission 与实际 head readout profile。随手做一个以假 EVAL、假 GeneratorV3 signals 或假 runtime receipt 填洞的 adapter 会违反现有合同，不能算产品闭合。

因此本轮交付固定源码证据、精确输入/输出映射和具名四阶段切片；没有修改 production HIA branches、没有生成研究数据、没有编译或调用任何 native 库。下一次代码切片应从 A 开始，在源发布后进行真实 Rust 功能验证，再逐段推进 B/C/D。

## 8. 源码证据索引

下列 M 引用均指固定 main `9b849ab60cb26677831b3fcac409317093e9585e`；H 引用指固定 product `e20ab931d1ebe5c4facf218a1e08df998b90c58c`。对应字节和逐文件 pin 保存在本报告旁的两个 source manifest，根目录为 `source/` 与 `product/`。

- **M01** `codex-rs/hepta-neuron/src/cell_update.rs`：14–66 请求/结果/trait，68–147 wrapper。`cell_types.rs`：28–39 是 action candidate，不能与参数 candidate 混同；291–342 为 state owner trait。
- **M02** `codex-rs/hepta-agentd/src/neuron_runtime.rs`：模块注释及全部 `AgentdNeuronOwner` API。product 同 blob `58b196367826f87b9a0c65f7d24fd229b8d47413`。
- **M03** `codex-rs/hepta-neuron/src/cell_head.rs`：25–138 immutable shape/getters；145–221 实际整数前向；249 以后 canonical digest/shape。product 同 blob `43e2259fd71a000c953cad69b85f024e506de1e3`。
- **M04** `codex-rs/hepta-agentd/src/objective_runtime.rs`：165–228 签名认证与开关调用；`objective_frozen_credit.rs`：32–191 完整预览实现。
- **M05** `codex-rs/hepta-agentd/src/plasticity_learning_producer.rs`：23–47；`state.rs`：230–276；`plasticity_runtime.rs`：79–95、121–235、270–335；`plasticity_host.rs`：525–609、646–762。
- **M06** `codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs`：26–58 binding/outcome；95–179 prepare；182–233 原始 handoff 解码。
- **M07** `codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs`：95–153 bind；210–239 run；249–299 实际 backend。
- **M08** `codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs`：31–115 新 profile/绑定，126–161 exact prepared，273–317 实际执行及新 observation；`cell_sequence_bridge_v1.rs`：68–151 dispatch，156–220 readback。
- **M09** `codex-rs/hepta-neuron/src/bin/hepta-cell-population/{main,models,store}.rs`：main 1–11 scope；models 98–181 加载/前向/真实 IdentityEncoder；store 111–225 install/request pin。
- **M10** `codex-rs/hepta-neuron/src/cell_population.rs`：1–12、41–87、96–176；`cell_journal.rs`：46–60 frozen specs，69–117 journal open；`cell_owner.rs`：247–265 reset。
- **M11** `codex-rs/hepta-plasticity/src/generator_v3.rs`：36–59 信号与 profile，186–267 全集合生成，269–281 重算验证；`hepta-types/src/fixed.rs`：6–9、48–58 Q32 toward-zero；`hepta-neuron/src/plasticity.rs`：196–223、359–378 Q24 ties-even / global toward-zero。
- **M12** `codex-rs/hepta-learning-artifacts/src/learning_iteration_types.rs`：各 stage/Training/NoUpdate/NextUse；`learning_iteration.rs`：197–236 next_stage，377–418 Training/Evaluation/Proposal 验证；`learning_iteration_scope.rs`：固定范围不允许任意 state semantics 变更。
- **M13** `codex-rs/hepta-neuron/src/memory_model.rs`：37 数值 profile；77–118 原始 HMCELL3 codec；222–262 真实配置/字节核对；278–360 实际模型端口。
- **M14** `codex-rs/hepta-infer-core/src/neuron_feature.rs`：20–31 request，84–121 observation/receipt；`hepta-infer-worker-host/src/neuron_feature_plan_v2.rs`：36–95 complete plan；`neuron_feature_control_v2.rs`：33–46 backend，79–122 原 worker dispatch，128–181 原 readback。
- **M15** `codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs` 和 `cell_parameter_bundle_owner.rs`：固定 3 component/CAS ref、源继承/重新初始化约束及内存 owner。
- **M16** `codex-rs/hepta-learning-artifacts/src/owner_service.rs`：39–59 owner/publish inputs，100–150 reopen，285–311 publication；`selection.rs`：265–366 verified selection，371–412 lifecycle selection，417–426 pinned load。均保留原身份/withdrawal/角色合同。
- **M17** `codex-rs/hepta-neuron/src/runtime_types.rs`：139–196 runtime/native tuple；`runtime_binding.rs`：54–96 V2 full binding；`runtime_bound.rs`：14–73 fresh/recover bound generation。
- **M18** `codex-rs/hepta-learning-artifacts/src/cell_bundle.rs`：223–293 cutover Preserve/Reset/Migrate 条件，295–330 readback validator。
- **H01** `codex-rs/hepta-neuron/src/plasticity.rs`：feature-gated native aggregate/project；`plasticity_native.rs` 全文；`plasticity/temporal_credit_native.rs` 全文。此处属于实际 Rust ABI 调用 wrapper，本文未执行它。
- **H02** `codex-rs/hepta-neuron/Cargo.toml`：14–23 hia-native 开关；`codex-rs/utils/hia-native/src/lib.rs`：安全 slice 边界及 feature exports。既有单独 temporal-credit borrowed cfg 问题另有先前审计/patch，本轮不重复修改。
- **H03** product `codex-rs/hepta-neuron/src/memory_model.rs` 与 main 的精确 diff，以及 `memory_model_native.rs` 全文：native feature 保留实际 int16LE payload bytes，按 dot/clip/logits 三阶段执行。此轮已按旧固定 blob 取回并精读 wrapper；没有把旧 HIA资格执行当成本轮新执行。
