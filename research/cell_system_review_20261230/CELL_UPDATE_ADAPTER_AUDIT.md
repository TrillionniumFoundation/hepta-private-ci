# 冻结训练行 → 实际 head 工件 → CellUpdate：最小适配路径审计

审查日期：2026-12-30。审查者：cell_neuroscience。本报告为只读源码审计和接口建议，没有修改生产/测试代码，没有运行模型、训练、实验或编译。建议名称均明确标作新增设计，不代表已存在或已安装。

固定来源：main `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`；本轮工作树基线 HEAD `76c27c9f4eaaef35b37c26a02ce45646fe375446`；donor `0cc431a7592f3a6c322dce02d26cbe3b7a8ff785`。上述 main 与 HEAD 在本报告涉及的训练、工件、plasticity 核心中相同；HEAD 另有 CellPopulation 的泛型 propose_update 入口及对应测试，应保留，不能被较旧 donor 覆盖。ObjectiveStart 和 typed-worker 并行修改不属于本报告修改范围。

## 1. 结论与可以立即安排的工作

**可以实现一个真实、范围很小的 head 更新适配器，无需新建权威 owner，也无需先训练新的基础模型。** Donor 已有从具体训练数值计算参数增量、构造完整新 head 字节并校验的求解器；main 已有 CellUpdate 的 generation/frontier/mask/fence 边界、真实 ledger 取数、现有 artifact 发布服务和 plasticity 约束。正确工程切面是把这些接口组合起来，而不是重新设计一套学习系统。[M1][M2][M3][M4][D1][D2]

不过，“只实现一个返回 Candidate 的 trait”与“可供真实宿主使用的完整生产路径”仍有区别。还需把三份实际宿主材料接入构造边界：**冻结行的真实来源和投影、parameter ID 到 head 坐标的明确绑定、训练工作量的真实计量**。三者目前不能由非零 digest 或测试 fixture 代替。在审计的 main/donor Rust 路径中，CellUpdatePortV1 的实现仍只有测试实现；HeadTrainingRowV1 在 main 的实际构造点为测试及例子，donor 增加的是数值 proposal 接口和测试，没有增加生产行生产器或 CellUpdatePort 实现。[M1][M5][D1]

建议 root 可以先协调以下独立范围：

1. 精确移植第 3 节的 5 个 donor 数值源文件和 4 处接入增量，保留当前 main 的 CellPopulation 更新入口；不整包覆盖 neuron/intelligence。
2. 在既有 Agentd 组合层增加一个私有构造的 CellUpdatePortV1 adapter，借用宿主材料，返回实际 canonical head bytes 所绑定的 proposal；它不持有新数据库、签名者或发布权。
3. 按既有 shared_terminal_publication 的模式绑定这些 head bytes 到 LearningArtifactOwnerService。先通过 CellUpdate 外层 fence，再由原 owner 发布、读回；返回明确的 publication receipt，不能只返回一个无法读取的 digest。
4. 将缺少真实投影、地址映射或计量的情况明确拒绝。这个有限失败结果可以验证边界，但不能被记为 E3 的真实任务学习闭环已经完成。

这里的“小”指新增组合层窄、复用既有实现，不等于所有宿主条件已经齐备。原 LearningIteration 的完整成功还要求独立评价、选择和下一任务使用，均不应塞进训练器来制造闭环。[M6]

## 2. main 已经有什么：可直接调用的边界

