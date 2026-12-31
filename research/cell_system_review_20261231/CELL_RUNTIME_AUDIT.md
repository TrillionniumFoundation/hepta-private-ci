# Cell runtime、分化与学习闭环源码审计

日期：2026-12-31。固定源码基线：`8e5869608ec18e94b997001865ef5b191c901176`。

本报告聚焦 cell runtime、七族/十一角色、持久化、typed split 和学习入口。文件清单核对与重点源码审阅不等于运行全仓测试；原生验证以单独保存的实际日志为准。

## 1. 判断

现有框架已有可保留的类型化状态机、持久日志、角色约束、受约束候选生成与独立采用接口。下一步应让不同计算内核在同一 owner/journal/评价/采用边界内运行，并让每次状态迁移和学习增益可以复查。把七个 family 改称七类脑细胞，或把外部 agent 连续修改仓库称为 RSI，都不补齐真实任务闭环。

“干细胞”宜定义为可分化的计算协议：类型化状态及动力学、输入/输出端口、参数与可训练掩码、短期/长期状态、eligibility、目标/成本、谱系、持久化与失效行为。HCSN 是可研究的内核候选；已有 Sparse、Temporal V1/V2 也具有不同状态语义。没有证据要求所有角色必须采用同一状态方程。

七族、十一角色是责任与接口分类，不是七个已训练完成的通用能力模块。实际个体数和进一步子类型应由任务迁移收益、负迁移、状态容量、误差传播、通信与部署成本决定。

## 2. 七族与十一角色

| family | 主角色 | 已核验机制 | 不能据此宣称 | 下一项可验收工作 |
| --- | --- | --- | --- | --- |
| Perception | Representation | SharedEncoderOwnerV1::encode_for_cells 一次 driver、不可变 feature 共享；bounded multimodal stem projection | identity encoder/固定投影不证明自然多模态能力 | 冻结 encoder/source，比较共享/专用 head 与独立编码器；缺失模态、跨域和端到端成本 |
| Memory | MemoryRead | MemoryCellArtifactV1::from_bytes/predict_q12 真实 HMCELL3 int16、两层整数 hard-tanh/bit readout；MemoryCellModelPortV1 | prediction_q24 明确为零；不能当 forecasting head 或 HCSN 长期记忆证明 | exact bytes 冷加载；容量/干扰/删除与撤销；真实查询保持集 |
| Prediction | Predictor | Sparse、Temporal V1/V2，V2 全 Q61 checkpoint 与 typed replay | trace 滤波不等于 world model | 真实 prediction head，冻结未来窗口、多步误差/校准、无更新基线 |
| Control | Value、Decision、Planner、Router | CellCircuitRoutePolicyV1::evaluate_route/evaluate_selected 执行 native router；margin/uncertainty abstain；greedy first-max；只执行选中 child | router 数值不是 NDU/动作权限；Planner 名称不证明规划能力 | 固定预算的选择性计算、错误转路、abstention；后续有界预测搜索 |
| Action | ActionProposal | cell prepare/infer/decide/commit、candidate mask、截止时间与持久 receipt | 决定/commit 不是外部动作终态 | 真实 action owner/FinalUse/outcome；未知结果用原 operation 对账 |
| Verification | Evaluator | metric profile/receipt、角色分离、split admission 合同 | 结构有效和 fixture 不代表独立质量评价 | 冻结候选的完整覆盖、未来窗口、强基线、负结果与真实成本 |
| Learning | Plasticity | 三因子统计、参数组约束、row-QR weight edit、candidate-only update；Agentd producer/owner 与 NDU/neuron evidence adapter | proposal 不等于新权重已采用或 RSI 净收益 | 同任务 outcome→credit→owner signals→candidate→独立评价→采用→不同任务 cold next-use |

Communication 可附着于任何一个具体 family：10 个主角色加 1 个跨族角色，共 17 个合法 family-role 绑定。重放保留具体 family，Communication 不是 wildcard。

主要源码：

- [neuron/cell_role.rs](../../codex-rs/hepta-neuron/src/cell_role.rs)：CellFamilyV1::admits、CellDefinitionV1::bind_role、CellRoleKernelV1。
- [types/cell_role.rs](../../codex-rs/hepta-types/src/cell_role.rs)：十一角色与 capability/definition/receipt。
- [shared_encoder.rs](../../codex-rs/hepta-neuron/src/shared_encoder.rs)、[memory_model.rs](../../codex-rs/hepta-neuron/src/memory_model.rs)、[cell_circuit_route.rs](../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs)。
- [plasticity.rs](../../codex-rs/hepta-neuron/src/plasticity.rs)、[weight_edit.rs](../../codex-rs/hepta-neuron/src/weight_edit.rs)、[cell_update.rs](../../codex-rs/hepta-neuron/src/cell_update.rs)。

