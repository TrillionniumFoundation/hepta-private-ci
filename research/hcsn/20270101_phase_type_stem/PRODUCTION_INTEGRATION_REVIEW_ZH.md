# 四相连续 belief 接入生产 CellKernel / typed journal 的只读评估

日期：2027-01-01（America/New_York）。本报告只读审查，不提交 Rust 改动，不把已有 Python/HIA 数值资格等同于生产接入资格。

**后续状态：** 这是实施前的固定接口审计，正文保留当时时点。随后已完成两个传感器的 Phase sealed kernel 与原 journal 切片，并在新 `80601ec0` 基线执行 503 项通过、1 项默认跳过；新基线格式作业结果仍在核对。当前实现、源身份和明确的未接线范围见 [Rust 实际结果](RUST_INTEGRATION_RESULT_ZH.md)。

## 结论

**存在可复用的真实生产状态链，无须再造研究 owner。** 在固定 `7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`，`CellOwnerJournalV1<W, K>`、`CellPopulationRunV1<W, K>`、`CellRoleKernelV1<K>` 都以 sealed `CellKernelV1` 为边界，ProgramCell 已有真实文件 journal、独立 witness、冷恢复、原操作去重及原推理回执读回测试。四相核可以作为 hepta-neuron crate 内的新内建 profile 接入这些边界。[S1]、[S3]、[S6]

**当前尚无已核实的四相生产 adapter。** Python `Model/State`、HIA 的概率乘加核、ProgramCell、TemporalTraceV2 都不能直接代替新 profile：前两者未实现 Rust sealed trait；后两者分别是离散阈值程序与隐式 Euler 定点迹，数值语义不同。最小合理切片是新增四相 sealed kernel、完整四维 checkpoint、受限事件编码和真实 typed journal 测试，先绑定 Prediction/Predictor、InferenceOnly。无需先修改通用 journal 格式，也无需先扩展所有七类角色。[S1]、[S2]、[S6]、[S11]

**真正要解决的是精确重放、时间语义及生产准入，而不只是把四个浮点数装入 Rust。** 通用 owner 在决定、提交校验、冷重放中重新执行同一个纯 kernel，并比较完整 checkpoint/摘要。SciPy 或 HIA 容差一致不自动给出跨进程、跨平台的逐位重放。完整部署还受限于实际 model-port 准入、校准、Sparse 专用塑性来源加载及 TemporalV2 专用分裂入口。[S3]、[S4]、[S8]、[S13]、[S14]

## 1. 证据范围与当前可执行环境

