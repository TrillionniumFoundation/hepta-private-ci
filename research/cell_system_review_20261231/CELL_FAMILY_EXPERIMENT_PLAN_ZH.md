# 七族分化细胞：下一步实验与 HIA 接口计划

日期：2026-12-31。代码固定审读基线：`8e58696`。本文是拟执行实验和接线规格；除单独列出的既有代码/资格及本轮 morphology 比较验证外，不宣称这些新实验已完成。文献编号 N1–N12 见 [neuroscience_notes.md](neuroscience_notes.md)。

## 1. 共同起点与研究规则

保留现有 7 family、11 role、17 bindings。七族不是七套独立数值内核；当前角色包装复用 Sparse/Temporal 等实现。实验必须改变实际观测、状态、学习或行动机制，不能以增加类型名作为结果。每次先明确可证伪的因果预测，再实现最小变更和必要对照。

开发顺序按证据依赖推进：纯数值与状态契约 → 对应宿主端口 → outcome/observation 证据 → 真实 owner 的 candidate/adoption 边界 → 保留任务和新任务收益 → 多代未见任务。并行适用于不同机制的研究；同一链条中，后一步不能以预期结果代替前一步实际证据。

## 2. 每族一个明确机制、对照、接线点及失败条件

| 族 / role | 本轮应优先检验的机制和任务 | 必要对照 | 已有接线点、下一条真实数据连接 | 明确失败条件 |
| --- | --- | --- | --- | --- |
| **Perception / Representation** | 在固定共享 encoder 后设置有界、可恢复的快适应表征；以真实迟到教学结果触发小范围更新。用带噪声/背景漂移但标签含义不变的任务流，另测含义变更流；比较适应速度和旧表征保持。N2/N3 为候选机制依据。 | 冻结 encoder/head；相同参数与更新次数的普通 adapter；置乱 teaching signal；相同事件次数但随机触发。 | `shared_encoder.rs::SharedEncoderOwnerV1::encode_for_cells` 已生成共享 features；在其后、head 前加可独立开关的适应器；状态进入 typed checkpoint，提交仍通过 `cell.rs` owner。共享 feature 的原始版本与适应版本必须可区分。 | 新分布收益依赖额外 encoder 调用；旧探针输出漂移超预算；乱序/恢复后状态不一致；置乱教学信号仍取得同样收益且无法解释机制。 |
| **Memory / MemoryRead** | 原始事实保真路径与可压缩/回放的语义路径分开；以包含相似事件、冲突更新和延迟提问的任务检验选择性 replay。N10 提供计算模型线索，N12 提供经验因果干预要求。 | 无记忆；相同字节预算的原始检索；压缩但无 replay；随机 replay；删除/替换所需事件。冻结 encoder 与读头训练预算，避免把检索收益和模型训练混为一谈。 | `memory_model.rs::MemoryCellArtifactV1::predict_q12` / `MemoryCellModelPortV1` 已是真整数模型，但不是完整 episodic store。新检索和 replay 端口需绑定外部 source/episode/时序；模型端口的预测输出仍按其真实定义处理。 | 记忆替换后行为不按任务因果关系改变；压缩制造不存在事实；答案来源无法绑定；exact-memory HOLD 被伪装成 q<1 收缩；重复 replay 偷增训练/检索预算。 |
| **Prediction / Predictor** | 利用现有高精度 TemporalV2 状态，在其上训练有限视野预测头及独立校准；用带变点和非均匀采样间隔的受控序列，检验真实时间尺度而非采样次数。 | 最后值/简单统计预测；同参数无状态 head；现有 TemporalV2 加冻结读出；同参数常规 recurrent predictor；时间戳置乱但样本量相同。 | `temporal_trace_v2.rs::TemporalTraceConfigV2`、`TemporalTraceCheckpointV2`、`CellKernelV1::step`；从现有 authoritative Q61 state 投影到只读特征，再接预测头。NUM-01 修复是基线，不重新实现。 | 单步好而多步误差恶化超预算；重采样即变结果却声称连续时间一致；校准误差/拒答率恶化；用 Q24 投影替换 Q61 持久状态；HIA borrowed-buffer 未过资格却当上线内核。 |
| **Control / Value、Decision、Planner、Router** | 先检验真实 native utility router 的资源敏感选择：选择少量专家、必要时 abstain，在固定任务预算下改善结果。Planner 的更长搜索只作后续独立机制，不能用角色名称替代。 | 固定最佳分支；同度数随机路由；同调用预算的全部候选或常规 router；不含任务上下文的 router；oracle 仅作有标记的诊断上限。 | `hepta-intelligence/src/cell_circuit_route.rs::CellCircuitRoutePolicyV1::{evaluate_route,evaluate_selected}` 已对 native head 求值；host 必须先持久化 route，再求值被选 child。将真实结果/成本回馈到学习 owner，禁止用调用方填入的 logits 冒充推理。 | 收益完全由额外分支/调用产生；head schema 相同但 latent 语义不兼容；abstain 或未提交 route 仍 dispatch；路由 proposal 与实测 outcome 对不上。 |
| **Action / ActionProposal** | 将提议、实际执行、独立结果和延迟学习关联；在可重复的工具/环境任务中注入拒绝、延迟、重试和丢失确认，检验 feedback 是否改善后续行动。 | 不使用 outcome 学习；错配/置乱 outcome；固定行为策略；相同失败/重试轨迹与相同合法 candidate masks。 | `cell.rs::{prepare_cell_step,decide_cell,commit_cell_step}` 产生 state/proposal receipt；实际 effect 的已有边界是 `hepta-memory/src/production_writer.rs::ProductionFinalUseOutboxDispatcher::{dispatch,reconcile}`。需新增/核验二者的 operation 对应及 destination observer → learning episode 接线，不能假设天然相连。 | 把成功 receipt 当实际效果；重复外部效果；indeterminate 被计成功；反馈来自 proposer 自评；恢复/重试改变因果归属。外部 authority 仍归原 owner，不能转移给 cell。 |
| **Verification / Evaluator** | 冻结评价规约后，以独立未来窗口和已知真值的故障注入测验资格门：评价器应拒绝错误结果并保持正常结果可用。这是测量机制，不预先要求再造一个学习模型。 | 同源自评 vs 独立观察；去掉 future-window 或 baseline 对照；错误/缺失证据；相同样本预算和同一预先冻结阈值。 | `hepta-types/src/cell_role_gates.rs`、`metric_kind.rs` 和 `hepta-neuron/src/cell_role.rs::check_role_metrics` 已检查 role/metric 结构；`cell_evidence.rs` 绑定诊断，明确非 attestation。把真实观察和 evaluator 测量接至现有 owner，而非新增“可信”字段。 | 对已知错误的接受率超阈值；Evaluator 与 proposer 证据源实际相同；未来窗口泄漏；只检查结构便声称任务正确；反复调整阈值至同一 holdout 通过。 |
| **Learning / Plasticity** | 在受控延迟任务中验证已有三因子更新的因果 credit，再接到真实 owner：同一活动在不同未来结果下应产生正确方向的参数组更新，并带来保持约束内的新任务收益。 | 无 eligibility；标量共享 modulator；现有向量 projection；组间置乱/符号反转 modulator；相同更新范数/步数；小网络精确梯度只作诊断参照。再以 replay、受控 renewal、protected-subspace adapter 做持续学习比较。 | `plasticity.rs::accumulate_plasticity`、`plasticity/real_time_credit.rs` 已有向量投影和只读时钟 credit；`cell_update.rs::propose_cell_update` 产生 candidate。`hepta-agentd/src/plasticity_learning_producer.rs` → `plasticity_runtime.rs` 已有真实 producer；补全 outcome coordinator 和每种 kernel 的合法信号 adapter。 | 只有 delta/receipt 没有独立确认的新 artifact 使用；错位反馈同样有效；晚期新任务学习塌陷；旧任务损失超预算；Temporal/HCSN 直接冒用 SparseCheckpoint eligibility。 |

