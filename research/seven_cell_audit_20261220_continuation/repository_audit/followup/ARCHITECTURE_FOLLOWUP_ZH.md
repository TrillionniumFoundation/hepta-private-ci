# Hepta 固定 main：细胞运行与学习接口的架构复核

审计基线：`9b849ab60cb26677831b3fcac409317093e9585e`。报告日期：2026-12-20。本文只评价这一固定提交的源码和原有文档；续研分支新增加的 Python owner、HIA 接入和实验结果不回填为 main 已具备的产品能力。

## 1. 结论

**现有架构已有可复用的不可变身份、运行状态、候选、推理回执及恢复边界；最直接的主线缺口是把这些边界接成实际产品调用链。现有证据不要求先整体重写框架，也不支持把七个研究职责称为七种已工作的原生学习细胞。**

三项需要分别表述：

1. `AgentdNeuronOwner` 是真实的泛型 owner 封装，但固定仓内未发现它在 daemon 启动、运行实例或请求路径中的实际构造和使用。其唯一测试仅检查类型名称。Agentd 的其他 cognitive、plasticity、shared-terminal 等 host 和任务确有源码接线；这里的缺口只针对这条 neuron owner 路径。[S1–S3]
2. `CellUpdatePortV1` 和 `propose_cell_update` 已实现有约束的候选接口。唯一显式 trait 实现仍在 `cell_tests.rs`，返回候选元数据而没有实际训练或生成参数工件。不能由此推出整个 Hepta 没有训练功能：`AgentdSharedReplayHostV1` 等其他路径已有真实冻结数据、拟合、发布和加载代码，但尚未通过这一 cell-update 接口形成通用接线。[S4、S13]
3. `SharedEncoderDriver` 不全是 mock。除六个测试实现外，还有一个独立原生 CLI 的 `IdentityEncoder`，以及两个资格程序的 driver。CLI 真正执行共享特征适配和 Q24 head，提供 cohort 与请求版本固定；它的固定输入透传、独立进程入口与纯计算重执行语义，仍不同于 Agentd 中的已部署编码器与学习闭环。[S5–S8]

七个研究职责、十一种 `CellRoleV1`、七种 HNMF engram population 分别描述研究分工、语义职责和记忆内容。它们不是同一个枚举，也不是三套互相竞争的细胞数量设计。应加显式映射与运行绑定，而非为了名称统一修改已有类型编号或重解释历史工件。[S9–S11]

## 2. 覆盖范围与证据强度

本次独立扫描逐一读取固定提交的 **12,636 个 tracked blob 条目、12,416 个唯一 blob、176,525,286 字节**；检查 Git blob identity、字节数和 SHA256 与主审 `FILES.json` 一致。随后再次核验实体化的 **49 个直接 `hepta-*` crate、1,817 个文件**，全部与固定清单一致。`RAW_SYMBOL_MATCHES.json` 保留关键名称的原文命中；`CORE_SOURCE_VERIFICATION.json` 保留实体源码核验结果。

主审语法清点覆盖 6,918 Rust、533 Python、272 TOML、859 JSON 文件。这是全量机器读取和结构提取，**不是人工逐行审阅 3,489,356 行，也不是一次 Cargo 构建或产品运行**。本报告人工精读限于 `READ_PATHS.json` 所列文件和区间，包括所有 `NeuronOwner`、`CellUpdatePort`、`SharedEncoderDriver` 命中文件的相关上下文，以及父模块、测试 cfg、Cargo/CLI 和 daemon 入口。

否定性结论同时使用原文扫描与 AST：不是只数 `call_expression`。原文扫描也会发现通常的 struct literal、类型别名、导入和宏源码中的名称；再沿父模块和入口核查。它不展开 procedural macro，不执行 build script，不证明仓外消费者或生成代码绝不可能使用这些接口。因此本文使用“固定仓源码未发现实际产品调用边”，而非声称证明所有可构建程序都不可能调用它。

自动解析的 3 项 Rust grammar error 和 4 项 JSON error 未被本报告升级为产品故障。主审已区分 Rust 解析器适配问题、3 个 JSONC 配置和带保留失败记录的历史截断研究输出；本次未以这些条目推断 Rust 编译失败或当前产品执行失败。

