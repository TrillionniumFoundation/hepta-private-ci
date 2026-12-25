# 普通产品入口至 NDU 输出完成的调用链审计

**后继状态索引（2026-12-20）**：本文以下调用链结论固定于所注明的 1cf 审阅基线。后续已经实现独立 native 原候选适配及显式 V2，并在 054cc 的三个新 core 用例和 CLI 主组合中实际通过；两包总 gate 仍含两项组合 fixture 失败和两项容量用例超时。17949 已补组合 fixture 五个来源字段，后继验证另记。最新范围见 [NATIVE_EXACT_CANDIDATE_INTEGRATION_ZH.md](NATIVE_EXACT_CANDIDATE_INTEGRATION_ZH.md) 第 9 节和[主报告](../CURRENT_RESEARCH_STATUS_20261220_ZH.md)。普通入口的真实七 owner provider、联合 encoder 和全程资源结算仍未装配。

## 1. 审阅范围与结论

调用链审阅固定于 [1cf39ef572ec7566698754a333c91690277c19f4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1cf39ef572ec7566698754a333c91690277c19f4)。该提交已正常合入 `a7c6c37848ffaddba8f4addd808c4a97945b3975` 的异步 SequenceReader host 增量。本文另外明确记录本轮尚待原生 gate 的 Agentd 输入一致性修复，不将它归入原始 1cf 源码，也不把静态审阅写成运行验收。

当前存在三个可辨认的源码路径：普通 CLI/Agentd 的 AppServer 路径、可注入的 canonical 七 owner composition、以及独立 infer-worker 的 NDU generation 路径。接口已经具备若干正确的局部约束，但普通入口尚未形成“真实多模态 encoder 初态 → 联合输出状态 → 动态全局 NDU → 实际生成 → 完成同一个已评估候选”的完整装配。

本次没有启动模型、远端主机任务或云 observer，也没有新增部署证据。下文“存在调用”只说明固定源码中有该调用；“没有找到调用”限于本仓库非测试 Rust 调用点，不排除仓库外宿主装配。

## 2. 已有调用路径

| 入口或边界 | 固定源码路径与函数 | 实际源码作用及边界 |
| --- | --- | --- |
| 普通 CLI | `codex-rs/cli/src/main_impl.rs::cli_main`；`codex-rs/exec/src/lib.rs::run_main` | Exec 进入 `InProcessAppServerClient::start`；AppServer 子命令直接进入 `run_main_with_transport_options`。CLI 默认打开的 Hepta 功能是 governance 与 memory，未在这里创建 Neuron、CellPopulation 或 NDU generation loop。 |
| Agentd 服务启动 | `hepta-agentd/src/main.rs`；`runtime.rs`；`app_runtime.rs::run_app_server` | Agentd 创建或接入实际 AppServer。命令行可创建 intelligence product runner，但未找到同时安装 concrete intelligence invocation provider 的非测试调用。 |
| canonical composition 安装口 | `hepta-agentd/src/config.rs::with_intelligence_invocation_provider`；`intelligence_ingress.rs::AgentdIntelligenceInvocationProviderV1` | 是宿主提供当前 owner 输入的真实扩展口；本仓库未找到该 trait 的非测试具体实现。默认 runner/provider 为 None，存在 API 不等于默认启用。 |
| ObjectiveStart → canonical | `hepta-agentd/src/state.rs::start_canonical_intelligence` | 调用 provider.build，核对 durable RunStart，再调用 runner.prepare_for_run_start。`canonical_intelligence_enabled` 需要 runner 与 provider 同时存在，部分装配会拒绝。 |
| 七 owner 准备 | `hepta-agentd/src/intelligence_product_runner.rs::prepare_with_run_fence`；`hepta-intelligence/src/canonical_continuation.rs::{prefix,finish}` | 顺序运行 objective、utility、neural、prompt、intuition、context、evaluation，并在边界检查冻结 owner 状态。准备结果与 Agentd run/context admission 有明确绑定。 |
| 当前 utility/neural 端口 | `hepta-agentd/src/intelligence_product.rs::{evaluate_utility,collect_neural_signal}` | utility 调用真实 `evaluate_candidates_with_policy`；neural 消费调用者预先提供的 `SparseConfig/SparseTick` 并调用 `sparse_tick`。这里没有 encoder、NeuronRuntime、CellPopulation 或模型调用。 |
| 独立 NDU 生成入口 | `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs`；`native_generation.rs::AppServerModelDriver::run_generation` | `--output-generation-profile` 驱动有限状态/有限预算 generation controller，并调用实际 AppServer driver。当前与 canonical intelligence/context query 的组合在 `native_cli.rs` 明确被禁止，尚需每一步的独立绑定。 |

