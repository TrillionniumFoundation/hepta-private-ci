# HCSN 直接赋权产物的准入与生产接入方案

**历史状态说明：** 本文件保留 artifact 资格执行前的源码审计与实施计划。
随后本轮已实际完成 DatasetIndependent 发布、跨进程冷 pinned 加载、逐次
CURRENT 校验及有限消费者资格，见[实际发布与冷消费报告](constructed_artifact/REPORT.md)。
下文“S2 待实施”和“本轮未执行 owner 实验”均为撰写时状态；尚未覆盖的生命周期
负例、完整 stateful CellKernel、后继 bundle/cutover 与 Agentd next-use 仍需分别验收。

审计日期：2026-12-29。性质：只读源码调查与可分阶段实施的设计；本报告没有修改 Rust，没有调用真实 publisher/selector，没有采用生产模型，没有伪造 dataset、optimizer step、训练回执或评估身份。

## 1. 结论

**现有仓库已经能够合法登记、固定加载并只读消费零优化步构造的普通 artifact；首选复用 `DatasetIndependent` 与现有 artifact owner。现有 Cell 更新和完整自迭代协议尚不能诚实表达这种构造流程，需要新增明确的 construction profile。** 两者不是同一个接入阶段。

最小路线为：先把真实赋权程序和真实权重封装成带构造来源的不可变 payload，走现有 `LearningArtifactManifestV2` → withdrawal-bound admission → `LearningArtifactOwnerService::publish` → authenticated CURRENT → pinned read-only consumer；随后再增加 Cell 专用构造提案、带构造来源的 bundle/cutover 和完整 next-use 观察。**不要删除 `CellUpdatePortV1` 的非空 dataset / 非零训练步检查。** 该 V1 是明确的学习数据提案协议，适合作为保持不变的兼容路径。[S1][S2][S3][S4][S5]

必须更正一个容易扩大化的说法：PFT boundary publication **没有要求** `accepted_outer_steps > 0` 或 `attempted_linear_solves > 0`；真实的已收敛零外层步结果在计数关系上可以通过。但它仍要求真实 `DatasetDerived` 来源、非零 solver budget、2–16 个实际参与 owner，以及 solver/linear/forward/worker 证据，不能用它替代无数据、无该求解协议的纯知识构造。[S6]

## 2. 固定版本与证据范围

- 逐文件审读固定于 `hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`，本地目录 `/tmp/hcsn_85cbbb4d4f72/hepta-current`。
- 根代理提供的组内固定比较：`4d328bcb..24bc6b3d7f50cb6fad647b50b2218c488c79b545` 仅新增 `tools/hcsn/cell_graph_20261229/` 下 4 个研究文件、497 行，未改变本文涉及的生产接口；因此该 delta 不改变本报告结论。本文没有重复获取这个比较。[D1]
- 当前 checkout 为 sparse，缺少的生产源码通过 GitHub `fetch_file(ref=完整固定 SHA)` 读取。代码搜索只用于定位调用者；其索引返回了其他 SHA，未把索引 SHA 当作已审 main。
- 对 `CellUpdatePortV1` 的全仓索引检索，加上固定树实际定义/测试，找到定义、导出、两个测试实现与研究说明，未找到命名的非测试 learner 实现。这个范围支持“尚未找到普通生产请求完整调用链”，不支持断言外部宿主不可能接入。
- 下文区分“已有函数可调用”“实际源码组合”和“生产端到端已运行”。本轮没有执行 artifact owner 资格实验，不能据源码审计宣称直接构造已在真实生产闭环中采用。

## 3. 现有入口能否接受零步构造

