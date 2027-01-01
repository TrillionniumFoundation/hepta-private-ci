# Current repository audit for multimodal NDU control

日期：2026-12-28（America/New_York）。全树 identity：`16c1932916813ff7e862020b65a6b4c37a8dace2`。本地恢复后保留原审计要点，并补充下文最新 Cell taxonomy 与调用链核对。机器可读统计见 [INVENTORY.json](INVENTORY.json)。

Baseline: `dcf21de7635ae7f295f87748bee040bc49f62bd5` (main read through the GitHub connector).

## Coverage

The full Git tree contains 22,619 leaf paths, all blobs, with no gitlinks. There are 10,424 paths under `codex-rs`, 9,019 under `research`, and 1,409 under `tools`. File extensions include 6,975 Rust files, 2,811 Python files, and 1,960 Markdown files. These counts are a complete path inventory, **not a claim to have reviewed every line or executed every branch**. [INVENTORY.json](INVENTORY.json) preserves counts and exact blob identities for the central files read.

Semantic review covered the shared encoder, deterministic utility recursion, generation owners, completed-rollout adapter, joint empirical Bellman model, entropic action tables, their integration design, and recent HCSN/Cell research reports. Published experimental results below were read from the pinned repository; they were not rerun by this audit.

## Baseline implementation to reuse

| Layer | Current source | Implemented scope |
|---|---|---|
| Shared input representation | `codex-rs/hepta-neuron/src/shared_encoder.rs` | One concrete driver invocation per request, immutable Q24 features shared through Arc with up to 4,096 cells; driver implements actual encoding. |
| Deterministic recursion | `codex-rs/hepta-ndu/src/recursive.rs`, `RECURSIVE_UTILITY.md` | Finite 1–512-step signed-Q32 recursion with ordered events, immutable objective/context and terminal-outcome reference. |
| Generation budget owner | `codex-rs/hepta-ndu/src/modality_portfolio.rs` | Emit plus four named Refine actions, fixed MP1 profile, decoder reserve, actual execution handshake; values supplied externally. |
| Joint transition model | `codex-rs/hepta-bellman-operator/src/joint_world_model.rs` | Immutable empirical outcome/successor pairs, counts and source identities; no invented independent marginal factorization. |
| Risk-sensitive backup | `codex-rs/hepta-bellman-operator/src/joint_entropic.rs` | Positive fixed eta, stable F64 empirical CE, frozen continuation, declared reward contract; no population/error guarantee. |
| Whole candidate table | `codex-rs/hepta-bellman-operator/src/joint_action_table.rs` | All candidates use one model/state/target, complete support required, cumulative structural work precheck, all-or-error. |
| Offline final evaluation | `codex-rs/hepta-ndu/src/generation_rollout.rs` | Required modality masks, physical/modelled resources, measured whole-rollout latency once; no model execution. |
| Native integration plan at the audit baseline | `experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md` | The historical plan says its owner/Bellman adapter is not implemented. This round implements the scoped C1a research seam; see the C1 section below and current status. |

## Mathematical semantic boundaries

`docs/learning/NDU_FBSDE_SPEC.md` specifies an augmented state including task state, memory, preference, budget, and effective parameters. A run freezes selected parameters; parameter control updates candidates for subsequent adoption. Its stochastic regression uses `Z Sigma = B`, not `Z = B/dt` unless the covariance is `dt I`.

The existing fixed-eta entropic backup is a declared risk-sensitive profile. It is not automatically equivalent to the specification's general NDU model with forward endogenous preferences and a registered driver depending on utility/noise sensitivity. The deterministic discounted recursion is another explicitly selected baseline, not the definition of every admissible driver. Inputs define initial state and retained conditioning information. Any compression to a single initial latent needs a sufficiency argument.

[native_joint_20261223/THEORY_ZH.md](../../experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md) already derives joint-pair dependence, continuation and law-changing gradients, root CE versus average conditional CE, finite-horizon bounds, and the difference between portfolio mixing, time allocation and categorical control. These should be reused, not reported as novel work.

## What the experiments establish

The 12/23 joint-law experiment uses a small known four-atom model, 41 contexts, and 2,048 training seeds. At N=512 its empirical-joint mean root CE is -0.1619205419, versus -0.2099517074 for empirical marginal-product control, -0.2402290139 for risk-neutral control, and -0.1609596486 for the known-law oracle. This is a mechanism result, not natural media generation. The published full data have independent saved-result checks, but their scientific execution was local fallback after cloud observation failed.

The E64 research-line aggregate cited by the current report records 16 natural contexts, 64 actual encoder forwards and a 16×4×768 feature bank. The private original bank was not rematerialized or verified in this audit. It therefore provides an existing asset lead, not a fresh encoder experiment.