## 3. 三个接口的实际调用层级

| 对象 | 固定源码中的具体事实 | 证据能支持什么 | 尚缺什么 |
|---|---|---|---|
| `AgentdNeuronOwner<W,P>` | `neuron_runtime.rs:19–65` 持有 `NeuronRuntime` 与端口；`tick` 建立 `InferenceControlModelPort` 并调用 runtime；`lib.rs:39,244` 编译和导出；测试 `:39–41` 只有 `type_name` | 存在可复用的长期 owner API 和委托关系 | 在 daemon composition 中构造、注册生命周期、选定工件/当前端口/witness，并由真实请求触发 |
| `run_neuron_tick_v1` | `hepta-intelligence/src/neuron_runtime.rs:15–25` 是真实 wrapper；全仓 Rust 原文只出现定义、导出和测试调用 `neuron_runtime_tests.rs:241` | 有 typed intelligence 调用表面；其测试比类型名更深入 | 不等于产品 run/turn 已调用它 |
| `CellUpdatePortV1` | `cell_update.rs:61–155` 校验冻结 source、mask、预算、generation 和 owner 不变性；唯一实现 `cell_tests.rs:427` | 已有受约束、无授权的 candidate proposal 合同 | 实际读取不可变训练数据、计算更新、写入真实候选参数工件、报告真实成本的非测试实现 |
| `SharedEncoderOwnerV1` | `shared_encoder.rs:148–357` 每次 `encode_for_cells` 调一次 driver，核查绑定，将 `Arc` 特征交给合格 cell roster | 单次调用范围内共享特征和绑定校验 | 不自动提供跨请求的持久缓存、已学习编码器或跨冷恢复的计算恰好一次保证 |
| 独立 `hepta-cell-population` | `models.rs:138–183` 真正构造 owner、执行 identity driver 和所选 head；`store.rs` 保留 cohort、session、journal；Cargo 自动发现其 `src/bin` 入口 | 原生数值推理、cohort 安装、请求固定历史选择、journal 恢复的可用参考入口 | `Install` 是 operator 选择安装，不是学习候选资格评估；`Evaluate` 的纯计算可再次执行；不是 Agentd 请求入口 |

### 3.1 `AgentdNeuronOwner` 的缺口有双重证据

原文命中共 8 个文件，其中 3 个 Rust 文件仅为实现、导出和类型测试，另外 5 个为文档/映射。`main.rs` 最终调用 `run(config, arg0_paths)`；`runtime.rs` 建立 `AgentdState`、attach hosts、启动 control/app-server、generation monitor，以及可选 plasticity/shared-terminal owner 任务。`AgentdState` 持有 run coordinator 和多种 host，但这些已读启动/状态入口没有构造 neuron owner。[S1–S3]

仓内文档也明确保留相同接线任务：`docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json:174–178`、`runtime.agentd/IMPLEMENTATION_MAP.json:278–282`，以及 `qualification/lane-b/LANE_B_NATIVE_CLOSURE.md:80–85`。这支持“缺少这条产品接线”，但不能扩大成“Agentd 只是空壳”或“所有 native 执行都是测试”。

### 3.2 训练接口已约束候选，但不会凭空训练

`propose_cell_update` 在调用 learner 前后比较 owner snapshot，要求相同 scope、definition、source frontier 和 writer epoch，核查 successor generation、mask 子集、步数、时间、内存与 authority。它会拒绝不合格候选；它没有替实现者读取 dataset、求梯度、保存参数或采纳模型。[S4]

测试中的 `Learner` 仅填写 `candidate_artifact_digest = d("candidate")`，并返回指定 changed-parameter 列表和常量成本。该测试证明接口校验的意图，不证明数据学习。3 个 `propose_cell_update` 调用均位于同一 `#[cfg(test)]` 模块。

