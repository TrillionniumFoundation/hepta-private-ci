# Hepta 轨迹在线学习：主干架构审计

日期：2026-12-14（America/New_York）。固定源码：`7f467abbd6d64bf4c939010d2f0863499f3fd09c`。以下路径、行号和 caller 结论均指这个提交；本目录的新实现和新实验另记。

下文省略前缀的 `hepta-*/src/...` crate 路径均位于仓库的 `codex-rs/` 下；HIA 候选引用使用第 8 节另行锁定的提交。

## 结论与范围

主干已有真实的定点 Cell 数值运算、共享特征、学习 ledger、模型工件、签名评估、恢复和固定 Circuit 路由。它们是可复用的工程基础。当前没有证据证明“任意外部 agent 的获准可观察轨迹 → 在线训练通用 student → 独立效用评价 → 多用户实际采用 → 去中心化奖励”已成为完整产品闭环，也没有证明 Cell 数量增长会自动形成有效组织或独立 foundation model。

本次遍历完整 Git 文件清单，核对 40 个模块的 source bindings，深查目标数据流源码和 caller，并读取现有研究报告。清单有 **12,578 个 tracked files**，其中 Rust 6,864、Markdown 621、Python 532；`codex-rs` 10,359 项、`qualification` 689、`tools` 489、`docs` 244、`scripts` 190、`.github` 159。40 个模块声明的 source roots 和 technical documents 均存在。部分 root 只有集成声明或门面，路径存在不等于能力完成。

这是全仓目录及模块覆盖、关键路径深入审查，未将 12,578 项逐行审查、全平台测试或完整安全审计冒充完成。历史训练和历史测试没有在本次只读审计中重新执行。`docs/STATUS.md` 与 readiness status 是静态基线/文档索引，明确要求另核 exact-candidate 证据；不能从文档中的 L0/N0/S0 推断最新代码为空，也不能从文档的 `closed` 推断学习与发布完成。

## 1. 全仓模块覆盖

| 模块族 | 核对入口 | 对本目标的作用和边界 |
|---|---|---|
| `platform.types`, `platform.wire` | hepta-types、hepta-wire | 类型、版本、数值与摘要；摘要不证明真实性或语义一致。 |
| `kernel.authority`, `kernel.operations`, `kernel.evidence` | contracts、operations、evidence | 既有授权、耐久意图、证据保存；学习应消费现有 owner。 |
| `runtime.supervisor`, `runtime.fleet`, `runtime.agentd`, `runtime.codex` | supervisor/fleet/agentd/Codex adapter | 进程、generation、请求和恢复；普通入口到学习的 composition 尚缺。 |
| `auth.authbus`, `secrets.heptabao` | AuthBus、Bao adapter、外部依赖声明 | 身份和密钥；多把密钥不等于真正独立参与者。 |
| `inference.control`, `inference.worker` | infer-core/inferd/worker-host | 实际 App Server driver、定点 reference kernels；reference Stem 不是预训练 Transformer。 |
| `objective.compiler`, `utility.ndu`, `intuition.policy`, `intelligence.control` | 对应 crates | 目标、数值评分、候选路由和顺序；不能补出未知 teacher 行为概率。 |
| `neuron.runtime` | Cell、shared encoder、temporal kernels、moments、weight edit | 已有数值核心；不单独提供通用表征学习。 |
| `prompt.registry`, `prompt.optimizer`, `context.compiler` | 对应 crates | 版本化 prompt/context 干预；不等于独立模型训练。 |
| `cognitive.types`, `cognitive.store`, `cognitive.read`, `memory.retrieval`, `memory.federation`, `knowledge.graph`, `compact.engine` | cognitive/memory/graph/compact | replay、来源、撤回、检索；跨网络一致性和统计遗忘另验。 |
| `learning.ledger`, `learning.operator`, `learning.eval`, `learning.artifacts`, `learning.plasticity` | ledger/Bellman/eval/artifacts/plasticity | 冻结、有限训练、评估和工件候选；使用闭环与自组织净收益未齐。 |
| `automation.taskflow` | TaskFlow、NeuralCircuit V1/V2 | 有界图及可恢复执行；图发现是另一学习任务。 |
| `channel.matrix`, `browser.servo`, `ui.control`, `ui.native`, `control.runtime`, `control.engineering` | Matrix、apps、control-plane、engineering-control | 用户入口与研发控制；仅核模块绑定和目标关系，未声称全部产品兼容性验收。 |