The 12/28 HCSN report contains 21 saved HAR fits. Full HCSN BP achieves mean accuracy 87.6485% with median complete fit 112.9600 s; GRU 87.7616%/39.6110 s; Transformer 86.5400%/36.8572 s; fixed-body HCSN plus ridge 84.3909%/6.6309 s. HCSN can learn useful representations in this task, but the full current fit is slower than the strong recurrent/Transformer baselines.

The continuous renewal stem uses ready and boundary-readout states in [0,1] with an exact triangular affine interval flow. Constant inputs yield two negative eigenvalues, not an autonomous oscillation. Three dense parameter-count tiers and seven heads exist, but those heads are four-dimensional numerical probes. The cited native bridge is ACT echo/negate and does not establish full-modality foundation-model capability.

## Initial priority blockers at the audit baseline

This list records the starting gaps. Implementations, published commits and remaining acceptance items after this round are tracked in [STATUS_ZH.md](STATUS_ZH.md).

1. **C1:** Connect the existing immutable Bellman table to the existing MP1 owner using complete state/target/model/unit/cost bindings, preserve decoder reserve, and require separate real execution acknowledgment.
2. **E2:** Train a natural-input adapter to initial latent and preference/belief state, preserve missing-modality and conditioning semantics, and test on independent inputs.
3. **G1/T1:** Actual natural text/audio/image/video decoding, joint task loss and cross-modal consistency, with encoder/stem/decoder training gradients and correct law/stop/reset effects.
4. **C2/T2:** Calibrated conditional joint outcomes and rare-event support, strongest fixed schedules and ordinary training at equal measured total cost, including controller/decoder/failed attempts.
5. **P1–P3:** Ordinary Agentd provider installation, authenticated outcome/evaluation consumers, learning/adoption/next-use lifecycle and independent future-task evaluation.
6. **H1:** Qualified target numerics and device kernels; integer/direct or bounded fixed-point kernels alone do not constitute a full tensor training backend.

## Privacy and historical source scope

The current `research/PRIVACY_REDACTION_NOTICE_20261224.md` removes private raw archives and bound artifacts from the public tree and prohibits their republication. The historical `research/ndu_completion_20261219` directory is absent from this main tree. It was inspected read-only as background and is not being restored. New public delivery must contain public methodological/code increments and newly produced nonsensitive evidence only.

## 当前七家族 / 十一角色：不能按同一层统计

当前 [cell_role.rs](../../codex-rs/hepta-types/src/cell_role.rs) 的 Rust `CellRoleV1` 有 **11** 个枚举值：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。源码明确这些是 authority-free 语义描述合同，不是执行命令。`CellCapabilityProfileV1`、语义 `CellDefinitionV2`、`CellStepReceiptV1` 保存 owner/objective/resource/schema/generation 等绑定，不自动安装 runtime。

[HCSN ARCHITECTURE.md](../hcsn_foundation_20261227/ARCHITECTURE.md) 定义的是七个分化家族：

| 家族 | 映射的语义角色 | 当前证据和边界 |
| --- | --- | --- |
| PERC | Representation | [SharedEncoderOwnerV1](../../codex-rs/hepta-neuron/src/shared_encoder.rs) 能真实调用 driver 一次；自然模态编码须由 driver 提供。[population/models.rs](../../codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs) 使用 IdentityEncoder，不能当成新 HCSN body。 |
| MEM | MemoryRead | 真实整数 [MemoryCellModelPortV1](../../codex-rs/hepta-neuron/src/memory_model.rs) 与持久 owner 存在；不能把它的能力转给 event stem 的 MEM 四维探针。 |
| PRED | Predictor | 独立经验 [joint_world_model.rs](../../codex-rs/hepta-bellman-operator/src/joint_world_model.rs) 有联合预测；HCSN 同名头的真实预测分布/校准须另验。 |
| CTRL | Value、Decision、Planner、Router | [CellCircuitRoutePolicyV1](../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs) 实际执行 router 和选中 child；MP1 有预算状态机。它们不证明四维 CTRL 探针具有根 NDU/规划语义。 |
| VERIFY | Evaluator | 数值界、mask、校准拒绝和验收合同存在；不等于独立结果评价器或通用语义验收能力。 |
| ACT | ActionProposal | [native bridge](../../tools/hcsn/editing_continuation_20261228/native_bridge/README.md) 真实调用 ACT 投影与两个 CellHead；echo/negate、value=0、uncertainty=1 明确为数值传输 fixture，不是自然 decoder。 |
| LEARN | Plasticity | 实际编辑、[task-BP handoff](../../codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)、独立 [PFT boundary handoff](../../codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) 均存在；不自动代表普通请求已采用且下次使用新 event stem。 |

