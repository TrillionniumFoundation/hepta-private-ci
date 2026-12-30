# 活跃 Cell / RSI 分支独立审计

审计日期：2026-12-30。基线：`adb081b28a1daa46552f022510e37db7a520270b`。方法为本地 Git 对象只读检查：固定提交的 `git show`、两端 `git diff`、源码检索和现有研究回执读取。本次未 checkout、未修改 sparse 配置、未复制模型、未启动服务、未执行外部动作或重跑实验；唯一写入为本报告。

## 1. 直接结论

四个活跃分支有实质增量，不能用 main 的单点状态代表全项目。其中 typed-worker 分支补齐泛型 Worker 桥接与角色化 Temporal V2 迁移；native 分支补齐实际目标材料交接、模型 pin、head 编解码与候选求解；robust-credit 分支已有可选宿主安装、后台学习所有者、持久 Cell 和受控多轮学习接线；recurrent-editing 分支有实际 HCSN 研究执行与受限 HIA 原生预算核。

**这些增量仍未证明默认普通部署已完成通用七族学习闭环。** 五个固定快照（main 加四分支）的默认 `intelligence_invocation_provider` 均为 `None`；robust-credit 的 `learning_runtime` 也默认 `None`。实际 CLI `main.rs` 在五个快照中是同一 Git blob `60595420f4bf42089b5745830ac611df1c7ec2c2`，没有安装该分支新增的完整宿主组合。

因此应修正两种过度结论：

- “完全没有产品接线/学习闭环实现”不成立：robust-credit 已有可选真实运行时接线和受控两轮学习测试。
- “普通生产请求已自动完成学习、采用和后继消费”也缺证据：默认安装、真实任务独立结果、多族联合学习和跨请求 HCSN 生命周期仍未闭合。

同理，不能笼统写“没有持久 HCSN”：native 分支存在研究用固定 Q24 原生 session 的 checkpoint/恢复/迁移；尚缺的是接入生产 `CellKernelV1`、typed journal、普通请求和采用链的持久 HCSN。

## 2. 固定提交与比较边界

| 分支 | 固定提交 | 相对基线的 codex-rs 两端差异 |
|---|---|---|
| `fix/cell-rsi-typed-worker-20261229-0cac` | `147d79f7aa3ddd941b7630b6aea95f3ec3555935` | 27 路径，+2,560 / −162 行 |
| `work/cell-rsi-native-20261229-1596` | `0cc431a7592f3a6c322dce02d26cbe3b7a8ff785` | 47 路径，+5,421 / −1,025 行 |
| `research/cell-recurrent-editing-20261230-15a3` | `be4611f41ac7654793f300967215ae4b826840af` | codex-rs 完全相同 |
| `research/seven-cell-robust-credit-f6484b50` | `f564ad396e3142fa306b6a40305c6c24b33f539d` | 339 路径，+49,859 / −15,893 行 |

本地是有限历史仓库，三点比较返回 `no merge base`。上述是固定两端源码差异，**不是已证明的 ahead/behind 数量，也不是逐提交新增统计**。main 较新代码在某分支不存在，不自动等于该分支主动删除了功能。不能据此直接作整分支覆盖合并。

基线已经包含 Q61 Temporal V2、精确 split/genesis、父代 fence、typed/mixed、typed 历史查询和 generic update。本报告没有把这些既有能力列成待从零实现。分支旧 `BLOCKERS.md` 中仍称 `propose_cell_update` 只支持 Sparse 的条目，不应照抄为当前 main 结论。

## 3. typed-worker：真实 Worker 的泛型桥接及恢复

固定提交 `147d79f7`。

### 3.1 已落实的生产源码增量

`codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs` 将 `CellSequenceDispatchV1` 参数化为 `K: CellKernelV1`，新增 `dispatch_prepared_cell_with_kernel` 与 `recover_cell_step_with_kernel`。原 Sparse 同名入口保留为兼容包装。`cell_sequence_input_v1.rs` 实现 `CellInputEncoderV1<K>`；`cell_sequence_reader_v1.rs` 的 `validate_prepared` 同步接受泛型 checkpoint。此增量把已有 typed kernel 接到真实 Worker 派发/恢复路径，不能仅称“多加了类型标签”。