完整映射来自 `docs/modules/SOURCE_BINDINGS.json` 和 `docs/modules/MODULES.json`；逐模块清点数据保存在 `AUDIT_INVENTORY.json`。其中 `production_implementation` 是注册字段，不替代实际运行证据。

## 2. 轨迹采集和真实训练

### 2.1 已有 native terminal capture，普通入口尚未组装

`hepta-infer-worker-host/src/native_terminal_learning.rs:122-155` 的 `run_intelligence_with_learning` 先执行现有 durable driver，再捕获对应 terminal。它要求现有 source policy、原 signed Decision 和独立 Observer。`native_terminal_capture_protocol.rs:1-5` 明确物理完成不等于 usefulness 标签；39-62 行绑定 model/provider、thread/turn、request、output digest、token count 与实际状态。

较新的 `native_terminal_durable_learning.rs`、`native_terminal_observer_transport.rs` 增加实际 Unix Observer transport、持久化 intent 和 query/reconcile，不能概括为“全是 mock”。但完整 Git caller 检索显示：

- `SharedTerminalRuntimeBootstrapV1::new`、`with_shared_terminal_runtime` 的构造 caller 仍在 tests/support。`config.rs` 提供 API，`runtime.rs:302` 可启动给定 owner，但没有自行组装依赖。
- `run_intelligence_with_learning`、`run_intelligence_with_durable_learning` 的消费 caller 在 Agentd integration tests；native CLI 参数中没有 learning/Observer/bootstrap 配置。
- 因此已有库层调用与部分耐久联接，普通用户 session 自动进入学习仍未证明。

这些 capture 也不是任意第三方 app 的 demonstrations 管道。目标接口需明确记录获准使用的可观察 prompt、response、tool input/output、用户纠正、状态、时间和来源。未知 teacher logprobs、隐藏推理、候选集合、hidden state 保持未知。监督模仿可使用可见回答；因果/off-policy 估计不能凭 capture 得到未知 propensity。

### 2.2 Owner trainer 的任务范围有限

`hepta-bellman-operator/src/owner_terminal.rs:1-6` 明确是 constant-state terminal-value baseline；113-123 行拒绝 heterogeneous state/objective/action set。它从 authenticated owner events 读目标，检查 terminality、单位和时间，真实拟合 tabular operator。不能将此作为文本 SFT、开放域生成或全模态预训练的实现证据。

`AgentdSharedReplayHostV1` 保留 exact replay source、policy revision 和 dataset receipt，训练/加载/使用都复核。`shared_terminal_bound_training.rs:95-138` 连接来源关系、owner dataset freeze 和实际 fit，是应复用的来源/撤回框架。

`hepta-neuron/src/cell_update.rs` 提供有界 immutable update 接口。全树找到 `CellUpdatePortV1` 的具体 trait implementation 只有 `cell_tests.rs` 的测试 Learner；公共 Cell 更新口尚未接到通用生产 trainer，budget 字段不代表实际训练已执行。

## 3. Cell 和共享表征

`hepta-neuron/src/shared_encoder.rs` 的 `SharedFeatureBatchV1` 使用 `Arc<[i64]>`，Cell 共享 immutable slice，身份查找使用有序索引；上限为 4,096 cells/features。它减少同进程特征复制，不是跨网络零通信。

`cell_head.rs` 是真实 Q24 仿射头：action logits、value、uncertainty 各有输出行，input width 至多 4,096、action 至多 16、参数至多 262,144。它使用 i128 accumulator、明确舍入、范围与版本验证。

`SparseConfig`/`PopulationSparseConfigV2` 实际计算 decay、clip、inhibition、top-k、homeostasis、eligibility。`EXECUTION.md` 明确 eligibility 是局部对角读出机制，不是完整 dense gradient；prediction error 是针对 supplied prediction 的 residual，不是已经训练的世界模型。V2 pure mechanism 不意味着 V1 durable journal 已迁移到 V2。