| 层与实际接口 | 现行约束 | 零步构造结论与用途 |
|---|---|---|
| `hepta-neuron/src/cell_update.rs::propose_cell_update` | dataset digest 非零、dataset bytes > 0、maximum steps > 0；Candidate 的 executed steps > 0；role 的 InferenceOnly 在调用 learner 前拒绝 | **不能承接当前无数据零步构造。** 保留 V1 行为，新增并列的构造提案接口。[S1] |
| `hepta-learning-artifacts/src/closure_v2.rs::validate_artifact_manifest_v2` | 已有 `ProvenanceModeV1::DatasetIndependent`，要求 source datasets 为空；没有 optimizer/executed-step 字段；payload 非空且 ≤ 64 MiB；真实来源、代码、运行时等摘要必须非零 | **现有普通 artifact 来源入口可复用。** DatasetIndependent 可用于 Model/Parameters，并不限于某一种 artifact kind。[S2] |
| `admission_v3.rs` + `owner_service.rs::publish` | withdrawal scope/head、实际 payload、签名 owner/current head、前驱、租约与有序持久化；没有训练步 gate | **可复用发布机制。** 发布 receipt 没有模型选择、采用或外部操作权限。[S3][S4] |
| `selection.rs::verify/load_selected_candidate`、`pinned.rs::load_pinned_candidate/RevalidatingCandidate::with_current` | 独立 selector、完整 manifest pin、实际字节、当前 registry eligibility/前缀/作用域；每次只读使用重新取得 CURRENT | **可合法只读消费零步 artifact。** 这些接口不证明语义能力，不完成模型激活。[S5][S7] |
| `CellHeadV1::new/evaluate`、`bin/hepta-cell-population/models.rs::Population::load/evaluate` | 真实 Q24 权重、canonical digest、维度/数值范围、encoder generation 与 cell 绑定 | **本来就不要求训练步。** 适合现有 26 维特征的数值读出接入；它不会自动拥有完整 HCSN 动力学或全模态语义。[S8][S25] |
| `cell_parameter_bundle_owner.rs::publish` | scope、CAS、精确前驱、generation + 1、三份真实 artifact 引用、共享 base 不可换、clone/fresh inheritance、rollback | **记录层不要求 dataset 或步数。** 但这是内存中的组成记录 owner，不等于 `LearningArtifactOwnerService` 的磁盘持久化或 live adoption；新构造 lineage 必须诚实保留。[S9][S10] |
| `cell_bundle.rs::CellCompatibilityBundleV1` | 非 genesis 的 training lineage 与 rollback 必须一起存在，lineage.dataset 必须非零 | **后继 bundle 尚缺无数据 construction lineage。** 不能把规则文本摘要冒充数据集。需要 additive V2 bundle。[S11] |
| `closure_v2.rs` lifecycle + `lifecycle_journal.rs` | 当前只有 `Proposed → Trained → Evaluated`；Producer 只能发 Proposed→Trained，Evaluator 只能发 Trained→Evaluated | **缺 Constructed 分支。** 不应为了贯通 lifecycle 把直接构造伪记为已训练。[S2][S12] |
| `learning_iteration.rs::LearningIterationCoordinatorV1` | 固定 Experience→Dataset→Training→Evaluation→Proposal→Selection→NextUse，dataset rows/bytes、training steps/milliseconds 均至少 1 | **完整自迭代缺构造 profile。** 必须新增显式流程，不能提交虚假的 Training observation。[S13] |
| `hcsn_candidate.rs::prepare_hcsn_publication_v1` | TaskLossBackpropagation、optimizer steps > 0、梯度证据、DatasetDerived | **不能复用为直接赋权 handoff。** 普通 artifact publisher 可以复用，BP handoff 不可改名套用。[S14] |
| `pft_boundary_candidate.rs::prepare_pft_boundary_publication_v1` | Converged、真实 solver/evidence/counts、DatasetDerived；计数允许零次已收敛求解 | **仅在确实执行该 PFT 协议时复用。** 当前无数据直接知识赋权不符合这些来源要求。[S6] |
| `AgentdSharedReplayHostV1::load_pen_phase`、`PreparedTerminalPublicationV1::prepare` | 明确绑定 DatasetDerived、Replay/terminal 来源、指定模型家族和格式 | **不能当通用 constructed-stem consumer。** 可复用 CURRENT/加载/失效关闭的工程模式，必须新增明确模型 profile。[S15][S16] |

`DatasetIndependent` 和 `optimizer_steps = 0` 是两个独立维度。若参数确实由真实任务观测、标签或数据锚点推导，应保留真实 DatasetDerived provenance，即使算法采用解析求解、没有反向传播。纯公式和显式知识规则的构造规格可以是 construction input；独立评测集与其构造输入应分别记录，不应把评测集事后改称训练数据以满足旧 gate。

## 4. 已有真实调用路径与中断点

### 4.1 Cell 提案入口

