# Hepta 当前 main：架构、真实调用与七细胞研究差异审计

审计日期：2026-12-20（用户时区 America/New_York）。主线固定为 `9b849ab60cb26677831b3fcac409317093e9585e`；研究 checkout 起点为 `bbc1d3ba26768390803356f3a08dd6136f175581`。本报告只读，不改 Git index、工作树或共享配置。

## 结论

主线已经具备值得保留的持久化 owner、运行时、数值 Cell、学习证据和候选制品基础；目前的关键问题是这些机制与七谱系研究之间缺少已执行、可恢复、可评价的产品调用闭环。现有证据支持“在原有架构上完成数据通路与学习生命周期的结构性整合”，不支持“整个框架必须推倒重建”，也不支持“当前 main 已运行七种生物分化细胞或具备 RSI”。

必须区分三件事：Rust 主线的可编译接口和机制；研究分支的 Python/HIA 实验；实际 daemon/目标主机的执行证据。三者不能相互替代。

## 范围和证据强度

- 对固定 main 的完整 Git 树进行目录/文件清单审计，共 12,636 个 tracked entries；`codex-rs` 下 10,416 个；识别 49 个 `hepta-*` Cargo crate。
- 精读/定位 39 份关键文本文件，共 609,623 字节，包括 daemon 入口、Cell/Neuron、population、shared encoder、affine stem、circuit routing、plasticity owner、learning ledger、HNMF gap ledger、运行时 dossier；完整缓存位于 `main_audit/source/`。
- 补充 GitHub 默认分支的符号 caller 检索，结果链接同为上述 main commit；保存在 `main_symbol_search_evidence.json`。对少量结果的搜索只能支持“本次检索未找到产品 caller”，不能替代全仓编译和部署追踪。
- 没有重新运行主线 Rust 测试、实际 daemon 或目标硬件实验。源码中的 tests 和文档里的 `closed_reference` 都不记为本次实测通过。

## 1. 最强的分支差异证据

固定 main 的完整树中没有任何 `.hia` 或 `.hepta` 文件，没有含 `hia` 的路径片段，没有 `scripts/hepta_cells/`，没有 `research/seven_cell*`。这由完整树清单直接确定，不依赖关键词搜索是否召回。研究 checkout 的 `scripts/hepta_cells` 当前有 84 个 Python 文件；它的七谱系数值计算、会话、HIA lowering 与主线的集成情况应分别记录。

这不是说 main 没有任何 Cell：main 有 Rust `hepta-cell-population` 可执行入口。其开头明确限定为一个命令一个进程的 Q24 reference consumer，所有 head 是无状态 affine 计算；逻辑 cell 名称不赋予记忆、时序、工具或学习语义。它调用 identity encoder 和真实 Q24 head，证明了有限数值与版本 pin 机制，不证明七谱系机制已经 native 化。[源码：main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs)；[models.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs)。

因此，Python 七谱系 backend、HIA 片段和 Rust native affine reference consumer 是三种不同成熟度的实物。报告应逐一给出支持的算子、状态、caller 和测试，不统称“native cell 已完成”。

## 2. 主线实际调用边界

