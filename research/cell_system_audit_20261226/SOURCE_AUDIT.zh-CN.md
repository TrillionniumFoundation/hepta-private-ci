# Cell 系统源码审计：主线、七类研究与产品接缝

审计日期：2026-12-26，America/New_York。主线固定为 [26eb2d635916be55600fdd1c47cc4d07d24e2805](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26eb2d635916be55600fdd1c47cc4d07d24e2805)。各分支分别固定提交，不将不同分支的功能拼成一份已经运行的产品。

**已完成全树路径清点和关键执行链审查；没有完成全仓每一行的语义审计。** 主线已有可复用的 Cell、owner、恢复和数值计算实现；七类研究也有真实训练及 HIA 执行记录。但主线 canonical invocation provider 缺少具体实现，七谱系没有接入其十一角色执行绑定，现有对照结果不支持“已经实现 RSI”或“全面超越现有 agent 范式”。

## 1. 覆盖与证据口径

| 范围 | 本次核实 |
|---|---|
| 冻结主线 tree | 20,586 个路径；codex-rs 10,423、research 7,203、tools 1,193、qualification 683、docs 244、scripts 191 |
| 文件类型 | Rust 6,970、JSON 4,996、Python 2,445、Markdown 1,728 |
| HIA 文本源 | 30 个 .hia、1 个 .hiaasm；canonical JSON、对象文件和执行回执另计 |
| 本地缺失正文 | 2,129 个 blob，全部在 research；已记录路径，没有把缺失大小当作零 |
| 主线内容审查 | 留存 59 个相关文件快照；语义检查集中于本文列明的架构、运行时、数值和接入路径，快照数量不等于逐行完审数量 |
| 定向分支清点 | 10 个名称前缀，共 126 个引用；没有遍历所有 5,000 余分支历史 |
| 分支内容身份 | 留存 26 个源码/报告快照，共 275,131 bytes；全部重算 Git blob 并匹配对应远端 tree |

配套证据为 [主线 inventory](evidence/architecture_hia_inventory.json)、[分支引用清单](evidence/branch_ref_census.json)、[分支来源 manifest](evidence/branch_sources_manifest.json)。完整树清点、文本搜索、函数体阅读、程序执行和科学效用验证是不同层级。

定向前缀为 cell、seven、hia、research/cell、research/hia、feat/hia、feature/hia、rewrite/hia、research/seven、codex/seven。非空前缀分别返回 64、20、1、28、5、8 个引用。这些是读取时的固定引用集合，不是所有活跃开发线的完备清单。

## 2. 当前框架的真实基础

[架构定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/architecture/ARCHITECTURE.json)和[开发规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/docs/DEVELOPMENT.md)已经区分 DecisionCell、Circuit、Organ、CNS，并采用共享底座、organ/cell adapter、私有状态及稀疏激活。逻辑 Cell 不等于操作系统进程，也不自动等于 NDU subject 或独立大模型。

| 可保留部分 | 源码事实与限定 |
|---|---|
| Cell 执行与恢复 | [cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/cell_types.rs)、[cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/cell_population.rs)有定义、scope、状态、代际和 population；V1 的 native 配置仍具体绑定 SparseConfig，不能靠增加 role enum 获得任意异构 kernel |
| 共享计算 | [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-neuron/src/shared_encoder.rs)支持共享不可变特征；共享/复制模型、实际编码成本与任务收益仍须分开测 |
| 源、执行与状态边界 | [neuron_feature_control_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs)沿已有 FinalUse、worker WAL 和 inference.control 持久化实际数值事实，不在数值层产生执行权限 |
| 生命周期与效果 | 现有 owner、generation/fence、journal、outbox、readback 与原请求身份可继续使用；重试不能通过生成新身份抹去未决效果 |
| 学习提案 | [generator_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/generator_v3.rs)实际计算三因子候选，并保留 trust-region、数量限制与 no-change；候选生成不等于采用或净收益 |