有一处有限文档滞后：`NEURAL_BIOMIMICRY_SPEC.md:441–447` 仍把包括 `propose_cell_update` 在内的名字称为尚未导出的目标接口，而当前 `hepta-neuron/src/lib.rs:118–120` 已导出该 trait/function。后续应更正为“接口存在，真实学习适配和产品接线待完成”；这不是运行时错误。

### 3.3 九个 SharedEncoder 实现的准确分类

| 显式实现 | 数量 | 父入口或 cfg | 实际含义 |
|---|---:|---|---|
| CLI `models.rs::IdentityEncoder` | 1 | `src/bin/hepta-cell-population/main.rs` → `mod models`；独立 Cargo bin | 真实执行输入向量透传及 Q24 head；没有语言模型 forward |
| `cell_head_tests::FakeDriver`、`cell_population_tests::IdentityEncoder` | 2 | 各自父模块 `#[cfg(test)]` | 原生 owner/head 行为测试 |
| `shared_encoder_tests::{FakeDriver,BadDriver,MisboundDriver}` | 3 | `shared_encoder.rs:359–361` | 共享与错误绑定测试 |
| intelligence integration test `TypedPort` | 1 | `hepta-intelligence/tests/cell_circuit_route.rs` | Cargo integration test，实际有限 Q24 路由夹具 |
| 资格程序 `RecordedFeaturePort` | 1 | `native_driver.rs` → `mod native_profile`；`build_native.py` 单独链接 workspace 库 | 读取已有特征；源码明确 `new_encoder_forwards=0`，不能计成新的编码器推理 |
| 资格程序 `ProvidedFeatures` | 1 | `native_owner_probe.rs::main`；`build_probe.py` 单独构建 | 真实 head / 工件发布与冷加载的有限研究消费者，特征由输入提供 |

CLI 的特征计算按 `Evaluate` 命令执行一次，并向完整 roster 绑定，但数值 head 只执行命令选中的 cell。它不等于“一个请求已经并行调用所有 cell head”。该 CLI 的 `Store::execute` 对 `Evaluate` 返回 `changed=false`，因此请求版本可以稳定，纯推理仍可重复；不能借用 Python owner 的回执重放语义来描述它。[S5–S8]

## 4. 已存在的 native 能力应继续复用

`infer-worker-host` 已有一条非测试的具体数值路径：`SequenceReaderBackend::execute_feature` 调用 `evaluate_sequence_heads_v3`，观测内存和耗时，经现有 worker 与 durable inference.control 保存回执。`cell_sequence_bridge_v1.rs` 进一步把 `CellPopulationRunV1` 的 pending、异步取得材料、原时钟采样和 readback/commit 接起来。[S12]

这条路径没有实现 `SharedEncoderDriver`，也没有直接实例化 `AgentdNeuronOwner`；搜索前一个 trait 时不能把它遗漏为“没有实际原生模型路径”。同样，`cell_inference.rs:223` 的 `ReceiptPort` 是现有回执适配器，返回既有结果；不可将它当作又一次模型执行。

Agentd 的 shared replay terminal cell 也提供了冻结真实 ledger dataset、调用 `fit_terminal_cell_from_owner_v1`、经 artifact owner 发布、按身份加载并预测的代码。它有窄 tabular profile 和来源使用限制，不能当成一般七职责学习系统，但它证明本项目无需另造一套候选工件所有权和发布主干。[S13]

## 5. 七职责、十一角色和 HNMF 的对应关系

### 5.1 三种不同层级

| 分类 | 固定源码中的集合 | 所描述的对象 | 不应作出的推论 |
|---|---|---|---|
| 研究七职责 | PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN | 续研实验的职责分工 | 不能由名称数量推出 main 已实现七种学习器 |
| `CellRoleV1` | Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication | authority-free 的单个语义职责标签 | 11 个 enum 项不等于 11 个已接入的运行 cell |
| `EngramPopulationV1` | SensoryTrace、EpisodicBinding、SemanticConcept、ProceduralSkill、PredictiveWorld、UtilitySalience、MetaMemory | HNMF engram 的记忆内容/群体类别 | 七项不是七职责的一对一别名 |