表中省略的源码目录前缀均为 `codex-rs/`。七 owner 中的 neural 端口不能仅因名称包含 neuron 就等同于一个实际 encoder 或语言模型前向调用。

## 3. Encoder、Neuron、Cell 的具体衔接位置

`hepta-neuron/src/cell_types.rs::CellInputEncoderV1::encode` 接收 observation、scope/frontier 与 encoder 身份，返回 Q24 feature 及实际 consumed/truncated bytes。`cell.rs::prepare_from_snapshot` 在验证 cell 定义和输入后调用 encoder，再将 model、encoder、head、weights、generation 与输入摘要绑定成 `NeuronModelRequest`。这是将真实编码器放进 cell 路径的明确位置。

`shared_encoder.rs::SharedEncoderOwnerV1::encode_for_cells` 可执行一次 driver 编码并将同一不可变 feature batch 共享给多个 cell。但它目前接收的输入已经是 Q24 feature；本仓库找到的非测试 driver 是 `bin/hepta-cell-population/models.rs::IdentityEncoder`，原样返回 feature。它不构成文字、声音、图片或视频的已实现学习型 encoder。

`hepta-agentd/src/neuron_runtime.rs::AgentdNeuronOwner::tick` 可以通过 `InferenceControlModelPort` 进入实际 NeuronRuntime；文件明确说明构造 owner 不会自动激活 daemon startup。本次没有找到该入口的非测试调用方。`hepta-intelligence/src/neuron_runtime.rs::run_neuron_tick_v1` 同样是可用封装，未找到普通产品入口调用。

`hepta-neuron/src/cell_population.rs::CellPopulationRunV1` 固定 cell 表和定义版本，再按 admission → inference → decision → commit 推进。`cell_inference.rs::infer_cell_with_clock` 先持久化 admission，再计算实际排队耗时、调用 control、验证回执；恢复路径使用原 admission/receipt，不重派模型，也不以零耗时或恢复耗时替代原排队账目。本仓库未找到 CellPopulationRunV1 的非测试产品消费者。

新 `SequenceReaderHostV2` 在异步 Assigned control 边界工作；当前 Cell 的 `NeuronInferenceControlPort` 与 population 执行链仍是同步接口。尚缺保留上述先后次序的产品适配层。不能先运行模型，再将既得结果包装成 Cell 的同步回执以声称走过原 admission 顺序。新 host 的七文件及五个测试作用范围已有 `ASYNC_HOST_FOLLOWUP_ZH.md`，本文不重复其运行结论。

`cell.rs::decide_cell` 消费 NDU snapshot 摘要并执行 sparse/calibration、资源/期限检查与局部激活选择。它没有在每个 cell 内重新计算全局 NDU。因而“局部读取冻结 NDU 边界”已有接口，“真实联合状态的全局效用/转移模型如何更新并下发”仍是独立装配工作。

## 4. 动态 NDU 与实际输出的现有边界

### 4.1 有限状态 generation 路径

`hepta-ndu/src/generation_completion.rs` 在调用者提供的有限状态、条件转移、效用、预算和 horizon 上执行有界反向归纳，支持期望值或嵌套 entropic utility。它可以对该显式模型求控制决策，但不能据此推出学习型生成器、所有模态或任意状态空间的全局最优性。

`native_generation_profile.rs` 将固定 JSON 字符串字段投影为状态，当前至多八个字段；`initial_state` 来自 profile，而非 encoder latent。`project_output` 检查结构/长度，不是跨模态语义或质量评估。`native_generation.rs` 以实际模型响应更新投影状态和输出摘要，因此这里有真实生成接线，但状态/效用模型仍由宿主给定。

`generation_execution.rs::begin` 在派发前扣除 modeled units；失败或停止不返还已记消耗。观察到的后继状态必须处于原决策支持集才可继续。完成证据还绑定 session/version/task/validator/output。该模型化预算账目不等于实际 provider token、费用、GPU 时间或内存结算。

