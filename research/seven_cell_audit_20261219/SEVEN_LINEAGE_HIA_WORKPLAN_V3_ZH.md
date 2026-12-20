# 七类细胞：下一步研究与 HIA 开发计划 v3

本文是新增工作计划，接续[基本细胞与 RSI 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/STEM_LEARNING_AND_RSI_V2_ZH.md)、[完整四臂确认](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/JOINT_CONTINUAL_CONFIRMATION_V2.md)和[普通 feature issuer 依赖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/FEATURE_ISSUER_DEPENDENCIES_20261219.md)。下文各类的下一步任务、接口和验收是拟议工作；“已有实证”栏单独记录已经完成的事实；原协议、确认 seed、原件和已发布结论保持原义。

## 1. 共同底座及当前证据

继续采用**一个公共生命周期、两个可训练模板、确定性服务和七类初始职责**：`SemanticComponent` 管理固定表示上的私有 head；`TemporalComponent` 管理显式递归状态、参数和优化器；检索、规则、计量和工具效果使用各自确定性机制。七类 lineage、11 个 `CellRoleV1`、HNMF population、调度 worker 是不同轴。EVAL 是独立评价职责，不是第八个可训练 lineage。[现有 population 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/scripts/hepta_cells/POPULATION.md)

| Lineage | 已有实证的范围 | 尚不能据此宣称 |
|---|---|---|
| PERC | 原数值 fixture 为固定二维 identity head；另有有界投影、缺失模态和共享 features 契约 | 已有具备通用语言、图像、声音理解的干细胞 encoder |
| MEM | 原 fixture 为 6 参数、64 步 CE；实际私有 head 更新；冻结 Q12 调用/冷读回；真实 11×2 学习后 direct head 已通过 identity 与列缩放的有界导出验证 | 无误差导出、覆盖原无界任务分布，或已接产品在线学习/next-use |
| PRED | 原 fixture 为 hidden=4 GRU、64 步 Adam；持续学习 v2 使用 hidden=6，保留模型、Adam 和数组；已有状态 Jacobian 诊断 | HIA 原生 GRU 资格、持续学习普遍收益或已经复现 CritL |
| CTRL | 原回路使用确定性 dot 合并 MEM/PRED margin；已有具体组合选择与采纳机制 | 已学得一般控制策略或多尺度资源分配器 |
| VERIFY | 规则、身份、回执与数值复核；fresh gate 等推导；研究风险账本 19 子进程/20 拒绝/12 轮通过，两个 HIA 范数内核实际编译运行 | 已有生产独立标签保管、真实数据领取链，或学习型 verifier 能签发资格 |
| ACT | 原 ACT fixture 是本地 ledger，外部效果为 0；原生 MEM port 有真实调用及故障后原结果读回 | 七类技能已经接入真实工具，或工具效果可由模型自己授权 |
| LEARN | 确定性编排、实际局部候选、有限程序比较和完整四臂研究 | 已学会改进规则，或已经证明 RSI |

这些证据分别来自[原七类定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/scripts/hepta_cells/POPULATION.md)、[原生 MEM 接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/NATIVE_MEMORY_INTEGRATION.md)、[v2 原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/results/joint_continual_confirmation_v2.json)与[状态敏感度诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/PRED_STATE_SENSITIVITY_V1_ZH.md)。v2 的 joint−enumeration 主差为 **+0.013620199774550298**，8 个 seed 中 6 个为正；不能以联合事务正确替代学习效果对照。

另须区分三条实现线：研究 MEM/PRED 的 Python 学习；HIA/Q12 MEM 的原生资格及学习后 head 有界导出；main 的 **CPU/Q24 Sequence Reader** 与 A/B/C/D/E 链。D 已在 `e833fb60650dc4c79dd7c9b68e11ccc27fa62494` 发布完整 `neuron.feature.acquire.v2` 客户端，合并后 167/167、0 skip/retry，包含 C 原 161 项。新 operation 返回未消费 grant，旧 turn-start 仍消费自己的 grant；测试 issuer 仍是 fixture，ordinary 启动、真实 issuer 与 Cell/Circuit currentness 待接通。[固定 D 协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/NEURON_FEATURE_GRANT_V2.md)