`propose_cell_update(definition, owner, learner, request)` 首先读取当前 scoped snapshot，再校验 definition/base bundle、source frontier 与 next generation，最后调用 `CellUpdatePortV1::propose`。返回的 Candidate 仍是不可变提案，函数没有 publication 或 adoption 调用。此函数对 learner 前后的 scope、definition digest、source frontier、writer epoch 作比较；它**没有比较** snapshot 的 revision/checkpoint。若新构造接口承诺“构造不推进 Cell 状态”，应另外冻结并对照 revision 与 checkpoint，而不能把当前四项检查描述成完整 snapshot 等同性。[S1][S17]

### 4.2 已可复用的 artifact 只读消费链

`validate_artifact_manifest_v2` → `admit_manifest_at_withdrawal_head_v3` → `LearningArtifactOwnerService::publish` → `publish_inner` → `ArtifactPublicationTransactionV1` 的 Prepared / PayloadDurable / RegistryDurable / WitnessDurable / Acknowledged → `current_registry_view` → `ArtifactSelectionVerifierV1::verify` → `load_selected_candidate` → `RevalidatingCandidate::with_current`。

该链能登记并读取真实零步产物，训练计数不是其输入。应保留 V2 manifest sidecar 和完整 support binding；V1 compatibility registry 的 support 是 **V2 manifest digest**，不是随意替换成 construction-input digest。若宿主只需要明确批准的 bounded shadow/read-only evaluation，可复用 exact pinned reader；若宿主要求独立选择，应保留 `ArtifactSelectionVerifierV1`，不能以 candidate 可读取为理由跳过选择。[S3][S4][S5][S7][S16][S26]

### 4.3 命名的生产 plasticity 提案链

固定 main 的实际源码调用顺序是：

1. `hepta-agentd/src/state.rs::AgentdState::submit_parameter_plasticity_v1`。
2. `plasticity_learning_producer.rs::AgentdLearningPlasticityProducerV1::submit_parameter`。
3. `plasticity_runtime.rs::PlasticityRuntimeHandleV1::propose_parameter`，通过 bounded channel 发送请求。
4. `PlasticityRuntimeOwnerV1::run` 先检查 daemon generation/readiness，再持有真实 artifacts、ledger、resolver、writer 和 anchor 执行。
5. `plasticity_host.rs::propose_agentd_plasticity_v1` 重新解析当前 owner evidence / registry / ledger frontier，与请求的 admission 完整相等才继续。
6. `hepta-intelligence/src/plasticity_product.rs::propose_authenticated_parameter_plasticity_v1` 验证 generator、observer、coverage 和独立 evaluator，再向带外部 rollback anchor 的 proposal owner 提交。[S18][S19][S20][S23][S24]

这条链不直接依赖 `CellUpdatePortV1`，也不直接读取其 Candidate。其当前 `PlasticityAdmissionEvidenceV1`、owner evidence query 和 candidate evaluation 都要求真实 dataset digest、modulator、eligibility、generator coverage 等事实。**因此仅新增一个 CellConstructionPort 不会自动打通 Agentd 自编辑。** 需要给实际 producer/owner 增加明确构造请求和证据类型，或先只接现有只读 artifact consumer；不要把 construction digest 伪装为 dataset/modulator/eligibility。[S20][S24]

当前查到的非测试 façade 是真实源码入口，普通任务自动产生这些完整请求与最终 next-use 的全链仍需实际 trace 证明。该链目前返回的是治理后的 proposal receipt，而不是模型已经采用。

## 5. 最小实现分层：先复用，再添加缺失类型

### A. 第一阶段：普通 constructed artifact + bounded read-only consumer

建议新增 `codex-rs/hepta-learning-artifacts/src/direct_construction.rs`，通过 `lib.rs` 和对应 `BUILD.bazel` 接入。不要修改 `hcsn_candidate.rs`、PFT handoff 或 V1 CellUpdate gate。

新增一个有 domain/version 的 `DirectConstructionProfileV1`，至少绑定：