`model_worker_stem_v4.rs:1-7` 是 research-only 冻结 Q24 CPU 投影。`StemSourceSequenceV4` 同时接受 source bytes 和调用者提供的数值输入，不 tokenize 原始 bytes，也不证明该转换的语义。计数仅含 scalar projection，不含 tokenizer/上游 encoder。

训练统计量必须绑定同一 encoder、checkpoint、preprocessing、tokenizer、normalization、feature basis、target units 和 action dictionary。相同维度不使两个 LLM 的隐藏坐标一致。异构 teacher 可在可观察语义层蒸馏，或使用实际训练并独立验证的 adapter；不能直接合并不相容坐标的矩阵。

## 4. 无 BP 计算的已有实现与增量落点

| 现有代码 | 已有能力 | 本轮适合接入的工作 |
|---|---|---|
| `head_learning_contract.rs` | 64 features、16 actions、65,536 unit-weight rows；Q24 输入/target、Q48 i128 Gram/RHS、bias=1；相同合同合并/显式 action permutation；拒绝重复 ID | 同统计量的 ridge solver、normal residual、量化误差、分片与 pooled 对照。 |
| `examples/head_contract_merge.rs` | native 统计量导出 caller | 实际调用它或后继 native CLI，不能只跑 Python 后声称 native 闭合。 |
| `weight_edit.rs` | <=256 features、<=16 outputs、<=512 constraints；双重正交 row-QR 最小范数 affine edit | 局部 residual Cell 修正、保留行和未见输入评估。 |
| `cell_head.rs` | unchanged Q24 consumer | 原 consumer 读回真实解；不静默 clamp 不合格的解。 |
| `cell_circuit_route.rs` | 同 encoder/generation 的真实 router+child；greedy/abstain | 固定预算下和 best single、pooling、固定/随机图比较。 |

`HeadStatisticsV1` 已实现 exact merge，不是本轮新贡献。它存 unregularized moments，全局 prior/正则化只能加一次；平均局部最优 W 或 inverse covariance 通常不等于 pooled 解。数值对象不认证 teacher truth 或 source permission。

`weight_edit.rs:1-13` 限定 binding 是 caller-supplied identity；只构造候选，不更改 live head。Retention constraints 仅覆盖提供行，跨任务保持、未见输入和长期干扰需另测。对固定表征的二次问题可以不用 BP；这不等于任意神经算子或 pretrained backbone 都可以同质量更快地替代 BP。

## 5. Circuit 与组织形成

`hepta-automation/src/neural_circuit.rs:1-7` 定义编译到 TaskFlow 的有界控制程序。V1 candidate 显式存 nodes/edges、route policy、parameter bundle、resource profile；上限 256 nodes、1,024 edges。

`hepta-intelligence/src/cell_circuit_route.rs:138-143` 要求 router/child 同 encoder、generation 和 shape；186-230 行真实执行 router，233 行起执行选中的 child。它是固定候选集内路由。Cell 的分工信号、边学习、图剪枝和组织净收益并不由数据结构自动提供。

`hepta-agentd/CELL_SPLIT_OWNER.md:5-8` 明确 split owner 未安装到 canonical startup；110-127 行列出实际 CAS、状态迁移、child process、Supervisor fence、CNS cutover 和 composition 尚需实现。源码中 `CellSplitExecutionPortsV1` 实现仅为测试 `MockOwners`。

检验组织形成需固定任务、训练量和总资源，比较 best single、强固定 capability scheduler、扁平 ensemble、随机图和学习图；冻结后删除/打乱必要消息与路由，测性能、延迟、通信变化。真实 split 只有在全搜索、验证和维护成本后仍稳定改善，才支持自组织有效。

## 6. 独立效用存在两条不同消费路径

`ProductEvaluationRunnerV1` 可从 estimator receipts 派生 intervals，冻结 cohort/metric roles，消费 final holdout，验证身份并耐久发布。Canonical `evaluated_shadow.rs` 要求 sealed `ProductQualificationReceiptV1`。