| 现有位置 | 已有 API / 实现 | 对适配器的实际用途和限制 |
|---|---|---|
| neuron/runtime | CellUpdatePortV1::propose；propose_cell_update；HEAD 的 CellPopulationRunV1::propose_update | 外层核验当前定义、整 bundle、generation 严格 +1、source frontier、可训练 mask、候选 changed IDs、预算以及调用后 writer fence。不会读取工件、验证训练真值或自动 adopt。 |
| neuron/head | CellHeadV1；canonical_cell_head_digest_v1；HeadLearningContractV1；HeadStatisticsV1::from_rows | 已有不可变 Q24 head 和精确 Gram/RHS。Contract 绑定 encoder、feature schema、normalization、target units、objective、prior、generation 和有序 action IDs。它明确不是数据来源认证。 |
| learning/ledger | LedgerWriter::freeze_dataset；read_dataset_records；revalidate_dataset_snapshot | 冻结实际 owner 的数据集；读取当前仍有效的记录；训练/发布前检查纠正或撤销。read_dataset_records 对来源记录数设 4096 上限。 |
| learning/operator | freeze_terminal_cell_from_owner_v1；fit_terminal_cell_from_owner_v1 | 已从真实 authenticated decision/outcome 派生 selected action 和 terminal scalar target，拒绝异质 state/objective/action set、未来或非终局结果、缺失配对。当前是常状态终局值表学习，不能直接当通用 head 特征训练器。 |
| learning/operator | fit_tabular_operator_strict_controlled_v3；WorkControlV1 | 已有训练循环内的 deadline、取消和 operation 上限。该控制器不是时间/内存成本收据；donor coordinate 尚未使用它。 |
| learning/plasticity | ParameterMutationPolicyV1；authorize_parameter_mutation_v1；ParameterDeltaV2 | 已有 selected artifact/window、parameter/layer、LearnableParameter、增量上下界核验；没有 head 坐标映射。Pure candidate materializer 不自行执行此授权。 |
| learning/artifacts | LearningArtifactManifestV2；admit_manifest_at_withdrawal_head_v3；LearningArtifactOwnerService::publish | 可发布真实 Parameters payload，保留 dataset lineage、训练代码、runtime/device/profile、withdrawal、signed CURRENT 和原 writer lease。已有持久 payload→registry→witness→ack 路径，无需新 artifact owner。 |
| artifact 只读路径 | load_pinned_candidate；RevalidatingCandidate；ArtifactOwnerCurrentReaderV1；current_registry_view / revalidate_current_registry_view | 可检查完整 manifest、真实字节、当前 registry 和撤销；类型解码仍需 donor head codec。仅 load 一个旧 snapshot 不证明当前仍可用。 |
| Agentd 现有组合 | AgentdSharedReplayHostV1；PreparedTerminalPublicationV1 | 已有“真实来源→训练→发布→当前源再核验→冷读取”的窄终局值模式可照用。其训练工件是 tabular Policy，不是 CellHead，更不是 runtime bundle。 |

来源分别为 [M1]–[M12]。MODULES/CARGO_BINDINGS 将 learning.operator、learning.plasticity、learning.artifacts 保留在原 owner；operator 明确没有 production_write / online_current_artifact_mutation 权，artifact owner 负责不可变存储。新增 adapter 是这些 owner 的组合消费者，不需要第四种训练权威。[M13]

### 一个容易漏掉的具体差别

verify_tabular_operator_plan_v2 会验证 DatasetSnapshotReceiptV3 的自洽、dataset/objective identity 和 exact evidence membership；**这并不从那些记录重建调用者提供的 target 数值**。owner_terminal 的 freeze 函数则确实读取 owner records 并派生 target。新的 head adapter 应参考后者的来源边界，而不能复制前者的 membership 检查后就把任意 features/targets 标作 owner-authenticated。[M3][M4][M14]

## 3. donor 的最小依赖闭包

当前 main 缺少 canonical head decode 和 paired analysis，单独拷贝 cell_head_candidate / coordinate 会缺符号。完整但窄的数值闭包如下：

