# 七类 Cell、共享编码器与 HCSN 事件干细胞的实际连接

审查日期：2026-12-28（America/New_York）。固定源码基线：
`6f9c1d5adba582098378573a56cee66a112c15ec`。

本专项逐段读取下面列出的实现，并在 `codex-rs` 全树检索类型与调用者。
该提交在 `codex-rs` 下的 6,634 个 Rust 文件全部在本地；文件齐备性与
接口调用检索是本报告的范围说明，不是逐行审计全部 6,634 个文件的声明。
报告直接引用的 47 个源码文件均按 Git blob 身份核对，与上述基线完全一致。
没有检出其他分支、修改 Rust 实现或重新执行原生桥的 45 项资格程序。
历史执行结论均链接到保存证据；本报告新增的是固定主干的源码核查。
训练、编辑修复、HAR 比较和文献分析见
[TRAINING_AND_BASELINES_ZH.md](TRAINING_AND_BASELINES_ZH.md)，此处只讨论 Cell 接入。

后续跨分支补查另发现实际 K/V 权重记忆、有限词表语义读出和更完整的 HIA
定点链，详见 [BRANCH_SCOPE_ZH.md](BRANCH_SCOPE_ZH.md)。以下“未找到调用”
与类型/宽度判断均限定上述主干基线，不抹去分支上的这些增量。

## 1. 结论

**当前已有可复用的 Cell 执行基础设施、真实 HCSN 时序主体，以及实际调用原
Rust 消费接口的研究桥；七类 HCSN Cell 的任务能力和日常产品闭环尚未完成。**

需要把三个事实同时保留：

1. 七个名称是研究层的功能分组。Rust 的 `CellRoleV1` 有 **11 个角色标签**，
   `CellDefinitionV2`、角色指标和阈值判定有实际验证逻辑；现有 Cell 执行主路径
   仍使用 `CellDefinitionV1`、`SparseConfig` 和 `SparseCheckpoint`。
2. `SharedEncoderOwnerV1` 真正执行一次 driver 调用并共享特征分配；
   `CellHeadV1` 真正做有界 Q24 仿射计算。Memory 整数模型、来源复核、
   Cell 路由、状态 journal、Outcome/Credit 和参数采用基础设施也有实现。
3. 当前大事件 stem 的七个 head 都是 **4 维 MSE 数值探针**。原生桥把
   **完整 hidden 经 ACT 仿射矩阵投影后的 4 维输出**交给两个 echo/negate
   `CellHeadV1`；尚未把七种任务语义、模型预测、独立效果反馈和新代次实际使用
   串入日常产品请求。

因此，“接口存在”“模型实际运行”“某个角色完成真实任务”需要分别验收。
来源分别为 [角色契约](../../codex-rs/hepta-types/src/cell_role.rs)、
[Cell 执行](../../codex-rs/hepta-neuron/src/cell.rs)、
[共享编码器](../../codex-rs/hepta-neuron/src/shared_encoder.rs)、
[head](../../codex-rs/hepta-neuron/src/cell_head.rs)、
[事件 stem 构造](../../tools/hcsn/direct_stem_20261227/program.py) 和
[原生消费者](../../tools/hcsn/editing_continuation_20261228/native_bridge/rust/consumer.rs)。

## 2. 七类 Cell 究竟对应什么

### 2.1 实际类型与运行契约

`CellRoleV1` 的枚举值是 `Representation`、`MemoryRead`、`Predictor`、
`Value`、`Decision`、`Evaluator`、`Planner`、`Router`、`ActionProposal`、
`Plasticity`、`Communication`。研究中的 CTRL 聚合四个角色，Communication
是跨角色的消息契约，因此“七类”不能直接解释成 Rust 中七个可训练的类。

`CellCapabilityProfileV1` 已绑定 observation/output/state schema、输入/输出/终止端口、
owner、持久化等级、更新模式、objective、资源预算和评价 profile。
`CellDefinitionV2::validate` 会核对角色、state schema、owner 和 fallback；
这些记录明确不赋予执行或采用权限。`RoleMetricAcceptancePolicyV1::evaluate`
会按真实传入的指标值、样本数和阈值生成 Pass/Fail/InsufficientEvidence。
它没有生成训练样本或训练 loss 的职责。
来源：[cell_role.rs](../../codex-rs/hepta-types/src/cell_role.rs)、
[metric_receipts.rs](../../codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs)、
[cell_role_metric_policy.rs](../../codex-rs/hepta-types/src/cell_role_metric_policy.rs)。