`CellCapabilityProfileV1.role` 仍是单个 `CellRoleV1`；“多角色 cell”不是该结构已支持的位集合。下面是建议的 many-to-many **架构映射**，不是仓内已有转换函数，也不是要求立即修改枚举。[S9–S11]

| 研究职责 | 可复用的角色合同 | 与 HNMF 的合理关系 | 必须保留的边界 |
|---|---|---|---|
| PERC | Representation | 可产生 SensoryTrace；其他表征不必都是记忆节点 | 输入质量、漂移、缺失、OOD 和编码器成本需有实际测量 |
| MEM | MemoryRead 只直接覆盖“读” | 跨 EpisodicBinding、SemanticConcept、ProceduralSkill、MetaMemory 等 | 写入、修订、删除和来源 owner 仍是独立职责，不能由 read 角色暗授 |
| PRED | Predictor | 可消费/更新 PredictiveWorld 类知识 | 预测 NLL、Brier、多步误差和版本兼容，不能以记忆类别存在代替预测能力 |
| CTRL | Value、Decision、Planner、Router 的分工 | 可消费 UtilitySalience、PredictiveWorld、ProceduralSkill | 每个实际 cell 的单 role 与 profile 仍须明确，不能把四角色抹成一个无约束控制器 |
| VERIFY | 没有精确同名 variant；Evaluator 的部分质量检测指标可能适用 | 可使用 MetaMemory、来源及矛盾信息 | 系统内部 VERIFY 模型与独立 EVAL/admission owner 必须分开；VERIFY 不能自授采纳或取代外部评估 |
| ACT | ActionProposal | 可以读取 ProceduralSkill | 只产生 proposal；动作执行与效果授权归已有 effect owner |
| LEARN | Plasticity | 可影响任何 engram population 的合法更新 | 学习产物是 candidate；评价、当前选择和参数实际切换分别归已有 owner |

Communication 在现有 enum 确实单列。把通信作为跨职责能力是设计建议，不是 main 已实现的通用 trait，也不能由此擅自删掉第十一种角色。

另有两种容易混算的窄分类：`MemoryCellKindV1` 是 Event/Semantic/Procedure 三种 typed value profile；`MemoryInventoryKindV1` 在另一有限程序 profile 中额外含 Hold。`MemoryKind` 的 Episode/Fact/Preference/Procedure 又是基础记忆记录类型。这些数量均不能作为细胞系统的“总类数”。[S11]

### 5.2 V2 角色元数据尚未成为 V1 执行分派

`hepta-types/src/cell_role.rs:255` 的 `CellDefinitionV2` 绑定 role、capability、parameter bundle、owner、fallback 和证据 owner；而 `hepta-neuron/src/cell_types.rs:50` 的执行 `CellDefinitionV1` 不含 `CellRoleV1`。全仓 Rust 原文查询中，`CellDefinitionV2` / `CellCapabilityProfileV1` 仅在类型定义、同文件测试和 `hepta-types` re-export 出现。[S9–S10]

因此下一步应增加明确的 profile/执行器绑定层和版本迁移规则，不能通过重命名认为角色定义已经控制真实 runtime。既有角色指标还可直接利用：Predictor 已要求 NLL/Brier/多步误差等，Plasticity 已要求 usefulness/retention/forgetting/rollback/cost，Evaluator 有误收/误拒指标；这些是已有指标合同，不是已经获得的实验成绩。[S10]

## 6. 最小接线目标与验收

下列顺序是开发建议；本次没有改 main、编译程序、创建新模型或声称完成这些项目。