| 类型 | donor 文件 / 增量 | 用途 |
|---|---|---|
| 新源文件 | neuron/src/cell_head_codec.rs | 严格解码现有 head digest 的完整 preimage；分配前校验长度/形状；拒绝非规范尾部。 |
| 新源文件 | neuron/src/cell_head_analysis.rs | 对合法 feature box 给出每行值域及成对差界；保留完整 base/candidate identity。 |
| 新源文件 | intelligence/src/cell_head_candidate.rs | 明确 typed address + ParameterDeltaV2 → next-generation head；拒绝 ID/address 别名及非精确 Q32→Q24 增量。 |
| 新源文件 | intelligence/src/cell_head_coordinate.rs | 从训练行重建精确统计量，求一个 Action weight/bias 坐标的有界整数最优步，再 materialize/decode/analyze。 |
| 新源文件 | intelligence/src/cell_head_coordinate_evaluation.rs | 使用真实、各自 generation-bound 的 SharedFeatureBatch 对原冻结行计算实际 trunc0 loss。 |
| 小修改 | neuron/src/cell_head.rs | 增加 canonical_bytes，复用原 digest 的 encode_head；只扩大内部 scale 常量可见性。原 head identity 算法不换。 |
| 小修改 | neuron/src/shared_encoder.rs | MAX_SHARED_FEATURE_Q24 仅扩大为 pub(crate)，供 analysis 使用。 |
| 小修改 | 两个 crate 的 lib.rs | 只加入上述 module / export。 |

应带入相应 codec、analysis、candidate、coordinate 测试以及 cell_head 的 digest 等价回归。allocation probe 是可单独选择的资格验证；本报告没有运行它。两个 crate 已有这条数值路径所需的 neuron/plasticity/types 依赖，基本数值移植不需新增 Cargo 依赖。若直接在 intelligence 引用 WorkControlV1，则会新增 bellman-operator 依赖；可以让已有 Agentd 宿主承担控制组合，避免无必要的依赖扩张。[D1]–[D5][M15]

不要从 donor 覆盖 cell_population.rs：donor 比当前 HEAD 少 propose_update 的增量。也不要把 donor 的 model pin、Pendigit 例子或其他学习协调改动一起带入本次适配器。[M1]

### 求解器到底学了什么

HeadStatistics 的特征/目标是 Q24、单位样本权重，最后附加 bias=1。Coordinate 求解器以重建的 Gram/RHS 和 base 参数求单坐标未正则化平方误差的整数最优步，再与请求 delta 区间、参数/全 feature box 输出界和输出变化 budget 相交。非零且 surrogate 改善才产生下一代 head；NoSignal、NoChange、SurrogateNotImproved 不制造 successor。[D1][M5]

限定条件不能删：HeadLearningContract 的训练 feature_width 上限是 64，而 CellHead 本身允许 4096；这个 learner 不是所有合法 head 的通用训练器。它只支持 Action weight/bias，不支持 Value/Uncertainty 坐标；prior_digest 不表示已加入数值正则项；parent 必须在整个合法 feature box 上满足输出界。这些拒绝是实际 profile 限制，不应通过放松 core gate 来假装覆盖七族所有能力。[M5][D1][D4]

Surrogate 改善不等于真实 trunc0 loss 改善，更不等于 held-out 任务提升。已有 evaluate_cell_head_coordinate_rows_v1 要求 base/candidate 两份各自 generation 的真实 encoder batches，检查数值特征与冻结行完全相等，再返回实际 loss。没有这些 batches 时可报告数值 proposal，不能伪造新 generation 的 batch 来宣布实测改善。[D3]

## 4. 推荐的最小执行路径

### 4.1 适配器放置和输入

建议新增一个 Agentd 内部、无 writer 的 adapter，例如 **AgentdCellHeadUpdateAdapterV1（建议名称）**。其构造只允许既有宿主组合完成，保存以下不可变材料；不开放“任意 digest + Vec 就标作生产认证”的构造器：

- 当前 admitted CellDefinition / CellCompatibilityBundle 以及真正读取的 base head bytes、完整 manifest、当前 artifact view；保存 bundle→head component 的实际关系。
- 与该 head 一致的 HeadLearningContractV1、按冻结顺序的 HeadTrainingRowV1，以及 owner-derived source projection / feature receipts。保留 dataset digest 与 ordered rows digest 两种身份。
- 原 control/learning 宿主提供的 parameter mapping：每个 parameter_id、layer_id 明确对应 Weight{row,feature} 或 Bias{row}；包含 base head/layout 与 action ID 顺序绑定、mutation policy 和 proposal window。
- 完整 admitted CellUpdateRequestV1 的冻结副本；只接受完全相同的 request，避免 proposal_id、scope、credit profile、预算或 trainable mask 在构造后被换掉。
- 宿主训练控制及真实计量接口。缺少计量能力时不产出可被称作 measured 的 Candidate。