[main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/main.rs)已有 plasticity descriptor/digest bootstrap，[runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/runtime.rs)会组合 proposal owner；因此不能称主线完全没有可塑性运行入口。其队列和 API 仍是有界提案机制，不自动安装模型或拓扑。

## 3. 七类的明确来源与十一角色的关系

七类原始定义位于 [population.py@962e8614](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/population.py)，第 13 行声明 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN。对应[种群规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/POPULATION.md)是“一个共同 lifecycle、两类可训练模板、七个功能职责”。

shared_semantic 服务 PERC/MEM/VERIFY；stateful_temporal 服务 PRED/CTRL/ACT，含 GRU 与 diagonal recurrence；确定性组件也可承担职责。默认只有 MEM 私有 head 和 PRED kernel/head 可塑，其余五类 frozen。plan 允许 7–128 个逻辑实例，可塑实例默认 2、配置上限 3；没有自动 split/merge/population search。这里的实例数和模板数均不是生物学最优性结论。

| 七类职责 | 与主线十一角色的研究映射 | 原有研究计算 |
|---|---|---|
| PERC 感知 | Representation | 共享特征与私有 semantic head；早期 closure 为 identity affine |
| MEM 记忆 | MemoryRead | semantic association/ranking head、检索；另有 Q12 MemoryCell 路线 |
| PRED 预测 | Predictor | GRU/BPTT、diagonal recurrence；后续 temporal native 研究 |
| CTRL 调控 | Value、Decision、Planner、Router | 决策组合，registry 可指定 temporal component；早期 closure 没有学得 controller |
| VERIFY 验证 | Evaluator | semantic assessment 或有界 RuleVerifier；不能代替正式独立 EVAL authority |
| ACT 行动 | ActionProposal | host-injected ToolCell 与 readback；包装器不产生外部权限 |
| LEARN 学习 | Plasticity | 组织 trainer、候选和评价请求；尚不能称学得的递归改进器 |

Communication 是横切能力。上表映射见[后续架构研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/ARCHITECTURE_ZH.md)，不是主线已有的版本化 execution binding。

主线 [CellRoleV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-types/src/cell_role.rs)有十一项。冻结 codex-rs 的 CellRoleV1、CellCapabilityProfileV1、CellDefinitionV2 搜索均落在 hepta-types 的契约、指标与测试；未找到运行时对这些角色合同的具体消费。主线 tree 不含 scripts/hepta_cells、scripts/hepta_pred1、hia/ 或本文审查的 seven-cell 研究目录。

研究 Python owner 确有 SQLite、logical epoch、unused-observation 检查和新进程 next-use；规范同时明确 host callback 不是独立 evaluator custody，不承诺代际状态迁移或 native daemon 激活。HNMF 的七种 memory population 和 canonical composition 的七个 owner 是另外两套分类，不能按数量混同。

## 4. 主线 canonical provider 的确定性缺口

### 4.1 接缝定义与现有调用

[AgentdIntelligenceInvocationProviderV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_ingress.rs)是 Send + Sync 的 host-owned trait；build 接收 AgentdIdentity 与已经持久化的 RunStartRecordV1，返回 request、七 owner inputs 和可选 intuition product material。它没有 wire 构造路径，且方法是同步的。

冻结 codex-rs 的精确搜索结果：

- trait 名只有定义、公开导出、config/state 存储引用；没有具体 impl。
- with_intelligence_invocation_provider 只有定义，没有产品 caller。
- AgentdIntelligenceOwnerInputsV1 的实际 struct 初始化只有 intelligence_product_tests.rs 中的 fixture。
- CanonicalSnapshotRequestV1 的实际构造也只见于测试。
- with_evaluation_trust 除定义外只有测试调用。