`feedback_generation.rs` 和 `modality_portfolio.rs` 已有联合状态/模态选择的有界研究 owner，但 action values、latent 摘要和部分固定成本由调用者提供；四类输出摘要不是对四类真实输出执行的独立证明。这些模块尚未成为普通 CLI/Agentd 的多模态编码与解码装配。

### 4.2 “生成一次”与“完成当前候选”必须分开

在 `native_generation.rs` 的 V1 路径中，Refine 和 Emit 都调用 `self.run`。Emit 会产生新的模型输出，再检查状态及封存结果。它不是直接完成上一次 refine 的原字节。

`hepta-infer-worker-host/src/model_worker_local_candidate.rs` 是另一个显式选择的流程：`prepare_local_candidate_completion` 要求下一动作是 Emit、候选状态匹配、原输出摘要匹配、原验证观察已经 Completed，并绑定完整 decision、模型 manifest、源请求/保留/观察/token/usage。`complete_local_candidate` 不接收 model driver；它提交并封存同一候选，提交不确定时保持 Indeterminate，已提交结果支持同身份回读。

这两个 API 的差异是源码中声明的语义分支，不是本次新发现的实现错误。集成时不能以“完成当前候选”的价值进行决策，却执行一次新随机生成并仍宣称完成的是原候选。

`hepta-infer-core/src/local_candidate_completion.rs` 当前依赖普通 `RequestRecord` 的 Completed/Settle 源事实。它不接受 `native_record` 作为同一来源。将精确候选完成接入 native AppServer 路径，仍需要一个有真实来源证明的 native adapter；不能直接绕过该来源检查。

## 5. 本轮 canonical 输入一致性修复

### 合同依据

`docs/readiness/NDU_SYSTEM_EXECUTION.md` 第 1、2 节规定同一不可变 objective、legal-action set 和 generation，明确将 contribution generation 写为 body generation。类型 `ContributionSet` 本身没有单独把 generation 命名为 body，但生产 `hepta-control-plane/src/planner_ndu.rs::evaluate_prepared_plan_with_ndu` 明确比较 `contributions.generation == prepared.body_generation()`，并验证完整候选/owner 覆盖。这里没有将“任意稀疏候选子集”当成本次完整评价的生产合同。

原 Agentd runner 仅按顺序比较 legal candidates 和 intuition candidates。`evaluate_utility` 比较 objective，NDU owner 内部比较各行与 contribution envelope 的 objective/generation，但缺少 envelope 与当前 canonical body generation、完整 legal candidate set 的交叉检查。没有发现现成非测试 provider 构造参数可证明该交叉一致性由真实宿主补齐；这应归类为源码合同缺口，不是线上已发生错评。

### 修改的四个文件与行为

- `hepta-agentd/src/intelligence_product_runner.rs`：在 `spawn_owner_work` 前，保留原 intuition Vec 顺序比较，再检查 contribution envelope generation 等于 snapshot.body_generation；用规范化 `BTreeSet<&StableId>` 比较贡献候选覆盖与 legal 集合。
- `hepta-agentd/src/intelligence_product.rs`：新增准确区分的 `UtilityGenerationMismatch { expected, actual }` 和 `UtilityCandidateSetMismatch`。
- `hepta-agentd/src/intelligence_product_tests.rs`：公共 fixture 从入口起就让 legal/intuition/contribution 都包含 abstain；候选数量由真实列表长度计算。
- `hepta-agentd/src/intelligence_product_signed_tests.rs`：移除 signed_fixture 的重复 abstain 补入，并增加四个回归函数。

集合比较只核对候选覆盖；没有去重或改写原贡献行，没有将多 organ 对同一候选的贡献视为重复。原 intuition 候选顺序与抽样语义保持不变。objective、每行 generation、重复 organ、缺失 required organ、候选上限 128 和贡献上限 4096 仍由原 owner 验证，未放宽这些条件。

新回归分别覆盖 stale envelope generation、缺失候选、额外候选，以及有效多 organ 候选在两种贡献顺序下走原 signed prepare_and_admit 流程。前三个关闭 owner semaphore，要求仍先返回准确输入错误，以区分“owner work 前拒绝”与稍后的 Busy/owner 错误。正例重新使用真实 evaluator 和 sparse_tick 生成匹配的下游摘要，未以虚构回执代替原函数。