这些是新增组合输入，原数据、policy、artifact、Cell state owner 都不改变。可把纯数学执行留在 intelligence，把真实源读取和 artifact 发布留在 Agentd/原 owner。不要为了让通用 port 可构造而再定义一个可自签信任的“Head owner”。[M1][M3][M8][M11][M12][M13]

### 4.2 单次 proposal 的顺序

1. 宿主读取当前 head / 训练来源与 policy，冻结它们和完整 request；固定一个已有规则授权的坐标。第一版限一个坐标，避免引入 coordinate search / 多候选选择语义。
2. 由 CellPopulationRunV1::propose_update（或原 propose_cell_update）进入。保留它已有的定义、role update mode、generation、mask、frontier、parent fence 检查。
3. Adapter 检查冻结 request、base head、contract、row provenance 和地址映射；调用 authorize_parameter_mutation_v1 校验真实 selected artifact/window/rule。不是拿整 bundle digest 盲目替代 policy 原来指向的 artifact digest。
4. 真实计量从规定边界开始。运行 HeadStatisticsV1::from_rows → propose_cell_head_coordinate_v1；后者会再次重建统计量校验一致性，这第二次工作也必须计入成本。第一版只求解一次，不能把失败搜索漏掉。
5. NoSignal/NoChange/SurrogateNotImproved 返回 NoUpdate，保留尝试原因与真实成本 sidecar。Proposed 时保存 candidate.canonical_bytes、由字节计算的 content digest、真实变化坐标、训练绑定与计量；不修改 live head。
6. 构造 CellUpdateCandidateV1：request identity 原样绑定；changed_parameters 仅包含那个实际非零变化的获准 ID；executed_steps/elapsed_micros/peak_working_bytes 来自真实计量；authority=DENY_ALL。candidate_artifact_digest 绑定保存下来的 head payload，不能是任意标签摘要。
7. 外层 CellUpdate 重新检查 owner 的 scope/definition/source frontier/writer epoch。失败则丢弃 prepared payload，不发布、不改运行版本。
8. 宿主提取与返回 candidate 精确相配的 prepared bytes，再次检查 dataset、来源使用许可、policy/current artifact、时钟。按第 5 节使用现有 artifact service 发布并冷读校验；只有收到真实 receipt 才报告 durable artifact。

内部 propose 返回的是已具体化、待原 owner 发布的候选。对外宿主结果应区分 **prepared** 与 **published**，否则一个只有内存字节的结果会被误读为已持久交付。可以让包裹原调用的宿主函数最终返回 candidate + publication receipt；不必改变 CellUpdatePortV1 的既有 trait。[M1][M8][M12]

这条路径也不应在控制热路径持有跨训练的长锁。遵循现有慢学习作业的调用位置；训练前后以原 owner 重新验证 currentness。跨 owner 发布后若来源失效，应像 SharedTerminalPublicationAcknowledgedSourceUnavailable 一样保留真实 ack，同时拒绝 usable consumer，不能把已发生的 durable 写入当作没有发生。[M12]

## 5. 工件发布和 identity：哪些 digest 绝不能互换