可从仓库根目录按固定 SHA 复核，例如：

    git grep -n 'AgentdIntelligenceInvocationProviderV1' 26eb2d635916be55600fdd1c47cc4d07d24e2805 -- codex-rs
    git grep -n 'with_intelligence_invocation_provider' 26eb2d635916be55600fdd1c47cc4d07d24e2805 -- codex-rs
    git grep -n 'with_evaluation_trust' 26eb2d635916be55600fdd1c47cc4d07d24e2805 -- codex-rs

[main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/main.rs)三个 intelligence authority 参数只构造 runner。[config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/config.rs)的 provider 默认 None。[state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/state.rs)要求 runner/provider 同时存在，半配置返回 canonical_composition_required；执行前后仍检查 durable run、current generation 和 policy admission。

**这不是已存在 provider 少调用一次构造器。** 必须从真实 current owners 取得输入和证据，不能把测试 fixture 复制成默认 provider，也不能把拒绝条件改成成功。

### 4.2 已有七个算法 wrapper，不等于七谱系

[intelligence_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_product.rs)的 AgentdOwnerPortsV1 实现了全部七个 CanonicalOwnerPortsV1 方法，调用真实 crate 算法；缺的是当前产品材料的产生与组合。

| Canonical owner | 已有调用 | provider 必须取得的真实材料 |
|---|---|---|
| objective.compiler | admit_and_compile_objective_v1 | 原 source envelope、已选 admission profile/context，与 durable objective 一致 |
| utility.ndu | evaluate_candidates_with_policy | 实际候选贡献、utility/scalarization/policy |
| neuron.runtime | sparse_tick | 当前 config、tick、previous checkpoint，绑定 NDU predecessor |
| prompt.optimizer | optimize | 当前 objective 对应的 prompt candidates 与预算 |
| intuition.policy | decide_calibrated_v2 | 同一 legal candidate set、实际评分、calibration/OOD/profile |
| context.compiler | compile | 真实 context items、相同 snapshot/objective 和成本 |
| learning.eval | AgentdEvaluationSessionV1::evaluate | 独立 evaluator bundle、use attestation、已激活 trust 与当前 owner |

[canonical.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-intelligence/src/canonical.rs)明确要求以上七 owner，且 facade 不拥有它们的事实或效果权限。它们不是 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN。

[runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_product_runner.rs)初始化 evaluation_trust=None。提供 signed evaluation 却没有 host trust 会拒绝；完全缺少 evaluation session 时，Selected 路径也不能通过最后评价阶段。[评价绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intelligence_evaluation.rs)同时约束 run、objective、snapshot、context、candidate set 和所选 candidate。接线不能用自报分数代替这些来源。

[intuition product host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/intuition_policy.rs)还需要完整 profile pins 和同一 trust snapshot 下的唯一 LedgerWriter。其 new_product 和 config 注入目前只见测试 caller。RunStart 的 objective bytes 可复用，但[该记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-learning-ledger/src/run_start.rs)本身不包含其余六 owner 的全部当前材料。

### 4.3 可复用的真实前向路径与接入约束

主线已有 [SequenceReaderProviderV1::run_authorized](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs)，通过实际 feature V2 worker 和持久 inference.control 运行；[CellSequence bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)提供异步 dispatch_prepared_cell 与 recover_cell_step，保留 Cell pending、原始 readback 和 commit。这比重新制造一个无来源的数值 adapter 更接近可复用产品竖切。

但 [CellSequenceReadoutV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs)明确是 scalar-axis、prediction=0 的模型，不能算通用多坐标 head 或七谱系绑定。另一个 [AgentdNeuronOwner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/neuron_runtime.rs)持有长期 runtime 与 inference-control port，但源码明确构造它不会激活 daemon startup。

依赖方向也限定接入位置：[worker-host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-worker-host/Cargo.toml)正常依赖 Agentd；[Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/Cargo.toml)反向依赖仅限 dev。不能直接加反向正常依赖形成环；同步 provider.build 也不能直接承接现有异步 grant/dispatch。完整接入需要上层 host 注入或沿既有进程边界组合实际 owner，以及真实 candidate/evaluator 材料；本审计没有发现可直接启用的现成七职责 provider。