全树符号检索中，`CellDefinitionV2`、`CellCapabilityProfileV1`、`CellRoleV1`
的引用均留在 `hepta-types` 的契约、校验、测试及导出内；没有发现它们被
`hepta-neuron` 的执行主路径或 `hepta-agentd` 用于挑选 HCSN 角色模型。
这个结论限定于上述固定提交和明确检索的符号。

### 2.2 当前七个 HCSN head 与各角色缺少的任务闭合

下表的目标和验收是**下一实现建议**；指标名称来自当前
[CellRoleMetricKindV1](../../codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs)。
它们不是已经跑过的七组训练结果。

| 研究 family → Rust 角色 | 当前事件 stem 的真实输出 | 需要交给现有系统的语义 | 最小训练/构造目标与独立验收 |
|---|---|---|---|
| PERC → Representation | 四个无量纲坐标探针 | 带输入来源、时间、缺失标记和预处理身份的 representation | 先限定一种真实观测：给定缺失/噪声/漂移条件学习或直接构造表征；按固定下游任务检查 OOD、missingness、drift、校准、延迟和内存。没有文本/图像/音频适配器和配对任务证据时，不称全模态表征。 |
| MEM → MemoryRead | 四个数值探针，外加共享短时 `(b, ready)` | `MemoryRequestV1` 的 query/scope/entity/time 与 `MemoryReadoutV1` 的来源、状态、prediction kind 和值 | 在独立来源的事件/事实集合上做检索或明确有限记忆赋权；测 recall、contradiction、freshness、abstention、provenance。持续状态不自动提供可寻址、可撤回的长期记忆。 |
| PRED → Predictor | 四个未标注预测量纲的探针 | 给定预测时距的状态预测/分布与校准信息 | 固定训练/验证/未来时间窗口，拟合真实未来值或 proper scoring rule；测 NLL/Brier、多步误差、校准、OOD 和 world revision。当前 `kind='mse'` 只是配置，不会创建未来标签。 |
| CTRL → Value / Decision / Planner / Router | 四个数值探针 | Value 的效用与成本、Decision 的合法候选分布、Planner 的约束计划、Router 的分支选择分别有输出合同 | 固定 legal set 和 NDU 目标；利用真实 outcome 拟合价值/成本或监督路由，再测 regret、task success、Bellman residual、风险校准、计划有效性和路由成本。一个四维 head 不能自动同时证明四项能力。 |
| VERIFY → Evaluator | 四个数值探针 | 候选质量、失败原因和弃权建议；独立评价事实由外部 owner 保留 | 冻结带独立结果的成功/失败样本及旧任务保留集，训练评分或使用可证明的约束判定；分别测 false accept/reject、OOD、retention 和 rollback precision。模型自评分不能替代独立 outcome。 |
| ACT → ActionProposal | 四个数值探针；桥已完整消费其矩阵/偏置 | 明确 action ID/schema、precondition、effect class、expiry 的候选建议 | 对真实、合法、完整的候选集合做监督映射或精确有限规则赋权；测 schema/precondition/effect/expiry，再由既有执行 owner 得到实际结果。目前原生 echo/negate 无此任务目标。 |
| LEARN → Plasticity | 四个数值探针 | 有来源的更新建议、参数布局、约束、保留集和采用结果 | 将 outcome/credit 转成一个具体 head 或 adapter 的可检验目标；按实际 solver 与真实回放产生 candidate，测 usefulness/retention/forgetting/rollback/cost。四个 LEARN 数字尚未生成这些对象。 |

`program.py` 的 `HEADS` 对所有 family 都指定 `{'kind':'mse','dim':4}`；
`probe_matrix` 直接选择/组合 32 个输入坐标；`head_contract` 明确声明输出是
dimensionless coordinate probes。构造过程不使用标签、梯度或 optimizer。
`HCSNStem` 则对每个名字创建普通 `nn.Linear(width, 4)`，返回 raw values/logits。
这证明数值算子和 editable sites 存在，尚未给出表中语义。
来源：[program.py](../../tools/hcsn/direct_stem_20261227/program.py)、
[config.py](../../tools/hcsn/direct_stem_20261227/upstream/config.py)、
[model.py](../../tools/hcsn/direct_stem_20261227/upstream/model.py)。

