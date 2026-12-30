# 普通 Agentd / CellUpdate 接入缺口：有限适配器的工程边界

## 1. 审阅范围与结论

本次只读审阅的工作树基线为 `dd0d046de9ec30a6dbf89d0e2887c33fd618ef69`，另读已经交付的 `codex-rs/hepta-neuron/src/head_statistics_window.rs`。随后按精确 `62a978739b5d64685309c4c3f2dfed6d117d64a9` 复核了 plasticity bootstrap 的间接装配，见第 3 节。本轮只新增本说明，没有修改 Rust、已有研究证据、协议或实验结果，没有运行训练、Rust 测试或新集成测试。下述“未找到实现/调用”限定于这次读取与搜索的仓内基线，不能外推到未检查的外部 embedding host 或后续整个 main。

**可以独立实现一个有限的、候选级的 `CellUpdatePortV1` 适配器，但不能靠加一个 trait 实现，宣告普通 Agentd 到真实在线训练与使用的全部闭环完成。** 前者的可实现条件是宿主已经能提供并重新验证真实的源数据、语义记录、作用域、模型与授权状态。当前数值组件与发布组件基本齐全，尚缺的关键内容是这些真实 owner 输入的解析与接纳关系，而不是另写一遍 ridge 或 artifact 发布器。

**普通 `AgentdIntelligenceInvocationProviderV1` 的装配点也已经存在；本基线没有找到具体实现与普通产品配置调用。** 它要求从七个 owner 装配当前输入，且生产路径还需要可用的直觉策略 host、同信任的持久账本和签名评估。用手填结构体、测试签名者或非生产 profile 可以证明接口形状，不能证明真实 owner resolver 已成立。[provider][ingress]、[调用边界][state]、[生产策略门][serving]

已有 `PreparedCellHeadPublicationV1`、`LoadedPublishedCellHeadV1` 是实际的发布与冷加载适配器；已有终端 Replay 和 governed plasticity 也包含具体 owner 组合。因此后续实现应接入这些现有组件，不应把它们写成“尚不存在”再重复开发。[发布与加载][publication]、[终端训练][terminal]、[plasticity resolver][plasticity]

### 必须保留的版本差异

| 精确版本 | `propose_cell_update` 的实际形态 | 本说明如何使用 |
| --- | --- | --- |
| `dd0d046de9ec30a6dbf89d0e2887c33fd618ef69` | 第 68 行的 definition/owner 使用默认 `CellDefinitionV1` / `CellStateOwnerV1`，即默认 Sparse 类型 | 本次接入分析与全树搜索的固定基线 |
| `5bea41b8d28afd51d25f4b23acca6108fb9d12d5` | 同样是默认 Sparse 形态 | 主审阅者另行按精确 SHA 读取确认；不是本轮重跑 |
| `62a978739b5d64685309c4c3f2dfed6d117d64a9` | 第 70 行已为 `propose_cell_update<K: CellKernelV1>`，使用 `CellDefinitionV1<K>` / `CellStateOwnerV1<K>`；第 77 行已有 `owner.require_writable(&request.scope)?` | 主审阅者已按精确 SHA 读取确认。合入此版本必须保留泛型与 writable 检查，不能再把 Sparse 专用写成最新 blocker |

三个版本的来源分别为 [dd0 update][update]、[5bea update][update5bea]、[62a update][update62]。对最新版本这里只记录上述已核对的局部差异及第 3 节的 bootstrap 复核，不声称完成了 62a 全树 provider 搜索。

## 2. 已经存在的接点与未找到的具体实现