- producer、operation、principal/agent/cell scope、基座 payload 与 bundle digest、from/candidate generation；genesis 必须显式标记，不能伪造旧基座。
- 实际构造规格、输入、constructor/编译器代码、图与变量布局、数值 profile、允许修改范围、评测协议的摘要。
- 实际 output payload digest/size、从真实前后权重算出的 changed set、最大幅度和累计旧约束残差。
- 明确 `optimizer_steps = 0`、`backward_calls = 0`；CPU 解析求解/构造耗时、内存、算术操作或 solver 次数按真实活动记录，不能折算成训练步。
- `InputProvenance::Independent` 或 `InputProvenance::DatasetDerived`。前者不允许 datasets，后者必须引用真实 admitted dataset。
- 输出具有 `DENY_ALL` authority，只能由既有 owner 在独立 gate 后继续处理。

`prepare_direct_construction_publication_v1` 的可信 expected facts 应由宿主在构造前固定，再核验 actual payload 与 receipt，最后返回封装现有 `LearningArtifactPublishRequestV1` 的 prepared value。发布仍调用现有 ordinary `LearningArtifactOwnerService::publish`。

最小编码复用方案：`schema_profile_digest` 明确指向 construction profile；V2 的历史字段 `training_code_digest` 在该已声明 profile 中承载**实际 constructor 程序摘要**，并在 payload/receipt 中明确没有训练。如果项目不接受此字段的显式兼容映射，再新增 manifest V3 的 `producer_code_digest` 与生成方法枚举；不得默默解释旧 DatasetDerived/BP manifest。所有现有摘要域、枚举 tag 和旧 reader 行为保持不变。

新增 `codex-rs/hepta-agentd/src/constructed_stem_model.rs` 作为明确的 read-only consumer，采用 `hcsn_pen_model.rs` 的固定 family/schema、owner readiness、CURRENT 和失败关闭模式，但绑定 HCSN structured-stem 自己的 payload 与 state profile。先验证 decode→actual inference→数值对照；不把其输出直接送到电脑/手机 effect executor。外部动作继续由现有独立权限与 FinalUse 路径负责。

**可缩小的第一批落地：** root 当前 `CellHeadV1` constructor export 可以直接使用既有 `CellHeadV1::new/evaluate` 验证真实读出。它仅消费给定的 26 维特征；若要宣称完整 stem consumer，必须把 renewal/ready/三时间尺度 memory 的真实状态 owner 与 checkpoint 也接进去。

### B. 第二阶段：Cell 专用 construction proposal

建议新增 `codex-rs/hepta-neuron/src/cell_construction.rs`，提供 `CellConstructionRequestV1`、`CellConstructionPortV1`、`CellConstructionCandidateV1`、`propose_cell_construction_v1`。这比向 V1 request 填一个“允许 0 步”的 bool 更可审查，也不会改变原有训练语义。

保留 `propose_cell_update` 所有与基座、代际、scope、source frontier、writer epoch、参数掩码和 deny-all 相关的检查；构造输入使用独立命名的 `construction_input_bytes` 与有界预算。不要添加虚假的 dataset bytes。Candidate 仍不允许修改 live weights。为 typed role 保留 InferenceOnly gate；OutcomeProposal / OnlineConstrained / BatchCandidate 的存在也不自动授权任意构造方法，应由 construction profile 与既有 owner policy 绑定其可执行范围。[S1][S17][S21]

对新的构造 callback，除了比较返回的 changed IDs，还应由独立 payload decoder 计算实际 changed parameters，验证它们确实是允许集合的子集。原始 owner snapshot、已部署权重与其他 role 的产物必须保持不可变；构造提案遇到并发 frontier/generation 变化就失效，不能带旧检查结果采用。

### C. 第三阶段：bundle lineage、lifecycle、迭代与实际采用