| identity | 应当绑定什么 | 不允许的替代 |
|---|---|---|
| request.base_bundle_digest | 当前 CellDefinition 真正 admitted 的完整 runtime compatibility bundle | base_head.head_digest、模型名称、训练代码 hash。 |
| base/candidate head_digest | canonical head 字节，含 cell ID、generation、encoder、形状、权重、bias、threshold | 单独参数数组 hash 或兼容 bundle digest。 |
| dataset_digest | 原 ledger 冻结数据集；有其 correction/revocation/inclusion 等上下文 | donor 的 ordered rows digest。 |
| rows_digest | contract + 有序 sample identity + 实际 feature/target 数值 | source record membership、样本数或任意字符串。 |
| trainable_mask_digest | 原请求中有序 ID 列表，使用 CellUpdate 的现有域和长度编码 | address map hash；擅自重新排序后的 mask。 |
| credit_profile_digest | 原学习宿主冻结且能取回的实际 credit/profile 定义 | coordinate 的 evidence_digest、update_rule_digest 或任意非零占位；这些字段不是同义词。 |
| parameter binding | 原 owner 给定的 ID/layer → typed address 和 action semantics | 从 ID 文本猜第几个参数；把 action 顺序当不重要。 |
| candidate_artifact_digest | 本次真正保留/发布的 head payload content digest | 整 successor bundle digest；尚不存在文件的任意非零摘要。 |
| manifest/runtime/device/code pins | 实际执行和发布时的真实配置、代码与设备 | head digest、预算值或测试占位 label。 |

Donor 的 head canonical bytes 正是现有 head_digest 的 preimage，因此 **candidate_artifact_digest 等于新 head digest 可以成立，但其含义是 head payload 的 content identity**；这不授予它 runtime bundle 的含义。[M1][D2][D5]

发布采用现有 LearningArtifactManifestV2，kind=Parameters、provenance=DatasetDerived。payload、bytes_digest、encoded_size_bytes 必须逐项等于 prepared bytes；source_dataset_digests、objective、generation、predecessor、训练代码/profile 和 lineage 都来自真实输入。按原 admit_manifest_at_withdrawal_head_v3 和 LearningArtifactOwnerService::publish 执行；signed_current_head、writer lease、trust 和 storage binding 由既有宿主提供，adapter 不创建签名权。[M8][M9][M12]

现有 PreparedTerminalPublicationV1 已展示适当模式：先比较完整 manifest 与实际 encode 的 bytes；publisher 只借用现有 owner；读取时 support_digest 对应完整 V2 manifest digest，而不是 dataset digest；保留已 acknowledged 但来源后来失效的状态。新增 head 版本可以复用这一结构，不应强行把 head bytes 当作现有 tabular Policy codec 的输出。[M12]

**CellParameterBundleOwnerV1 不是这条路径的现成持久服务。** 它当前保存 Vec/BTreeMap 中的组成记录与 CAS receipts，不实际持久保存参数 bytes；其 CellComponentModeV1 只有 Cloned/Reinitialized，不能为了表达一次训练增量而不加说明地称其为 clone。使用它并不能替代 LearningArtifactOwnerService 的真实 payload 发布。[M16]

若后续需要 successor runtime bundle，应从原 bundle 的真实 composition 构造 CellCompatibilityBundleV1，绑定新 heads component、dataset/update_rule/evaluation_profile lineage 和 rollback predecessor。单 head profile 才可能直接让 heads 等于该 head 的 content digest；多 head composition 必须重新计算真实组合。head 替换也不能沿用 Preserve cutover：现有 prepare_cell_bundle_cutover_v1 要求 Preserve 的所有 components 完全相同，变化时需原 owner 的 Reset 或经资格验证的 Migrate。此步骤不属于纯 CellUpdate candidate。[M6][M17]

## 6. 必要的原 owner API：哪些已经存在，哪些最小补齐