生产接口结论绑定仓库 `TrillionniumFoundation/hepta-private-ci` 的固定 SHA `7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。本地缓存位于 本轮固定源码缓存；文件均按该 SHA 重新获取。搜索索引一度返回不同版本，索引仅用于找路径，未作为固定源码证据。

ROG 隔离 metadata 仓库的只读检查确认上述 commit 对象存在，`codex-rs/Cargo.toml`、`Cargo.lock`、`hepta-neuron/src/lib.rs`、`scripts/run-nextest.py`、`justfile` 的 git blob 均存在，但这些工作区文件当时均未 materialize。ROG 有 repo 要求的 Rust 1.96.0、cargo、just、rg、cargo-nextest 和 Cargo registry 缓存；因此不能写成“无 Rust 环境”。准确阻塞是尚无可直接运行的完整固定版本 checkout，依赖缓存是否完整也未验证。

本次没有创建 checkout、编译或运行 Rust 测试。可行后继是另建受控完整 checkout，再执行下面列出的项目门。Agentd 全内容 `git grep` 曾达到 40 秒超时；之后按明确文件路径取得固定源码，因此本文关于启动接线的结论限定于所列实际路径，不声称完成 Agentd 每个文件的内容证明。

适用规则为根 `AGENTS.md`，目标目录树未发现更近的 AGENTS：新增 Rust 逻辑放独立模块、生产模块目标小于 500 行、测试放兄弟文件、测试走 `just test` 而非直接 `cargo test`；完成改动后 `just fmt`，较大 Rust 改动还要项目限定的 `just fix -p codex-hepta-neuron`。如增加依赖，必须同步相应 Cargo/Bazel lock；不能靠未声明依赖完成本地构建。[S16]

## 2. 哪些生产接口已经可用

| 已核实接口 | 对四相切片的实际用途 | 不应继承的额外能力 |
|---|---|---|
| `CellKernelV1` / `CellCheckpointV1` | 新类型在 crate 内实现 sealed marker；接入纯步进、配置校验、完整 frontier | crate 外 Python/FFI 对象不能自行实现 sealed trait |
| `CellOwnerJournalV1<W, K>` | 复用 locked 文件、独立 witness CAS、顺序提交、冷恢复、待定推理读回 | 泛型不自动提供新 kernel 的确定数值、准入端口或全角色能力 |
| `CellPopulationRunV1::open_with_kernel` | 同一 Rust kernel 类型、不同参数的多个分区共同运行 | 当前 Mixed enum 没有四相变体；异构同一 journal 是后续扩展 |
| `CellRoleKernelV1<K>` / `CellRoleEncoderV1` | 封装 Predictor 的角色身份、证据、完整内核 checkpoint | 角色枚举不产生语义能力、校准数据或动作权限 |
| witnessed checkpoint / history | 从原 live owner 读有当前 witness 的完整状态和历史回执 | 拷贝公开 export 对象不等于原 owner 的真实性/当前性 |
| `propose_cell_update<K>` | 复用有界候选提议与版本/预算检查 | 不负责采纳或改写 live kernel；InferenceOnly 可拒绝更新 |

`CellKernelTickV1` 目前只是 `SparseTick` 的别名。这个命名并不把所有内核状态强制成 Sparse；ProgramCell 和 Temporal 已证明非 Sparse checkpoint 可进入同一泛型链。相反，`CellCheckpointV1` 要求 `Clone + Debug + Eq`，新四相状态必须能参与确定的相等判断，不能简单给带裸 `f64` 的结构体派生 `Eq`。[S1]、[S2]

### 原 journal 的记录与重放为何有利

普通 `CJ03` commit frame 记录 tick 与回执，恢复时用完整冻结 admission table 和 kernel 重新产生 checkpoint。`cell_journal_transition.rs::validate_commit` 在实时提交和重放都运行同一 `native.step`。因此只要事件的全部语义能装入已有有界 tick/config，第一切片不用新增 checkpoint wire codec，也不用导入 Python checkpoint JSON。[S3]、[S4]

该设计要求新 step 是纯函数：不可在重放中查询外部模型、读取新的观察、访问隐藏标签或执行工具动作。外部推理已由 inference-control 回执负责；恢复原操作时使用原 admission/request/receipt，不重新派发。[S8]

现有约束包括冻结 admission table、精确 source frontier 与 writer epoch、文件排他锁、独立 durable witness、64 MiB journal 上限、65,536 record 上限、1,024 partition 上限和有界 frame。它们可复用，但模型编辑后不能用新 config 打开旧 journal 并重贴身份。[S3]

## 3. 最小可实现切片：新 PhaseBelief profile

以下名称是设计建议，尚未新增 Rust 文件或声明测试通过。

### 必要源改动

| 文件 | 最小职责 | 是否需要改现有通用协议 |
|---|---|---|
| 新 `codex-rs/hepta-neuron/src/phase_belief_cell.rs` | `PhaseBeliefConfigV1`、`PhaseBeliefCheckpointV1`、有界数字 artifact、实际 F32 权重、纯四相转移/Bayes、完整状态 digest、sealed 实现 | 否 |
| `codex-rs/hepta-neuron/src/lib.rs` | 注册模块及必要 public export | 仅模块导出 |
| 新 `phase_belief_cell_tests.rs` | 数学 fixture、权重域/时钟/身份拒绝、完整状态和数值合同 | 否 |
| 新 `cell_phase_belief_journal_tests.rs` | 使用现有真实文件/witness fixture 验证原 owner 路径 | 否 |
| `codex-rs/hepta-neuron/src/cell_journal_tests.rs` | 按现有 ProgramCell sibling test 方式注册新 journal tests | 仅测试注册 |
| 必要时新 `phase_belief_input.rs` | 真实事件编码器和输入 schema；防止核心模块超过 500 行 | 只要使用既有向量 transport，可不改 tick wire |

`cell_journal.rs` 已用 `#[path = "cell_journal_tests.rs"]` 注册父测试文件；后者已注册 `cell_program_journal_tests.rs`，可在同一位置添加新 sibling test。测试用 NumericTransport 可以先验证 journal 的机械语义，但不能因此宣称 daemon 的实际 inference-control 准入已完成。[S6]

