# 普通 Agentd CLI 的真实宿主组装出口

研究日期：2026-12-28（America/New_York）。**状态：未闭合，缺接线代码与实际部署资源绑定。** 固定 main `6f9c1d5adba582098378573a56cee66a112c15ec`，研究快照 `f564ad396e3142fa306b6a40305c6c24b33f539d`。机器记录见 [HOST_COMPOSITION.json](HOST_COMPOSITION.json)，准确配置回执见 [ENTRY_CONFIGURATION_CHECKS.json](ENTRY_CONFIGURATION_CHECKS.json)，修正后的入口方法清单见 [ENTRY_REVIEW.json](ENTRY_REVIEW.json)。

## 目前可以复用什么

正确的已有入口是 `AgentdConfig::with_published_committed_intelligence_v1(runner, open)`。可信宿主按原始 `RunStartRecordV1` 和已认证的 objective publication 打开 `AgentdCommittedRunV1 { request, inputs, cell, evaluation }`。它会保持 objective 的 envelope/profile/context，检查 agent/run/principal、当前 owner 与候选选择后的评价绑定。Cell 阶段已有 typed population、混合核、journal/witness、模型读回及评分接口；学习阶段已有共享 terminal、durable reservation/readback 和后续使用确认。无需新建一套平行 agent 框架。

但这不是一处调用就能完成的 CLI 补丁。当前 main 解析 authority flags 后只安装 runner；没有安装真实 invocation factory、product intuition host 或 shared terminal。研究版 runner 的 `new` 仍将 `evaluation_trust` 留为 `None`，需独立激活的 learning trust 经 `with_evaluation_trust` 注入。`--evidence-trust-file` 是另一配置字段；现有 authority 三个 flags 也不签发学习、评价或 Replay 权限。

研究版在 `runtime::run` 开始时检查 runner/provider 是否成组配置。只传 runner 三参数会得到 `agentd.intelligence.startup.invocation_provider_required`。不传三参数，只能说明这项配对检查没有失败，不能推论具备 intelligence/learning 闭环。optional objective observer 未安装也不能被说成所有 objective 都无法编译；这是不同的入口层次。

## 已执行的纯配置验证

直接复用固定研究快照的 `reg127_entry.py`，没有修改其源码或 pins：

| 检查对象 | 精确文件数 | 刻意破坏配置被识别 | Exit | 验证范围 |
| --- | ---: | ---: | ---: | --- |
| 冻结 main 的当前同字节文件 | 6 | 6/6 | 0 | 原构造顺序、空槽、setter 写入和 owner 启动位置 |
| 固定研究快照 | 9 | 10/10 | 0 | 增加 runner/provider 成组检查、learning owner、panel endpoints |

完整 stdout/stderr、checker 和每个输入的 Git blob/SHA-256、命令模板均在回执中。所有 mutation 都只在内存里发生，没有启动服务、创建 owner、取得签名权限或运行 Rust。这个检查证明当前入口有哪些未组装项，不是 runtime 成功回执，也不是一般 Rust 控制流分析。

`ENTRY_REVIEW.json` 原来的 `with_shared_terminal_runtime_v1` 查询已改为实际存在的 `with_shared_terminal_runtime`。其余方法也逐版本核对：main 未定义的 `with_published_committed_intelligence_v1`、`with_learning_runtime`、`install_terminal_learning` 不再被计作 main 的零调用证据；它们只计入定义实际存在的研究版本。

## 缺资源与缺代码分别是什么

本表记录当前审阅入口尚未绑定的材料，不声称所有外部部署都没有它们。七个 canonical intelligence module owners 与七个 cell family 是不同划分。