| 层 | 已有的源码能力 | 本次核验的限制与结论 |
|---|---|---|
| Agentd 入口 | `main.rs` 解析显式 intelligence 配置、plasticity bootstrap，然后调用 `run(config, ...)` | 入口没有构造 `AgentdNeuronOwner`。这与下面 runtime/dossier 的未激活说明一致。 |
| Agentd 生命周期 | `runtime.rs` 打开/附接 cognitive、automation、production writer 等 owner；启动 control server、app server、generation monitor、authbus relay、automation；显式配置时启动 plasticity-owner 和 shared-terminal-owner | 属于真实 daemon composition 基础。opt-in owner 存在不等于每次启动都会启用，也不等于已经生成有价值的学习候选。 |
| Neuron owner | `AgentdNeuronOwner<W,P>` 包装长生命周期 `NeuronRuntime` 和 `NeuronInferenceControlPort`，tick 通过 inference-control adapter | 文件明确说构造 owner 不会激活 daemon；主线 implementation map/dossier 把接入 daemon run lifecycle 列为剩余工作。符号检索只找到定义、导出、测试和文档。 |
| Cell 执行 | `prepare_cell_step` 编码并绑定输入/状态；`infer_cell` 经 control；`decide_cell` 执行真实 sparse Q24 kernel、校准、预算和合法候选选择；owner CAS commit | 真实机制，不是纯名称映射。但本身没有具体七谱系算法的语义。 |
| 一次运行的 population | `CellPopulationRunV1` 持有一张完整冻结 definition table、版本向量和 witnessed journal；完成 retry 返回原 receipt；pending 只能 readback/recover | 文件明确不执行 selection/promotion/adoption/effects，也不构造 control port 或激活普通 Agentd。host 必须保留原表、journal、witness 和 clock epoch。 |
| 异步 worker | `SequenceReaderHostV2::dispatch_prepared_cell` 把 staged pending 接到 async acquisition，再走原 readback/commit | 真实 bridge；本次符号检索只找到定义与行为测试调用，未发现实际 Agentd 的这个 caller。 |
| 学习候选 seam | `propose_cell_update` 检查 source frontier、generation、trainable mask、数据/步数/耗时/内存预算，并要求 live owner 未变 | 数值更新实际委托 `CellUpdatePortV1::propose`；本次仅检出测试 `Learner` 的具体实现。不能据此宣布 seven-lineage learner 已产品化。 |
| Plasticity daemon | `PlasticityRuntimeOwnerV1` 长驻任务、bounded channel、parameter/topology proposal writer；`AgentdLearningPlasticityProducerV1` 为明确 non-test façade | 真实 proposal owner composition；仍是候选登记和证据复核，不执行模型安装、选择、拓扑应用或发布。与 CellUpdate 的具体七谱系训练器仍需显式接线。 |
| 同主机窄学习 baseline | `AgentdSharedReplayHostV1` 有 train、publish、load_published、predict_published；绑定 source、ledger、artifact owner | 是 terminal/tabular baseline，值得保留用于对照。不能替代 MEM/PRED/CTRL 等七谱系学习效果。 |
| 数值 router | `CellCircuitRoutePolicyV1` 实际执行 Q24 router head、margin/abstain、选中 child；host 要先持久记录 route 再 evaluate_selected | 真实 frozen numerical routing；不是可随时自改拓扑的神经网络。检索主要为测试/qualification caller。 |
| Cell split | `CellSplitExecutionOwnerV1` 的 drive 编排 CAS、迁移、shadow、独立选择与切换等真实 owner ports | 文件明确 “No port is installed at Agentd startup”。这是产品侧 seam；不是已连接的生长/分化执行通路。 |