但 `hepta-agentd/src/intelligence_evaluation.rs:126-134` 将 supplied `AgentdSignedEvaluationV1.bundle` 传给 public `decide_with_signed_evidence_v2`。它验证签名和 run binding，不重新计算 estimator，也不要求 sealed ProductRunner receipt。`PRODUCTION_CONTRACT.md` 已记录 migration 未完成。这是信任/证据范围的差别，不能夸大为实际链上奖励漏洞。

次级文档 `EVIDENCE_ADMISSION.md` 仍写 V2/V3 都为 crate-internal、不是 default cross-crate ingress；实际 V2 public 且 Agentd 在用。应对齐已正确区分两条路径的 normative contract，避免把签名断言当作重算效用。

签名不能独自证明主体独立性、cluster independence、训练/评估隔离、跨代多重试验有效性、真实未来窗口或物理采用。无许可节点增长不会自动提供这些条件。

## 7. 必须保留的已有负结果

以下是从当前提交重读的**历史实验结果**，本轮未重新训练。

| 已有报告 | 实际结果 | 含义 |
|---|---|---|
| `qualification/memory-cell-v6/RESULTS.md` | 覆盖 128/192；OOD 误接 13/96；15 个案例均未过 80%/5% 门槛 | 参数记忆运行不等于可靠通用语言寻址。 |
| 同报告参数/精确读者 | 同路由同准确性；参数快照约 1.552 倍、平均读延迟约 1.804 倍 | 参数化本身未给出压缩或速度优势。 |
| 同报告结构搜索 | 两个预算条件正全搜索净收益均 0/5，最后 fixed-4 | 有 split 候选，尚无净收益证明。 |
| 同报告分工迁移 | typed tasks 400/400；学得分工工作量比强固定 scheduler 高 39.3% | 必须保留强固定基线。 |
| 同报告生命周期 | 同机三进程 270/270；未收到 writer 更新时副本仍可读旧值 | 局部恢复不等于跨 WAN 共识/撤回一致性。 |
| `qualification/cell_circuit_route_20261208/SEMANTIC_ROUTER_RESULTS.zh-CN.md` | router fit 7/8；selection 4/8，与 pooling/BP 4/8 持平 | Native 数值路由已接，不证明独立未来泛化。 |
| `qualification/head_learning_contract_20261208/README.md` | synthetic artifact owner、separate issuer、真实 FinalUse fence 下 cold-loaded forward | 合同/加载/数值证据，不是新增学习质量或 useful work 结果。 |

## 8. HIA 范围与下一步

主干固定提交的 source inventory 和 Cargo/Bazel 入口未发现 HIA native 集成。另对远端候选 `integration/hia-native-closure-20261205-2c241863` 的 **`84bd4e794cc0a95d8a3caed2eaee9ad65b16d360`** 做了只读 Git object 检查；以下是该候选自身状态，不能自动转移到 main。

| 核查对象 | 具体发现 | 证据与限制 |
|---|---|---|
| 全树清单 | 10,231 tracked paths，40 个 `.hepta` 源文件，`.hia`/`.h7` 数量为 0 | `git ls-tree -r --name-only 84bd4e...`；所以“无 `.hia`”显然不能判断语言不存在。 |
| 真实源格式 | `hia-asm.v1 hepta.hia.program.v8`，有 typed SSA blocks、buffer、effect 和显式 ABI | `hia/output_text_helpers.hepta:1-43`。这是真实 HIA 源码，不只是文件后缀或 Markdown 设计。 |
| 编译及调用 | pinned compiler `0de5657a80f96b138525ac7ee9ce11712a83a10d`；Python B0 后 native B1/B2/B3，同一 B3 编译为 ELF；Cargo 静态链接 | `hia/build.py:1-5,244-258,277`，`hia/toolchain.json`，`hia/cargo_build.rs:332-341,478-479`。没有 `CARGO_FEATURE_HIA_NATIVE` 就返回；当前限定 Linux x86-64。 |
| Opt-in 生产 caller | 40 build modules，37 opt-in links，三个 retained oracle-only kernels | `hia/README.md:20-26`；`codex-rs/utils/output-truncation/build.rs` 实际链接两个 kernel，`src/lib.rs:14-54` 有 `hia-native` 分支。并非只有测试 caller。 |
| 已记录验证 | 当前报告记录 40 模块 build、组件/ABI/oracle 检查；原 default token stream 保留 | `hia/README.md:34-60`。这些是仓库记录的历史证据，本轮没有重跑，也没有独立读取所有大型 payload。 |
| 未完成范围 | 15 capability groups 均未闭合：13 pending，2 partial opt-in；默认 Rust dispatch active | `hia/README.md:104-117`；`hia/migration.json` 的 capabilities。`hepta_cells_and_adapters` 在 2747 行起明确 pending。 |
| 发布与性能 | whole rewrite、default release、workspace、performance、legacy retirement 均 false | `hia/migration.json:4-5,4424-4427`。当前 full native40 workflow/installed CLI/平台和整链性能尚未被该记录资格化。 |