第一切片限定 **单一冻结 rate、至多 16 个固定顺序传感器、条件独立且同时到达的 observation bundle、配置中的固定 forecast horizon、完整四相概率、Prediction/Predictor、InferenceOnly**。不同传感器的发射权重可分化，生成元保持同一已知四环合同。可直接装入实际 F32 bits；运行必须消费保存的这些 bits，不在 forward 从标称准确率重新生成另一份无身份的权重。

不在第一切片修改 `CellKernelV1` trait、普通 `CJ03` codec 或重写 journal owner。若第一切片需要动态每事件 delay，应先定义有界显式 channel/schema，而不是悄悄借用未定义字段；这会扩大输入合同，应单独冻结。

### 数值合同

建议 checkpoint 用经过验证的规范化概率 bit representation，例如 `[u64; 4]` 表示 F64，避免 `Eq` 对 NaN 的问题，并明确拒绝 NaN、非有限值、负质量以及非规范负零。内部保存完整四相，输出投影仍可用 Q24。只有 `P(+)` 或四个 Q24 输出不足以保留相位年龄信息，也不能保留低于 Q24 的概率残余。

artifact 至少绑定 schema/version、生成元与发射 F32 bits、传感器顺序、时钟/读出合同、normalization、generation 和数值 runtime profile。checkpoint 继承 ProgramCell 的完整绑定：config/scope/objective/body、predecessor、输入 digest、sequence、物理时间、完整概率、checkpoint digest。初始 prior 也必须是明确配置或已授权 genesis 的一部分。[S2]

Python v2 已修复的三个边界须在 Rust 合同中保留：发射严格位于支持的开区间（现有 F32 支持域可明确为 `[2^-24, 1-2^-24]` 并校验互补）；归一化所有除法前先检验 evidence 有限且严格正；正时间推进必须表示为真正正的时间变化。最多 16 个传感器的联合 likelihood 按固定顺序累计，不能接受超出明确支持域的极端构造值后再默默产生零 evidence。

**需要先固定数值后端，不能把 oracle 容差当身份合同。** Rust 标准浮点超越函数的跨平台逐位一致性不能由当前 Python/HIA 数值对照推出。可先把生产资格限定到同一已冻结二进制、平台、ABI、运算次序及依赖版本，并做跨冷进程逐位重放；若要求跨 runtime 可恢复，要采用另有验证的确定数学实现或新定点 profile。新增数学依赖涉及 Cargo/lock/Bazel，不能隐藏在测试机环境里。定点替代也必须重新建立误差界，不能冒称原 F64 profile。

## 4. 输入、时钟和输出必须这样接线

### 输入

现有 `CellStepInputV1` 含 operation id、完整 scope、source frontier、objective/NDU digest、`u64 monotonic_micros`、deadline、原始 observation bytes 和候选 masks。编码器输入可读 typed previous checkpoint，必须如实报告 consumed/truncated bytes。runtime 输入维数上限 512；输出 drive/prediction 的宽度必须和 state width 一致，通用 Q24 范围约束也必须保留。[S7]

最小事件编码可按已冻结传感器顺序，使用 `-Q24 / 0 / +Q24` 表示负观察/缺失/正观察，剩余 padding 为零；若采用 ProgramCell 式事件 transport，prediction 向量保留为零并严格验证。编码器只搬运观测、sensor identity 和明确允许的时间/延迟信息，不把答案、后验或隐藏相位塞进输入。未知 sensor、重复 sensor、非法幅值、额外 bytes、错误 padding 都应拒绝。

同一物理时刻的多传感器联合观察必须作为一个 commit bundle，条件独立由该 profile 明确承诺。生产已有 frontier 通常要求时间严格递增，因此不能把两个同时传感器强行拆成两个零时间 journal commit。若今后支持同微秒内有序事件，需要新的时钟/序列合同，不能假称现有严格钟已覆盖。