主要源码：[Agentd main](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/main.rs)、[Agentd runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/runtime.rs)、[neuron owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/neuron_runtime.rs)、[Cell pipeline](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell.rs)、[population owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_population.rs)、[worker bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)、[Cell update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/cell_update.rs)、[plasticity runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/plasticity_runtime.rs)、[shared terminal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)、[router](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[split owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/cell_split_owner.rs)。

## 3. 两个容易误记成“全部闭合”的地方

### V2 多 population 不等于 durable V2 已运行

`PopulationSparseConfigV2` 确实实现 temporal/activation 不同宽度、显式投影、population 内 top-k 后 global top-k、活动阈值与 eligibility 等 Q24 数值机制。模块明确是 pure mechanism；model selection、persistence、calibration 在外部。主线 dossier 还明确：当前 durable `SparseConfig` 保持 V1 单 population/同宽度；V2 持久状态需要单独版本的 journal/owner migration，不能把 V1 历史当作 V2 解释。[V2 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/population_v2.rs)；[主线 dossier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/module-execution-dossiers/detail/neuron.runtime.md)；[implementation map](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/modules/neuron.runtime/IMPLEMENTATION_MAP.json)。

### HNMF “allReferenceGapsClosed” 仅是 reference 范围

`docs/hnmf/GAPS.json` 同时声明 `allReferenceGapsClosed: true`、`scope: qualification_reference_blockers_only`、`productionActivationClaimed: false`；18 个 gap 的 productionState 都是 `requires_independent_activation_evidence`。把该 true 转述为整个仿生系统 blocker 全闭合，会违背同一文件的范围。HNMF 的七 memory populations 也不是 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 七谱系。[HNMF gap ledger](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/hnmf/GAPS.json)。

## 4. 干细胞与类型的准确含义

`SharedEncoderOwnerV1` 规定一次 invocation 只调用一次具体 driver，返回用 `Arc` 共享的不可变特征。这是共享表征的正确接口；具体 encoder forward 由 `SharedEncoderDriver` 实现。已检索具体实现主要是 identity/provided/recorded/test driver，不能由此认定某个神经基础模型已真正通过目标主机验证。[shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/shared_encoder.rs)。

`MultimodalStemV1` 真实执行有界 Q24 affine projector，连接预先存在的各模态数值特征、填充缺失模态并追加 mask。它没有把原始文本、图片、视频或波形直接变成语义 embedding 的模型实现。[multimodal stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/multimodal_stem.rs)。

`CellRoleV1` 有 11 个语义角色：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。该层自己明确是 authority-free description，不是 runtime command。它可作为七谱系中细分职责的映射，不能与谱系数量相加；EVAL 要保留独立评价职责。[role contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-types/src/cell_role.rs)。

建议把“干细胞”落为可版本化共同细胞协议：共享输入表征、活动/时序状态、eligibility、长期参数、慢调制与资源合同。谱系选择的是局部计算/读写/学习规则；同一协议可以实例化多个同类型细胞，不要求一个模型名称承载全部七种功能。这是架构建议，不是对当前实现的事实描述。

## 5. 是否重构：具体要保留和改变的边界

### 应保留

现有单 owner 写入、不可变 artifact、generation/version pin、完整 population table、原 request 的 retry/readback、限定 budget、独立 evaluator/selector 等机制直接支持持续运行和恢复。全量重写会重新承担这些兼容/恢复成本，没有本次证据证明它们阻碍七谱系计算。

### 需要集中整合，而非新增第二套 runtime

1. **完成实际运行通路。** 让已选定 population/cohort 通过 daemon-owned run lifecycle 构造可执行 Cell/Neuron owner；将实际 backend receipt、queue time、clock epoch 与 request 绑定。以一次真实任务的 start→dispatch→state commit→recover 为验收，不以导出类型或静态 caller 清单为验收。
2. **给数值 backend 建立统一契约。** Python 研究、Rust reference 和 HIA backend 共用明示 dtype、shape、rounding、overflow/clip、时间单位、状态布局和异常定义；一致性只在同一算子/profile 上声明。按算子逐步 native 化，不把若干 affine HIA 算子覆盖称为七细胞完整 native。
3. **接入真正的学习生产者。** 为每一谱系明确数据来源、label 可用时间、更新的参数/状态、optimizer bytes、约束预算和候选格式；把具体训练器接到现有 learning/artifact owner。`CellUpdatePortV1` 的 protocol 验证不替代训练器。
4. **固定模型身份，分离运行时间。** 参数/encoder/head 身份表达“运行什么”；execution binding 表达“哪次运行、哪个 host epoch、什么时刻、哪种 integration profile”。resume 必须恢复原 request 的 binding；局部 adopt 不应因为无关当前时钟变化重写所有 cell 身份。该方向与主线 population 的原表/原 clock 约定一致。
5. **版本化持久状态和结构变化。** V1→V2 或新时序 stem 需要明确迁移/重置规则；split/merge 通过现有 owner ports 完成，并记录状态分配、预算、回退和旧请求的版本保留。不能让拓扑生成器直接变成 writer。
6. **用匹配预算消融决定仿生机制。** 在相同共享 encoder/总参数/训练与评价总计算/数据时间窗上对比 stateless、时序、多时标、replay、neuromodulation 和结构变化。系统结构漂亮不能替代持续学习收益或 RSI 证据。

主线已存在 `continuous_time.rs` 的 HCSN clock/integration interval planner，但模块明确不是数值 kernel 或 writer；本次符号检索只找到该模块、导出和测试。它值得作为时间协议起点，尚不足以证明 continuous-time backend 已接入产品。[continuous_time.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-neuron/src/continuous_time.rs)。

## 6. 可验证的剩余问题清单

| 待闭合问题 | 最小可信验收 |
|---|---|
| neuron/cell 真实 daemon caller | 原 main 的产品入口配置真实 cohort，实际产生 backend/Cell/journal receipt，并在重启后 readback 原请求；记录目标机器和 source commit。 |
| 七谱系与 Rust/HIA 一致性 | 每谱系声明已覆盖算子，state/update 与参考实现做明确精度/量化边界比较；没覆盖的功能保留研究状态。 |
| 具体 online/batch learner | 非测试的训练器+不可变候选+已有 owner 接线；没有任何当前权重的隐式修改。 |
| durable V2 | 新 journal schema、旧 checkpoint 兼容或显式转换、恢复后的输出/状态一致性。 |
| 真正分化/结构改变 | split owner 实际 ports、状态迁移和 route cutover 的执行记录；变更后的效能、遗忘、总成本与固定拓扑对照。 |
| 长期净收益 | 封存时间切分和固定未参与选择的测试；多 seed，含旧任务/新任务/OOD/错误反馈；成本包含候选生成、评价和失败尝试。 |
| 递归改进 | 固定起点的 task-agent 与 improver 交叉实验，下一轮未见任务改进，匹配预算/能力不变对照，且独立评估器不能被被评系统同步改写。 |

此处的“未闭合”是目前证据不够，不能靠文档改状态消除。只关闭本轮实际完成并满足对应验收的问题，其余保留明确范围。

## 证据文件

- `main_tree_manifest.json`：固定 main 完整路径/mode/type/blob identity。
- `main_tree_summary.json`：上述树统计与 HIA/研究目录缺失结果。
- `main_symbol_search_evidence.json`：caller 符号检索的路径和片段。
- `source/`：39 份关键源码/文档快照，仅用于本次审计。