| 需要的宿主能力 | 已有具体接口 | 最小补齐建议；当前没有的材料 |
|---|---|---|
| 从真实经历取目标 | LedgerWriter::read_dataset_records；freeze_terminal_cell_from_owner_v1 | 在既有 learning.operator / Agentd 源适配层增加 **FrozenHeadTrainingRowsV1（建议类型）** 的私有构造：从真实记录与 encoder feature receipts 构造，不从外部任意 Vec 授予 authenticated 标记。 |
| 训练行值域/单位/目标含义 | HeadLearningContractV1 | 宿主提供实际 encoder/schema/normalization/target-unit/action-order/objective/prior profile；仅填写这些字段的 hash 不能证明语义。 |
| 真实 feature 数值 | SharedEncoderOwnerV1::encode_for_cells；CellInputEncoderV1；真实批次 getter | 尚未找到把这些实际特征与 ledger terminal outcome 按 episode/sample 联结并冻成 HeadTrainingRow 的非测试生产投影。需要原宿主完成关联和来源保留。 |
| 当前 base head 读取 | 原 artifact current-view / pinned-load API | 增加已有 host 的 **读取并验证 head component（建议 helper）**：严格 decode + 实际 bundle/manifest/encoder/generation 绑定；无需新 store。 |
| 参数地址和可变范围 | ParameterMutationPolicyV1 / authorize_parameter_mutation_v1 | 增加原 control/learning profile 中的显式 **HeadParameterBindingV1（建议类型）**；绑定实际 head/layout 和 ID→typed address。Policy 现有字段不含这个映射。 |
| credit profile 的真实内容 | CellUpdate 当前只有非零检查和返回值相等检查 | 在宿主材料中携带原 learning owner 实际冻结的 profile，核对 bytes/profile identity 与语义。审计范围未发现该字段的生产读取/解码 API；不能在 adapter 中生成一个 label hash 来充数。 |
| 真正生成参数 | donor coordinate/materializer | 移植第 3 节即可，支持范围按原有 action-coordinate profile；不必再发明一个神经优化器。 |
| 训练成本 | WorkControlV1 及宿主已有时钟机制 | 增加/接入实际 **训练计量（建议接口）**。当前未发现可直接给 coordinate 返回 per-call peak_working_bytes 的生产实现。只声明一个 mock trait 不算补齐。 |
| 候选持久发布与冷读 | LearningArtifactOwnerService::publish、acknowledged_publication_receipt、load_pinned_candidate | 新增 head payload 的精确 prepare/readback 组合；调用者仍须提供现有 signer/lease/trust/current head 和真实 runtime/device/profile。 |
| 采用和下一任务消费 | LearningIterationCoordinator、原 evaluator/plasticity/selector/state owner | 此次 adapter 不获得这些能力。需真实独立评价结果、完整 bundle、原 owner cutover、下一任务 committed receipt。 |

上述“没有材料”指固定源码和本次审阅没有查到对应生产行生产器/地址映射/计量产出，并不声称用户所有远端环境都没有这些资产。本轮没有枚举凭据或私有训练数据，更没有为通过门限生成它们。[M1]–[M17]

### 可以复用真实 terminal learner，但不能伪造多动作标签

owner_terminal 的 FrozenTerminalCellV1 内部 plan 私有，只公开 dataset 和 sample_count；其 target 来源真实，但每个 episode 只知道 selected_candidate_id 对应的 terminal value。HeadTrainingRowV1 则要求 action_ids.len() 个目标值。**不能给未观察动作补 0，就声称得到了真实完整监督行。** 同理，FixedQ32 outcome 不能无声明地截断成 Q24；须由固定数值 profile 规定精确拒绝或量化规则，并纳入身份与误差预算。[M4][M5]

如首先使用这一现有真实来源，有两条明确工程选择：

- **完整 head 行路线：** 原宿主已有实际每动作 target 和真实 feature traces 时，增加上述 frozen-row factory，直接使用 donor coordinate。它最接近当前 donor profile。
- **窄终局值路线：** 保留现有真实 selected-action 观测语义，在 learning.operator 增加只读、不可重标的 frozen observation 投影；针对已观察 action 定义显式标量 coordinate profile，或将真实拟合得到的常状态均值按固定 Q32→Q24 规则映射到获准的 bias 坐标。不得把其他动作目标、完整 feature dependence 或保持参数继承的效果凭空补出。该路线需要一个明确数值/语义 profile，不是目前 donor 接口已经完成的能力。