## 3. 已有真实实现，应直接复用

### 3.1 SharedEncoderOwner 与 CellHead

`SharedEncoderOwnerV1::encode_for_cells` 依次验证 request 和 cell roster，
只调用一次 `driver.encode`，验证输出身份，再将唯一 feature vector 放入
`Arc<[i64]>`。`features_for_cell` 从相同分配返回借用切片。
它是共享和身份绑定机制；具体数值主体仍由 driver 提供。

`CellHeadV1::evaluate` 核对 encoder、generation 和 roster 中的 cell ID，
使用 i128 accumulator 计算 Q24 仿射结果。前若干行是 action logits，
最后两行是 value/uncertainty；uncertainty 必须非负，高于阈值时 abstain。
一般 head 的缩放除法使用整数 `checked_div`；桥中 dense projection 的
ties-to-even 是另一个数值合同，不能把二者的舍入方式混写。
来源：[shared_encoder.rs](../../codex-rs/hepta-neuron/src/shared_encoder.rs)、
[cell_head.rs](../../codex-rs/hepta-neuron/src/cell_head.rs)、
[pinned_projection_v1.rs](../../codex-rs/hepta-infer-core/src/pinned_projection_v1.rs)。

现有非测试二进制 `hepta-cell-population` 的 `Population::evaluate` 确实调用
这两个类型，但构造的是 `IdentityEncoder`，将输入 Q24 原样返回。
它当前不能作为 HCSN body 在普通产品中执行的证据。
来源：[models.rs](../../codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs)。

### 3.2 Cell 执行与状态所有权

`prepare_cell_step → infer_cell → decide_cell → commit_cell_step` 有真实实现；
输入、候选 mask、deadline、资源、owner revision 与 checkpoint 均参与。
`decide_cell` 实际调用 `sparse_tick(&definition.native, ...)`，故当前
`CellOwnerSnapshotV1.checkpoint: Option<SparseCheckpoint>` 不能不经版本化地
当作 HCSN 全部层的 `(b, ready)` 状态。

`CellPartitionOwnerV1` 提供有界内存 owner，`CellOwnerJournalV1` 提供持久路径；
推理的 durable admission/readback 用来避免不确定返回后的重复 dispatch。
`NeuronRuntimeBindingV2` 绑定完整 runtime 身份，但源码明确不将旧 V1
head-only profile 自动升级为新 body/state profile。`continuous_time.rs`
实现时钟、间隔与 checkpoint 绑定，本身不执行数值流。
来源：[cell.rs](../../codex-rs/hepta-neuron/src/cell.rs)、
[cell_types.rs](../../codex-rs/hepta-neuron/src/cell_types.rs)、
[cell_owner.rs](../../codex-rs/hepta-neuron/src/cell_owner.rs)、
[cell_journal.rs](../../codex-rs/hepta-neuron/src/cell_journal.rs)、
[cell_inference.rs](../../codex-rs/hepta-neuron/src/cell_inference.rs)、
[runtime_binding.rs](../../codex-rs/hepta-neuron/src/runtime_binding.rs)、
[continuous_time.rs](../../codex-rs/hepta-neuron/src/continuous_time.rs)。

### 3.3 MEM、CTRL、LEARN 已有具体功能，尚未与新 stem 合并