跨仓升级另有一组版本背景：据 [HIA_Integration_Progress_20261219_b90ab_ZH.md（Library v4）](https://chatgpt.com/library?file_id=libfile_fde3_f-8dc27de721c88191bd4e15f8100b6339_8da960a3c0b48191a74898256d846263&account_id=personal)，统一候选分支为 `integration/hia-product-chain-b90ab0bc-r7`，Runtime 为 `9e4f7c6eb062388a777c09129d7af339cf2fec29`，Hepta 为 `efbeb39027b18b8ac28270306b69e5f94f89b881`；该报告所列 main 基线仍分别为 `818d86257d05f859e81ceff25f2f86e8f78e9d4c`、`e3ff51605c1bb3cdfce11f734d9b73096b1fa20b`，生产安装未切换。报告中的 Hepta 146 项原门与 109 项 source/preflight 是其既有证据，并非本轮新增验证；Runtime 实际 producer、Worker、ARM 和安装仍开放。这组跨仓候选、本轮独立的 Q24 Reader 提交，以及固定旧 compiler `ef784`（短前缀）的 83-module MEM 切片资格应分别列账。未来升级到新同源候选后，须按其实际 compiler/source/build/numeric profile 重新完成资格；旧 MEM 资格不能随候选版本自动继承。

新增 [HIA 参数范数两阶段算子](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a63bcbae70b1b1e6bfcf40ac25dd4c97f961369d/research/seven_cell_audit_20261219/hia_gate_numeric_norm)已实际编译，8 案例共 56 次新内核调用（40 次拒绝）及 18 次旧 MEM 调用通过；同 artifact 的宿主管理仍独立。数值功效与时序推导已发布为 [80b2f6e4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/80b2f6e4de52ebe11bbc02051b71df32b6272fdb)，不取代实际 NLL 评价或生产 gate。[E 异步 host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a7c6c37848ffaddba8f4addd808c4a97945b3975/codex-rs/hepta-infer-worker-host/SEQUENCE_READER_HOST_V2.md)已在 main `a7c6c37848ffaddba8f4addd808c4a97945b3975` 发布，172/172、0 skip/retry，七个最终源远端逐字回读与受测 tree 一致；它只编排已有 Assigned 请求，未激活 Agentd、未实现同步 CellPopulation port，正式 feature issuer/ordinary feature owner 尚无已部署证据。原 test 回执 SHA-256 为 `4e0fa00d2778f770e0e97a9a5a5442b2810d0e062b799ea5cc17c0c2f84faa49`。

共同合同应保留 principal/agent/cell/run/request、population 与 component 身份、单调 epoch、模型/provider/schema/numeric profile、状态/reset/cursor、允许更新参数、优化器及观测消费记录；实际 backend 的输出、成本、未知结果和原始回执也属于合同。新请求使用当前已采纳版本，旧请求恢复原版本和原结果。缺原产物或完整耗时记录时仍保持 pending，不能重新执行来补齐历史。[原生请求与成本语义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/NATIVE_MEMORY_INTEGRATION.md)

## 2. 必须按依赖顺序推进

| 顺序 | 最小可交付工作 | 真实验收与失败处理 |
|---|---|---|
| 1．ordinary 接线 | 将已验证的 E 库编排与 D/C/B 接入真实 artifact/sequence owner、Cell/Circuit currentness 与实际 reservation/assignment owner | issuer 从自身可信状态核 admission/currentness；返回未消费 grant，由既有 worker 唯一 claim；真实普通请求执行与原请求恢复闭合。D 的客户端通过与外部部署分别验收。 |
| 2．单点 next-use | 一枚冻结 MEM，固定 artifact、native profile 和 consumer 路由 | 原请求重启仍用原产物；重复请求不增执行序列；不同新请求有各自身份；完成版本发布后，新请求确实读到新版本。单点首先验证使用链，不声明学习收益。 |
| 3．局部更新 | 同一目标下的一个私有 MEM head 更新器；参照训练、导出/原生推理、独立评价和采纳接成链 | 训练与 optimizer 原件、实际执行工件、数值误差、观测消费、采纳后 next-use 和旧任务保持同时可复核。功能通过而质量无净收益时保留 HOLD。 |
| 4．时序 | 固定 GRU 或受控 diagSSM 的 observe/predict/reset/checkpoint，再接局部更新 | 全状态与 optimizer 恢复、状态域和 episode 误差界、独立 episode 质量共同通过；一次静态推理 parity 不算时序闭合。 |
| 5．组合 | 同源候选、有效组合集合、ordinary 枚举/强顺序/联合选择、真实 group 发布及回退 | 保留所有失败候选和不利 seed；完整依赖闭包一致；原子采用与选择政策分别验收。预算不够全枚举时明确只评价了子集。 |
| 6．元改进 | 学习候选生成或预算分配规则，再把新旧改进器从相同系统起点交叉评价 | 新任务族、同数据机会与总预算下比较旧改进器和普通搜索；计入失败搜索、评价与部署成本。单代权重提升不算改进器提升。 |

实际已有 `AuthorityLeaseVerifier`、不透明 `LeaseVerifiedUseToken` 和 worker FinalUse 路径；`SharedComputePermit`、`CellExecutionLease`、`CircuitExecutionLease` 不应被写成当前可调用的既有类型。D 与旧 turn-start 分开，重建 FeaturePlanV2 字段只保证传输一致性，sequence/mask/coordinates/source 事实仍须真实 source owner 独立 admit。已实现 acquisition 客户端之后，第一阶段还需按[issuer 依赖](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/FEATURE_ISSUER_DEPENDENCIES_20261219.md)落实真实发行方和普通 owner；同步 population 与异步获取需要 prepare/pending→await→原 readback 编排及等待成本，不增加替代许可。

## 3. 七类的具体研究包

本节所有带函数形状的名称均为**拟议 API 草案**，不是新增的既有 ABI、Rust 类型或部署声明。这些是候选端口契约：HIA 执行数值部分，metadata、资格与回执由既有宿主 owner 负责。首次实现先复用现有 owner/模板/确定性 port；仅把经过功能与数值资格验证的计算内核下沉到 HIA。

### PERC：可定位的感知表示

**最小算子与合同。** 拟议 `perc_encode(input_view, missing_mask, time_index, encoder_identity) -> features, schema, receipt`；先接一个真实冻结 encoder，HIA 首批只承担明确的规范化、投影或私有 readout。固定模态/单位、缺失值语义、顺序、tokenizer/encoder、shape/dtype、量化与缓存键；共享 buffer 只共享同一身份的 features。表示变更必须显式产生新版本。

**任务、基线、消融。** 拟议文档字段/表格状态提取，按文档族而非同页切片划分确认；测试新布局、缺失模态和噪声。比较确定性解析器、现有固定投影、同一个冻结 encoder+同预算 head；消融单模态、缺失 mask、时间标记与课程顺序。课程结构是可检验变量，[R4] 的单任务 RNN/小鼠结果不能当作通用感知能力证明。

**blocker 验收。** 普通 consumer 使用真实 features；输入到 provider 再到下游的身份能追溯，重启不换 encoder；漂移能分清原输入、encoder 与 head。新任务质量、旧任务保持和端到端表示成本达到预声明门后，才考虑把 PERC 私有 adapter 作为第三更新点；本阶段先冻结共享 backbone。

### MEM：事件绑定、干扰与经验的实际使用

**最小算子与合同。** 复用已有 Q12 `dot → clip → logits` 切片；拟议 `mem_associate(features, artifact, memory_epoch) -> scores`，证据引用由宿主绑定。离散检索/索引仍由确定性服务持有，记录 namespace、事件时间、读视图、保留/失效和写入成本。direct Python affine head 现在可在显式有限坐标域内，通过 identity 或列缩放导出为 HMCELL3；必须把原 head、radii、精确 adapter、artifact、误差及 numeric profile 共同绑定，域外拒绝不能悄悄截断，low-rank `second` 仍不支持。

**已经完成的导出证据。** [Identity](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d81172b5c2e718a8ba7e945abcc99e4272ee4f5/research/seven_cell_audit_20261219/affine_export) 11 案例/6,417 次 HIA 调用；[列缩放](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/affine_column_export) 10 案例/6,420 次调用，均含同一学习后 11×2 head 的 2,093 个固定输入且不读标签。该 head 的原计算为 22 dense 项；identity 为 143 项/336 字节，列缩放为 26 项/84 字节，但后者误差界及观测最大误差更大。n=1、b=32 时列缩放反而更贵，尚无自动选择器。下一步在任务域预声明、数值裕量和完整成本约束下选择导出 profile，接生产 manifest 与 next-use；不能把两个资格检查的总 wall 当作加速实验。

**任务、基线、消融。** 拟议延迟关联检索、相似事件干扰、旧事实更新与跨上下文隔离；比较冻结检索、同表示最近邻、head SGD、固定配额 replay。再把短/长 eligibility trace 与 gBTSP 风格更新放进相同反馈时钟，保留 BP/SGD 参照；[R1] 本身揭示了快速归因的结构限制。删除、打乱、替换已保存经验，检验行为是否真正依赖它，[R6] 提供这种因果对照的动机。

**blocker 验收。** 在已完成有界导出的基础上，先把实际数据范围、模型保管与独立 admission 接通；采用后的新请求确实消费新 head/索引，历史请求读回原结果。随后共同测量新事件检索与旧查询保持。原 Gaussian/Laplace 支持无界，不能因有限格点通过就认为原任务已接管；域外比例及处理必须进入新协议。容量、索引重建、replay、淘汰、导出、持久化和查询服务成本全部入账。

### PRED：状态、反馈时差与多步预测

**最小算子与合同。** 拟议 `pred_observe(state, observation, cursor) -> state_next`、`pred_predict(state, action) -> logits`，两者分开；reset/checkpoint 固定 episode 边界。先选一个固定形状 GRU 作参照，再比较 diagSSM；HIA profile 覆盖权重、sigmoid/tanh、累加/舍入、全部状态、动作输入和 optimizer。当前没有原生 GRU 资格，不能以 MEM 的误差界替代它。

**任务、基线、消融。** 拟议部分可观测、动作条件的延迟预测与 A→B→C→A 保持任务；比较预算匹配的固定历史窗口、GRU、diagSSM。单独改变任务 cue、窗口长度/trace 时间常数、局部误差信号和课程次序；局部反馈的正负号与来源应独立于前向状态和稳态调节端口。[R1]、[R2]、[R4] 支持这些机制问题，不提供跨任务单调改进定理。

**blocker 验收。** 新任务重学速度、旧任务风险、多步误差和校准有真实确认；冷恢复包含 optimizer，reset 不残留其他 episode 状态。按[时序误差界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/HIA_TEMPORAL_ERROR_COMPOSITION.md)认证允许状态域与整个 episode 的误差；终端 head 使用 \(e_T\) 并计动作输入差。对 [R5] 与 [R7] 的维护方法分别比较，无维护/常规正则/等距或 CritL 候选；记录完整谱和维护成本，不能把当前局部 Jacobian 诊断称为已获临界性或收益。

### CTRL：有约束的选择与信用分配

**最小算子与合同。** 拟议 `ctrl_select(candidate_refs, scores, cost_bounds, constraints) -> proposal, decision_trace`；HIA 首批可实现有界归约、mask 与确定性选择，继续保留当前 dot/四组合策略。固定可见信息、效用、HOLD、成本单位和平局规则；输出只是提议，授权仍由现有 owner 验证。

**任务、基线、消融。** 拟议有限预算下选择查询、动作或更新点；比较固定轮转/最低成本策略、强顺序、完整可行组合枚举及同信息的小型 contextual policy。消融成本项、历史反馈与任务 cue，比较只改变路由与只改变学习率。用 [R3] 的结构化多点协同作为组合干预动机，不能直接假定增加控制细胞会提高回报。

**blocker 验收。** 在相同信息和预算下改善预声明任务效用，并报告延迟反馈、旧任务损失及无贡献组件的误更新；每个提议能追到实际采纳或 HOLD。若第三更新点选 CTRL，先冻结 PERC/VERIFY/ACT 的学习，防止无法区分收益来源；学得 policy 不得改变 gate、阈值或执行许可。

### VERIFY：把契约检查与风险预测分开

**最小算子与合同。** 确定性 schema、身份、范围、有限值和回执检查继续使用现有边界；拟议 `verify_assess(features, objective_profile) -> risk_estimate, calibration_ref` 只给评估信号。HIA 可下沉有界残差、mask 检查或小型校准头；学习结果不签发资格。独立 EVAL 持有候选冻结记录、评价单位、数据与统计预算。

**任务、基线、消融。** 拟议含可判定数值/数据一致性条件的真实任务结果筛查；比较确定性规则、固定阈值和独立校准的风险模型，画出误接受与过度拒绝的代价曲线。消融置信特征、模型分数和相同数据重复使用；对无规则 oracle 的结果保留未知，不能自行生成“正确”标签。

**blocker 验收。** 先固定有界目标、fresh episode/cluster 单位、候选集合、分层权重与误检预算，再产生确认数据；保存 raw 分数、截断率及未截断尾部。[研究预算账本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aa218b199ff07ab1327b0d919cbdb242716eb8ce/research/seven_cell_audit_20261219/eval_risk_ledger)已在 19 子进程（17 账本＋2 日志负控）、20 拒绝、12 轮中核实持久支出、并发去重和失败不退款；总 1/20 已支出 3/65、剩 1/260。下一项是由真实独立 data owner 将 ticket 与实际面板领取绑定，另验标签来源和独立性；账本声明不能释放数据或认证决定。当前 raw-NLL 保持描述性。[新鲜 gate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/FRESH_GATE_DERIVATION.md)

### ACT：实际效果与可恢复技能

**最小算子与合同。** 拟议 `act_propose(state, target, skill_profile) -> bounded_argument_plan`；HIA 仅执行已声明技能的数值前向。真实工具由已有 HostToolPort/效果 owner 执行，固定 operation、请求、版本、预算与前后条件；invoke、原结果 readback 和结算分开，readback 不 enroll、不重执行。

**任务、基线、消融。** 拟议先在明确授权、可检查前后条件的文件/表格变换任务中验证，再扩展多步技能；比较确定性工作流、同一工具集合的固定 policy、候选技能。自有测试环境内覆盖 ACK 丢失、重启、超时与新旧版本切换；技能消融改变规划/数值预测，不移除权限或效果去重边界。

**blocker 验收。** 成功必须由真实后置状态确认；同一请求恢复不重复外部效果，新请求加载正确已采纳版本。完整 invocation 与 native child wall 分开计量；原耗时或效果未知时保持 pending。只有普通许可链闭合并出现真实工具结果，才能把原“外部效果 0” fixture 的 ACT 状态升级。

### LEARN：从固定编排走向可检验的改进器

**最小算子与合同。** 保留确定性编排；拟议 `learn_propose(history_ref, source_bundle, update_rule, budget) -> candidate, training_receipt`。第一批 HIA 更新只针对明确的局部目标和参数范围，记录梯度/局部误差信号、更新次数、数据释放时钟、optimizer 与失败成本。元规则若更新，其代码/参数/状态/预算策略也必须有自己的版本；不赋予修改 EVAL 或授权边界的能力。

**任务、基线、消融。** 拟议先学习 replay 配额、更新步数或 trace 时间常数的分配；比较固定规则、预算匹配的普通枚举/搜索与旧改进器。新旧改进器从相同系统 checkpoint 开始，在未用于选择改进器的新任务族上评价后续改进；消融冻结元规则、打乱/替换历史、只复用既有权重。[R6] 要求区分真正使用经验与答案偶然改善；[R5] 与 [R7] 的维护策略也须作为有成本候选比较。

**blocker 验收。** 证明新改进器改善的是未来改进的净收益，而非仅产生新版本；包括旧能力、失败候选、全部评估和 next-use。若改进器和普通枚举得到同一候选空间与选择结果，不能宣称超越普通搜索。跨代复用须逐代使用新的适当评价，任何单步结论都不自动保证无限单调 RSI。[既有有限结论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/THEORY.md)

## 4. 第三个可塑点、新表型与合并的明确条件

现有 plan 默认两个可塑逻辑 cell，显式 cap 最多三个；不同可训练实例分别占槽，相同 cell 的新 run 不增槽。逻辑 cell 的 7–128 容量约束也不意味着七种神经网络架构。先完成 MEM/PRED 可归因的基线，再提出一个第三点：PERC 私有 adapter、CTRL 选择器或 VERIFY 校准头择一；没有预先指定的必胜类型。[现有 cap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/scripts/hepta_cells/POPULATION.md)

第三点开启须同时具备：可重复的当前功能缺口；该点能改变缺口的独立干预证据；明确目标/状态/局部反馈与允许参数；同底座、数据机会、调参和总预算对照；新的冻结协议、完整确认与旧任务保持；实际 next-use、恢复和完整成本。若确认不支持净收益，保留两点与 HOLD；不能删除不利 seed 或重复查看原确认集直到通过。

三个独立旧/新组件只有在各 mask 兼容时才构成 8 个有效组合；训练、组合评分、统计选择和 group 发布成本均须纳入预算。共享 backbone 变更不只是一个私有 head 更新：需先建立 provider 版本与完整消费者依赖闭包，联合评价并原子发布兼容集合，保留旧会话原版本；现有 semantic 私有 head 合同不能自动授权共享表示更新。

更大 population 的拟议扩展是保留多数冻结组件，按可观察的依赖图选择局部更新组。共享参数、状态、被消费观测或效果 owner 的组不能仅凭不同 lineage 名称并行发布；即使这些资源独立，下游效用也可能耦合，局部门仍不能替代完整任务确认。并行调度带来的吞吐变化另行计量，不算方法本身的学习收益。

新表型应解决至少一个已测区别：不兼容的状态/记忆、目标、反馈时差、更新规则或稳定重复的负迁移。先与共享实现及现有两模板比较；仅名称、存储布局或路由标签变化不算分化收益。不相交 head 与共享 bank 的布局等价试验只能给等价/HOLD，不能证明分化有利。

合并的条件是同预算下保留新任务与旧任务质量、状态隔离、恢复及服务行为，并减少真实复杂度或成本；预测功能相似不能抹去 VERIFY/EVAL、工具效果或不同主体的权限边界。新 kernel/lineage 或共享 provider 的变动需要新受审 plan 与迁移合同，当前没有自动 split/merge 或自动结构搜索能力。

## 5. 数值、功效、时序与成本必须同时入账

下述统计 gate 只用于预声明有界评分、冻结候选后的新鲜独立评价；完整条件以相应推导为准。

1. **数值目标固定。** 若直接评价同一个 native profile，跨实现误差项可为零；若用参照推断部署表现，先给 source/candidate 及完整 episode 的误差界。对称配对误差 \(E\) 的理想 safe gate 使用精确经验均值 \(\widehat\Delta_q\)，即 \(\widehat\Delta_q+r_\alpha+E+c\le-m\)；这里 \(c\) 是事先固定、同量纲的成本差，\(m\) 是预声明改善阈值。净参照改进满足 \(\Delta^*+c=-g\) 时，理想式的功效充分条件为 \(r_\alpha+r_\beta+2E\le g-m\)。真实评估若返回保守上界 \(U\ge\widehat\Delta_q\)，实际 gate 使用 \(U+r_\alpha+E+c\le-m\)；只有另证 \(U-\widehat\Delta_q\le\eta_{\rm eval}\)，才能得到包含评估保守量的功效充分条件 \(r_\alpha+r_\beta+2E+\eta_{\rm eval}\le g-m\)。仅有安全上界不自动给出功效。缩小跨实现误差、收紧评估上界与增加样本是不同工程选择，当前无界 NLL 不能追溯套入。[数值转移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/hia_gate_numeric_derivation.md)、[功效推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/hia_gate_numeric_power_derivation.md)、[独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/HIA_NUMERIC_POWER_REVIEW.md)

2. **样本预算先于新数据。** 对独立分层评价单位、固定非负权重和预声明配对分数半宽 \(B_h\)，半径使用 \(V=\sum_h w_h^2 B_h^2/n_h\)。在正权重且非退化的层上，若已知正的确定性单位成本 \(c_h\)，连续分配满足 \(n_h\propto w_h B_h/\sqrt{c_h}\)；整数实现须预留最小样本并使用不超预算的保守方案，不足最低预算则 HOLD。权重、误差界、分配和候选在新数据前固定，多轮/多候选须分摊失败概率；随机墙钟不能冒充确定成本。[分配推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/FRESH_GATE_ALLOCATION.md)、[多轮预算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/FRESH_GATE_MULTIROUND_COST.md)

3. **时序与闭环分开。** 统一状态误差按 \(e_{t+1}=\rho_t e_t+\kappa_t\delta_t+\nu_t\) 传播，终端用 \(e_T\)。局部 Jacobian、平均奇异值或单 MEM parity 不证明统一收缩；阈值动作可把任意小 logit 差变成不同效果。部署闭环需另证输入差/环境耦合，或直接评价实际完整 episode。[时序条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/HIA_TEMPORAL_ERROR_COMPOSITION.md)

4. **完整成本分账。** 报告候选训练、失败搜索、encoder/检索、组合评价、统计样本、编译/导出、状态/索引维护、持久化、恢复与服务。共享前向只按实际执行记一次；缓存命中与 dense serving 分开。记录 MAC/work units、墙钟、process/thread CPU、保留字节与可测硬件指标；两线程重叠 process-clock 不相加，未测能耗/峰值和冷验证额外计算明确列为未知或另项。[现有成本审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/348e337f1f03db9daa5d67dc9f6e19f0331b0fe2/research/seven_cell_audit_20261219/JOINT_CONTINUAL_COST_AUDIT_V2.md)

每一阶段的“功能闭合”与“研究假设获得支持”分别报告。正确执行但无收益可以得出 HOLD/否定结果；它不允许把功能已闭合改写成 RSI 已闭合。新训练优先经 HeptaRuntime 使用实际 ready 的 Colab/Kaggle，遵守其时限与输入合同；对本类外层全队列确认实验，分片必须先完整封存所有拟合产物，再统一确认，保留不同平台的计时与环境。

## 6. 七篇正式来源与本计划使用范围

以下只提取机制和对照需求；研究中的生物结果、基准收益或作者的更广泛解释不作为 Hepta 性能证据。期刊部分文章为已接收、可引用的提前版本。

| 来源 | 本计划使用及不外推的边界 |
|---|---|
| [R1] Cone、Clopath、Costa，*Theoretical frameworks for credit assignment via behavioral timescale synaptic plasticity*，Nature Communications，2026 | MEM/PRED 的多时间尺度 eligibility 与局部归因；该工作也报告结构限制，不保证本项目 few-shot 或 RSI。 |
| [R2] Rossbroich、Zenke，*Encoding local error signals by breaking the balance of excitation and inhibition*，Nature Communications，2026 | 将有符号局部反馈与前向/稳态端口分开。论文默认由 network Jacobian 构造最优 top-down feedback，需要完整前向权重；它隔离的是误差信号编码，不等于消除 BP 或解决生物可信的全局信用分配。 |
| [R3] Perks 等，*Connectome analysis of a cerebellum-like circuit for sensory prediction*，Nature，2026 | 多点可塑性的连接与干预对照；特定感觉抵消回路不能证明七 lineage 是最优分解。 |
| [R4] Bowler 等，*Structured experience shapes strategy learning and neural dynamics in the medial entorhinal cortex*，Nature Neuroscience，2026 | 冻结并消融课程结构与任务 cue；单任务时序学习不能替代多任务保持验证。 |
| [R5] Rosseau、Müller、Nowe，*Preserving Plasticity in Continual Learning via Dynamical Isometry*，ICML 2026 | 比较等距维护与实际重学速度、完整谱及维护成本；性质不能由最大奇异值一个数代替。 |
| [R6] Zhao 等，*Large Language Model Agents Are Not Always Faithful Self-Evolvers*，ICML 2026 | MEM/LEARN 的删除、打乱、替换经验干预；有版本变化或答案变好不足以证明经验导致改进。 |
| [R7] Vock、Meisel，*Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse*，Nature Communications，2026 | 将 CritL 当作需独立复现的候选；其交叉熵加 αLλ 目标需要调 α，大模型 power iteration 及维护成本须入账。当前状态 Jacobian 诊断不等于论文的输入输出指标或已改善可塑性。 |

[R1]: https://www.nature.com/articles/s41467-026-79000-y
[R2]: https://www.nature.com/articles/s41467-026-79423-7
[R3]: https://www.nature.com/articles/s41586-026-10690-6
[R4]: https://www.nature.com/articles/s41593-026-02409-7
[R5]: https://proceedings.mlr.press/v306/rosseau26a.html
[R6]: https://proceedings.mlr.press/v306/zhao26aw.html
[R7]: https://www.nature.com/articles/s41467-026-79645-9