后续实现的测试应覆盖普通 ObjectiveStart、实际前向/原结果恢复、currentness 变化、同一 candidate/context 的独立评价、policy 提交后失败恢复和冷进程 next-use。可复用现有 intelligence_product_signed_tests、intelligence_evaluation_tests 与 CellSequence bridge 测试；只有 fixture 成功不能声明实际产品闭环已闭合。

## 5. HIA 与重点分支：实现存在，来源必须分开

| 固定分支头 | 已读取的具体增量 | 证据边界 |
|---|---|---|
| [cell-rsi-hia@14b02a5e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/14b02a5e9d65289e72355922381f9acd878b9716/research/cell_rsi_20261213) | 七谱系历史源码审计；full-width Q24 CellHead 数值移植 | 不是 main 的完整 owner/训练/采用 |
| [seven-cell-memory-qualification@6d0f4e48](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec/research/seven_cell_audit_20261219/NATIVE_CORE_QUALIFICATION.md) | 合成冻结 Q12 native memory 与 Rust owner 冷恢复/next-use | 默认关闭 feature；ordinary Agentd 未接新入口；不是 learned semantic MEM 无损迁移 |
| [seven-cell-numerics@bddd9d85](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bddd9d85a454f11894f0993520ab036b4c86fdea/research/cell_biomimetic_20261221/CELL_IMPLEMENTATION_AUDIT_ZH.md) | temporal、persistent-register 和学习调用的研究记录 | 该审计页记录自己的较早冻结点，不能把其测试数字移到后续 head |
| [seven-cell-credit-transfer@68d5180b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/ARCHITECTURE_ZH.md) | 七职责数值核、查询/信用与 packed read 研究 | 有限任务算术不等于完整七种认知能力 |
| [seven-cell-robust-credit@bd497bb7](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/SEVEN_LIVE.md) | 16 库/20 exports 研究包；七职责计算与受控 Agentd 确认 | 默认产品、完整成本净收益、独立运营者与 RSI 未因此成立 |
| [cell-circuit-utility@fc11c689](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc11c689281a648357cf0bd7786d05a4872367d3/research/cell_utility/README.md) | 公开任务上的多头、撤回统计、路由、同预算对照 | 论文式局部收益不能代替真实终态、生产接入和独立未来评价 |
| [cell-routing-transfer@2b623b42](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2b623b423e8f6036848300006c88b3daa01a7711/research/cell_routing_20261226/README.md) | 多机器 Cell、局部读出、数值对照和跨来源冲突 | 参数完整匹配、跨基准迁移和通用基础能力仍有负结果 |
| [rewrite/hia-native@1aa73af0](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1aa73af0cf980d9318939260b29d978001d47cfb/hia/README.md) | HIA 子树 1236 条；已有 native helper/memory 工作 | 该分支第二 parent 是冻结 main，HIA 分支合并了 main；不代表 main 包含该分支内容 |

最后一行的合并以 main 为输入、HIA 分支为输出。冻结 main 没有 hia/ 目录，但已有 tools/research 中的 HIA 内容；两者都不能被忽略。

主线 [hia_q30_boundary_20261222](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26eb2d635916be55600fdd1c47cc4d07d24e2805/tools/hcsn/hia_q30_boundary_20261222)保留真实 HIA-ASM、ELF 和回执：402 个工具案例、7×4096 次 chained native 调用与整数 oracle 一致；报告明确未取得 native refinement、训练、采用或提速结论。这是可复用资格模板，不是整个 HCSN 已通过。

[full-width CellHead 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14b02a5e9d65289e72355922381f9acd878b9716/research/cell_rsi_20261213/hia_head/RESULTS.zh-CN.md)保留 D=1..4096、K=1..16、558 案例 HIA/Rust/Python 一致与定义内拒绝整帧不变。它明确没有移植 model identity、encoder、generation、membership 或 owner adoption，也没有性能和新学习结果。

