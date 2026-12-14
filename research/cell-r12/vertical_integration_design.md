# Agentd → Cell → 提交 → 反馈：最小纵向接入设计

2026-12-13，America/New_York。本文记录纵向接入的只读设计阶段，尚未启动新的 Cell 生产 owner 或完成该接入。R12 后续另行完成了 [现有 CellSplit 恢复缺陷修复及 37 项 Rust 验证](cell_split_recovery/README.zh-CN.md)；该局部修复不等于本文纵切面已实现。下文把实际代码与待实施设计分开。

## 1. 结论与基准

最小合理改动是接通一个使用真实观察、原生推理、持久状态、至少两个合法业务动作和独立结果回执的 Cell。保留 Agentd、inference.control、Cell journal、intuition.policy、learning.ledger 的既有所有权，先使用 V1 数值核完成一条纵向路径，再扩展多群体与更多细胞。

**本设计阶段没有发现一个 ≤300 行、可独立验证的修补就能闭合默认生产接入。** 当前主要缺口是尚未实现的纵向组合及其版本、生命周期协议。加一个没有真实启动/消费点的 wrapper 或复制七角色 enum 不解决这些问题。局部恢复 bug 与默认 Cell 接入应分别修复和验收。

版本必须明确区分：主线基准是 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`；R11 研究基准是 `3442fe7b416365b0ed565705ebe89cb3679832d3`。当前 R12 工作树继承研究线；审阅时本地提交对应的同树远端提交为 `13afa8d044997b10ad7ee87915f16271954ea1e2`，树为 `7b0d2dc9c38387f91e48098ca5ce202003554ee6`。

`terminal_host.rs` 在 e76 不存在，是 R10/R11 新增路径，R11 修正后的 blob 是 `dccf0f85b604ad996f05e4b709747c648c7e8995`。相反，e76 的 V2 checkpoint 已有 `split_state_v1` 纯投影，R11 基线没有该主线增量。生产移植应按提交/功能边界集成，不能用研究分支整棵较旧核心树替换新主线。

来源：[主线 Neuron owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/neuron_runtime.rs)、[R11 V4 host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3442fe7b416365b0ed565705ebe89cb3679832d3/codex-rs/hepta-agentd/src/terminal_host.rs)、[R11 Rust 验证范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3442fe7b416365b0ed565705ebe89cb3679832d3/research/cell-r11/rust/README.zh-CN.md)。

## 2. 当前真实调用链

| 边界 | 当前实际行为 | 缺口 |
|---|---|---|
| `AgentdNeuronOwner::tick` | `InferenceControlModelPort` → `NeuronRuntime::tick_with_inference_control`；持有长期 runtime/control | 构造不激活 daemon；它不是 `CellStateOwnerV1` |
| `AgentdOwnerPortsV1::collect_neural_signal` | 消费 host 预备的 `SparseConfig/SparseTick/neural_previous`，核验 objective/NDU，纯 `sparse_tick` | 不读取长期 Cell owner，不做 Cell inference admission、CAS 或 journal commit |
| Cell API | `enter_cell_step`、`infer_cell_with_clock`、`decide_cell`、`commit_cell_step` 已实现 | 当前 codex-rs 非测试源码未发现 Agentd 产品调用这一组 API |
| R11 V4 builder | `with_terminal_product_v4` 安装 runner/provider/policy/shared-terminal bootstrap；`runtime.rs` 会启动配置好的 shared-terminal owner | builder 的已见调用点仍在资格测试，不能推断普通 CLI 已自动组装完整材料 |
| R11 V4 `stage` | 重算纯 sparse successor，要求策略 state_digest 与之相等，再准备/校验策略证据 | 是预备输入的一致性检查，不证明数据来自真实 Cell inference 或自然分化 |
| terminal learning | 原生结果捕获、同一 learning writer、dataset freeze、replay relation、terminal fitting 已存在 | 不是通用 Cell adapter/权重训练与采用服务 |

来源：[canonical 神经端口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_product.rs)、[Cell 执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell.rs)、[Cell 推理/readback](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_inference.rs)。

## 3. 接入切口：保留纯 worker，把提交交给长期 owner

`intelligence_product_runner.rs::prepare_with_run_fence` 通过 `spawn_owner_work` 在 `spawn_blocking` 中运行 canonical 流程。permit 属于 worker；请求超时不能终止已经运行的 blocking task。现有模块依赖这个 worker 没有持久 effect/ledger 能力，因此晚结果可丢弃。

直接在 `collect_neural_signal` 里放可写 journal 并调用 `commit_cell_step`，会使超时后仍运行的 worker 继续推进状态。保留当前 timeout 包装不足以保持旧契约。这是待接入设计的约束，不是当前纯计算实现的既有错误。

已有切口是 `canonical_continuation.rs::suspend_after_ndu`：真实完成 Objective/NDU，保留同一 ports、freshness oracle、绝对截止窗口；`neural_input()` 给出实际 NDU 前驱；`resume()` 重查 currentness 且不重复前两阶段。当前 Agentd 产品代码没有消费该 continuation。

**实施选择：** 在创建 ports 时预置受限的一次性结果接收端。worker 建立 NDU prefix 后向 Agentd 宿主发送绑定该 run 的 neural input，宿主请求长期 Cell owner，worker 后续神经端口只接收不可变 committed receipt。不能给 worker journal/签名/账本写权限。continuation 不可 Clone、不可序列化，且借用 ports；不要把它当可任意移动/重复执行的恢复令牌。

宿主在 admission 前检查 run 活跃、scope/generation/source/currentness 与原绝对期限。admission 后由实际 owner 结算已发生的计算及晚到费用；这是 owner 的原事务恢复，不是废弃 canonical worker 自行发布。晚到按 Cell 既有规则弃权，不能重新获取外部动作权限。

来源：[runner/timeout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intelligence_product_runner.rs)、[NDU continuation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-intelligence/src/canonical_continuation.rs)。

## 4. 第一条 V1 切片与精确调用顺序

固定一个已准入 run、一种已选定 encoder/head/bundle、一个 Cell、两个合法业务动作和显式弃权。`CellScopeV1` 包含 agent/cell/run/principal，因此 temporal state 默认不跨 run；跨 run 学习先通过下一代不可变 bundle 实现，工作记忆跨 run 转移另设协议。

长期 Cell owner 按现有 shared-terminal/plasticity bootstrap 模式，显式注入 `AgentdConfig`，在 `runtime.rs` required-task 组启动，服从同一 admission readiness、generation monitor 和 shutdown。它实际持有 Cell journal/witness、只读 encoder、control/readback 端口及有界队列。只有完成真实启动及消费，新增模块才算接入。

`CellOwnerJournalV1` 的 admission table 在 header 中冻结，包含 scope、definition、frontier、初始 writer epoch。第一版每个已准入 run 固定一份分区定义与 journal，限制活跃 run/句柄数；不得往既有 journal 随意加 run 或改 bundle。新 definition/generation 通过 owner 生命周期转移和新 journal 引导。

| 顺序 | 调用与责任 | 不可省略的检查 |
|---|---|---|
| 1 | canonical prefix 完成，宿主接收 `neural_input` | 原 run/snapshot/objective、真实 NDU 输出、overall/neural 绝对期限 |
| 2 | owner 从事实来源取得观察，构造 `CellStepInputV1` | 稳定 operation id、scope、frontier、完整有序掩码、原观察时间 |
| 3 | `enter_cell_step` | `Replayed` 原样返回，编码/模型调用为零；ID换语义冲突 |
| 4 | 若已有 pending，`recover_cell_inference` | 原 raw input、原 feature 请求、只读 readback；缺失/unknown 不能重发 |
| 5 | 新 Ready 请求调用 `infer_cell_with_clock` | admission 持久化先于 native；control 再查当前 lease/generation/deadline；保留原 host queue 成本 |
| 6 | `decide_cell` | 只消费已核验 typed feature receipt，产生 sparse successor/校准/合法 policy |
| 7 | owner 活动边界复核后 `commit_cell_step` | exact snapshot CAS、writer epoch、definition/frontier；checkpoint 与 policy 同 frame；独立 witness ack |
| 8 | 不可变 receipt 返回宿主/continuation | scope/operation/bundle/frontier/checkpoint/model-output/cost 精确关联 |
| 9 | 新策略材料进入后半段 | advisory 不能直接授权外部效果；继续现有 Run/context/FinalUse |

`infer_cell_with_clock` 只测函数入口之后的 admission 等待。此前 actor 排队须另计，避免漏计或与 control queue 重复计费。Cell monotonic 微秒与 Agentd Unix 毫秒不能混用；journal 的 clock epoch 必须可恢复，进程重启不能从新 `Instant` 的零点继续旧历史。

来源：[Cell 类型与晚到 settle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_types.rs)、[Cell journal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_journal.rs)、[R11 长期 terminal owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3442fe7b416365b0ed565705ebe89cb3679832d3/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)。

## 5. 动态 Cell 与策略签名之间的真实断点

`state.rs::start_canonical_intelligence` 在 runner 前 clone `inputs.intuition_request`，runner后 `authenticate_canonical_intuition` 使用这个旧副本。因此只改 worker 内的状态或评分，外层仍会核验旧材料。R11 V4 `stage` 又在执行前准备/核验 Decision、scoring/assignment commitment 与签名；Cell 动态结果出来后不能修改已签材料。

新 opt-in 路径需要两阶段 host orchestration：真实 NDU→Cell commit，然后现有 policy/Generator owners 根据该回执生成完整不可变策略材料，再继续 canonical 后半段及认证。V4 旧契约保留；新路径定义独立 continuation profile 版本。

宿主返回同一份材料给 `state.rs`：committed Cell receipt、run/operation/source/NDU绑定、冻结的 Cell→policy 投影版本、完整 `CalibratedDecisionRequestV1`、qualification/scoring/assignment/Generator证据和 ledger 前驱。外层不能再使用运行前的旧副本，也不能只传一个 checkpoint digest。

这里必须真正实现评分投影：receipt 的 representation 是 drive/prediction，并不是公开的全 activation 向量，不能凭空使用不存在的 activation getter。可用受版本约束的已有输出或新增明确只读结果端口，但单位、校准、OOD、支持证据必须由实际 intuition profile 核验。Cell `selected_candidate` 是建议；最终 propensity 记录真正执行的 policy，不能把建议 one-hot 伪记成随机策略概率。

弃权的接口也不同：Cell candidates 显式含 Abstain；intuition 用 disposition，`production_decision_from_authenticated` 在 ledger 完整候选集补保留 id `abstain`。保持各自有序集合及 digest，不能直接 zip 两种列表。

Cell CAS 与 Decision ledger 是独立提交，不存在跨 journal 原子事务。Cell commit 后、Decision append 前崩溃，必须查回同一 Cell receipt、恢复同一策略绑定/原前驱，再走原历史 Decision 语义；不重复推理、不制造第二个 reward 样本。跨 owner 关联需要持久保留稳定身份，而不是把两个 ack 当成单次原子提交。

来源：[state交接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3442fe7b416365b0ed565705ebe89cb3679832d3/codex-rs/hepta-agentd/src/state.rs)、[V4 stage](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3442fe7b416365b0ed565705ebe89cb3679832d3/codex-rs/hepta-agentd/src/terminal_host.rs)、[策略/ledger转换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/intuition_policy.rs)。

## 6. 依赖方向及真实 readback

目前生产依赖 `hepta-infer-worker-host → hepta-agentd`；Agentd 对前者仅有关闭默认特性的 dev-dependency。不能增加 Agentd→worker-host 的反向生产依赖。

复用现有低层边界：infer-core 定义 feature request/receipt，neuron 定义 `NeuronInferenceControlPort`、`CellInferenceReadbackPortV1`。Agentd 接受这些受控接口。具体 `InferenceWorker<D>` 适配器放在 worker-host 或上层组合根；那里本就可以依赖 Agentd。

已有 native64 CellHead 的 action logits/value/uncertainty 与此端口要求的 drive/prediction 不是相同输出语义；不能仅凭输入都为 64 维直接连接。须选定真实支持 feature 合同的模型，或先定义并验证显式投影与版本。

`InferenceWorker::run_neuron_features_receipt` 已能把真实 worker observation 投影为 typed receipt，应作为具体适配器内部路径。reservation/current grant/期限/请求状态继续由 inference.control 管；Agentd 不能从 digest 自造授权或观测回执。首版可以是受信嵌入式组合根，但必须有真实可执行启动测试，不仅导出一个泛型类型。

尚缺通用持久 readback：未发现非测试 `CellInferenceReadbackPortV1` 实现。一次 `run_neuron_features_receipt` 返回值不等于持久结果查询服务。应在 inference.control 边界保留完整 typed receipt/向量、原 request digest、terminal status 与实际成本；只知道通用 request status/运行计数不足以恢复 drive/prediction。

b49 的[独立接线审阅](typed_feature_readback_review.md)进一步确认可复用 `DurableInferenceControl` 的单 writer journal，但 generic record 未保存完整 typed 向量；native text/capture 的持久字节不能改名替代。另有 host queue 采样在控制调用后才落盘的崩溃窗口：即使后端结果可查回，原 queue 计量缺失仍须保留 pending，不能补零或用恢复时长替代。后续协议应逐项关闭这些子项。

[原费用恢复协议设计](feature_dispatch_cost_protocol.md)提出让原 host 采样随原请求进入同一控制 journal，再由长期 owner 按完整绑定补回 Cell 测量。该版本化上下文仍未实现；完整 typed receipt 存储与这个费用窗口是两个独立子项。

来源：[Agentd Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/Cargo.toml)、[worker-host Cargo](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-infer-worker-host/Cargo.toml)、[worker feature receipt](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-infer-worker-host/src/model_worker.rs)、[control port](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/inference_control.rs)。

## 7. feedback、候选学习与采用

Cell commit 不是结果标签。反馈继续走 `AppServerModelDriver::run_intelligence_with_learning` → 实际 run/相关性核验 → `PrepareNativeTerminal` → 独立 Observer签名 → `CommitNativeTerminal` → 同一 learning writer 的 `append_outcome`。保留 Acknowledged/KnownCommit/Unknown；超时可能已入账时只查原 intent。`append_terminal_credit_v4` 是同一 Outcome 的独立守恒分配，不是新增结果样本。

通用学习先接候选边界：learning owner 从已获准 Decision/Outcome 冻结带lineage的数据集，经 `propose_cell_update` 核验 base bundle、source frontier、trainable mask、from→next generation、预算。该函数只验证不可变候选，不改live权重。不能把现有 terminal tabular fitting 直接当成通用 `CellUpdatePortV1`；需为首种具体后端实现真实 trainer/候选适配。

每份训练行要关联 Cell operation、最终实际动作与独立结果。缺失/迟到/冲突/撤回/pending/censored 保留原义；timeout不自动变失败标签，模型自评不成为独立结果。

候选通过独立评估、no-change、保留能力和总成本门槛后，由 artifacts/selector/FinalUse/生命周期 owner 采用新bundle，并启动下一generation/journal。它与temporal state commit是不同操作。若首版只完成结果→候选工件，应保留“采用尚未完成”blocker。

现有 V1 typed worker 回执还隐含 runtime generation 与 worker generation 相等：[固定 b49 身份审计](generation_identity_audit.md)已沿请求构造、摘要、worker 与回执投影核对。独立 Cell 采用不同模型世代时，可保留不同 worker 实例，但不能假定一个当前 worker 同时支持这些世代。后续新版本须显式分离模型制品、Cell 写者、worker 隔离及 authority 身份，并保存 V1 历史解释；本纵切面继续遵守现有相等约束。

e76 已有 `CellSplitExecutionOwnerV1` 七步 orchestration/receipt ledger，但明确未在Agentd startup安装真实ports。它可以约束将来的 artifact→migration→shadow→selection→FinalUse→fence→CNS切换；不能把这个协调器或纯 `split_state_v1` 投影当成默认生产迁移已接入。

来源：[原生结果捕获](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs)、[Outcome提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/native_terminal_capture.rs)、[Cell update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_update.rs)、[主线Split owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-agentd/src/cell_split_owner.rs)。

## 8. V1 journal 与 V2 multi-population

| 对象 | 真实含义 | 兼容处理 |
|---|---|---|
| `CellOwnerJournalV1` | V1 SparseCheckpoint、admission、policy回执；当前header `HPTACJ03` | 初版直接复用格式与恢复，历史不重编码 |
| `NeuronRuntimeBindingV2` | 完整runtime tuple身份绑定；内部仍是 `SparseConfig/SparseJournal` | 不是 multi-population runtime，不能混淆两个V2 |
| `PopulationSparseConfigV2` | temporal/activation宽度分离、群体内与全局竞争的纯核 | 另设durable owner/codec/校准/迁移版本 |

V2不只是替换checkpoint：当前 `NeuronFeatureRequestV1.expected_output_width` 同时约束drive和prediction；V2要求 temporal_drive长度为temporal_width、prediction长度为activation_width，两者可不同。须显式版本化输出契约与digest，不能任意padding/截断或偷偷复用旧width。

新 PopulationSparseV2 journal 绑定model/generation、normalization、population partition/projection/inhibition、state schema、clock epoch、scope/frontier，并用专有核重放。`PopulationSparseSignalReceiptV2.requires_calibration`恒为true，不能直接套用旧结构校准。

迁移顺序：明确处理旧pending→封存可信V1 anchor→生成迁移候选→新generation/新journal引导V2→shadow→独立评估→原supervisor/CNS切换。映射对每个状态分量明确版本；e76 split投影要求recurrent/eligibility partition、optimizer reset，本身不发布checkpoint。切分/投影不保证行为等价。完成这些前，V2仅作shadow/资格机制，V1继续承担产品回放，两者可以共存。

来源：[runtime binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/runtime_binding.rs)、[population核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/population_v2.rs)、[feature维度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-infer-core/src/neuron_feature.rs)、[主线split投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/cell_split.rs)、[V2 journal明确待办](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json)。

## 9. 分提交实施和可证伪验收

以下均待实施，不是已完成清单；每项都要求真实启动/调用方。

1. **V1 owner与原生control/readback。** 明确bootstrap、scope/clock、Cell journal和原始推理receipt存储；真实backend在组合根注入。叶子测试覆盖原生只调用一次、exact retry、readback不计算、模型身份核验、恢复费用不归零。
2. **NDU continuation与commit接通。** 实际`start_canonical_intelligence`消费长期owner；保留worker permit和原绝对deadline。必须有真正daemon/嵌入式启动测试，不能只直接调用helper。
3. **动态策略材料与动作接通。** cell提交后生成policy绑定，外层认证同一完整材料。至少两个可执行业务动作，比较完整输入、遮蔽/替换Cell输出、固定策略；验证真实动作及独立结果，不只比较digest。
4. **独立反馈与下一代候选。** 一次物理结果一个Outcome；测试迟到/unknown/reconciliation；冻结dataset、真实CellUpdate候选、独立评估。尚未采用则保留blocker。
5. **V2与多Cell扩展。** 新维度契约、durable codec/migration/calibration验收后扩大实例/共享encoder；活动数、状态量、调用数和角色种类数分开计量。

必要故障矩阵：

- admission前取消：无native、无虚构Decision/Outcome。
- admission后结果未知：保留pending，只查原请求，不重发。
- native后Cell commit前退出：原请求readback，原生调用数不增加。
- journal写入/witness/ack丢失：原日志与独立witness恢复相同receipt，不降格已知commit。
- Cell commit后Decision append前退出：同Cell操作/策略绑定恢复，不重推理、不增加奖励样本。
- source/generation在阶段间变化：外部行动和采用重新核验；pending处置、删除及谱系传播未解决时明确保留，不能靠reset掩盖。
- deadline跨越：不刷新期限；晚到记录真实费用并弃权；旧canonical worker不能持久发布。
- 新版本恢复V1历史：原policy/checkpoint不变；不同definition/clock epoch/V2状态不能误解释为V1同代。

这些是持久化、真实执行次数和动作正确性的必要集成验证。本报告没有执行这些新测试，不能引用为通过证据。

## 10. 本轮交付边界

已完成e76/R11差异定位、实际调用链审查、Cell调用位置、策略签名交接、超时worker约束、依赖环、readback持久化、V1/V2兼容以及feedback/采用设计。该设计尚未完成新的owner启动、动态策略签名接入、持久feature readback或新端到端验收；另行发布的CellSplit修复有独立源码、测试和PR证据。

下一步应使一个Cell的新观察真正改变可执行决策，并让推理、提交、结果与更新在同一稳定身份下恢复和核算。这个纵向闭环比增加角色标签更接近原目标。