## 3. 可保留的框架基础

CellDefinitionV1<K>、sealed CellKernelV1 和对应 checkpoint 保留内核类型。CellMixedKernelV1 已容纳 Sparse、Temporal V1、Temporal V2 三种，不应沿用旧文档的“两种”结论。partition identity 冻结具体内核；typed journal 通过同一 K::step 重建状态，同名 schema 不能静默重新解释旧 checkpoint。

bind_role 把 family、cell/scope、generation、parameter bundle、state schema、objective、metric profile、evidence owner 约束到原 definition。普通 flow 已分离 admission、inference dispatch、decision 与 commit；未知提交须由原 owner 的原 operation readback 对账。

优先补 typed readback、普通学习触发、payload 到采用、跨代迁移和真实 benchmark。没有依据整体推翻 owner/journal 架构；新动力学以新版本 kernel 和显式迁移进入，避免每族重复实现生命周期与恢复。

## 4. Typed split 的真实进度

基线 cell_split_typed.rs、cell_journal_genesis.rs、cell_population_genesis.rs 已实现 live source 的 exact-Q61 分裂材料，绑定原 source/targets、operation/request、checkpoint 与 witness head。children 可从保留的 genesis frame 冷重开后继续普通 step。

- prepare_split_genesis 是 shadow 冻结，不停止父 writer。
- fence_split_genesis 是实际持久父 fence；采用仍需 route/owner handoff。
- 独立 HPTACG01 header 与普通 HPTACJ03 不互相重新解释。
- 当前 split 入口具体绑定裸 TemporalTraceConfigV2；并未泛化到 role-wrapped 或 mixed Cell。children 的索引不重叠且覆盖父宽度，native model、normalization、time constant、state schema 和 encoder 必须保持；它证明精确状态分区，不证明自动产生新的动力学类型或七族功能。
- CellSplitExecutionPortsV1 仍是外部组合接口。source header 明确 Agentd startup 未安装生产 port；索引检索实现仅见测试 MockOwners。

剩余真实组合包括 artifact publication/current head、native migration/checkpoint、shadow 比较、父 writer quiescence/fence、CNS/route 切换、FinalUse、故障回滚与新 generation 冷使用。只读 observer 不授予这些能力。

源码：[cell_split_typed.rs](../../codex-rs/hepta-neuron/src/cell_split_typed.rs)、[cell_journal_genesis.rs](../../codex-rs/hepta-neuron/src/cell_journal_genesis.rs)、[cell_population_genesis.rs](../../codex-rs/hepta-neuron/src/cell_population_genesis.rs)、[cell_split_owner.rs](../../codex-rs/hepta-agentd/src/cell_split_owner.rs)、[CELL_SPLIT_OWNER.md](../../codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)。

## 5. 本轮已实现修复及验证边界

固定基线普通 journal 已泛型化，独立 CellOwnerJournalReadbackV1 仍固定 Sparse，导致 TemporalV2/Mixed/role-bound 状态不能使用同一个独立只读入口。

**第一阶段**泛型化 CellOwnerJournalReadbackV1<W,K=SparseConfig>，保留 Sparse 默认与原 bytes/replay/共享锁/witness。真实文件回归覆盖 TemporalV2 Q61 低位、role-bound V2、mixed variant、committed receipts、pending inference、双 reader、writer 互斥、witness 失效、complete-unwitnessed/torn tail；普通 open 继续拒绝 genesis。

**第二阶段**增加仅 TemporalV2 的显式 reopen_with_split_genesis。它要求原 source、targets、host-retained identity 和完整 acknowledged witness，复用 writer 原有首帧 codec 与同一 replay，持 shared lock；不创建状态、不修补、不更新 witness、不重复模型调用。提供原 genesis receipt 的受 witness 检查只读访问。

新增真实文件测试覆盖正常 genesis 与后续 child commit/pending、Q61 低位、source/target order/identity 错绑、缺失/失效 witness、complete unwitnessed suffix、torn genesis、writer 互斥、CJ03 不能冒充 genesis。

**最终原生验证：410/410 passed、0 skipped、exit 0。** 独立 Mac 上以 cd0a 上游及三阶段最终格式化源码，在三个相关 crate 的精确源码投影中执行 hepta-neuron 全 crate 测试；rustc 1.96.0，测试前后 13 个候选文件 SHA 一致。第一阶段曾发现并修复测试宏歧义，最终集成包含该修复。全 workspace 和其他下游 crate 未在本次范围运行。见 [FINAL_SOURCE_MANIFEST.json](FINAL_SOURCE_MANIFEST.json)；独立核对发布字节为 13/13 一致，见 [FINAL_SOURCE_INDEPENDENT_CHECK.json](FINAL_SOURCE_INDEPENDENT_CHECK.json)。