第二条路线可更早接触真实 owner 数据，但只证明常状态终局值更新。它不能被包装为任意复杂任务 head、世界模型训练、七族全部能力或 RSI 已完成。

## 7. 成本与失败必须有真实语义

CellUpdate 外层检查 dataset_bytes > 0、executed_steps > 0（Candidate）、elapsed/peak 不越预算，但**没有测量这些值，也没有要求 elapsed/peak 非零**。因此测试 double 填 0 可能通过结构检查，生产 adapter 不可据此声称零成本。WorkControlV1 的 checkpoint 只实施 deadline/cancel/operation 上限，也不生成内存或 elapsed receipt。[M1][M7]

建议计量合同固定如下：

- dataset_bytes：实际冻结数值 payload 的完整编码大小，保留编码/profile 定义。不能混淆存储编码大小、Vec 容量、source ledger 文件大小或样本数。
- executed_steps：实际执行的 coordinate 求解次数，第一版为一次尝试；重复统计重建、遍历/比较的 operation 数另行保留，不应把一遍 coordinate 说成没有读取 N 行的成本。
- elapsed_micros：真实单调时钟覆盖声明的训练区间，包括实际统计构造、proposal、codec 和检查；若编码/特征提取在区间外，也必须在端到端成本中另记，不能遗漏。
- peak_working_bytes：由现有宿主的实际隔离工作单元/分配计量获得。仅加总参数长度不能包含 BTreeSet、Vec、编码副本等临时开销；预算上限或解析内存上界不能标作实测峰值。进程历史 VmHWM 也不能通过简单相减冒充本次调用峰值。
- NoUpdate、超时、取消、被外层 fence 拒绝的尝试仍记录已耗工作。没有候选不等于零步/零成本；参数不变时不推进 generation。

Donor coordinate 没有循环内 WorkControl checkpoint。若允许接近其最大 65536×64 统计规模，仅在调用前后查看 deadline 无法提供及时中止保证。可增加 checked 数值执行 variant，把宿主控制接入统计/求解的适当循环，或由已有隔离资源运行边界实施硬限制；不能把最大可运行规模减小就自动宣称所有 deadline 已得到证明。第一版应明确自己的更窄准入上限和计量范围。[D1][M5][M7]

现有 LearningIterationObservationV1 的 Training 要求一个 candidate bundle，尚不能直接记录“训练尝试但无候选”。Donor 另有 TrainingRetained/RetainedModelEvaluation 及 no_candidate 模块，可单独审阅移植；它们不是 coordinate 数值编译依赖。若要把 NoUpdate 接入完整持久学习协调，需采用这种真实 retained 分支或等价原 owner API，不能构造一个 generation+1 的空 head 来填 Training。[M6][D6]

## 8. 推荐实施分段和有意义的验证

| 分段 | 可交付物 | 结束条件与不能声称的内容 |
|---|---|---|
| A：数值闭包 | 精确 donor 移植 + 单坐标 adapter 的 prepared head bytes | 行数值变化确实改变计算结果；权重/字节精确对应；NoSignal 保留 base。可关闭“没有真实参数生成接到 port”的代码缺口，不能称真实宿主已配置。 |
| B：原 owner 材料 | 实际 frozen-row factory、head binding、parameter map、计量 | 拒绝同 digest 不同值、错误 target/action/feature 来源、地址别名、错误 generation、撤销；成本来自真实执行。达到可调用生产适配路径的条件。 |
| C：现有 durable artifact | Parameters manifest / payload 发布、ack、冷读 decode | bytes/manifest/lineage/current view 一致；旧请求重试读已有 ack；来源失效保留 truthful ack 但不发可用句柄。关闭真实工件交付缺口。 |
| D：评价、采用与下一任务 | 真实 evaluation + 完整 bundle + 原 state owner cutover + 下一任务 receipt | 这是 E3 更完整的闭合范围。不能用 A/B/C 的 pass 直接替代，也不能只把候选 head digest 填入 runtime bundle 字段。 |