## 3. HIA 接口规格：拟新增数值工作，不冒称已上线

下表是接口设计，不是当前仓库已有 HIA 符号列表。先把每族的一段纯数值运算做成可比较的小 ABI，再通过现有 Rust/owner 宿主连接。cell、scope、generation、schema、source frontier、操作标识、证据和 adoption 仍由相应宿主管理。HIA 算术成功不能自行生成这些事实，也不能给外部 effect 授权。

| 族 | HIA 候选纯数值输入 → 输出 | 必须保持的语义和资格证据 | 宿主接入位置 |
| --- | --- | --- | --- |
| Perception | 有界 Q24 feature、adapter 参数、调节量 → 适应 feature、受限更新统计 | 固定长度/范围；溢出前拒绝；确定舍入；冻结参数时与原 feature 路径一致；需区分 encoder 本体和 adapter 原生化 | `SharedFeatureBatchV1` 之后到 `CellHeadV1` 之前；共享原 feature 不被原地改写 |
| Memory | 现有 HMCELL3 Q12 输入及参数 → 整数 readout；另行实现受限 replay 索引打分 | 先与 `predict_q12` 的舍入/夹取/输出逐项比对；exact fact 的保存/来源由 owner 处理；replay 索引不等于内容正确 | `MemoryCellModelPortV1`；新增 episodic/replay 服务仅返回受来源约束的输入，不绕过模型 contract |
| Prediction | Q61 state 的只读 Q24 投影、读出参数 → 有界多视野预测/误差统计 | 第一阶段只做读出；不把 Q24 投影写回 authoritative Q61 state。完整 TemporalV2 kernel 若目标 lowering 不支持，保留宿主实现并报告 unsupported | `TemporalTraceCheckpointV2` 的只读投影出口；预测头及 calibration 宿主单独绑定 |
| Control | 有界 native utility logits、合法候选/成本、margin → 选中索引/abstain | 复现 deterministic tie-break 和 margin；保留成本单位；非法/缺候选失败；不得让外部自报 logits 顶替原 head 执行 | `CellCircuitRoutePolicyV1` 的真实 head 输出之后；host 持久化 route 后才允许 child 求值 |
| Action | 已绑定输入的 activation、candidate mask、资源约束标志 → proposal 索引 | 与 `decide_cell` 当前合法候选、非正分数时 abstain、canonical tie-break 相同；不返回 effect permission | `decide_cell` 的纯选择段；state commit 和 final-use outbox 保持为宿主职责 |
| Verification | 独立观察器给出的有界 prediction/target/error 样本 → 整数计数、误差和阈值比较值 | 对计数、缩放、极端值和空样本定义清楚；数值汇总不证明 target 真实性或 evaluator 独立 | metric receipt 的数值产生端；`check_role_metrics` 仍是结构/身份校验而非观测 oracle |
| Learning | 已绑定 eligibility、modulator、组投影和 trust-region 参数 → candidate group delta、截断/舍入统计 | 与 `accumulate_plasticity` 的 Q24 运算、排序和边界保持一致；迟到反馈的 occurrence time 与 delivery time 不混淆；有界历史需真实 owner 证明 | `plasticity.rs` / `real_time_credit.rs` 纯数值段；候选交 `CellUpdatePortV1` 与真实 Agentd producer，不能直接改 live weights |