重放等价的功能性依据是：相同 admitted definition table 和初态，每帧调用同一 apply_frame<K>/K::step，归纳得到相同 checkpoint、receipt 与 pending admission；genesis 初态来自原 full-Q61 codec，没有 Q61→Q24 往返。这不证明学习收益或 RSI。

## 6. 学习入口：局部 API 不代表全项目

hepta-neuron::IndependentModulatorV1 字段私有，公开方法只有读取，索引检索只见定义、导出、测试构造。这个局部 API 缺生产构造路径；**不能推广为全仓没有学习 producer**，也不能新增接受 caller-authored digest 的公共 constructor 假造独立结果。

固定基线已存在：

1. AgentdState::submit_parameter_plasticity_v1/submit_topology_plasticity_v1。
2. AgentdLearningPlasticityProducerV1 持 bounded handle。
3. PlasticityRuntimeHandleV1 转到长生命周期 PlasticityRuntimeOwnerV1。
4. owner 持 proposal writer、artifact/ledger frontier、trust、evidence resolver、独立 anchor/fence。
5. PlasticityDynamicOwnerEvidenceResolverV1 用 NDU journal 当前 selected projection 核对 modulator，用 anchored SparseJournal 核对 eligibility，用已发布 policy 核对 broadcast，重算具体 parameter signal。

实际缺口在上游和下游：普通任务终态/credit 尚未形成已接通的非测试 coordinator；owner signals 与原任务参数/trace 的因果绑定、candidate materialization、独立评价、selection、采用和 cold next-use 不能靠 facade 自动完成。CURRENT_IMPLEMENTATION 明确 upstream self-iteration coordinator 未 product-composed。

这一产品 evidence adapter 具体依赖 SparseJournal/SparseCheckpoint。不能因此认定 TemporalV2/HCSN 的学习信号已被同一个 owner 接受；需要独立 typed eligibility/parameter 映射与迁移合同。trace 数值不能无定义地当梯度或 reward。

源码：[plasticity_learning_producer.rs](../../codex-rs/hepta-agentd/src/plasticity_learning_producer.rs)、[state.rs](../../codex-rs/hepta-agentd/src/state.rs)、[plasticity_runtime.rs](../../codex-rs/hepta-agentd/src/plasticity_runtime.rs)、[plasticity_owner_evidence.rs](../../codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs)、[CURRENT_IMPLEMENTATION.md](../../docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md)。

已有 [ORDINARY_LEARNING_SLICE_DESIGN.md](../cell_system_review_20261227/review/ordinary_learning_slice/ORDINARY_LEARNING_SLICE_DESIGN.md) 提出上层同进程组合宿主、唯一 ledger owner、原 Decision 保留、credit historical readback、shared frontier 与 payload codec。它仍是设计，不能复述成已实现能力；实际改动须逐块复核当前源码。

## 7. 下一轮的可验收终点

先完成一个窄而真实的 changed-adoption 切片：保留同一普通任务的原 Decision/模型调用/outcome，独立 credit 绑定当次 native parameter/eligibility；选择一类冻结 head，以受约束方法生成 exact candidate bytes；完整候选在冻结数据/未来窗口实际评价，经原 owner 选择采用；新进程不同任务冷加载确切新内容，与原基线及无更新基线比较，演练回滚。

| 层面 | 首个可测变化 | 必须保留的证据 |
| --- | --- | --- |
| Typed state | 本轮 readback/split readback | 固定源原生日志、bytes 不变、原 witness、Q61 等价 |
| 普通任务数据 | Decision→native→outcome→credit→dataset，唯一 writer | 同一任务身份、独立真实 owner receipts、未知结果对账/冷恢复 |
| 学习信号 | 原任务到 NDU/eligibility/broadcast 的 typed 映射 | causal/content binding、撤销/漂移拒绝、数值单位与参数范围 |
| 单家族参数 | 有限 head 的 delta→payload codec | baseline/new payload 身份、protected fields、量化/舍入、保持集 |
| 采用与使用 | 原 Selector/FinalUse/Artifact CURRENT 后 cold next-use | 新 generation、不同任务、真加载与效用/成本、回滚 |
| 结构分化 | 父 fence→exact migration→shadow→route cutover | 父停止写、children 真使用、故障恢复 |
| RSI 研究 | 更新器/搜索策略自身的受约束改进 | 多轮冻结强基线、未来任务净收益、所有发现/评价/部署成本 |

仅做 no-change、写 proposal、模拟 future time、重复查询旧模型或执行一个很长的远程训练，都不能代替上述终点。失败和无净收益同样保留。

## 8. 待语义确认的合同差异