| 文件与符号 | 实际边界 | 本基线的实现/调用情况 |
| --- | --- | --- |
| `hepta-agentd/src/intelligence_ingress.rs::AgentdIntelligenceInvocationProviderV1::build` | `&AgentdIdentity`、`&RunStartRecordV1` → `AgentdIntelligenceInvocationV1`；host-owned、`Send + Sync` | 全树检索没有找到 concrete impl；不是可由请求字节构造的对象 |
| `hepta-agentd/src/config.rs::with_intelligence_invocation_provider`；`runtime.rs`；`state.rs::start_canonical_intelligence` | 配置 → `OnceLock` → 当前 RunStart 校验 → `provider.build` → invocation 校验 → runner | seam 是真实可调用路径；未找到 setter 的产品调用。默认配置为 `None` |
| `hepta-agentd/src/main.rs` | `--intelligence-authority-*` 可构造并附加 `AgentdIntelligenceProductRunnerV1` | 这组参数没有构造 provider；也没有构造 `new_product` 直觉策略 host，不能单靠它使 canonical 产品路径完整。已有 plasticity 参数另见第 3 节 |
| `hepta-neuron/src/cell_update.rs::CellUpdatePortV1::propose` / `propose_cell_update` | 在 owner snapshot、generation、frontier、mask、预算等检查内获取不可变候选 | 找到的唯一 Rust impl 是 `cell_tests.rs::Learner`；该 fixture 返回构造的候选 digest 和计量字段，未执行 ridge |
| `hepta-neuron/src/cell_head_ridge.rs::propose_cell_head_ridge_v1` | 真实 Q24 action-head、语义声明、统计 → generation + 1 的不可变候选 | 已有数值桥，返回 `DENY_ALL`；不读取/认证语义 owner，也不代替 adoption |
| `hepta-agentd/src/cell_head_publication.rs::PreparedCellHeadPublicationV1` / `LoadedPublishedCellHeadV1` | 实际 payload 绑定、持久发布、CURRENT 冷加载、每次预测重验 | 已有具体实现；搜索到的调用在 publication / trajectory publication 测试中，没有发现把它装到普通 provider 的产品调用 |
| 新 `hepta-neuron/src/head_statistics_window.rs::HeadStatisticsWindowV1` | 同合同、完整 partition 撤入撤出、精确合并、父 digest 和修订链 | 已有；返回候选快照，宿主仍须原子接纳 CURRENT，不是持久 owner 或跨代学习调度器 |

表中文件路径以 `codex-rs/` 为前缀。搜索覆盖 trait 名、setter、方法调用、reexport、实现及相关类型；也检查了 research Rust、其他语言/文档中的同名入口和具体相邻流程，而不只搜索一次 `impl Trait`。[配置][config]、[启动][runtime]、[主程序][main]、[候选桥][ridge]、[窗口源码](../../codex-rs/hepta-neuron/src/head_statistics_window.rs)

有几种已有具体实现容易被“两个 trait 没有 impl”这一结果掩盖：

- `AgentdSharedReplayHostV1::train_bound`、`SharedTerminalRuntimeBootstrapV1`：已有真实窄终端训练组合，使用 Memory 的当前 Replay 许可、持久数据集、原 Generator 对 Decision/source 关系的签名，以及同一个 intuition learning sink 的单 writer。它训练的是既定 terminal/tabular profile，不是通用 `CellHeadRidgeCandidateV1` 适配器。[终端训练][terminal]、[有签名的关系][bound]、[运行期组合][terminalruntime]
- `ConcretePlasticityOwnerEvidenceResolverV1` 与 `PlasticityDynamicOwnerEvidenceResolverV1`：已有 dataset/artifact 及 NDU/SparseJournal 动态证据解析。它们服务 governed plasticity 的特定合同，不能直接当作 action-head 的 action ID、投影、训练许可和参数语义映射。[具体 resolver][plasticity]
- `hcsn_shadow_readout.rs::HcsnShadowReadoutV1`：是带独立 pins 的只读七特征 readout 资格检查；注释引用 `#7149 HcsnStreamingUpdatePortV1` producer。当前基线未找到该 producer 的具体实现；此引用也不是 `CellUpdatePortV1` 的实现。`hepta-cell-population/models.rs` 有真实 affine head 与 identity encoder，但明确不因此增加训练或工具语义。[shadow readout][shadow]、[population 模型][population]

## 3. 最新 bootstrap 的间接装配复核

为排除“只搜 main 的 setter 而漏掉间接安装”的可能，额外读取了精确 62a 的以下五个文件，并逐字节与 dd0 工作树比较：`plasticity_process_bootstrap.rs`、`config.rs`、`runtime.rs`、`plasticity_runtime.rs`、`state.rs`，均相同。执行只读 `git show` 时继续使用环境提供的 CA 配置，没有关闭 TLS 校验。主审阅者另行读取了 62a 的 `main.rs` 与 `intelligence_ingress.rs`；其精确 Git blob 分别为 `60595420f4bf42089b5745830ac611df1c7ec2c2`、`ffbe3b17e4dd1926ba87dfeea7764c9b30ff08e4`。