### 时钟

先对两个 `u64` 时间戳求整数差，再转换为秒。这样避免把绝对秒写成 F64 后在大时间值上出现 `t + 1 == t`。还应设最大可接受 gap（现有 clock helper 用不超过 `2^53-1` 微秒的边界）、检查 overflow，并绑定实际 host monotonic epoch。writer epoch/run id 本身不证明两次启动使用同一个物理钟原点。[S9]

固定 horizon 的 forecast 只作用于输出：checkpoint 保留在实际观察时刻，不能先预测到动作时刻，再把这个未来状态当下一观察的当前 prior。第一次事件必须定义初始化时间锚：例如在首个合法非零时间戳处建立均匀初始 prior，再执行该事件的零 gap Bayes；不能把机器启动零点默认为细胞出生时刻。缺失观察但有效流逝也应推进完整状态，journal sequence 统计 committed tick，不能直接复用 Python 只统计 observation 的 cursor。

`continuous_time.rs` 可复用其检查纪律，但不能原样复用 profile identity。其文档明确它不是数值 kernel/writer，现有语义是左端样本、零阶保持、右端输出，且 profile horizon 为正；本四相核是先预测到右端再应用观测，可能允许零读出 horizon。其 checkpoint 只绑定 backend-state digest，也不保存四相张量。必须创建与本事件顺序相符的新时钟语义。[S9]

### 输出与真实运行 tuple

四相 state 的 `P(+) = p0 + p1` 可以形成两类任务的 Q24 读出，内部仍保留四个概率。输出和 state width 必须匹配；Q24 舍入、边界 tie、缺失输入和 abstain 条件都要固定。通用 owner 的最终 action policy 是候选选择及 one-hot/action mask 语义，不应把 posterior 数组冒充实际权限。

`validate_kernel_binding` 要求真实 manifest/encoder/head/weights/tokenizer/preprocessor/quantization/runtime/device/normalization/native-config 等非零 digest、generation、维度、资源预算和 calibration；随便填非零 fixture digest 只是测试材料。`prediction_error_q24` 进入 confidence/OOD 校准，因此必须定义该字段的实际意义并进行 profile 对应的校准，不能把零误差和宽阈值写成“生产高置信”。[S7]

inference-control 路径要保留 durable admission、请求绑定、实际 queue 等待、deadline 重新检查、错误及不确定回执处理。已存在的 `infer_cell_with_clock` 和 `recover_cell_inference` 可复用；测试 NumericTransport 不等于实际 daemon 注册了该 profile。[S8]

## 5. checkpoint、角色、分裂和 RSI 的明确边界

### 角色

首个角色建议是 `Prediction → Predictor`。`bind_role` 校验 scope/cell/generation/bundle/state-schema/objective/profile/evaluation digest；角色证据的独立 evidence owner 必须与自身 owner module 不同，不能重复绑定。wrapper 保留并委托原 typed checkpoint，适合四相连续状态。角色证据仍需要真实已提交回执和独立观察 artifact；预测概率不自动产生 Planner、Action 或 Plasticity 的能力。[S10]

所有动作授权仍走既有外部链。Cell 返回的 deny-all/default 与 abstain/deadline 约束须保留，不能为让示例运行而旁路。

### 编辑与恢复

rate/emission 真正发生 bit 变化后，新的 config/generation 必须导致旧 journal admission 不兼容。仅修改 lineage 文本而实际 F32 bits 相同，和实际改模型，须明确区分。旧 posterior 是旧模型下的状态：可通过旧观察记录在新模型下重放，或走明示的新 genesis；不能只替换 model_id 就宣称后验有效。[S2]、[S3]

同生成元、不同未来传感器发射的 specialization 可以继承完整当前 posterior，但它需要显式继承时间、状态解释和授权 lineage。修改对过去观测的解释则须重算。这个差别不能由“分化”一词省略。

### 当前分裂不是通用四相克隆

已公开的 typed split 和 validated journal genesis 对外入口专用于 `TemporalTraceConfigV2`：保持 Q61 完整坐标、按穷尽且互斥的坐标集合分区，并校验 tau/model/normalization、generation+1、encoder/schema/scope/witness。`JournalGenesis<K>` 内部泛型不等于存在任意 K 的公开已验证构造。[S12]