`codex-rs/hepta-neuron/src/cell_split_typed.rs`、`cell_role.rs`、genesis/fence 文件扩展角色包装的精确 Temporal V2 迁移。对应 `cell_temporal_role_split_tests.rs` 是新增覆盖。这里关闭的是 role-bound 扩展和真实恢复覆盖；main 的 Q61、split/genesis 和 parent fence 本来已经存在。

`codex-rs/hepta-agentd/src/cognitive_ranker_admission.rs` 及 currentness/rollback 测试还增加了评价所有者、数据域与当前性检查。这是采用与使用可靠性进展，不代表新认知能力已被实证。

### 3.2 恢复证据的实际范围

`cell_sequence_bridge_process_tests.rs` 明确启动独立 producer/consumer，producer 被 `kill().await` 终止；两个测试为 `temporal_v2_pending_result_recovers_after_sigkill` 与 `role_bound_mixed_v2_pending_result_recovers_after_sigkill`。源码检查恢复时 control/metrics 字节保持、数值执行数仍为 2、新 issuer 接触数为 0，并保留 checkpoint 细节。它是实际进程边界测试，不是单函数内重新构造状态。

本分支已有 `research/cell_rsi_continuation_20261229/rust_execution_v1/` 运行记录；本审计未重新执行，不将历史通过数重新记为当前 main 通过，也不把同构建 SIGKILL 恢复扩张成任意断电/文件系统/跨构建保证。

### 3.3 对总判断的影响

应提升“typed Worker、role-bound Temporal V2 迁移和崩溃恢复”的完成度。`config.rs` 第 221 行仍为 provider `None`；`state.rs::start_canonical_intelligence` 仍要求已安装 runner/provider，缺完整组合时不会凭普通请求自动建造。因此它没有独立完成 ordinary learner/adoption loop。

分支最新 `research/cell_rsi_continuation_20261229/CONTINUATION_ZH.md` 也明确保留 ordinary provider、persistent HCSN CellKernel、七族任务收益及改进器递归收益等开放项。这与源码检查相符。

## 4. native：目标交接、head 实化与研究用持久原生状态

固定提交 `0cc431a7`。

### 4.1 普通 ObjectiveStart 的信息缺口已局部修复

新增 `codex-rs/hepta-agentd/src/objective_canonical_input.rs`，由真实 `ObjectiveRuntimeHost::submit` 在认证、发布和读回之后构造借用材料。`AgentdIntelligenceInvocationProviderV1::build` 增加 objective 参数；`state.rs::start_canonical_intelligence` 在调用前后核验原始 envelope/profile/context 与 invocation 完整一致。

这是生产路径上的实际交接改进。它没有提供默认 provider：`config.rs` 第 221 行仍为空，所查 provider 实现位于 `objective_canonical_input_tests.rs` 的 ObservingProvider/SubstitutingProvider。相应研究审计为 `research/cell_system_review_20261229/production_objective_handoff/HANDOFF_AUDIT_ZH.md`。应把“目标原材料无法交给 provider”改成“已有修复待集成”，而不是继续把材料传递从零排期。

### 4.2 现行模型精确消费与 head 候选

`shared_terminal_model_pin.rs`、`shared_terminal_pinned_runtime.rs` 和 `shared_terminal_runtime_protocol.rs` 新增 expected-model pin 与 `PredictBound`。读取时将真实 resident model 与期望 artifact/payload/source-use 身份比较；失败关闭或移除该模型，成功沿原 owner/current-use 检查消费。源码明确 pin 是一致性要求，不是候选发布或选择凭据。它提高“下一请求使用的确实是指定模型”的可检验性，但不会自行执行选优和安装。

`codex-rs/hepta-neuron/src/cell_head_codec.rs` 严格解码现有 V1 canonical head，检查长度、维度、完整输入范围后分配。`cell_head_analysis.rs` 计算受限输出差边界。`codex-rs/hepta-intelligence/src/cell_head_candidate.rs` 与 `cell_head_coordinate.rs` 将参数地址、边界和精确统计接到可实化候选；coordinate solver 只处理一个 action 的权重或 bias，提供 NoSignal/NoChange/SurrogateNotImproved/Proposed 等结果。提案仍需实际损失与独立评价；不能把 surrogate 下降写成任务收益。

### 4.3 HCSN/PenDigits 的真实范围