| 资源层 | Issuer / owner 角色 | 可复用 API | 真实材料 | 还需代码 |
| --- | --- | --- | --- | --- |
| identity | Fleet supervisor / Agentd identity owner | `AgentdConfig::from_process_environment / load` | 真实 FleetRegistry 中 Starting 的 agent/generation、匹配 workspace/home/run root 与唯一 writer lock。 | 该身份加载器无需重造。 |
| current-owner-authority | 部署 authority 的已指定签发方；各 canonical owner | `AgentdIntelligenceProductRunnerV1::new; FileBackedFreshnessOracleV1::read` | 独立提供的 authority 文件、可信 signer/verifying key；每个 owner 的当前 generation、implementation/key digest、key epoch、authority epoch 和 revocation frontier。 | 新组装入口须将 runner 与真实 invocation factory 一次性成组安装。 |
| learning-evaluation-trust | 已配置 learning trust root 与授权的 generator/evaluator/observer principals | `activate_learning_trust; AgentdIntelligenceProductRunnerV1::with_evaluation_trust` | 当前 root 与其签发的 SignedLearningTrustDistributionV1；正确 scope、有效期、代次和角色；实际独立 evaluator 的签名材料。 | 没有默认部署加载器将该 trust/端点注入 runner。with_evidence_trust_file 写的是另一配置字段，不能直接替代。 |
| run-factory | 可信宿主组装方与七个 canonical intelligence module owners | `AgentdConfig::with_published_committed_intelligence_v1; AgentdCommittedRunV1` | 已认证 publication 的 envelope/profile/context 原样保持，以及真实 utility、neural、prompt、intuition、context、evaluation 当前输入。 | 需要部署专用 open(identity, record, objective) 适配器；不能从 wire 输入或 fixture 拼出 owner 材料。这里的七个 module owners 不等于七个 cell family。 |
| cell-and-scorer | Cell journal/witness owner、模型/inference owner、已资格化 scorer | `AgentdCellPopulationStageV1::from_bound_population / from_witnessed_sources; AgentdCellScoringPortV1` | 同一原 run 的真实 journal、独立 witness、encoder/model/bundle、control/readback port、clock、source frontiers 和对实际提交 features 的合格评分材料。 | 把现有 typed constructors 连接到部署模型、存储和评分 owner；不新建平行 Cell 框架。 |
| selected-evaluator | 与候选生成区分的独立评价 owner | `AgentdSelectedEvaluationPortV1::material_for_use` | 独立评价 bundle、metric roles、signed evidence 与对本次 run/objective/snapshot/context/candidate-set/selected-candidate 的 use attestation。 | 实现访问既有独立评价 owner 的端口适配；不能重签另一个候选的旧结果，也不能每次在线使用重刷最终留出集。 |
| policy-ledger | 唯一 learning ledger writer、独立 witness owner、产品策略 owner | `LedgerWriter::from_durable / from_segmented; IntuitionPolicyLearningSink::new; AgentdIntuitionPolicyHostV1::new_product` | 已授权 ledger 与独立 durable witness、目录句柄、激活 trust、当前完整策略 pins。共享 terminal 必须使用同一个 Arc sink。 | 部署加载与生命周期接线；不能用历史 new 构造器代替 new_product，也不能另开第二份 writer 绕过同一 owner。 |
| replay-source | Memory/source publisher 与当前 Replay policy/grant owner | `AgentdSharedReplayHostV1::new; CognitiveStore::read_shared_experience` | 真实 CognitiveStore、匹配 agent/workspace 的 consumer identity、Replay parameter scope、当前 source policy/grant 与撤回状态。 | 从现有 Memory owner 获取和绑定资源；FederationConsumerAccess::new 只构造身份，并不签发访问许可。 |
| artifact-publication | artifact writer-lease issuer、current-head owner、withdrawal owner | `LearningArtifactOwnerService::open; LearningArtifactOwnerServiceConfigV1` | 真实 root/storage binding、ArtifactOwnerTrustV1、SignedArtifactWriterLeaseV1、当前 head 要求与匹配 scope 的 DatasetWithdrawalRegistry。 | 部署配置读取与 owner lifetime 组装；不得创建自签租约来填空。 |
| learning-stages-and-next-use | experience/dataset/training/evaluation/proposal/selection 六个指定 owner，加下一次使用的原 effect/witness owner | `SharedTerminalRuntimeBootstrapV1::new; AgentdPanelLearningHostV1::install; AgentdLearningOwnerV1::initialize / recover` | 冻结 request/owners/scope、每操作 payload 与独立 witness、真实 terminal capture、各阶段真实回执及 C next-use 的见证确认。 | 可信宿主保留 driver/inboxes 并连接具体 owner；触发真实 capture 后 bind/drive，读取不确定状态并确认下一次使用。拆成六个 channel 不产生独立 principals。 |