候选保留原 native39 整体 workflow 在 steps 33、85、86、92、115 的失败和下游跳过；README 没有把局部通过冒充全局通过。失败涉及物理路径、原始/当前 Cargo 依赖域和原 Core 初始化 timeout。不能把这些历史 native39 失败直接断言成 native40 当前必败，也不能用 native40 组件通过把它们抹掉。

40 个锁定模块主要是 patch、parser、string、template、output 和网络策略工具核；当前迁移表没有把 Cell/Neuron 学习内核迁移标为完成。这个分支提供了可用的低层语言/FFI/编译骨架，却没有提供“因为 HIA 所以训练不需要 BP”或 GPU/多机训练更快的证据。

HIA 可承载确定的数值核、消息 ABI、资源界限和可重放更新。是否更快须测已编译核、特征提取、搬运、验证、冷加载和总路径；语言或神经算子名称不能替代学习目标与效用证据。

本轮优先把已有 head statistics 接到 solver 和原 CellHead consumer：在固定语义空间内验证分片训练等于 pooled 目标，记录误差、成本、通信与未见用户收益。最低对照包含 pooled ridge、merged ridge、RLS、充分调参的 minibatch gradient optimizer、best single、pooling 和 sparse router。BP 必须相同数据/目标/regularization/prior，不用任意学习率的失败 SGD 充当速度基线。

结果分别报告 normal residual、按用户/episode 分组 heldout、旧能力保持、实际不同样本数、特征/训练/验证/冷加载时间、参数/统计量/上传字节，以及非 IID 扩展曲线。局部数值闭合不关闭真实外部 trajectory composition、生产效用链、自动图学习、跨 WAN 一致性、无许可奖励经济学或独立 foundation model 的科学与工程义务。

## 9. 主要只读核查命令

```sh
git rev-parse HEAD
git ls-files
git grep -n 'run_intelligence_with_learning\|run_intelligence_with_durable_learning' HEAD -- codex-rs
git grep -n 'SharedTerminalRuntimeBootstrapV1::new\|with_shared_terminal_runtime' HEAD -- codex-rs
git grep -n 'impl.*CellUpdatePortV1\|impl.*CellSplitExecutionPortsV1' HEAD -- codex-rs
git grep -n 'decide_with_signed_evidence_v2\|ProductQualificationReceiptV1' HEAD -- codex-rs
git ls-tree -r --name-only 84bd4e794cc0a95d8a3caed2eaee9ad65b16d360
git show 84bd4e794cc0a95d8a3caed2eaee9ad65b16d360:hia/README.md
git show 84bd4e794cc0a95d8a3caed2eaee9ad65b16d360:hia/toolchain.json
git show 84bd4e794cc0a95d8a3caed2eaee9ad65b16d360:hia/migration.json
```

caller 检索结合具体函数和配置源阅读，不从一个无匹配命令独自推断整个系统不存在。GitHub 读取候选 README 时遇到 API rate limit 后停止该途径，改用已获准且已取得的只读 Git 对象；未更换凭据或绕过访问控制。