四相 posterior 是一个共同归一化分布，不能把前两个相位给一个子细胞、后两个给另一个并各自当完整 belief。正确的同模型克隆需要每个子细胞继承完整四相及新的 scope、lineage、fence、时钟和原 owner 证明。因此 warm split/differentiation 要单独增加新 phase genesis/receipt 和原 owner 测试，不属于第一切片。

### 塑性来源与 process bootstrap

`PlasticityDynamicOwnerEvidenceResolverV1::new_with_cell_history<W,K>` 看似泛型，但实际 `witnessed_sparse_eligibility_history` 只解包真正 Sparse checkpoint。Temporal/ProgramCell 会返回 `IncompatibleBundle`；ProgramCell 已有拒绝且不修改 owner/witness 的负控。四相应继续让 `uses_sparse_checkpoint()` 为 false，不能把投影结果伪装为 Sparse eligibility。[S13]

Agentd 的 `plasticity_cell_descriptor.rs` / `plasticity_cell_bootstrap.rs` 仍是 `CellSparseHistoryDescriptorV1` / SparseV1 / 默认 Sparse owner 的实际进程恢复入口；`AgentdNeuronOwner` 包装既有 `NeuronRuntime<W>`，其构造也不等于 daemon startup 已激活新 kernel。故“泛型 journal 可容纳新 K”不能直接推出“四相已进入生产 RSI proposal/evaluate/adopt/后继使用”。[S14]

第一切片成功后，仍须定义 phase 对应的 credit/学习证据、真实 proposal 生成、独立评估、新 artifact 的受控采纳、冷恢复、后继真实使用和回退。通用 `propose_cell_update` 目前返回有界候选，不修改 live 权重。[S15]

## 6. 现成验证入口与新增资格要求

这些是从固定源码核实的命令/测试入口，**本次未运行**。在完整受控 checkout 的 `codex-rs` 目录执行；root justfile 的工作目录也指向该目录。`just test` 经 `scripts/run-nextest.py` 执行 repo 默认 nextest，而非自行改 test runner。[S16]

```bash
just test -p codex-hepta-neuron -E 'test(exact_program_owner_reopen_matches_continuous_and_deduplicates_operation) | test(edited_numeric_artifact_cannot_relabel_existing_journal) | test(pending_program_readback_uses_original_output_without_redispatch)'
just test -p codex-hepta-neuron -E 'test(cold_reopen_keeps_sub_q24_state_and_matches_an_uninterrupted_owner) | test(role_bound_v2_checkpoint_retains_its_fractional_state_on_reopen)'
just test -p codex-hepta-neuron -E 'test(single_admission_sync_rechecks_deadline_clock_and_queue_before_contact) | test(single_queue_cost_and_policy_survive_errors_and_lost_measurement_ack) | test(single_uncertain_admission_never_contacts_native_or_invents_queue_cost)'
```

第一组证明新 family 可复用的 Program owner 路径；第二组证明完整低于投影分辨率的状态应如何保存；第三组证明真实 admission/deadline/queue 的边界。它们通过也不证明新四相 kernel 已实现。[S6]、[S8]、[S11]

新增 profile 应有以下实际门；不可只用 mock owner 跑预测准确率替代。

| 门 | 必要证据 | 可关闭的范围 |
|---|---|---|
| 数值与 artifact | 固定实际 F32 bits、独立 expm fixtures、全部概率状态、最小/最大 gap、联合观察、零 evidence 拒绝、整数时钟与错误身份负控 | 新 Rust profile 的有界数学/输入合同 |
| 原 typed journal | 连续与冷恢复逐位一致、完整 p4、去重无重新编码/推理、修改输入冲突、改权重不能重贴旧 journal、待定请求仅原回执恢复、截断/锁/witness 错误语义 | 同一原 owner 的持久状态资格 |
| 角色/资源/准入 | Predictor 同 owner 保存状态；真实 inference-control tuple、deadline/queue、校准与资源预算；动作仍经原授权链 | 受限预测器的生产接入 |
| 后续生命周期 | 新 phase genesis、完整克隆、独立 credit、候选评估/采纳、后继 cold use、回退 | 才能逐项讨论分裂/分化/RSI |