每个候选至少保留四种互不替代的证据：数学条件/范围推导；精确或高精度 reference 与极值/反例；真实 native HIA 执行和既有 claim 的逐项结果；真实宿主任务收益及状态恢复。测试通过不自动证明全输入等价，refinement unsupported 不等于通过，宿主进程启动也不等于 native 数值资格。

已有 HIA 审核显示，scalar CMOV gain 工作有真实 native 执行和四类 claim 的限定通过，但 baseline/candidate 使用同一 ELF 的情形只能支持 unchanged/no-adoption，不能写作净优化。TemporalV2 borrowed-buffer 完整核虽能 emit，其 lowering/refinement 限制不能被 scalar 结果覆盖。既有 Q24 field/phase 在 Python wrapper 内的原生执行，也不等于七族全部经过 Agentd 正式路径。[H1][H2]

本轮 morphology 的 `aH+b` 包络可作为迁移预算的独立标量计算目标；其 native 算术资格只覆盖该算术。真实矩阵 T、权重、完整延迟历史、在途消息及 epoch/fence 仍需 owner 提供并复核。[M1]

## 4. 横切机制：先以功能验证，不新增家族

| 功能 | 首个可检验实现 | 消融与失败条件 |
| --- | --- | --- |
| 慢巩固 / astrocyte-inspired | 独立慢状态，只在重复且一致的独立证据出现时提高保留权重；读出不改事实源 | 与相同写入次数的固定周期巩固、随机门控比较。若仅多写数据即解释收益，不能归因慢状态。N4 只支持生物机制动机。 |
| 活动与资源稳态 | 按活动/队列/成本反馈调节稀疏目标或更新预算，限制调节速度和幅度 | 固定阈值、等总预算、反馈置乱；若保持活动范围却降低任务能力，则控制目标无效。此处是工程控制假设，不宣称 N4 已证明软件稳态方案。 |
| 教学与活动隔离 | 活动端口不接收未来标签；教学端口只影响受控更新，向量组映射已有则复用 | 未来标签泄漏检查；教学端口关闭/置乱；固定范数下 scalar/vector 对照。新增字段本身不计能力。 |
| 结构更新 | 受预算的 split/merge/rewire，冻结迁移函数与历史处置，等待足够段内收敛/任务观察再评估 | 固定图、同度数随机图、同容量扩展；若频繁迁移放大超过段内收缩或事实丢失，拒绝该计划。低使用率不能单独作为删除判据。 |
| Communication | 已有共享 role 承载类型化、带年龄/版本的消息；改变带宽、延迟和内容做因果实验 | 空消息、同字节噪声、正确内容但错时序；保留消息丢失/超龄及重试开销。多 agent 数量不等于协作收益。 |