这条真实链路为：

1. `main.rs` 的 `--plasticity-bootstrap-descriptor` / `--plasticity-bootstrap-descriptor-digest` 调用 `load_plasticity_process_bootstrap_v1`。
2. loader 第 276 行起校验 descriptor、agent/generation、路径与 pin；实际恢复 artifact、ledger、dataset、NDU journal、neuron journal，建立 `PlasticityDynamicOwnerEvidenceResolverV1` 和 `ConcretePlasticityOwnerEvidenceResolverV1`，打开 parameter/topology writer；第 422 行只返回 `PlasticityRuntimeBootstrapV1`。
3. `AgentdConfig::with_plasticity_runtime_bootstrap` 第 455 行起仅设置 `self.plasticity_bootstrap`，没有设置 `intelligence_invocation_provider` 或 `intuition_policy_host`。
4. `compose_plasticity_runtime_v1` 创建现有 bounded channel，并调用 `AgentdState::attach_plasticity_runtime`；后者第 230 行起仅把 `AgentdLearningPlasticityProducerV1` 放进 `plasticity_runtime`。

因此它是已经成立的特定 plasticity owner 装配，**没有间接安装七 owner invocation provider、通用 CellHead learner 或产品 intuition host**。这些 flags 在此次 dd0 工作树也已存在，不应写成 dd0 → 62a 的新增进度。[62a loader][bootstrap62]、[62a config][config62]、[62a runtime][runtime62]、[62a plasticity runtime][plasticityruntime62]、[62a state][state62]

## 4. 普通 provider 的最小真实接通点

接入点应是宿主启动组合，在 `AgentdConfig::with_intelligence_product_runner`、`with_intuition_policy_host` 和 `with_intelligence_invocation_provider` 装配同一实际 owner 集合。`ObjectiveRuntimeHost::submit` 已负责 AuthBus 验证、编译与持久 RunStart；`AgentdState::start_canonical_intelligence` 已在调用 provider 前后复查当前 trust/Fleet/身份，并验证 invocation 与持久 record 的 run、objective、generation、fence 关系。没有必要另开一个接受调用方自报内部模型与 owner evidence 的 RPC。[objective 入口][objective]、[provider 校验][ingress]、[状态调用][state]

有限 provider 本身可只实现“按记录定位 owner、读取有界快照、检查绑定、装配已有输入”这件事。它至少需要下列真实状态：

| 所需输入/状态 | 为什么不能从已有调用参数随意补出 |
| --- | --- |
| 原 objective source envelope、选定 profile 与 admission context 的可读 owner 记录 | `RunStartRecordV1` 保存编译后的 semantic/protocol bytes 及 source/profile/admission digests，并没有保存完整原 envelope/profile 对象；而 `AgentdIntelligenceOwnerInputsV1` 的第一阶段仍要求这些对象并重新编译。应从原 owner 按 pin 找回或使用其已保留记录，不能声称 digest 本身就是原始内容或授权 |
| 七 owner 的当前 generation、implementation/key identity、authority epoch、revocation frontier 和配置 | canonical snapshot 要完整的七 owner binding；runner 的 `FileBackedFreshnessOracleV1` 会检查当前已签名 authority 文件。把同一组常量填入请求与 oracle fixture 不等于实际当前状态 |
| utility contributions/profile/scalarization/policy；neural config、真实 tick 与 previous checkpoint | `AgentdOwnerPortsV1` 会实际执行 utility 和 sparse tick；tick 的 objective 与 NDU predecessor 必须和前阶段结果一致。不能用固定无来源 tick 代替真实活动状态 |
| prompt、intuition、context 请求和同一 legal candidate 顺序 | runner 比较 legal candidate IDs 与 intuition IDs；context 还绑定 run snapshot。CellHead 输出需有已批准的 scorer/action mapping、校准和 OOD 合同，不能把数值行号当 action 身份 |
| 可用的 `AgentdIntuitionPolicyHostV1::new_product`、V2 policy pins 与同一信任的 `IntuitionPolicyLearningSink` | 默认 serving profile 为 Production；缺少 product-ready host 会拒绝。`new_product` 要求策略 verifier 与 ledger trust digest 相同；policy、scoring、assignment、completeness/profile/runtime evidence 和 expected ledger head 都有真实 owner 含义 |
| 选择候选所需的独立签名 evaluation 与 runner evaluation trust | 虽然 `signed_evaluation` 类型是 `Option`，选中候选后 `AgentdOwnerPortsV1::evaluate_candidate` 会取出必需的 `evaluation_session`；runner 在配置了 `with_evaluation_trust` 后才能建立它。`None` 并不是可绕过产品评估的有效 selected 路径 |