特别要保留三个边界：`FederationConsumerAccess::new` 只描述 consumer 身份，不能替代 source owner 的当前 Replay 许可；六个 channel 不自动产生六个独立评价主体；同一 learning sink 要使用同一个 `Arc`，不能用另一份等值 writer 绕过 sole-owner 检查。缺实际材料时不能由本审计自行签发 trust、evaluator evidence 或 writer lease 使流程看似完整。

## 最小正确接线顺序

1. 在已具备 committed factory、typed Cell 与 learning runtime 的共同候选树中工作；旧 main 不含这些全部 API，不能只给 main.rs 加一个方法名就声称闭环。
2. 由现有 FleetRegistry 和部署材料取得真实 identity；消费当前 authority 与 root 签发的学习 trust，建立 runner 并调用 with_evaluation_trust。保留全部新鲜性与 scope 检查。
3. 打开授权 ledger 和独立 witness；构造唯一 IntuitionPolicyLearningSink，再以同一 trust 和完整产品 pins 调用 AgentdIntuitionPolicyHostV1::new_product。
4. 获取真实 Memory Replay owner 和 artifact writer service，调用 SharedTerminalRuntimeBootstrapV1::new；先 with_intuition_policy_host，再 with_shared_terminal_runtime。
5. 调用 with_published_committed_intelligence_v1 一次性安装 runner 与真实工厂。它内部已安装 runner；不能先执行当前 CLI 的 with_intelligence_product_runner 再重复安装。工厂只打开并绑定原 RunStart 的资源，不先执行 Cell 或评价候选。
6. 对同一个 shared terminal 调用 AgentdPanelLearningHostV1::install；在可信宿主保留返回的 host/inboxes，分别连接实际阶段 owners，而非丢弃接收端或共用人为答案。
7. 启动现有 Agentd runtime，取得真实 terminal capture 后绑定冻结 learning operation；按 reservation/readback 推进，独立 B 评价与采用/保持之后，取得真实 C 下一次使用及冷恢复回执。
8. 所有真实材料与适配器齐备后，在隔离候选 checkout 验证实际链和原资源门；配置检查通过本身不满足该验收。

这条路径应先在已有完整类型和实现的共同候选树完成，再按真实依赖移入主线。新 flags 或 JSON 不能替代真实 owner 端口；在材料尚未绑定时，本次没有修改 `main.rs`、安装假 provider、放宽准入或更改 canonical policy。

## 固定源码身份

所有下列完整源码均已核对 Git blob 和 SHA-256。研究快照中的 API 不自动算作冻结 main 的能力。生产 ledger/trust/artifact/Memory 的四个基础文件在本次直接检查的是所注明的 main ref。