本轮检查三因子算术时还核实主线 [FixedQ32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-types/src/fixed.rs)采用 fixed-q32-toward-zero-v1。[generator_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/generator_v3.rs)按 eligibility×modulator→eta→scale 顺序逐次检查和截断。不可替换为浮点、负数右移取整、最近偶数或合并后单次截断；后续零因子不能掩盖中间 overflow。

## 6. 较新七职责 HIA 证据到底证明了什么

[seven_roles.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/seven_roles.py)实际调用七个 HIA export，并逐次对照宿主计算。它们是：

| 职责 | 真正执行的有限计算 |
|---|---|
| PERC | 近邻投票、半径与一致性编码成组号；近邻搜索本身在 Python 宿主 |
| MEM | 打包 count/win/loss/disagreement 四类 16-bit 计数 |
| PRED | 根据读取掩码累加 16×(wins−losses)−count |
| CTRL | 八种阈值掩码中的分数比较及平分处理 |
| VERIFY | 候选严格超过父分才选择候选掩码 |
| ACT | 检查组号、宽度、剩余预算并提出读取字节数 |
| LEARN | 有界计数下保留/翻转一位策略；该 caller 的扰动预算 k=0 |

源码分别是 [roles.hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/roles.hepta)、[read_gate.hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/read_gate.hepta)和 [local_credit.hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/local_credit.hepta)。这支持“七职责均有有限原生计算”，不能扩成“七个神经认知模型均完成训练”。

[SEVEN_LIVE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/SEVEN_LIVE.md)与[实际计分 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/seven_live_score.json)保留 84 次受控 Agentd 决策确认、36 份模拟付费输入；合计 chosen 1116 分、parent 1116 分、never-read 1120 分。费用只按每正确项 16、每购买 1，未计拟合、启动、签名和宿主时间。

七职责调用数为 PERC 251、MEM 167、PRED 640、CTRL 14、LEARN 64、VERIFY 2、ACT 84；只有 PERC/ACT 每个未来请求均再调用。另一个 [Agentd HIA 训练测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/AGENTD_HIA.md)只使用 lineage_pick/verify，默认比较仍为 Rust。[实测记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/seven_live_agentd.json)明确 fixture=true、authority=false，并保留首次 64-record 容量失败及后来分四进程执行的事实；不能改称单一账本扩容已经验证。

## 7. 对研究进度有决定意义的负结果

[两代 LINEAGE 实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd497bb73495cca2bd716884d01e79e4ad24eb3f/research/seven_cell_robust_credit/LINEAGE.md)的预设父代、重置和固定搜索比较未全部通过。固定候选字典与两批数据下，25 条允许路径均无法达到四来源胜出的必要条件。该上界只针对该有限实验，但说明同一行动集合不能靠重复时长或更快硬件获得不存在的行为差异；它不是 RSI 成功记录。

[七族审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14b02a5e9d65289e72355922381f9acd878b9716/research/cell_rsi_20261213/SEVEN_CELL_AUDIT.md)保留参数布局对照：同样任务信息、相同私有参数和选中头计算下，shared-bank 与 routed-head 的参数及预测逐位一致，结论为 REFERENCE_EQUIVALENT / HOLD / NoUpdate。把相同条件参数放入不同对象并不自动增加函数类或智能。

主线 [native_v25_stack_tile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/qualification/stem-cell-v1/native_v25_stack_tile.rs)使用两个原始预训练 skill 的参数填充多个 head slot，明确 original_pretrained_cell_skills=2、original_encoder_forward_count=0、worker_model_driver_integrated=false、q24_policy_parity_verified=false。16 个 slot 不能算 16 种能力，也不能用它代替完整编码器成本。

本次没有重跑这些历史科学实验，没有将其样本数、训练步数和测试数量加入本次新测试数，也没有将本次读取 head 等同于历史运行的源码身份。