## 5. 运行协议与资源分配

每一项新实验先冻结一个 manifest，至少记录：源码/runner 身份、环境依赖、数据生成器/任务族、训练/开发/未来评估划分、模型与参数量、所有比较 arm、随机种子、最大训练步/交互/调用/内存、合法动作、失败/超时计分、主指标、保持容忍度、最低有意义收益和停止条件。模型或任务流一变即形成新实验身份，不能挪用旧资格。

初期可用可复现的小任务流定位机制：Perception 使用表征漂移；Memory 使用带来源和冲突的情节检索；Prediction 使用非均匀时间序列；Control 使用不同费用/可靠性的专家选择；Action 使用可重放工具环境；Verification 使用已知真假结果的混合；Learning 使用结果延迟、因果相关性可控的任务。小任务成功只是进入真实任务的条件，不代表通用 agent 能力。

探索实验至少保留多个独立种子并完整记录失败；确认实验的重复数按最小收益与实测方差确定。以独立任务族或独立 episode 为统计单位，避免把同一次训练中的成千 step 当作独立样本。相同环境外生随机变化尽量配对；策略本身改变的轨迹不能被强行宣称完全相同。

所有 arm 同时报新任务适应曲线、旧任务保持、成功/拒答/失败率、观察/动作延迟、参数与状态内存、训练和推理实际成本。预先固定目标方向和非劣容忍度；新能力的确认要求相对于最强预算可比 baseline 的收益达到预定标准，且保持/成本约束满足。零个观察到的错误只描述该有限样本，不等于未来零错误证明。

精确算术、状态迁移反例和 ABI 小测试使用 CPU 即可。需要 encoder、adapter 或 RL 训练时优先通过 HeptaRuntime 分配 Colab/Kaggle，选择能区分候选机制的任务规模。readiness/plan 成功不等于 execution；保留真实执行终态、stderr、环境、provider/job/request 身份和原始输出。失败 run 不覆盖，修复形成新 runner/hash/request；未知成本填 unknown，不填 0。

研究以问题和证据推进，不用固定 40 小时的空转或重复训练替代方法改进。长任务必须说明期间检验哪些假设、出现什么反例会改变路线、何种指标使该候选停止。资源暂不可用时可推进独立证明、代码和小规模反例，不把定时重复搜索当作闭合。

## 6. 具体开发出口与闭合定义