这些要求直接来自 [RunStart 数据结构][runstart]、[owner 输入及各阶段][product]、[runner][runner]、[直觉产品 host][intuition] 和 [生产 gate][serving]。它们说明一个数十行转发 wrapper 可能容易写，但没有真实 resolver 就只把缺失状态移到新构造函数。

另外有两个运行边界必须保留：

1. `provider.build` 是同步方法，当前在 runner 的 `spawn_blocking`、worker semaphore 与 timeout 之前被调用。最小实现应局限于有界 owner 快照装配；不能假设在线训练或慢外部 I/O 放在 `build` 内也自动得到 runner 的时间预算保护。需要异步获取的数据，应由宿主已有受控 owner/队列提前形成可验证快照；具体机制尚需真实 owner 接口确定。
2. `ObjectiveRuntimeHost::reconcile` 遇到 canonical 组合时不会把持久 RunStart 直接当成已经恢复的七 owner handoff。它等待已鉴权的 `ObjectiveStart` 重试；provider 的成功构造不能被写成“重启后整个 handoff 已自动恢复”。[恢复分支][objective]

本基线的 `AgentdObjectiveInputOwnerV1` 是可复用的真实 objective publication 观测点，但其中只有编译目标与持久发布关系；它明确不是 token/tool 轨迹、embedding、训练许可或 Replay grant。[objective observation][observation]

## 5. `CellUpdatePortV1` 可以独立闭合的有限模块

建议后续实现把目标限定为：**一个作用域、一个明确的 action-head/语义 owner、一个固定 encoder/合同/原始 prior、一个有界授权数据窗口，生成可取回实际 payload 的候选；由现有独立评估与 artifact owner 决定后续接纳。** 这是可实现的工程切片，不要求先完成七 owner 的全部普通 Agentd 产品编排。

最小适配器需要做以下工作，调用现有数值接口而不重做它们：

1. **解析实际请求绑定。** 从宿主持有的 owner/receipt 读取 `CellDefinitionV1`、scope、base bundle、source frontier、dataset bytes、generation、credit/update policy。确认其描述的是该 `CellHeadV1`，而非仅仅让多个 digest 恰好相等。`CellDefinitionV1` 与 `CellHeadV1` 是不同对象，当前 update wrapper 并不替宿主建立 bundle → head → action rows 的语义映射。
2. **建立并认证一次明确的头语义记录。** 记录精确 source head、encoder、feature schema、normalization、target units、ordered action IDs、prior 和参数 ID 的具体行/偏置映射，再生成 `CellHeadLearningDeclarationV1`。现有 declaration 的 `semantic_owner_record_digest` 只是 pin；代码只检查其非零及数值合同，不能把构造该 digest 说成完成语义认证。
3. **仅从已授权来源生成 observation/statistics。** 使用真实 `SharedFeatureBatchV1` 和真实 native record 或 MCP exchange；用既定 `TrajectoryActionMapV1` / `TrajectoryProjectionV1` 建样本。现有 importer 已完成长度、版本、终态、身份/摘要、重复 sample 等检查，但外部 capture owner 身份、源权限、特征投影真实性仍由 host 负责。MCP importer 当前只接受固定 `2026-07-28` 的 `tools/call` 完整成功响应，行为标签是精确 tool name；native importer 的标签是最终 output 字符串。它们不会把任意长文本回答、整段轨迹或工具返回内容自动变成合适的 action label。[轨迹导入][trajectory]、[MCP 导入][mcp]
4. **修订已认证窗口、求解并保留候选字节。** `HeadStatisticsWindowV1::revise` 生成不可变新窗口；`statistics()` → `propose_cell_head_ridge_v1` → `encode_cell_head_ridge_payload_v1` 已经是完整数值/序列化路径。适配器应在有界候选存储中保留 exact payload 与请求/窗口 pin，因为 `CellUpdateOutcomeV1` 只带 candidate digest，不携带 payload；返回一个无法按 digest 取回的数值不构成真实发布接通。
5. **如实执行预算与参数检查。** `changed_parameters` 必须来自实际允许 action rows/bias 的比较；无数值更新时可返回 `NoUpdate`。必须界定 `executed_steps` 的操作含义、实际测量 elapsed，并对工作内存做可核查的计量/上界约束。当前 wrapper 只检查 learner 报告是否落在请求预算内，不独立测量这些字段，也不强制中断求解器。固定常量或复制 fixture 的 `100 µs`/`4096 bytes` 不能成为测量证据。[update wrapper][update]、[既有 fixture][updatetest]
6. **复查当前性并保持候选权限。** wrapper 的前后 owner snapshot 比较不能替代数据 owner 的撤回/权限复查；窗口 parent 还需宿主 CURRENT 原子接纳。候选继续 `DENY_ALL`，不得在 `propose` 内偷偷改变 live weights、生成选择授权或声称新一轮 useful work。合入 62a 时必须沿用该版泛型及 `require_writable` 约束。