| 最小新增/适配位置 | 需要表达的事实 | 原有机制的保留方式 |
|---|---|---|
| 新 `cell_bundle_v2.rs` | `CellLineageV2::{Trained, Constructed}`；Constructed 包含 source bundle、construction receipt/spec、评测协议与明确零优化步 | 保留 `CellCompatibilityBundleV1` 和 digest；新 bundle 使用独立 schema/domain。复用 components 和 state-transition 验证逻辑。[S11] |
| 新 lifecycle construction profile / versioned event | Proposed→Constructed→Evaluated，后续 Shadow/Canary/OperatorAccepted/Selected 与现有 owner 角色分离等价 | 不放开 V1 的 Proposed→Evaluated 跳转，不伪记 Trained，不重新编号旧 tag；新 journal 编码与 replay 明确版本。[S2][S12] |
| 新 construction iteration profile，置于 `hepta-learning-artifacts` 的并列模块 | Spec/Source→Construction→Evaluation→Proposal→Selection→NextUse；NoUpdate 仍是真实终态分支 | 保留 `LearningIterationCoordinatorV1` 的训练链；复用 frozen evaluation、owner separation、predecessor journal、不同 run 的 next-use 要求。[S13] |
| Agentd 并列 typed producer/request 与 long-lived owner 分支 | 真实构造 evidence、可用候选全覆盖、独立 evaluator、明确选择与新的 admission | 保留 bounded queue、generation readiness、owner-store 现时重读、签名身份分离和外部 anchor。不得调用者自发 trust root。[S18][S19][S20] |
| state/cutover owner 与 typed `CellPopulationRunV1` host | 新 model bundle、确切 checkpoint 映射、旧 run 固定版本、新 run 使用后继 | 不通过 `reset_at_frontier` 偷换 bundle；它是 state reset，不是参数采用。完整冻结 definition table 与原 journal/witness 必须可冷恢复。[S22] |

`CellParameterBundleV1` 的 `optimizer_lineage_digest` 目前必须非零，但它本身没有步数字段。构造 profile 可以使用“无优化器、零步”的真实 typed lineage record 摘要；这需要作为新 profile 的可解析事实保留，不能用随意字符串 hash 声称已有优化器继承。它的三份精确 artifact manifest 只容纳 shared base、adapter、head，不应额外塞第四个 construction receipt：将 receipt 嵌入对应 payload 的版本化 envelope，并通过该 artifact 的 V2 lineage/manifest 绑定。[S9]

## 6. 必须保持的采用不变量

| 不变量 | 接入判据 |
|---|---|
| 真实代际 | Cell proposal、参数 bundle owner、plasticity proposal 都使用 exact predecessor 和 `g + 1`。回滚也创建新一代，不重新把旧 generation 设为当前。V1 cutover 本身只检查 successor > predecessor；新构造 owner 仍应保持更严格的 +1 约束。[S1][S9][S10][S11][S20] |
| scope 与身份 | principal/agent/cell/run 不能从权重 payload 自行决定；profile、definition、owner snapshot、source frontier、writer epoch、selected artifact 和评测对象必须逐项相符。新 run 不是旧 run 的恢复替身。[S1][S17][S22] |
| 共享基座与继承 | 既有 `CellParameterBundleOwnerV1::validate_successor` 禁止普通后继替换 shared base。未变组件使用真实 Cloned 引用；改变 head/adapter 用真实新 artifact，并将构造来源写入 lineage，不能谎称 exact clone。[S9][S10] |
| state 语义 | `Preserve` 要求完整 components 相等，修改 heads 后不能仅因 b/ready 维度相等而选 Preserve。应选择显式 Reset，或提供 source/target checkpoint、变换和资格的 Migrate；identity 数值迁移也需要这些证据。[S11] |
| CAS 与 durable ACK | owner 必须验证精确前驱与 operation identity；payload→registry→witness 完成后才能 ACK。丢 ACK 后按原 operation reconcile，不能重构另一次发布或创建第二 owner。[S4][S10] |
| 角色与权限 | construction producer 不同时成为 evaluator/selector；所有候选、出版回执和数值建议保持 deny-all。已有 InferenceOnly、writer lease、current trust、mutation policy、FinalUse 不因直接赋权而放宽。[S1][S5][S12][S20][S21] |
| 当前有效性 | 训练来源与评测来源真实记录；DatasetIndependent 不消除 manifest expiry、scope、current-head、quarantine/revocation 检查。只读 cache 的任何刷新失败都关闭本 consumer，必须明确重载。[S2][S3][S5] |
| 下一次真实使用 | 资格终点是另一个 run 的实际 committed step，它引用被选择的 exact candidate、cutover receipt、checkpoint、selection 和 owner evidence；保存权重或打印新 model ID 不算闭环。[S13][S22] |
| 回滚 | `rollback_to_old_bundle` 创建新的 successor，并精确恢复目标 shared base、adapter/head、state schema、optimizer lineage 与 artifact manifest；作用域、代际和 CAS 仍成立。生产 state 的回滚另需当前 owner 的 checkpoint/cutover，不能只改权重指针。[S10][S11] |