| 已有功能 | 源码实际做什么 | 与当前新 HCSN stem 的边界 |
|---|---|---|
| 整数参数记忆 | `MemoryCellArtifactV1::predict_q12` 解码 HMCELL3 的 int16 权重，执行两层整数 hard-tanh/bit readout；`MemoryCellModelPortV1` 实现 `NeuronModelPort`；`NeuronRuntime::tick_reference_memory` 有真实入口 | 独立参考记忆模型。它的 `prediction_q24` 显式置零，没有时序 forecasting head；没有调用 `HCSNStem` 或 `(b, ready)` recurrence。 |
| 记忆语义与来源 | `MemoryRequestV1`/`MemoryReadoutV1` 验证有界 schema；`revalidate_memory_readout_v1` 对每个依赖调用 source owner；typed arithmetic interpreter 实际执行五个声明 opcode | 这是来源、读出和有限程序执行能力；MEM 四维探针尚未生成这些请求、读出或来源链。 |
| 路由 | `CellCircuitRoutePolicyV1::evaluate_route` 真正执行 router head、按 margin/uncertainty 弃权、固定 tie break；`evaluate_selected` 只计算选中的 child head | 是可用的数值路由算法。当前事件桥没有接此路由，也没有展示由真实任务训练出的 router head。 |
| NDU | `evaluate_candidates_with_policy` 执行 hard feasibility、policy-bound aggregation、容差 Pareto 和可选 scalarization | 适合作为 CTRL 目标及成本评价的外部 owner；HCSN 的 Call/Put 数值并不天然是 NDU 的效用。 |
| head 学习统计 | `HeadStatisticsV1::from_rows` 真实累计带 bias 的 Q48 Gram/RHS，绑定 feature/target/objective/prior 和 action IDs，支持一致合同下合并 | 可用于明确固定特征的线性 head 学习。输入 teacher/source 的真实性仍由 owner 提供；现有宽度限 64。 |
| 塑性与结果 | `plasticity.rs` 有三因子和 temporal-credit 数值接口；`append_outcome_credit_v2` 实际向既有 LedgerWriter 追加 outcome/credit，并保留部分提交错误；Agentd producer 转交长寿命 runtime | 不是只有空 trait；但没有找到新事件 stem 从真实任务 outcome 到新参数被下一普通请求消费的完整调用链。 |