Communication 是跨家族合同。这是七家族到十一角色的显式设计映射，不是数学矛盾。当前七头各四维，头名称不等于对应任务能力。

本次在完整已检出的 `codex-rs/**/*.rs` 精确检索 `CellRoleV1`，只命中 `hepta-types` 的 role/metrics/split 合同及测试；在 neuron、agentd、intelligence 中没有该符号的直接使用。此结论限定为该提交/符号检索，不排除仓外宿主以其他表示安装组件。

实际 [CellDefinitionV1](../../codex-rs/hepta-neuron/src/cell_types.rs) 含 `NeuronRuntimeConfigV1 + SparseConfig + candidates`，不含 role 字段。语义描述 `CellDefinitionV2` 并非该执行结构已经完成的升级，不能只按版本数字推断互操作。

## 执行管线、模型族和跨 Cell trace

[cell.rs](../../codex-rs/hepta-neuron/src/cell.rs) 已有真实 prepare → model request → sparse state transition → legal policy → owner commit；校验 scope/source/objective/NDU snapshot、encoder/model tuple、deadline、完整候选 mask。[cell_types.rs](../../codex-rs/hepta-neuron/src/cell_types.rs) 有独立 admission/pending/readback、实测 queue cost、状态和 receipt 同时提交合同。这里的 NDU snapshot 是输入绑定，不能据此称该管线为 NDU solver。

[CellHeadV1](../../codex-rs/hepta-neuron/src/cell_head.rs) 是实际 Q24 affine action/value/uncertainty head，最多 4,096 输入和 16 action。[runtime_types.rs](../../codex-rs/hepta-neuron/src/runtime_types.rs) 的通用 Neuron runtime 输入最多 512、drive/prediction channel 最多 256，须与 light head 区分。[continuous_time.rs](../../codex-rs/hepta-neuron/src/continuous_time.rs) 管时钟/checkpoint，不是当前 event body 数值核。