## 7. 分阶段验收与停止条件

| 阶段 | 可执行的验收 | 当前状态 / 不满足时的准确说法 |
|---|---|---|
| S0 源码审计 | 固定 SHA；确认 DatasetIndependent、zero-step gate、生产调用链、state 与 rollback 边界 | **本报告完成。** 不是端到端执行证明。 |
| S1 真实产物与只读 native consumer | 真实权重 → bounded canonical payload → 独立冷 decode → actual forward；constructor provenance 明确 0 BP/optimizer；原文件不变 | root 已有数值模型与读出 export 相关工作；需要独立绑定到本文 construction envelope 和实际 consumer，不能自动认为已完成。 |
| S2 隔离 artifact owner 资格 | 使用测试隔离 store/credentials，真实 DatasetIndependent manifest 发布、完整 durable ACK、冷 pinned load、每次 CURRENT 重验；记录 actual bytes/receipts | 待实施。失败必须保留阶段与原操作身份，不以手填 receipt 替代。 |
| S3 typed Cell 构造提案 | zero training steps 合法，真实非空 construction input；scope/base/generation/frontier/mask/InferenceOnly 负例；callback 前后完整 snapshot、其他角色、父权重不变 | 待新增 construction module；旧 CellUpdateV1 的 0 步拒绝测试应继续通过。 |
| S4 生产形状的后继 bundle/cutover | 显式 Constructed lineage/lifecycle；true head/adapter bytes；Reset/Migrate；持久化崩溃与 exact replay；新 run 后继、旧 run 原版本 | 待新增类型与 host 集成。不能把纯源码 `CellBundleCutoverPlanV1` 当已执行 owner receipt。 |
| S5 独立评测、选择、next-use 与 rollback | 独立角色签名评测；真实 proposal 与 selector；不同普通请求使用 exact candidate；随后新一代回滚并再 cold-use | 待取得目标宿主 trace；没有此证据时不能宣称 RSI 原目标全部闭合。 |

必要负例应针对实际剩余风险：错误内容 digest、替换 generator/constructor、不同 scope 或 generation、过期 CURRENT/lease、并发 registry/head 变化、被撤销 artifact、超出真实修改掩码、伪 clone、未冻结评测协议、伪造训练计数、丢 ACK 后重放、state migration 漏掉来源或资格、试图把其他 run 的 receipt 当 next-use。每个失败应保留原 live model、原 owner 状态和可恢复的 operation identity。

优先实施 **A → S1/S2**：它直接复用已存在的合法无数据 artifact 路径，能先得到真实零步构造字节的 owner 发布、冷加载、只读数值使用证据。B/C 仅在需要 Cell 自发构造、完整治理采用与 RSI 下一任务闭环时增加；这些阶段不通过假训练次数缩短。

## 源码引用

[D1]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/4d328bcbf01400e869a8cb0206411a577e471ec0...24bc6b3d7f50cb6fad647b50b2218c488c79b545
[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_update.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/closure_v2.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/admission_v3.rs
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/owner_service.rs
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/pinned.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/selection.rs
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_head.rs
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/lifecycle_journal.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/hcsn_pen_model.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/shared_terminal_publication.rs
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_types.rs
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/plasticity_runtime.rs
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-intelligence/src/plasticity_product.rs
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-types/src/cell_role.rs
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/cell_population.rs
[S23]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/state.rs
[S24]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-agentd/src/plasticity_host.rs
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4d328bcbf01400e869a8cb0206411a577e471ec0/codex-rs/hepta-learning-artifacts/src/publication.rs

补充精确调用位置：`hepta-agentd/src/state.rs::submit_parameter_plasticity_v1`（固定树约第 245 行）、`plasticity_host.rs::resolve_agentd_plasticity_admission_v1`（第 646 行）、`propose_agentd_plasticity_v1`（第 725 行）；`CellParameterBundleOwnerV1::rollback_to_old_bundle`；`CellHeadV1::new/evaluate`；`bin/hepta-cell-population/models.rs::Population::load/evaluate`。上述名字来自实际固定树，本文的 `DirectConstruction*`、`CellConstruction*`、`CellLineageV2` 等则是明确标注的建议新增类型，不是现有实现。