检查了公共 fixture 的现有用例，没有发现依赖原单候选数量或旧顺序的断言。signed fixture 调整后的候选集合/顺序与原 signed fixture 保持相同；durable Running generation 用例仍使用相同的 RunStart/fence 逻辑。

### 当前验证状态

局部 `git diff --check` 通过。此执行环境没有 `just`、Cargo 或 rustfmt；尝试 `just fmt` 与 `just test -p codex-hepta-agentd` 均在启动时返回 exit 127（`just: command not found`）。因此本轮不能声称 Rust 编译、格式化或新回归已通过。主代理统一冻结源码并交既有原生 gate；本文没有创建额外远端任务。

## 6. Utility disposition 与排序消费的独立审阅

### 已确认的源码行为

`AgentdOwnerPortsV1::evaluate_utility` 调用真实 NDU evaluator 后只保留 `evaluation_digest_v2`，总是返回 `CanonicalPortDecisionV1::Continue`。没有保存或传递 `base.disposition`、`evaluated_candidates`、`rejected_candidates`、`pareto_frontier` 或 `advisory_recommendation` 的结构化内容。

下游 neural 只核对 `SparseTick.ndu_digest` 与 predecessor 摘要一致，然后运行 sparse_tick。`decide_intuition` 消费另行提供的 `CalibratedDecisionRequestV1`，仅在这里核对 objective；其候选 legal/hard_veto/utility 与 NDU 评价没有交叉消费检查。`decide_calibrated_v2` 绑定完整 intuition request，并由自身候选数值和 policy 选取或进入慢路；它不读取 NDU receipt。之后 canonical 只检查 selected candidate 属于 legal set、propensity 为正；独立 evaluation 检查当前所选候选和上下文等绑定，不会恢复已被丢弃的 NDU 排除集合。

因此固定源码可以证明：NDU 的摘要参与了链式身份和最终 envelope；它不能证明 NDU feasibility、disposition 或排序已经约束了最终 intuition 选择。宿主 provider 可以将两套输入预先做一致，但目前没有具体 provider 或声明式跨 owner 映射可据此认定这项装配已经完成。

### 哪些合同明确，哪些不能过度推断

`docs/readiness/NDU_SYSTEM_EXECUTION.md` 第 3.1 节明确：硬违反、risk/resource 超限先移除候选；所有 effectful candidates 失败时输出 explicit abstain。`hepta-ndu/src/evaluator.rs` 实际在只剩 feasible abstain 时返回 `InfeasibleExplicitAbstain`。其测试 `hard_violation_is_filtered_before_utility` 和 generation rollout 的硬约束测试支持同一语义。生产 planner 将此 disposition、evaluated/rejected/pareto 集合及 advisory 绑定到后续计划；旧只读 vertical 也显式把 abstain recommendation 转成 abstention。

另一方面，NDU 的可行推荐是 advisory，本身不持有选择或执行权限。不能仅凭某个 feasible recommendation 没被 intuition 原样选中，就断言合同被破坏；最终选择是否必须局限 Pareto frontier、是否允许探索，以及如何消费慢路，仍需有明确 policy 与跨 owner receipt。本次没有把“非 NDU 第一名”自动判作错误。

`hepta-intelligence/src/canonical_continuation.rs::Prefix::stage` 还明确规定：只有 IntuitionDecided 可返回非 Continue，其他阶段必须 Continue。`canonical_continuation_tests.rs::neural_abstention_remains_a_failure_at_the_same_boundary` 覆盖这个规则。因此将 utility 返回值直接改成 Abstained 会变成 `UnexpectedDecision`，不能当作已正确接通终态。

### 后续已实施的硬可行性保护，原生验证待执行

在上述 1cf 基线审阅之后，本轮已对 `intelligence_product.rs` 与既有 `intelligence_product_signed_tests.rs` 实施这项保护。Agentd utility owner adapter 遇到 `InfeasibleExplicitAbstain` 时返回 `UtilityEvaluated / Rejected`，禁止随后生成 Ready。它沿用现有 canonical 错误合同，表示准备失败，不宣称形成了成功的 explicit-abstain 终态。