接口尺寸本身有界：head 合同 feature width 1–64、action IDs 1–16；statistics 最多 65,536 个唯一 sample；trajectory batch 最多 4,096 个 sample；新窗口最多 256 个 partition。它们使一个候选 adapter 可被局部验证，但有限尺寸并不证明上述数据和语义已真实取得。[合同与统计][contract]、[轨迹][trajectory]、[窗口](../../codex-rs/hepta-neuron/src/head_statistics_window.rs)

**不要把新窗口解释为跨代持续训练已经闭合。** 合同同时固定 generation 与实际 prior digest。现有 ridge 桥从 source head 提取 prior 并生成 g+1；同一旧合同不能直接作为新 head 的下一代学习合同。窗口只负责同一 objective 下数据 partition 的撤入撤出；先前参数和 encoder 中保留的信息不因移除 moments 自动消失。后续若决定 re-anchor，必须显式改变学习目标、权限和版本，并保留本目录 [moving-prior 推导](CONTINUAL_OBJECTIVE_AND_CIRCUIT_THEORY_ZH.md) 的区别。

## 6. 复用现有发布与冷加载，而非新增替代通道

`PreparedCellHeadPublicationV1::prepare` 会重新编码候选并比较 exact payload/size；`prepare_trajectories` 还核对每个 batch 的 lineage，并重新合并 statistics 与 candidate 的 statistics digest 比较。随后 `publish` 调用真正的 `LearningArtifactOwnerService`。这条服务已有真实 root、trust、writer lease、storage binding、撤回 registry、CURRENT、predecessor/CAS、恢复与 ACK 语义。[发布适配器][publication]、[owner service][artifactowner]

`LoadedPublishedCellHeadV1::load` 接受文件句柄，在独立冷启动时重新读取并验证 CURRENT、manifest、withdrawal eligibility 与 payload。`predict` 每次重新取得 owner current view，核对 trust/storage 和 manifest；失败会关闭缓存直到 reload。这部分不应重写成新的内存 map 发布器。

仍由宿主承担的事项需要准确写在完成标准里：

- `CellHeadPublicationSourceV1` 的两个 digest 不是凭据。发布适配器不负责读取并认证真实 Memory/teacher/source 许可，也不创建独立评估结果。
- `predict` 的源码契约要求调用者先复查外部 source/semantic permissions，并提供可信 host time；内部只刷新 artifact owner 一侧的当前状态。
- 允许读取已发布模型不等于已完成选择、FinalUse 或外部作用授权。现有 loaded adapter 输出 `CellHeadOutputV1`，没有把它自动接入普通 canonical candidate/scorer/dispatch。
- `CellHeadV1::evaluate` 还要求 feature batch 与实际 head generation、encoder 和 cell membership 一致；发布新 head 后，不能无说明沿用旧 generation 的 batch。[head 预测][head]