`codex-rs/hepta-neuron/examples/hcsn_pen_phase_ablation/model.rs` 是冻结 HCSNPD01 的实验派生，24 cell、每次预测从零状态开始，原 logits 与已有 production API 对照。它是有具体真实数据对象的能力研究，不是跨请求持续 HCSN owner。

`research/cell_system_review_20261229/pendigits_coordinate_benchmark_v1/preparation/DATA_SOURCES.json` 固定官方数据与模型来源，明确本轮 `model_executed_this_route=false`、`training_executed_this_route=false`。末次输入恢复/冻结不能计为新训练完成；旧官方测试已暴露，也不能重新称完全未见确认集。`tools/hcsn/pen_phase_ablation_v1/analyze_results.py` 属于分析准备，不替代实际运行与独立结果。

`native_stem_lifecycle_v2/INDEPENDENT_REVIEW_ZH.md` 记录固定 Linux x86_64 Q24 native session 的 checkpoint、显式 fork、句柄关闭和独立进程恢复。审阅记录区分 managed 调用与旧 driver 对照，修复返回状态校验失败后未关闭的缺陷。这使“研究用持久原生状态”成立；其范围说明明确不包含 production CellStateOwner、权重更新、采用或完整 RSI。

### 4.4 生产 HCSN CellKernel 仍未出现

本分支 `CellKernelV1 for` 的实际实现为 SparseConfig、TemporalTraceConfigV1、TemporalTraceConfigV2、CellMixedKernelV1 和 CellRoleKernelV1 包装；未发现 HCSN 实现。不能把 Python/native session 或可加载的冻结 PenDigits 推断器等同于已接 typed journal 和普通请求的 HCSN kernel。

## 5. recurrent-editing：有价值的研究增量，不改变生产安装结论

固定提交 `be4611f4`。`git diff --quiet adb081b2 be4611f4 -- codex-rs` 返回 0，故本提交的整个 codex-rs 与基线相同。

`research/cell_recurrent_editing/README.md` 与四个子包给出以下研究：

- `mixed_hcsn/`：冻结真实上游单层 HCSN，在常量与切换输入下检验保护空间；记录实际 Torch 调用。只保常量输入会漏掉混合词的反例，改变“有限锚点已足以保护未来状态”的方法判断。
- `protected_edit/`：精确最小范数 readout 更新、不可行/超预算/可行的区分，以及实际存储权重差校验；这是受限线性输出层问题，非一般深层训练完成。
- `affine_perturbation/`：条件不变域和误差传播分析，未假定不存在浮点误差。
- `hia_budget/`：比较有理最小范数平方与预算的受限 u64 原生核；保存 Core、实际 ELF、独立细化和有限执行回执。README 明确 512 baseline 与 512 candidate 调用使用同一个核，优化结果 unchanged；程序无循环、借用参数或模型状态，不覆盖完整矩阵求解与 HCSN 生命周期。

这些结果应纳入分化策略：保护空间满秩或可行更新成本过大时，考虑扩大表示/分化，而不是偷偷缩小保护集合。但它们未把 ordinary provider、七族能力、持续学习或递归改进接到生产链。

## 6. robust-credit：应计入的 opt-in 产品实现与仍缺的默认部署

固定提交 `f564ad39`。虽然重点审查前两分支，此分支有足够源码证据改变“产品接线完全不存在”的结论。

### 6.1 已存在的接口和运行时

`codex-rs/hepta-agentd/src/config.rs` 新增：

- `install_terminal_learning`：从已绑定 shared terminal 安装学习通道并返回宿主句柄。
- `with_learning_runtime`：显式安装学习 owner。
- `with_committed_intelligence_v1` 与 `with_published_committed_intelligence_v1`：将 runner、真实 RunStart 工厂、持久 Cell 与独立 evaluator 连接。
- `require_intelligence_composition`：启动前拒绝只配 runner 或只配 invocation 的不完整组合。

`runtime.rs` 取出 learning runtime，仅在配置存在时启动 required `learning-owner` task。`intelligence_run_binding.rs`、`intelligence_canonical_cell_v3.rs`、MEM/forecast/credit 模块进一步实现按真实 owner 打开的阶段与恢复。不能将这些统统降格成未执行文档或七个 prompt。

### 6.2 已存的受控两轮学习证据