新增代码完成后先运行新 sibling tests，再运行 `just test -p codex-hepta-neuron`；若实际修改跨 crate，则扩到那些确实变化的项目。按 AGENTS 完成项目限定 fix/fmt，遵守其“不在 fix/fmt 后重复测试”的项目规则。第一切片不要求改 common/core/protocol，也不应为了量大而无条件跑整个 workspace。

## 7. 与最新主线及既有失败门的关系

本报告生产接口基准仍是 `7ef551…`。另参考 `main_delta_review_ZH.md` 对固定新 head `f260bb7b21e73ebe8f8fcdaccee36bab257ea010` 的增量审查，并直接读取新增 Rust N2B57 R1 结果的机器记录。此增量不能默认为所有生产接口都已重新审计到新 head。

R19 constant-clock transient 已有 726 项检查；确定性不应期的完整年龄不能无条件用有限 Erlang 相位代替。H/M 也已有固定五状态、双观察通道、三头资格。本四相任务的生成律本来就是交替 Erlang-2，因此其精确有限状态表示仍成立；生产 profile 应按 dynamics family 分型，不能把其 checkpoint 声称为 R19 确定年龄的通用替代。[D1]

**不能忽略已有生产集成失败。** 最新 N2B57 R1 的绑定候选有 57 个源码路径，frozen/tested/failed 身份一致，source inventory SHA-256 为 `da406774ef0d0a61bdf98e71b24de1c4e816e67c21284a97463409d22e894a06`，源码 capsule git blob 为 `160881b8c03f08b1a5e3f7b2fb51ed9f2225a232`。codex/worker 构建通过；五个库共 797 项执行、779 通过、18 失败；54 个必选项全部出现一次，40 通过、14 失败。capture/fix/fmt 后继阶段未启动，结果明确 `accepted=false`。[D2]

这个失败只属于该 57 路径冻结候选，不是本次独立运行了当前 main 全仓 CI，也不应混记为四相单元测试失败；反之，四相数值/冷过程测试通过不能覆盖掉它。N2b.2 prepared-delivery 和物理消费者也不在该门内。后续生产整合必须保留失败原件，修订具体问题后用绑定新候选重新验收，不能把“能编译”计为全部生产链完成。

## 8. 给实施者的优先级与当前阻塞

1. **优先做新 sealed PhaseBelief kernel + 原 journal 测试。** 它是最小、可限定、已有真实模板的切片，能直接检验连续状态是否因果进入持久生产链。保持现有 owner/codec。
2. **在真实 model-port/role 接线前冻结 clock 与数值 profile。** 需要逐位冷重放、完整状态和 source/runtime 绑定；源文件 hash 或对 oracle 的容差都不足以独自担保跨 runtime identity。
3. **分裂和塑性单独推进。** 现有 Temporal split 和 Sparse plasticity process loader 是真实类型阻塞；不能用新的研究 owner 绕开，也不能将泛型函数的存在记成端到端可达。

当前实际阻塞是：未 materialize 的固定 Rust checkout、未冻结/实现的 Rust 数值 profile、未注册的真实输入及 inference-control tuple、未完成的 profile 校准、专用分裂/塑性/启动加载适配，以及独立 N2B57 候选未通过的集成门。没有发现必须重写整个 typed journal 的障碍。本文未提交无法编译验证的 Rust 代码。

## 固定来源

以下 S 来源均绑定 `7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。同段多文件以相关首要接口链接为入口；本地 `audit_parts/sources` 保存了正文提到的全部逐文件缓存。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_kernel.rs
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/program_cell.rs
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_journal.rs
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_journal_transition.rs
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_program_journal_tests.rs
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/runtime_types.rs
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_inference.rs
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/continuous_time.rs
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_role.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_temporal_v2_journal_tests.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_journal_genesis.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_journal_eligibility.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-agentd/src/plasticity_cell_descriptor.rs
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/codex-rs/hepta-neuron/src/cell_update.rs
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/AGENTS.md
[D1]: ./MAIN_DELTA_REVIEW_ZH.md
[D2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/canonical_rust_materialization/NATIVE_N2B57_GATE_R1_RESULT.json