因此，独立 adapter 的最小真实终点可以是“实际授权数据 → exact 候选字节 → 独立评估后进入既有 owner → 进程重开后在相同语义与当前权限下完成读数预测”。要声称“普通用户请求已经实际受新 head 影响”，还必须提供该预测进入合法 action/candidate 及最终生产记录的同一条相关证据。

## 7. 下一步验收与不能用夹具代替的材料

本轮没有执行以下验收；这是后续实现的有限验收范围，不是新增实验结果。

| 层次 | 有限适配器可验证的内容 | 仍需真实材料/状态 |
| --- | --- | --- |
| 数值候选 adapter | 请求绑定；错误 scope/frontier/参数 mask 的拒绝；真实 payload digest；预算记账；不修改 owner；撤回窗口正确排除已注册 partition | 一个由实际 owner 确认的 head/bundle/参数映射、许可数据和投影记录 |
| 现有 owner 接纳与冷加载 | 相同 candidate 经既有 publish/ACK；丢弃 live candidate 后重开；CURRENT/撤回/过期后拒绝；保留已提交 ACK | 已配置的 writer trust/lease、真实 source use、数据集 receipt 和独立评估结论 |
| 普通 ObjectiveStart provider | 已签名真实目标进入既有 submit；resolver 按 pin 取真实 owner 状态；selected 路径通过 evaluation/intuition；重试/恢复行为正确 | 原 envelope/profile 可读记录、七 owner 快照、实际策略 profile/scorer/calibration/OOD、签名者与当前 ledger head |
| 用户可见行为闭环 | 新 head 的输出确实影响同一合法 candidate/scorer/dispatch，权限变化后拒绝继续使用 | 真实调用轨迹、授权的 capture/Replay 范围和独立任务结果；不能只用两行构造 native/MCP fixture |

已有 `tests/support/trajectory_head_fixture.rs` 和 `tests/cell_head_trajectory_publication.rs` 明确声明 synthetic，已有 `cell_tests.rs::Learner` 明确返回构造字段；它们证明结构和失败边界，不证明多用户来源、真实收益或普通产品 adoption。[轨迹夹具][fixture]、[发布测试][pubtest]、[update fixture][updatetest]

**实施判断：** 先确定一个真实可解析的有限业务域和 owner 数据来源，再实现候选 adapter；这项不必等待完整 foundation-model 研究。若只有现有 fixture 或公开文本语料、而没有上述实际语义/source owner 关系，则本轮可关闭的是工程规格，不能宣称已取得产品训练许可或真实集成闭环。公开文本实验的统计数组不能自行变成用户 action-head 的授权轨迹。

此处没有 Hepta 一般开发需要新增审批的依据。主任务中提到的 frozen integration 是另一仓库 Chain PR #1120 的 V19 边界，本说明不跨仓修改，也不把该边界移植成 Hepta 的禁令。真正需要取得的是既有 owner 的材料、capability 和当前状态；若它们缺失，应如实报告具体缺失项，而非伪造一个看似可运行的 resolver。

## 8. 本轮只读核查身份

执行了源码读取、`rg` 引用/实现检索、`git rev-parse HEAD`、定点 `git show` 与文件 SHA-256 计算；未运行候选求解或任何集成测试。以下身份固定最关键的已读字节，便于把后续实现与本次判断对齐。已有证据、源代码与上游测试计数均未改动。