同一私有 `AgentdOwnerPortsV1` 从真实 evaluator 保存完整 `NduEvaluationReceiptV2`；它与 utility 阶段发布的 digest 来自同一个返回值，没有外部 receipt 注入口或跨 run 复用。在 `decide_calibrated_v2` 真正选出候选之后，检查该候选在本次 evaluated 集合中且不在 rejected 集合中；不满足时在 `IntuitionDecided / Rejected` 停止。检查通过后才写入 selected_candidate 并进入后续 context/evaluation。未改变 intuition 输入、概率、policy、正常 SlowPath/Abstained 分支或 canonical stage/trace。

新增三项真实 signed composition 回归：全部非 abstain 不可行时即使 intuition 仍选 read，也须在 utility 阶段拒绝且不产生 run；另有可行 other 时仍不能选已被 NDU 排除的 read；NDU advisory 偏好 abstain 而 read 仍可行时，intuition 选 read 仍可进入 Ready/ContextAttached。这些回归先以真实 evaluator 和 sparse_tick 重绑下游摘要，并核对各自真实的 NDU/intuition 决策，避免因陈旧摘要导致负例提前失败。

补丁完成后已有独立只读复核，`git diff --check` 返回 0；本地 `just fmt` 仍返回 127，原生编译及运行未执行。此处描述已经写入的代码和回归，最终门的实际结果须另行记录。

若要完整表达规范里的 explicit abstain，应另行设计并验证 utility terminal boundary 的 receipt/trace 语义，兼顾 `prepare_intelligence_run` 与 `suspend_after_ndu/resume`，在原 NDU 回执基础上形成明确的 canonical terminal outcome。不能伪造一份 intuition receipt，也不能静默重写调用者已绑定的 intuition 候选、概率或 policy。

硬可行性之外的慢路与排序策略消费仍须由声明式 projection/policy 接通。可行的非 advisory 选择不会仅因排序不同而被本补丁拒绝。完整 utility explicit-abstain 成功终态与一般排序协议仍是后续工作。

## 7. 模型版本、预算与终态的核对

`model_worker_generation.rs::GenerationWorkerSessionV1` 固定 worker identity/generation 与完整 loaded ModelManifest，并在每次执行重新核对；精确候选完成进一步绑定完整 manifest、原输出、源观察及 usage。Native AppServer 配置中则是 model 字符串/服务侧绑定；不能把一个 model alias 推断成不可变 weights、tokenizer、preprocessing 和 adapter 字节的证明。

`native_run_control.rs::NativeAdmission` 只限制并发 slot，源码也明确不是 token/计费/设备内存账本。动态 NDU 的 modeled unit、墙钟时间、队列时间与 provider 实测费用需要分开记录和约束，不能相互顶替。

审阅的 native run control 对已观察终态支持回读；可能已派发但无终态的请求保持未知，不自动重放。local candidate 提交未知也保留 Indeterminate。当前合并后的 journal reservation 已包含 response capture、local pending commit、neuron pending receipt 和 native headroom；本次没有确认新的遗漏或将 unknown 误标成功的确定缺陷。

## 8. 依赖顺序

1. 对本轮 generation/候选覆盖及硬可行性消费补丁执行原生格式化、编译与 Agentd 回归；不把静态通过替代运行证据。
2. 在已实施的停止/排除保护之上，设计 utility explicit-abstain 成功终态以及声明式排序与慢路策略，不把准备失败改写成成功终态。
3. 实现并在普通 Agentd 入口安装真正的 invocation/composition provider，派生当前 owner 输入和不可变模型/参数版本，而不是继续只保留 setter/trait。
4. 接入真实多模态 encoder，将实际 observation 与 preprocessing、输入消耗/截断记录绑定到联合 latent/状态；共享 encoder 的一次执行和多 cell 复用要保留真实证据。
5. 实现异步 Cell/control adapter，保留 admission 在先、实际排队/期限、模型版本、原回执和 commit/recovery 次序。
6. 将联合状态、完整动作候选、条件生成转移、全局 utility 和剩余预算交给 NDU；将实际 provider 资源结算与 modeled units 分列。
7. 为 native AppServer 来源补全精确候选 prepare/commit 适配，并补齐每一步 intelligence/context 绑定，之后才考虑放开现有 CLI 组合限制。
8. 从普通入口完成有界端到端资格：输入与模型版本、NDU 决策、真实输出观察、全程预算、同一候选最终字节和明确终态都在同一证据链中。局部 CPU、HIA、模型实验或 host 单测各自提供其限定范围的证据，不能代替这项产品闭环资格。