若安排实现，优先选择以下必要回归，不重复跑模型来验证结构逻辑：

1. 已获准真实数值输入经 adapter 后，差分 head 参数与 typed coordinate 完全一致；修改训练 target 后结果按真实求解改变，而非请求 digest 决定固定输出。
2. 相同 sample/evidence ID 下的 feature/target 被换掉、行动顺序被置换、参数 ID 被重映射，均在生产绑定层拒绝；单独通过 HeadStatistics 不算来源验证。
3. NoSignal / NoChange / 非改善路径不生成 successor，保留真实尝试成本；candidate generation 不前进。
4. 外层训练前后 source frontier / parent fence 改变时不发布 prepared artifact；role 的 InferenceOnly 仍拒绝。
5. 超预算、取消与缺失真实计量不产生成功 Candidate；失败搜索/统计重建工作不会被漏记。
6. 真实原 artifact owner 发布与重新打开 payload；严格 decoder 拒绝损坏、错误 head pin、长度和尾部；manifest 中 runtime/bundle/bytes 身份不互换。
7. Published 后来源或 registry currentness 变化时，保留真实 publication receipt，同时拒绝可用 consumer；幂等 ack 不导致重新训练。

本报告没有执行这些验证。它给出的是可直接交给实现者的边界和验收目标，不提供“全量复现”“默认装配已完成”或“所有 blocker 已闭合”的结论。

## 9. 对 E3 的准确判断

目前不是缺少任何可用 learner：main 有 owner-derived tabular terminal learner，donor 有真实 integer head-coordinate learner。**可闭合的下一步是将后者与现有 CellUpdate / artifact owner 做小范围真实材料适配，并保留前者的来源验证方式。**

若宿主尚未给出完整 head 训练投影、参数坐标 profile 或成本读取能力，最有用的工作是实现并验证这些已有 owner 的窄 API，以及 prepared/published 两阶段结果，而不是继续添加 abstract learner 名称、测试赋权或伪造 bundle。它们一旦具备，就可以不改变权威拓扑地跑真实 bounded head 更新；若要进一步证明多代任务改善或改进器本身改善，仍须独立实验和下一任务消费证据。

## 源码索引

[M1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-neuron/src/cell_update.rs
[M2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-neuron/src/cell_population.rs
[M3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-ledger/src/production.rs
[M4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-bellman-operator/src/owner_terminal.rs
[M5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-neuron/src/head_learning_contract.rs
[M6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
[M7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-bellman-operator/src/work_control.rs
[M8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-artifacts/src/owner_service.rs
[M9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-artifacts/src/closure_v2.rs
[M10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-artifacts/src/pinned.rs
[M11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs
[M12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-agentd/src/shared_terminal_publication.rs
[M13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/docs/modules/MODULES.json
[M14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-bellman-operator/src/dataset_bound.rs
[M15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-intelligence/Cargo.toml
[M16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs
[M17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76c27c9f4eaaef35b37c26a02ce45646fe375446/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs
[D1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cc431a7592f3a6c322dce02d26cbe3b7a8ff785/codex-rs/hepta-intelligence/src/cell_head_coordinate.rs
[D2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cc431a7592f3a6c322dce02d26cbe3b7a8ff785/codex-rs/hepta-intelligence/src/cell_head_candidate.rs
[D3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cc431a7592f3a6c322dce02d26cbe3b7a8ff785/codex-rs/hepta-intelligence/src/cell_head_coordinate_evaluation.rs
[D4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cc431a7592f3a6c322dce02d26cbe3b7a8ff785/codex-rs/hepta-neuron/src/cell_head_analysis.rs
[D5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cc431a7592f3a6c322dce02d26cbe3b7a8ff785/codex-rs/hepta-neuron/src/cell_head_codec.rs
[D6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0cc431a7592f3a6c322dce02d26cbe3b7a8ff785/codex-rs/hepta-learning-artifacts/src/learning_iteration_no_candidate.rs