| 出口 | 需要产生的工件 | 可以关闭的范围 | 仍不可据此宣称 |
| --- | --- | --- | --- |
| 纯数值 ABI | 逐族最小 contract、range/rounding 说明、独立 reference、实际 HIA required-claim 回执 | 对应冻结算术的实现/资格缺口 | 整个细胞、整个 graph、真实 Agentd 已合格 |
| Typed state/port 接线 | 一个 kernel 的真实输入、checkpoint、时钟、恢复、拒绝/abstain 轨迹 | 该 kernel 的特定生命周期与端口连接 | 七族共有的全能力干细胞 |
| 经验→学习→使用 | 观察来源、活动/反馈对应、candidate、新 artifact、后继真实消费、独立效果、回退记录 | 该任务/范围的实际 learning/adoption 路径 | 持续学习的普遍收益或递归学习能力提升 |
| 分裂/合并 | 真实迁移函数、完整历史/消息 cut、epoch/fence、残差/增益证明或测量、迁移后真实恢复 | 在声明假设和范围内的变维迁移资格 | 任意高频迁移收敛、exact-memory 严格收缩 |
| 持续学习 | 多轮分布变化、旧能力保持、新任务效率、关键消融、预算可比 baseline | 指定任务族上的净学习收益 | 对所有现存 agent 的完全超越 |
| 递归改进 | 多代 learner/课程变更、未见任务族、冻结 learner 对照、所有搜索/评估成本 | 被实验范围支持的学习能力改进 | 无条件或无限递归加速 |

最先应把 Learning/Action/Verification 的因果数据链贯通，因为没有真实 outcome 和独立判断，其他族的快速写入或结构可塑性无法知道自己是否改进。Perception/Prediction 的数值实验、Memory 的事实保真与 replay 消融可以独立并行。Control 在相同 native feature/branch 条件下研究路由；通过后再扩大规划深度，避免同时改变太多因素。

## 7. 现有实现依据及复核边界

文献依据使用 [neuroscience_notes.md](neuroscience_notes.md) 中 N1–N12；下列代码链接固定审读版本。文件名和 API 存在是接线起点，不作为端到端调用已经成立的证明。

- 分类与执行：[cell_role.rs（types）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-types/src/cell_role.rs)、[cell_role.rs（kernel wrapper）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_role.rs)、[cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_kernel.rs)。
- Perception：[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/shared_encoder.rs)。
- Memory：[memory_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/memory_model.rs)。
- Prediction：[temporal_trace_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)。
- Control：[cell_circuit_route.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)。
- Action：[cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell.rs)、[production_writer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-memory/src/production_writer.rs)。已读 `ProductionFinalUseOutboxDispatcher` 为非 test 入口；这不证明现有 cell proposal 已自动连接到它。
- Verification：[cell_role_gates.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-types/src/cell_role_gates.rs)、[metric_kind.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs)、[cell_evidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_evidence.rs)。
- Learning：[plasticity.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/plasticity.rs)、[real_time_credit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/plasticity/real_time_credit.rs)、[cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/cell_update.rs)、[weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-neuron/src/weight_edit.rs)、[plasticity_learning_producer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)、[plasticity_owner_evidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs)。
- **H1 HIA 执行边界**：[HIA_EXECUTION_AUDIT.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/research/cell_system_review_20261229/continuation_7ecbb/HIA_EXECUTION_AUDIT.md)。该历史审计有自己的更早基线与运行日期；本文只沿用其限定事实，不把历史设备状态当本轮实时状态。
- **H2 scalar CMOV 资格**：[CMOV_REVIEW.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e58696/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/CMOV_REVIEW.md)。冻结 claim 为 `core_admission`、`behavior_equivalence`、`encoding_check`、`lowering_refinement`，证据承担的作用互不替代。
- **M1 本轮 morphology 条件界**：[MORPHOLOGY_THEORY_ZH.md](MORPHOLOGY_THEORY_ZH.md)；独立跨稳态半径分支审核：[ROOT_BOUNDARY_REVIEW.json](ROOT_BOUNDARY_REVIEW.json)。这是比较系统验证，`agentd_qualified=false`。