| 源路径 | Ref 前缀 | Git blob | SHA-256 |
| --- | --- | --- | --- |
| `codex-rs/hepta-agentd/src/main.rs` | `f564ad396e31` | `60595420f4bf42089b5745830ac611df1c7ec2c2` | `00f3134561b2f5773c1f114fba897e369db9f2c4f28192086596a37bf93ba319` |
| `codex-rs/hepta-agentd/src/config.rs` | `f564ad396e31` | `71e33543e2a4d074510db2e1dd39afac8b938759` | `97e232c7acf36316dbcc7709a0bd77dc0705dae3011bb4a0ed5cd7a3db415c20` |
| `codex-rs/hepta-agentd/src/runtime.rs` | `f564ad396e31` | `a3454178b8068e21570407a17878400a785658bd` | `ad7a0bb0c9d4858573ecdc9d6cb6f00cd3471059196f2adb8daf9e9bff1df1f8` |
| `codex-rs/hepta-agentd/src/objective_runtime.rs` | `f564ad396e31` | `7240826041dafbd846ef415ad09285c73dba23e4` | `5298d60331482bf81c34c45f2bfa2b8f70f4ee7835f7855da9718f274a56d8e9` |
| `codex-rs/hepta-agentd/src/intelligence_ingress.rs` | `f564ad396e31` | `4017860f8a758d2ba9b7e5494fa19649b07462ac` | `9d683a672de8666fe0cb3f7f5b63f771a65c28298696a2433908105e528a035a` |
| `codex-rs/hepta-agentd/src/intelligence_run_binding.rs` | `f564ad396e31` | `fb402a26eca7557f9efed26dee620759c116c761` | `e3b0e7e1697c4cf4c4f897874fbf4fcaa19bbdd4cad013c3280b7f61ecb6f562` |
| `codex-rs/hepta-agentd/src/intelligence_product.rs` | `f564ad396e31` | `92487aede4e9515d6a7b71653d26f73d29ad3662` | `654477bcf97d0732e2726a30d1bed3ab215e052859bdc8cad192b75954c9ae07` |
| `codex-rs/hepta-agentd/src/intelligence_product_runner.rs` | `f564ad396e31` | `4102694b7d670b5a64788246f72a8dd15a790e66` | `654a4c21f07b0143bfed067e2f6bc13aaa468555f09db53600ce72c787a0fdda` |
| `codex-rs/hepta-agentd/src/intelligence_cell.rs` | `f564ad396e31` | `61e140c2d8c702b800f950d402314f66afe68605` | `e9064a901f11d65dde0433420dca06295da3dc56577388a9faafad86ef56f91c` |
| `codex-rs/hepta-agentd/src/intelligence_evaluation.rs` | `f564ad396e31` | `188ddc26b11d264a2116eb390ca8a4106d44e238` | `6050ea93f504d5701b7de39399a89cb5f570c08cb919ebf548a166dd58ccbc50` |
| `codex-rs/hepta-agentd/src/intuition_policy.rs` | `f564ad396e31` | `5c3e8fc6c241f778259c66bb55a35a58c42cd53e` | `98a56bb8da14253c3f1e98ba04b5ae24d6bad38951c339f9b14cf5f0f09cef83` |
| `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` | `f564ad396e31` | `baeb9d2795574d877f2dba46e92b34b9e7d40200` | `e502193990426d294b63c376e286800a62a751ed81229a5895a5d1415b3df2ad` |
| `codex-rs/hepta-agentd/src/shared_terminal_cell.rs` | `f564ad396e31` | `ac1a486e8bbbada5261bf59d6b0fb9fa2a763013` | `86b83fa9862396a1ac4109118595039898ad96ab004e3f97de13cf600ae14c07` |
| `codex-rs/hepta-agentd/src/learning_panel_host.rs` | `f564ad396e31` | `dd5fcf16fffb4163e84480a1acf22ad7d7a4c0bd` | `33ec5638d85bca1b99c91b2ee5b1227ce46893912853197d1474b8fdaf28fece` |
| `codex-rs/hepta-agentd/src/learning_owner.rs` | `f564ad396e31` | `5ca9df334e59a36ef7ccdcf7e9c60380b5df1fdb` | `0f7f7510a179cfd8c6b4083f5aceefd598a020f8dea377d0914df4b863775e09` |
| `codex-rs/hepta-agentd/src/learning_runtime.rs` | `f564ad396e31` | `b1397d01c43b4984f7ea98646747b54aef8e4eb2` | `bfe497e9bd12446fd317cdd59592d8e60164e3c8ef0735fafd46d2e764616f14` |
| `codex-rs/hepta-agentd/src/learning_terminal.rs` | `f564ad396e31` | `251d7a4e73cb11187befca817fb93ff586bcc222` | `a904600893de5fbe7435a9b755d45335cf5a047e81aa7355b27817659b2acbba` |
| `codex-rs/hepta-learning-ledger/src/trust_distribution.rs` | `6f9c1d5adba5` | `4a077f8f9601b0ca1dc5973c044da2201b8c6686` | `d2bb2d34091aabe350a71785d8d32cf40fa669cfdc3cf1e25a5152ae566fd03b` |
| `codex-rs/hepta-learning-ledger/src/production.rs` | `6f9c1d5adba5` | `9b45e099134fb06df367fd13eac87f06f26f4980` | `dbeed43a3393711f4ffe757e5127f9937be6820153fbd8008f95a0ee08f46db6` |
| `codex-rs/hepta-learning-artifacts/src/owner_service.rs` | `6f9c1d5adba5` | `09a2c265cc427e41f7957ed1fe193b65c3de6842` | `c6d624bbd9de3de9ddc2c43fb2c05fd73092b8459d1fe1bb5fe8f23421cbf428` |
| `codex-rs/hepta-memory/src/cognitive_federation.rs` | `6f9c1d5adba5` | `d0206ac0170cb3a17fd769f5e734983d596c5788` | `fb272150996effa2f7374a0f90f814fd445859fae368c3735c55e62068440b5f` |