`research/seven_cell_robust_credit/AGENTD.md` 及 `codex-rs/hepta-agentd/tests/support/learning_fit.rs`、`learning_continuation.rs`、`learning_restart.rs` 描述并实现受控两轮：一组先采用后保持，另一组两轮保持；真实 Agentd/App Server/本地请求、表格拟合、选择、下一任务与子进程冷读参与测试。

该文档同时明确响应服务、评分键与动作场景由测试固定，发布文件在临时目录，测试密钥与角色由同一操作者控制；第二轮只覆盖 NoUpdate。它支持“受控运行时链可执行”，不能估计真实任务采用率，不能证明连续两代新模型采用或普通真实用户学习。

`BRIDGE_RUN.md` 保存已发布目标与持久 Cell 组合的包级运行记录，同时仍要求同次普通任务的完整串联。`REG127_ENTRY.md` 对默认 CLI 与显式宿主的区分，与本次直接源码检查一致。

### 6.3 默认部署及能力结论

`config.rs` 第 217 行 `learning_runtime: None`、第 222 行 provider `None`；CLI blob 与基线相同。默认命令行没有安装 shared terminal、独立评价、对应 learning handle 和完整 provider。正常 CLI 仅装 runner 还会因配对检查拒绝启动能力。

`CELL_STATUS.md`/`REG125_RESULT.md` 等保存的任务研究包含正负结果、强基线比较和多代回放，但不能由七族命名推出七种专门能力全部成熟。`REG130_PLAN.md` 是新配对成本实验预注册，明确尚未产生新学习结果；不能把它算成已达成原 16 路/4 秒门限。

### 6.4 集成风险

相对基线有 339 个 codex-rs 路径差异，且缺 main 的 Temporal V2 文件、较新父代 fence/genesis 与 generic update 测试集合。它还有自己的 split/owner 路线。应移植明确 seam，保持当前契约并逐层验证；不能整树替换 main 或用旧分支的 Sparse/Temporal V1 状态覆盖 Q61 新状态。

## 7. 哪些新增证据才会改变总体结论

| 目前结论 | 足以升级的具体证据 |
|---|---|
| 默认 ordinary provider 未安装 | 实际发布入口从已授权配置构造 provider、shared terminal、独立评价和学习 owner；用同一发布二进制的普通请求验证，不能只由测试 fixture 安装 |
| 有受控学习链，真实任务闭环未证 | 原始任务执行→独立结果→信用→候选→冻结评价→采用/保持→下一普通请求使用→进程重启仍使用正确后继；失败候选和全部成本均记录 |
| 研究 HCSN 可持久，生产 kernel 未证 | 具体 HCSN `CellKernelV1`/state schema、typed journal、跨请求 checkpoint、参数/状态迁移、采用与回滚接入真实 owner；数值和恢复边界明确 |
| 七族是可组合职责，联合能力收益未证 | 相同数据、参数、工具与总成本下的职责合并/拆分、机制消融和联合新任务；分别报告记忆、预测、行动、信用与保持 |
| 有参数/程序更新，递归改进未证 | 同一父代与新任务上，后代改进器比冻结改进器更有效地产生并选择后继；控制求解器主效应、搜索预算、外部模型和评价泄漏 |
| HIA 有局部原生结果，完整执行图未证 | 原始完整输入、持续状态、张量/循环/借用边界、更新、采用与恢复的原生路径逐项验证；受限标量核不能替代该证据 |

## 8. 建议主审计的集成顺序

1. 以 main 的 Q61、父代 fence、typed/mixed 和 generic update 为保留基线。
2. 最先审阅移植 `147d79f7` 的泛型 Worker seam、role-bound split 扩展和恢复测试。
3. 独立移植 `0cc431a7` 的 canonical objective 交接与 model-pin 消费；head codec/coordinate solver 单列，避免把提案能力当采用能力。
4. 从 `f564ad39` 选择 opt-in committed factory、learning-owner 与真实结果适配器；对照 main 的接口和数据版本逐层整合，保留默认启用所需的完整配置检查。
5. 在已有 opt-in 链上固定一类真实任务，闭合 ordinary deployment；随后再把研究 HCSN state 接为生产 kernel，而不是等待重新写一套七族框架。
6. `be4611f4` 的受限编辑结果用作候选生成与分化可行性依据，仍经现有独立评价与采用 owner。

本次审计未宣称任何整分支已可直接合并，也未重新验证保存回执对应的全部运行。报告结论依赖上述固定提交；推送后新 head 应重新核对受影响的 seam。