来源：[memory_model.rs](../../codex-rs/hepta-neuron/src/memory_model.rs)、
[runtime.rs](../../codex-rs/hepta-neuron/src/runtime.rs)、
[memory_cell.rs（类型）](../../codex-rs/hepta-cognitive-types/src/memory_cell.rs)、
[memory_cell_values.rs](../../codex-rs/hepta-cognitive-types/src/memory_cell_values.rs)、
[memory_cell.rs（来源复核）](../../codex-rs/hepta-memory-retrieval/src/memory_cell.rs)、
[cell_circuit_route.rs](../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、
[evaluator.rs](../../codex-rs/hepta-ndu/src/evaluator.rs)、
[head_learning_contract.rs](../../codex-rs/hepta-neuron/src/head_learning_contract.rs)、
[plasticity.rs](../../codex-rs/hepta-neuron/src/plasticity.rs)、
[outcome_credit_v2.rs](../../codex-rs/hepta-intelligence/src/outcome_credit_v2.rs)、
[plasticity_learning_producer.rs](../../codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)。

## 4. 当前 HCSN 事件 stem 的已连接范围

### 4.1 Python body 是实际模型

`HCSNBlock` 有 drive/time/gate/out 稠密矩阵，计算 Call/Put/hit、两状态
affine recurrence、boundary gate 和 residual communication；`HCSNStem`
共享主体并计算七个 head。`session.py` 与 `session_v2.py` 具有真实的 advance、
head patch 准备/采用、generation、游标和 `(b, ready)` 冷恢复。
它们属于研究 runtime，源码没有把 `ADOPTED.json` 或 NPZ 状态自动注册到 Agentd。
来源：[model.py](../../tools/hcsn/direct_stem_20261227/upstream/model.py)、
[session.py](../../tools/hcsn/editing_continuation_20261228/session.py)、
[session_v2.py](../../tools/hcsn/editing_continuation_20261228/session_v2.py)。

还存在一个必须显式决定的时间合同：当前 `dt` 从 `time_pre` 的 sigmoid
产生，`head_contract` 将它声明为 model time units；而原生
`HcsnTimeProfileV1` 使用主机单调微秒和秒。将真实异步传感/交互事件接入时，
必须选择“物理 elapsed time 驱动”或“模型内部时间”，并给出明确编码/换算。
仅把 timestamp 放进一个未解释坐标，不能视为已接通物理连续时间。

### 4.2 原生桥的具体数据路径

下列顺序对应实际函数，不是拟议架构：

1. `produce.py` 取得 tiny 的真实 Python session 后缀及另一个保存的 0.1B
   后缀，导出原始 F32 bits、input、hidden、模型/source/profile、session、
   generation、cursor 和前后状态承诺。
2. `EventStemDriver::new` 重新解码并验证调用者独立持有的 frame/projection
   bytes 与预期身份；将 **完整 hidden row** 和 **完整 ACT weight/bias**
   转为 Q24，构造原有 `PinnedQ24ProjectionV1`。
3. `EventStemDriver::encode` 调用原 `project_into_cache`，保存至
   `SharedFeatureCacheV2`。这个 driver 不运行 HCSN body。
4. `consume` 调用原 `SharedEncoderOwnerV1::encode_for_cells`，把四维 ACT
   投影输出给 `cell:echo` 和 `cell:negate`。两个原 `CellHeadV1` 的 action
   矩阵是正/负单位阵，value=0、uncertainty=1，阈值=1。
5. 消费者另将同样数值放入 `SharedStemQ24BufferV1`，调用真实 borrowed
   view，检查错误 generation、撤回和过期。返回的 authority 是 DENY_ALL。

来源：[produce.py](../../tools/hcsn/editing_continuation_20261228/native_bridge/produce.py)、
[lib.rs](../../tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs)、
[consumer.rs](../../tools/hcsn/editing_continuation_20261228/native_bridge/rust/consumer.rs)、
[stem_feature_binding.rs](../../codex-rs/hepta-infer-core/src/stem_feature_binding.rs)。

**这条路径已证明：真实 HCSN 数值能进入原接口，原接口会执行实际投影、共享、
head 计算和拒绝不一致绑定。它没有证明七个语义 Cell 的能力。** 两个 head
共享同一 Arc 是准确结论；frame 解码、`to_vec`、单独 buffer 构造仍有复制，
因此没有端到端零复制结论。把 ACT 输出先压成 4 维后再 echo，也不能当作
其他六类 Cell 已消费完整共享 latent 的证明。

研究桥位于 `tools/.../native_bridge/rust`，`Cargo.toml` 声明独立 workspace，
以 path dependency 调用原 crate。全 `codex-rs` 检索没有 `EventStemDriver`
或 `HCSNStem` 调用者。保存的 45/45、16 行投影和 32 次 head 消费结果见
[RESULT_ZH.md](../hcsn_continuation_20261228/editing/native_bridge/RESULT_ZH.md)；
本专项没有重跑它们。该报告已分开 tiny 新执行与 0.1B 保存回放。

### 4.3 日常运行入口和采用链

当前 Agentd 已有真实 `LoadPenPhase`/`PredictPenPhase` actor 路径，loader
经 learning-artifacts owner 验证当前注册/撤回/source，再调用原生 HCSN 模型。
但其 profile 是 **HCSNPD01、24 cells、8×2 PenDigits 输入、10 logits、每次
zero initial state**。它与本报告的共享大事件 stem 是不同模型和状态合同。
来源：[hcsn_pen_model.rs](../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs)、
[shared_terminal_pen_runtime.rs](../../codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs)、
[shared_terminal_runtime.rs](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)、
[hcsn_pen_phase.rs](../../codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)。

普通 canonical intelligence 的 `state.rs::start_canonical_intelligence`
要求 runner 和 invocation provider 同时存在。`main.rs` 可安装 runner；
全树检索 `with_intelligence_invocation_provider(` 只找到 `config.rs` 定义，
没有发现固定主干 `main` 安装事件 stem provider 的调用。库允许外部宿主注入，
因此这里的结论是“仓库此入口的接线未展示”，不是关于所有外部部署的断言。
`intelligence_ingress.rs` 中的 seven-owner composition 指产品所有者组合，
不等于七个 HCSN family。
来源：[main.rs](../../codex-rs/hepta-agentd/src/main.rs)、
[config.rs](../../codex-rs/hepta-agentd/src/config.rs)、
[state.rs](../../codex-rs/hepta-agentd/src/state.rs)、
[intelligence_ingress.rs](../../codex-rs/hepta-agentd/src/intelligence_ingress.rs)。

`submit_parameter_plasticity_v1` 已有真实 façade，检索到的调用为两处
`plasticity_runtime_lifetime_tests.rs`。现有 outcome/credit 基础设施不能
据此推成新 stem 的日常自学习已闭合。
候选发布也已有两种不同合同：`hcsn_candidate.rs` 检查 task-BP 的 optimizer
budget、gradient coverage 和记录；`pft_boundary_candidate.rs` 有独立的
非 BP constrained-solver publication，要求线性检查、实际 forward 检查和
worker receipt。应复用合适路径，不能给解析 head 编辑填造 BP 梯度回执。
来源：[hcsn_candidate.rs](../../codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)、
[pft_boundary_candidate.rs](../../codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs)。

## 5. 接口中已经能确定的硬限制

| 接口 | 当前上限/语义 | 对接入的直接影响 |
|---|---|---|
| `SharedEncoderOwnerV1` | 输入/输出各最多 4096 features，最多 4096 cell IDs | 能共享是必要条件，仍要使用与真实 artifact 一致的 driver。 |
| `CellHeadV1` | 输入最多 4096，action width 1..16，再加 value/uncertainty 两行；Q24 输入/参数/输出绝对值 ≤8 | 原有 head 不承诺任意角色输出 schema；分布、结构化记忆、计划等需要显式 adapter/版本。 |
| `PinnedQ24ProjectionV1` | 完整 source width ≤1024，cell width ≤512 | 0.1B 的 width1024 可走当前桥；0.5B 的2048、1B 的2560 不能沿同一 profile 直接消费全宽。 |
| `SharedStemQ24BufferV1` 与普通 Neuron runtime | feature width ≤512 | 不可因 light head 支持4096就推断整个执行链支持4096。 |
| `HeadLearningContractV1` | feature width ≤64，action IDs ≤16 | 要直接复用现有 Gram/RHS 学习，先使用明确的≤64维共享投影，或另行版本化完整统计/solver合同。 |
| `CellRepresentationV1` | drive/prediction 等宽，各1..256，Q24范围[-8,8] | 要定义 PRED/ACT 等数值如何进入两通道及其量纲；不能随意把四个数字赋予动作含义。 |
| `PftParameterShardsV1` | 2..16逻辑owner，每owner一个≤64MiB分片；F32LE/F64LE | 当前完整0.5B/1B F32事件stem超过该全量发布容量。head delta 与完整 base 发布是不同问题；研究分块文件不自动成为原生 owner 已支持的格式。 |

上限直接取自 [shared_encoder.rs](../../codex-rs/hepta-neuron/src/shared_encoder.rs)、
[cell_head.rs](../../codex-rs/hepta-neuron/src/cell_head.rs)、
[pinned_projection_v1.rs](../../codex-rs/hepta-infer-core/src/pinned_projection_v1.rs)、
[stem_feature_binding.rs](../../codex-rs/hepta-infer-core/src/stem_feature_binding.rs)、
[runtime_types.rs](../../codex-rs/hepta-neuron/src/runtime_types.rs)、
[head_learning_contract.rs](../../codex-rs/hepta-neuron/src/head_learning_contract.rs)、
[cell_types.rs](../../codex-rs/hepta-neuron/src/cell_types.rs)、
[pft_parameter_shards.rs](../../codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs)。
事件模型的宽度由 [config.py](../../tools/hcsn/direct_stem_20261227/upstream/config.py)
的 `CORE_PRESETS` 给出。拓宽一个常量不等于同时完成状态、缓存、序列化、预算
和读取者兼容性。

## 6. 最低下一实施任务：先闭合一个真正的 Cell 垂直任务

下面是可分别提交、可明确判定完成的工程任务，不是本报告已实施的变更。
优先选一个有实际来源、明确未来目标和反馈的 **PRED + MEM 读取**小任务；
复用现有小事件 stem 即可，不要求先制造更大参数文件。

### 6.1 定义一个有数据语义的角色合同

在现有 research task 目录新增冻结 task manifest 与 producer，绑定输入来源、
时间单位、预处理、缺失标记、预测 horizon、目标量纲、划分和评价政策。
选择一个已能得到真实未来值的连续记录任务，并单独定义 memory query 的用途。
使用 `CellCapabilityProfileV1`/`CellDefinitionV2` 的字段创建真实绑定；输出至少
能产生 `CellRoleMetricReceiptV1`，交给 `RoleMetricAcceptancePolicyV1` 验收。
完成条件是标签来自独立未来观测，模型输出误差/校准可核算，而不是再次测四个探针。

### 6.2 将已验证桥改成一个受 owner 驱动的真实 body 入口

沿 `shared_terminal_pen_runtime.rs` 和 `hcsn_pen_model.rs` 的既有 owner 路径，
新增独立 event-stem profile/loader/advance 实现，并在
`shared_terminal_runtime.rs` 接入 typed request；不要复用 PenDigits 的 magic 或
zero-state 语义。复用现有 frame 检查和投影代码，同时让当前被选择的 body
实际运行，记录输入和 pre/post state，避免用预存 hidden 冒充本次推理。
Python worker 或 Rust body 都可作为实现选择，但必须给出实际 worker/模型回执。

共享特征应由完整 hidden 经过身份绑定的任务投影产生。若希望立即复用
`HeadStatisticsV1`，可以先冻结 width≤64 的投影；任务头应在该共同 feature
space 上学习或精确构造。现有 ACT→4→echo 路径保留作数值资格，不承担其他
六类角色的表征证据。完成条件是一次真实请求只运行一次 stem，两个真实任务
consumer 读取同一特征身份，并且各自输出有可核查的语义和误差。

### 6.3 给 `(b, ready)` 建立版本化状态 owner

以 `cell_owner.rs`、`cell_journal.rs`、`cell_inference.rs` 和
`runtime_binding.rs` 的所有权及恢复规则为依据，为新 event profile 增加独立
有界 state schema，绑定层数/宽度、数值 profile、session/scope、generation、
writer epoch、cursor、input/source frontier。不能将它塞入旧
`SparseCheckpoint` 字段后沿用旧 digest 语义。

完成条件是一条真实流拆成多次请求与连续执行对应；head-only 采用保持主体
状态的语义明确；body 参数变化有明确 reset/迁移规则；采用前后 crash/readback
不重放外部输入、不跳事件，并能恢复到相同代次和状态。
研究 `session_v2.py` 的冷恢复可以提供对照，但普通 owner 的执行与恢复需要
自己的接线证据。

### 6.4 用真实来源检验 MEM，而非用连续状态替代数据库语义

将角色输入/读出接到 `MemoryRequestV1`、`MemoryReadoutV1` 和
`MemorySourceVerifierV1`；复用已有检索/整数 memory model 作基线。
新 MEM head 可先只生成有界 query/候选排序，事实内容及撤回检查由当前 source
owner 返回。完成条件包含旧事实、新版本、矛盾来源、无匹配和撤回后的结果，
并把 ModelPrediction 与 SourceEvidence 分开记录。

### 6.5 闭合一个 outcome → edit → 下一次真实使用

在已有 outcome/credit 路径与 `AgentdLearningPlasticityProducerV1` 之间增加
具体任务 producer，将独立结果映射到冻结 feature space 的有限目标与保留集。
通过适当非 BP candidate 合同保留 base、约束、实际求解工作量和真实 replay
检查，由现有 owner 完成采用。先做一个 head，便于清楚区分主体状态与 head
generation。对于需要全量 base 的较大模型，先完成版本化分块 decoder/admission，
不能绕过第5节的物理容量限制。

完成条件是同一条可追踪记录含：真实输入、actual body receipt、typed output、
独立 outcome、credit、candidate、评价、接受/拒绝、冷恢复、下一请求使用的
确切新 head 身份，以及旧任务保留误差。训练/编辑的代价与优势只引用同任务
比较，详细方法见 [TRAINING_AND_BASELINES_ZH.md](TRAINING_AND_BASELINES_ZH.md)。

### 6.6 接到普通入口后再扩展七类

为 `AgentdIntelligenceInvocationProviderV1::build` 实现受宿主拥有的具体
provider，并在 `main.rs` 的正常组合中明确安装，连接真实 observation、Memory、
NDU、artifact 与上述模型 owner。复用 `state.rs::start_canonical_intelligence`
的既有校验。完成条件是普通 ObjectiveStart 路径实际使用新 stem 产生任务输出，
不是只让 qualification binary 或 example 调用成功。

之后扩展 CTRL 的真实 router、ACT 的 typed proposals、VERIFY 的独立评价与
LEARN 的保留/回滚目标。每增加一类，沿第2节对应任务和角色指标验收；
共享时序主体可复用，数据语义、目标函数、owner 调用及效果证据仍各有责任边界。

## 7. 对“干细胞”的准确定位

当前可成立的工程含义是：**一个可共享、带连续时序状态、具有明确可编辑位置的
HCSN stem，为不同任务 head/adapter 提供数值表示。** 它可以与既有 Cell
生命周期、Memory、NDU、路由和塑性基础设施组合；实际原生研究桥已证明
其中一段接口可以工作。

将同一 latent 接到七个名字不会自动形成七种认知能力。判断 stem 是否比为每个
任务单独训练模型更有价值，应在相同数据和资源下量化共享迁移、任务间负迁移、
持续保留、模型/状态内存、延迟，以及一次编辑对其他角色的影响。
本基线的最短可检验进展，是第6节的一条真实角色任务和采用闭环；其余六类的
能力状态应继续按各自的实际目标、调用者与结果记录。