| 路径（相对仓库） | SHA-256 |
| --- | --- |
| `codex-rs/hepta-agentd/src/intelligence_ingress.rs` | `81ac1f8798c0825c2866a46bc241c1dc5d1c89ba05592e0e8d7ae6ea8074b689` |
| `codex-rs/hepta-agentd/src/intelligence_product.rs` | `1414950ed26915503f4a3bb1bf75f356129cb1ed594ce67d45aeca481a949fae` |
| `codex-rs/hepta-agentd/src/intelligence_product_runner.rs` | `1fc497c743737f4002f26c5cecc39f47297c4497fbb532c71133cc32ddf5ce0e` |
| `codex-rs/hepta-agentd/src/main.rs` | `00f3134561b2f5773c1f114fba897e369db9f2c4f28192086596a37bf93ba319` |
| `codex-rs/hepta-agentd/src/config.rs`（62a 相同） | `1b077f5a1876d1e1fab9874347ac19a6796c829becfe5b316c0801d5e079007a` |
| `codex-rs/hepta-agentd/src/state.rs`（62a 相同） | `1b463e27100668b8a96010f94e479e02b5fe1bdf5d513fb22b1942d54f812109` |
| `codex-rs/hepta-agentd/src/runtime.rs`（62a 相同） | `0035be24f409b2e00081b449419b65611f8523027bddc3f5d3f0795ed1abf462` |
| `codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs`（62a 相同） | `af6719de095d777c5ea83552cb0db612127735fa7102c82f5cb15caba7f9bf60` |
| `codex-rs/hepta-agentd/src/plasticity_runtime.rs`（62a 相同） | `925e2fc780b4dc7ba6b5188076e33ba0aabde1c18471d3098c559ca5d8133df9` |
| `codex-rs/hepta-agentd/src/cell_head_publication.rs` | `0a6b8dbe1e7761bbf8d9eb6e4000a4294bfaab085e609aaffb6c6c1e4f9b3076` |
| `codex-rs/hepta-agentd/src/objective_runtime.rs` | `e4af7c80ead6152025df10e25032d26620f4fec85697ec46f683f952d6fc0780` |
| `codex-rs/hepta-agentd/src/intuition_policy.rs` | `cbe97ed31ecf6a3d9da72f8c0903b9bb4793f3683cae7e6dccfa114cad1c57c7` |
| `codex-rs/hepta-agentd/src/intuition_policy_serving.rs` | `048dcca9a968ad63643306def95ad1fc6ddfe991e149d18dd92388402f7bcf80` |
| `codex-rs/hepta-neuron/src/cell_update.rs` | `046d541e513435ed010194920a25cba8919d1862562361776ce2eacb7dd1349a` |
| `codex-rs/hepta-neuron/src/cell_head_ridge.rs` | `3e5ddaa59b13cff2edae89000fb4283aa45fb73e9d5ac75192c2e41c1c3471c4` |
| `codex-rs/hepta-neuron/src/head_learning_contract.rs` | `0b7c11a983caa718323d180362a4636732554bbde03bf95006f56b77a8a24f11` |
| `codex-rs/hepta-neuron/src/trajectory_head.rs` | `d609f4d4163efe8b8e9986202c1351ea8e0740b00208d9813fa08997d5b296bb` |
| `codex-rs/hepta-neuron/src/head_statistics_window.rs`（本轮已交付新增源，不在 dd0） | `df22e1e0b407b75a4dcda49a08fa9b0ca722a1839f3b39010a757be4d7424a0e` |

[ingress]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/intelligence_ingress.rs
[state]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/state.rs
[serving]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/intuition_policy_serving.rs
[publication]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/cell_head_publication.rs
[terminal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/shared_terminal_cell.rs
[plasticity]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs
[update]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/cell_update.rs
[update5bea]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bea41b8d28afd51d25f4b23acca6108fb9d12d5/codex-rs/hepta-neuron/src/cell_update.rs
[update62]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-neuron/src/cell_update.rs
[config]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/config.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/runtime.rs
[main]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/main.rs
[ridge]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/cell_head_ridge.rs
[bound]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs
[terminalruntime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[shadow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs
[population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs
[objective]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/objective_runtime.rs
[runstart]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-learning-ledger/src/run_start.rs
[product]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/intelligence_product.rs
[runner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/intelligence_product_runner.rs
[intuition]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/intuition_policy.rs
[observation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/src/objective_input.rs
[trajectory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/trajectory_head.rs
[mcp]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/trajectory_head_mcp.rs
[updatetest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/cell_tests.rs
[contract]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/head_learning_contract.rs
[artifactowner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-learning-artifacts/src/owner_service.rs
[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-neuron/src/cell_head.rs
[fixture]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/tests/support/trajectory_head_fixture.rs
[pubtest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd0d046de9ec30a6dbf89d0e2887c33fd618ef69/codex-rs/hepta-agentd/tests/cell_head_trajectory_publication.rs
[bootstrap62]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs
[config62]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-agentd/src/config.rs
[runtime62]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-agentd/src/runtime.rs
[plasticityruntime62]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-agentd/src/plasticity_runtime.rs
[state62]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/62a978739b5d64685309c4c3f2dfed6d117d64a9/codex-rs/hepta-agentd/src/state.rs