CellDefinitionV2::validate 检查 role/state schema/owner/fallback，但不强制 definition objective 与 capability objective 相等；实际 bind_role 会检查。旧 golden fixture 明确使用不同 objective。由于已有 wire identity 和直接消费者，添加 equality check 不是无条件兼容修复；先确认两级 objective 的语义、消费者与版本。本轮未修改。

## 9. HIA 仿射上界独立审查

19-op Core 计算 ceil(A*x/65536)+b。输入 A<=2^20，x,b<=2^32-1，q<=2^36-1。P=A*x<=2^52-2^20；q*65536<=2^52-2^16，两个 wrap multiplication 在受限域内不绕回。checked subtraction 强制 0<=P-qS<S，恰好验证 q=floor(P/S)。最大结果 17*(2^32-1)=73,014,444,015<2^37。

有效商最大 68,719,476,720；声明上界 68,719,476,735 多出的 15 个值仍被余数检查拒绝。先行 q guard 排除 q+2^48 的 u64 乘法 alias。独立 Python u64 operation interpreter 对 17,112 个原始/随机/错误商/alias/边界样例与 Fraction reference 比较，0 差异。

见 [HIA_AFFINE_INDEPENDENT_REVIEW.json](HIA_AFFINE_INDEPENDENT_REVIEW.json)、[independent_hia_affine_review.py](independent_hia_affine_review.py)。这是算术功能审查，native admission/lowering 要另有实际报告，尤其需保留 int.sub.checked 的 trap 效果，不能把未消费 guard 输出作为无副作用死代码移除。该 scalar operator 不推导真实矩阵增益、不证明实际迁移误差或采用、不提供性能收益。

## 10. 审计期间的主线增量与 Phase3

主线 cd0a961152013bdd93da42261c04750ce4fcb0ea 新增 ProgramCellConfigV1/ProgramCellCheckpointV1 与真实 journal 测试。它是 source-bound threshold-matrix 离散状态内核，使用首个匹配 rule 的固定优先序；输入为有界 numeric JSON，非运行任意程序文本，也不是连续 renewal/HCSN 动力学。CellMixedKernelV1 的原三个分派仍需与这个新的独立 sealed kernel 区分。源文件为 [program_cell.rs](../../codex-rs/hepta-neuron/src/program_cell.rs)、[cell_program_journal_tests.rs](../../codex-rs/hepta-neuron/src/cell_program_journal_tests.rs)。

本轮后续 Phase3 候选实现原 owner 的 witnessed_sparse_eligibility_history，直接缩小 action-time 状态与 Sparse 学习信号的接线缺口。它仅提取真实 Sparse/role-Sparse/mixed-Sparse 的 eligibility，保留原 typed 历史来源和两种不同锚点；明确拒绝 Temporal 与 ProgramCell。该实现已纳入上述 410 项最终原生回归；完整 Agentd 学习采用仍未因此闭合，详情见 [TYPED_LEARNING_BRIDGE_DESIGN.md](TYPED_LEARNING_BRIDGE_DESIGN.md)。

其中 checkpoint_monotonic_micros 明确表示原 Cell tick 输入时间，不能替代外部 action-owner 的实际 dispatch/commit 时间或反馈可用时刻；历史 query 仍核对原 commit frame 身份。

## 11. Phase4 生产接线审查

后续以 `babf43ee70f29270bc89db8b8c0dc7796c5d0bf3` 核验实际 production loader、dynamic resolver、CellPopulationRun、唯一 LedgerWriter 与 artifact owner。生产 opt-in bootstrap 已存在，但它恢复并持有旧 SparseJournal；V1 query 没有 Cell/action 身份，CellPopulationRun 又按值私有持有原 journal。仅增加一层 delegation 不能闭合学习。

一个具体边界是 `CellWitnessedCheckpointV1.shared_frame_anchor` 表示整个 journal 当前 head，可能已包含其他 partition 的提交，不能事后当成该动作的原 commit frame。最短实际路线是：原 owner 派生并保留精确 Cell commit 与真实 Decision/action 的关系；借同一个 IntuitionPolicyLearningSink 的 LedgerWriter 取得当前 active dataset/witness 与实际 artifact 选择；最后使用显式 V2 query/evidence-set 合同接 CellSparseHistory 后端。保持四类时间的原 owner/单位/clock epoch，Cell tick 不代替动作或 feedback 时间。

完整必要字段、生成者/核验者、借用方式与验收反例见 [PHASE4_AGENTD_OWNER_BINDING_ZH.md](PHASE4_AGENTD_OWNER_BINDING_ZH.md) 和 [PHASE4_SOURCE_INDEX.json](PHASE4_SOURCE_INDEX.json)。本阶段没有新增生产接口、owner 或可伪造证据构造器，未把这条依赖链宣称闭合。