| 切片 | 最小新增内容 | 复用的现有边界 | 必须给出的可检查结果 |
|---|---|---|---|
| A：一条 daemon-owned neuron 请求 | 在明确配置的 startup composition 中构造一个持有 selected artifact、witness 和当前推理端口的 owner，并接入一个实际 run/request 入口 | `AgentdState` / `RuntimeTasks`、现有 run coordinator、`AgentdNeuronOwner` 或已有 staged CellPopulation 路径 | 真实 daemon 进程收到请求；实际 backend 调用与成本；同请求重放；旧/新请求身份；冷恢复；拒绝/不确定状态不丢 |
| B：一个真实 `CellUpdatePortV1` | 先限定一个已有、可独立核对的有界学习 profile；读取固定数据，生成真实新参数工件和 lineage/cost，而非任意 digest | 原 source snapshot、parameter mask、budget、learning artifact owner 与独立评价/选择 | candidate 字节可重载；父工件不变；超预算/无更新/评价不合格均保留；接受后下一请求真正使用新身份 |
| C：role → 执行 profile | 显式登记研究 lineage、单 `CellRoleV1`、输入/输出/状态 schema、执行器和指标 profile 的关系 | `CellCapabilityProfileV1`、现有 role metrics/state-transform 合同 | 错 role/profile 拒绝；迁移/重置规则可恢复；不把 V1 journal 重新解释成 V2 |
| D：扩展共享编码与依赖闭包 | 从一个真实 encoder + 少量 head 开始；固定完整依赖集合与选择代际 | `SharedEncoderOwnerV1`、既有 worker/feature receipts、cohort/版本固定经验 | 每个 encoder/head 真实调用和成本可审计；候选依赖完整；旧请求仍用旧 cohort；更新收益在非玩具任务成立 |

A 需要先明确同步 `NeuronInferenceControlPort` 与异步 sequence host 的调度接口；不能把一次 async acquisition 隐藏成可以随意重试的同步函数。对于已经使用 `CellPopulationRunV1` 的路径，复用 `dispatch_prepared_cell` → 原 readback 的现有阶段设计，比再造一个临时 owner 更接近最小改动。

B 的首个有界 profile 可以选已具备独立 oracle 和工件恢复证据的窄数值学习器，但它的能力声明必须停在所选参数和数据 profile。增加一项真实学习接口，不会自动证明七职责共同学习，更不会证明改进器能持续改进自身。

架构层面应优先闭合 A/B/C 的实接线，再依据实际任务上的瓶颈决定更大重构。分化价值必须用共享底座/普通强基线、成本和历史数据访问量、保留/OOD、跨版本恢复以及改进器进步来判定；角色名称、源码行数、接口数量和资格夹具不能替代这些证据。

## 7. 固定源码索引

以下链接均固定到同一 main commit；更完整的路径、人工阅读区间、Git blob 和 SHA256 见 `READ_PATHS.json`。

- **S1**：[Agentd owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/neuron_runtime.rs#L19)、[类型测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/neuron_runtime_tests.rs#L39)。
- **S2**：[Agentd main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/main.rs)、[runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/runtime.rs#L38)、[state](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/state.rs#L33)。
- **S3**：[Intelligence wrapper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/neuron_runtime.rs#L15)、[Neuron implementation map](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json#L174)。
- **S4**：[Cell update 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_update.rs#L61)、[唯一 learner 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_tests.rs#L422)。
- **S5**：[Shared encoder owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/shared_encoder.rs#L148)。
- **S6**：[CLI main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs)、[models](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs#L138)、[store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/bin/hepta-cell-population/store.rs)。
- **S7**：[RecordedFeaturePort](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/native_profile.rs#L88)、[独立入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/native_driver.rs#L294)。
- **S8**：[ProvidedFeatures](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/head_learning_contract_20261208/native_owner_probe.rs#L253)、[构建入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/head_learning_contract_20261208/build_probe.py#L43)。
- **S9**：[CellRole/Capability/Definition V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_role.rs#L26)、[运行 Definition V1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_types.rs#L50)。
- **S10**：[角色指标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs#L226)、[角色转换合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_role_gates.rs#L1)。
- **S11**：[HNMF populations](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-cognitive-types/src/hnmf_learning.rs#L35)、[memory value kinds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-cognitive-types/src/memory_cell_values.rs#L11)、[inventory kinds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-cognitive-types/src/memory_inventory_values.rs#L11)。
- **S12**：[实际 sequence backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs#L249)、[durable feature bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs#L75)、[CellPopulation 分阶段接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs#L67)。
- **S13**：[Shared replay terminal 训练/发布/加载/预测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L203)。

本报告及辅助扫描仅写入独立审计目录，未更改固定 main、续研 scientific source、冻结源或旧实验输出。