## 8. 本次新执行的 QA 修复与验证

本次修复 qa/meta-network-scale/scale_matrix.py 的结果校验：原来只要求 metric 键存在，允许 NaN、Infinity、字符串、bool、负资源，并接受 size=True 或 1.0。非对象 JSON 根还会产生 AttributeError。

修复增加根对象、严格整数 cell count、有限数值、资源非负和 byte/count 整数检查；负 task utility、分数 latency/throughput、大整数计数仍合法，缺失值不补零。生产变动 +15/−2，测试 +91。新增回归用例施加到原实现时，12 项测试中实际观察到 71 个失败子项及 5 个 AttributeError；修复后同一 12 项测试全部通过。

在仓库根目录复验：

    python3 -B -m unittest discover -s qa/meta-network-scale -p test_scale_matrix.py -v

该次 suite 报告 12 tests、0 failures、0 errors，0.002 秒；进程墙钟约 0.110 秒。文件 SHA-256 为：

| 文件 | SHA-256 |
|---|---|
| qa/meta-network-scale/scale_matrix.py | 6d876941869e86dbc7b2fb9fd4da33f2c8ed376b4ef36269306845f875cf7d5a |
| qa/meta-network-scale/test_scale_matrix.py | 63bd9ad50b3ac0b62c04647867dbf83a85f03cd5eb498d9d9ee9d7a0fc5a3d12 |

这是 manifest 数据形状和数值完整性修复。evidence=true 仍只是声明，不因此成为独立测量或学习有效性证据。

## 9. 未覆盖范围与结论边界

没有完成全部 20,586 文件逐行人工语义审计，没有补读本地缺失的 2,129 个研究 blob 全文，没有阅读全部 126 个候选 head 的所有正文，也没有遍历所有分支历史。本次源码分工未执行全 Rust workspace、所有产品 HIA qualification 或新的真实任务训练。

能够明确区分的状态是：主线存在可复用执行与恢复基础；七类有独立研究实现和有限真实训练；较新分支存在七职责 HIA 计算与受控产品测试；canonical provider/current-owner material 生产接线仍缺依赖；已有强对照和递归实验保留了失败结果。数值一致、owner 可恢复、任务净收益和改进器跨代收益必须分别验收。

## 10. 交付前 main 增量复核

交付前远端 main 前进至 [d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4)。[完整提交比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/26eb2d635916be55600fdd1c47cc4d07d24e2805...d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4)为 ahead=1、behind=0、merge base=26eb2d63；唯一新增提交的 committer 时间为 2026-12-26 21:11:50 America/New_York。11 个变更文件全部是 research/wsp_continuation_20261226_29b5/ 下的新增文件，没有修改、删除或重命名既有路径。该比较的文件列表完整，未达到 GitHub compare 的文件截断上限。

因此，第 1—9 节的全树清点和精读仍以冻结 26eb2d63 为准；其中七角色类型、Agentd canonical provider、真实 worker/sequence bridge、HIA 主线已有实现及 qa/meta-network-scale 两文件的源码状态在 d2760e51 未改变。本轮 QA 补丁没有被这个远端增量替代。按该新增清单推得新树比原清点多 11 条路径；不能把增量检查称为对全部新树重新完成语义审计。

### 10.1 新增 checkpoint 证据的实际范围

[CHECKPOINT_AUDIT.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/CHECKPOINT_AUDIT.public.json)与[只读检查器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/inspect_laya_readonly.py)记录以下范围：