Pen phase、研究 QVI、parameter-memory、稀疏 Neuron、Python 两状态 renewal stem 是不同模型族。它们共享部分接口，不代表彼此任务资格可转移。[hcsn_pen_model.rs](../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 的真实 typed actor 装载/推理，不能当成 0.1B/0.5B/1B event stem 已接入的证明。

已全文核对当前 [upstream/model.py](../../tools/hcsn/direct_stem_20261227/upstream/model.py) 与 [config.py](../../tools/hcsn/direct_stem_20261227/upstream/config.py)：HCSNStem 真正计算 input projection、各层 drive/time/gate/out、renewal、共享 hidden、全部 heads，支持每层 `(boundary, ready)` 续算。返回 raw values/logits，语义由外部任务合同给出。另有 `HCSNLanguageModel` 的 token embedding/lm_head wrapper，所以不能称仓库完全没有语言模型架构；wrapper 存在也不证明已训练完成或全模态生成质量。

直接赋权三档为 100,824,092 / 503,687,196 / 996,692,508 参数，来自真实矩阵和紧凑 DCT/解析程序；参数量不是独立知识量。[ARCHITECTURE.md](../hcsn_foundation_20261227/ARCHITECTURE.md) 的资格覆盖有限序列因果性、历史作用、编辑/恢复和续算，不能直接扩展为自然全模态任务质量。

需要区分三个层次的闭环证据：

1. 数值复合：共享 stem → 多 heads、router → selected child、Cell journal replay、原生 bridge 两个 fixture heads。这些实际存在，仍非七类角色语义全部接通。
2. 外部数值环境：[CELL_TASK_BENCHMARK.md](../hcsn_foundation_20261227/CELL_TASK_BENCHMARK.md) 的 16 场景 × 64 tick、独立模拟 plant 与预算消费。该辅助控制组件及 MSE/冲量评分不能转称全局 NDU 或自然多模态闭环。
3. 本题的产品全链：自然输入 → 当前 event stem → 真实角色组合/decoder → 独立结果 → credit/候选 → owner 采用 → 下一普通请求使用。本审计未取得覆盖该链的当前 trace。Agentd 精确检索 `submit_parameter_plasticity_v1` 仅见定义和两处 lifecycle test 调用，`with_intelligence_invocation_provider` 仅见定义。接口/测试不能证明 canonical main 已安装此闭环，也不能据此断言仓外宿主永远无法安装。

[HAR encoder 比较](../hcsn_continuation_20261228/encoder/README_ZH.md) 确实训练当前事件主体，共 21 个预定拟合；它是九通道、128 时点窗口分类，不是自回归生成或七类 Cell 语义完成。任务表示学习、完整成本优势、全模态 foundation model 是不同验收项。

[当前 native bridge](../../tools/hcsn/editing_continuation_20261228/native_bridge/README.md) 保留 Float32 输入/hidden、state 和 model/profile/session 身份，调用实际 Q24 projection/cache/SharedEncoder/CellHead。0.1B 部分明确是保存证据重放，fresh body 仅在 tiny fixture。原生 projection 完整源宽度最多 1,024，不能截断 0.5B/1B 后假称兼容；独立 Rust capsule 也不是完整生产 workspace 资格。

## 本轮 C1 的限定范围

原 [INTEGRATION_ZH.md](../../experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md) 的 owner/Bellman seam 是本轮复用实现目标。新增显式 research API 冻结 model/target/objective/generator/units/state-encoding/reward-contract/cost，整表校验先于唯一 choose mutation，net utility 不重复收费，执行 ack 独立。生产默认选择不变。

只按 **C1a typed research seam** 验收；**C1b 自然 decoder 执行闭环仍未关闭**。语义 digest 是调用者声明，不是 state sufficiency、来源认证或预测精度证明；独立 ack 要执行端回填，不能凭 digest 证明其诚实。数值 fixture 不称自然生成。实际构建/测试已完成，阶段记录、初始失败、前置依赖修复和最终源码身份见 [C1_GATE_RECEIPT.json](C1_GATE_RECEIPT.json)。

## 发布期间的主分支更新

全树清单与基线语义审阅固定在 dcf21de。发布 C1 前，主分支已前进到
280005fdee48c9254c37da8c6c2ecb3b0a385cc8；此前本轮 e0ff2d9d 提交仍是其祖先。
完整路径差为本轮已发布的 38 个文件，加外部修改的两个文件：
`docs/learning/NDU_FBSDE_SPEC.md` 与登记其 blob 的 `docs/learning/ALGORITHM_SPECS.json`。
Rust、Cargo 与构建配置没有变化；本轮保留这两份更新，以新 main 为父提交正常前进。

已补读两文的完整差异及当前 NDU 定义。变化是参数场工程参考的来源对齐：
规范将当前稿件指针移到 hepta-papers 的 journal/jmlr 固定版本，并继续区分
参数/优化器状态、生成过程初态、训练时间与推理深度；历史评价记录及独立任务质量/成本要求仍保留。
这些是该规范的更新内容；本轮没有把外部论文的新指针当作已独立复现的 Hepta 定理或训练效果。
原 NDU 定义、`Z Sigma = B` 与运行中冻结选定参数的合同不变。

精确路径差与两版文件身份见 [CONCURRENT_PARENT_DELTA.json](CONCURRENT_PARENT_DELTA.json)
及 [CONCURRENT_DOCS_IDENTITIES.json](CONCURRENT_DOCS_IDENTITIES.json)。
两个 C1 普通 Git 推送与远端核验见 [C1_PUBLICATION_RECEIPT.json](C1_PUBLICATION_RECEIPT.json)。

自然输入可设置初态，也可能必须继续作为条件信息；“只保留初值”需要充分统计量或可观测性假设。MP1 text/audio/image/video 与其他 encoder/rollout 顺序须显式映射；MAC、结构工作单位、真实 latency 是不同量纲。

## 同时服务实验发布期间的 HCSN 二阶增量

在本轮一般 NDU 证据提交 `37419ad1` 之后，外部提交
`d58520d330c6fe5e2c3a0eb58db904da898f3b6e` 新增四个二阶扫描相关文件。
发布门确认祖先关系、四文件增量与本轮白名单无重叠，并核验十二项被测依赖不变后，
以正常 fast-forward 保留该提交；未覆盖并发成果或重置被测工作目录。

这四份文件现已全文补审。新增 `SecondOrderStem` 实际接入支持可微反向传播的三角仿射扫描，
是显式可选的完整 stem 执行方式。给定系数的扫描工作量为 O(BTD)、理想依赖深度为 O(log T)；
状态反馈系数的因果生成、非线性连接点的二阶光滑性和真实设备吞吐量仍需各自分析。
本轮 joint-clock、抽样反馈和一般 NDU 资格程序尚未采用该执行方式。

静态公式、测试设计、精确源码身份和外部证据取得范围见
[CONCURRENT_HCSN_DELTA_ZH.md](CONCURRENT_HCSN_DELTA_ZH.md) 及
[CONCURRENT_HCSN_DELTA.json](CONCURRENT_HCSN_DELTA.json)。本轮没有执行其新增测试；
上游引用的外部 51 项原始回执未取得，保留为上游文档声明。该增量不改变本轮已经取得的
六次 Colab 结果，也不把一般 NDU 的 C1 敏感度定理扩展为一般 C2 定理。