| 对象 | 新增证据 | 尚不能支持的结论 |
|---|---|---|
| Laya 基座 | 643,835,514 bytes，170 个张量元数据、321,908,998 个标量；完整文件 SHA-256 来自另一次版本绑定文件回执 | 未扫描所有基座张量数值，也未执行完整模型 forward |
| Adapter | 9,988 bytes，6 个张量、2,379 个参数；全部所读值有限；act_head.2、scorer.1、scorer.3 的 factor rank 分别为 1、2、1 | 非 parent-relative plasticity budget 验证；非新的训练质量、推理能力或净效用测量 |
| 调度观察 | 2026-12-26 20:48:03 America/New_York 的 running=0、admitted=0，状态为 HOLD_NEW_TRAINING_FORWARD_WINDOW；原因字段为 HOST_FULL_MEMORY_PSI_PRESSURE、TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT | 各状态来自独立版本读取，atomic_snapshot=false；不能推成之后始终没有训练或没有可用其他计算资源 |
| 候选身份 | 创建字段为 2026-11-04；model_promotion=false、active_prediction_workers=0 | 本次读取不能把旧候选记作新训练成果或生产晋级 |

检查明确记录 new_forwards=0、gradient_steps=0、parameter_writes=0；单次合并 F32 矩阵也不证明它与部署时两阶段 F32 adapter forward 等价。它为可编辑参数与工件身份补充了诊断材料，没有闭合通用 stem、LEARN 训练或真实产品采用。

### 10.2 WSP 求解器补充的是机制验证和反例

[冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver/wsp4vla_solver_protocol.md)固定 DSBA-Lab/WSP4VLA@d3696207de5e49d9a8e63f15f443beb96e433306。[执行脚本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver/wsp4vla_solver_qualification.py)按来源清单核对 edit.py 的 SHA-256，导入原版 fit，以独立 NumPy 增广最小二乘比较；所有调用检查父权重字节未变。该脚本不是重写求解器后自测。

本次对已提交的协议、脚本、来源清单重新计算 SHA-256 和字节数，三者均与[运行前清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver/wsp4vla_solver_prerun_manifest.json)一致。以下数值来自新提交的[结果 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver/wsp4vla_solver_result.json)和[进程回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver/run_receipt.json)，不是本源码审计重新运行所得：

| 检验 | 已提交结果 |
|---|---|
| 原版求解器执行 | 20 次 fit，CPU float64、1 线程；exit 0，含导入墙钟 2.346518415 秒，峰值 RSS 220,748 KiB |
| 独立数值基准 | 六组 matched/mean_reference/mean_residual × protection 0/2，delta 最大绝对误差 1.3322676295501878e-15，一阶方程最大残差 9.98378469468979e-14 |
| 配对语义 | 正确配对将保留集扰动正确数从 2/4 提升至 4/4；反号错配降至 0/4；两种均值目标仍为 2/4 |
| 软保护冲突 | 默认 protection=2 的一维例中，第一行更新后为 −1/19：扰动 0/4→4/4，同时旧正确 4/4→0/4 |
| 联合编辑 | 任务换序与正交变换误差低于 4e-16；分别求解后取平均与联合解的最大差异为 0.05530276419019184 |
| 未发生的操作 | autograd、optimizer update、外部 LLM、机器人 rollout、交易 checkpoint 读取和生产写入均为 0 |

这些源码与结果支持将“解析编辑候选生成”和“独立保留/NDU 验收”分开。软惩罚不能替代逐例旧能力保留；同一局部可编辑函数类无法满足的冲突也不能靠延长训练自动解决。[新增机制报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4/research/wsp_continuation_20261226_29b5/official_solver/NEW_MECHANISM_AUDIT.zh.md)明确没有实现新 HIA 运行时，没有真实 Hepta 六模块的闭环 NDU、跨时间/OOD 保留和完整模型质量比较。本增量不会改变第 4 节产品接缝仍未闭合的结论。

新增 11 个文件的文本/JSON 已纳入本次增量复核；论文目录在此只作为该提交声明的来源清单，没有代替独立论文研究。本次未重新访问在线 checkpoint、未重跑原版 solver，也未访问报告所称保留在私有证据包的原始日志、运行后清单和运行时回执。上述历史运行数不能计入第 8 节本次新执行的 12 项 QA 测试。
