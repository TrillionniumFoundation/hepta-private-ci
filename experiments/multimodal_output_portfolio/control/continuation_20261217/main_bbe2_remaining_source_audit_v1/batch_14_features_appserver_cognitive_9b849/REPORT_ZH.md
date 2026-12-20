# Batch14：默认功能、AppServer、HNMF 与认知检索链的全文语义审阅

## 交付状态与结论

本批已逐行读完原计划的 49 件源码：948,297 字节、25,835 行。103 个完整读段覆盖每件文件的全部行；两次截断显示（b14r010、b14r075）保留原失败记录，给予零阅读信用，随后分别补读。固定源提交为 9b849ab60cb26677831b3fcac409317093e9585e，固定根树为 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。本批继承并核对 Batch13 的 644 个相同 blob 路径，产生 693 路径的子代理累计覆盖候选；ROOT 完成交付全文复核前，这不是根审计已接纳的新增统计。[I1][I2]

这次审阅确认了一个具体接线缺口：hepta-cognitive-store 的 production.rs 明确设计为产品权威持久化 façade，已有持久化重开测试，但没有进入 Cargo 指定的默认 lib.rs 模块树，也没有公开导出。补上模块后，还必须补其直接依赖和测试依赖。本包给出四个文件的最小静态提案，保留全部原固定源码，未应用、未编译、未运行测试。[S28][S30][S49][P1]

同时，项目已有可执行语义的多通道检索、Q32 神经记忆传播和小型 f64 快速记忆更新；它们的实现边界必须保持准确。输入协议支持模态、HNMF 保存特征摘要、某个测试调用真实数值 Reader，都不能单独证明原始多模态编码器、全局 NDU 训练和产品默认启动链已经接通。本批没有运行模型、实验、H、云端任务或 Git ref 操作。[S05–S23][S32–S45]

## 一、明确的接线缺口与最小修复

### 1. 意图证据与缺失证据分别成立

| 证据 | 精确位置 | 能支持的判断 |
|---|---|---|
| production.rs 文首和结构体注释 | S30，第 1–6、23–27 行 | 这是明确要求产品调用者使用的语义 owner façade，不只是任意命名的样例文件。 |
| open / open_with_recovery / open_writer | S30，第 87–143 行 | 真实委托现有 SQLite 后端；恢复要求和外部授权 writer 仍由原实现处理。 |
| backend_for_test 与子测试模块 | S30，第 150–160 行 | 原始后端仅通过 cfg(test) 的 crate 内测试入口暴露，生产路径不新增 raw backend 获取器。 |
| 现有持久化重开测试 | S49，第 22–61 行 | 写入一个来源，关闭、重开 façade，比较数据库路径和 recovery anchor。测试表达了预期集成行为；本批没有执行它。 |
| Cargo library root | P1 Cargo.toml，第 8–11 行 | 实际库入口是 src/lib.rs，不能因为目录存在 production.rs 就算它参与库构建。 |
| 全文 lib.rs 模块声明与导出 | S28，第 8–9、22–80 行及全文 | 根模块只声明 durable、v2，没有 production；公共名称也没有两个 façade 类型。 |
| durable.rs、v2.rs 的全文 | S29、S31 | 二者没有间接装入 production.rs；v2 只装入自己的测试模块。 |
| Cargo 直接和测试依赖 | P1 Cargo.toml，第 16–19 行；S30 第 21 行；S49 第 3–9、22 行 | 缺少 hepta-paths 直接依赖，以及 contracts、tempfile、tokio 的测试依赖。只加 mod 会暴露新的编译错误。 |

因此，确认的缺陷范围是“默认库入口没有接入已声明意图的 façade 和其测试”。不能扩大为“整个 SQLite 后端都不可用”：durable.rs 已公开现有 hepta-memory 的 durable 类型和 writer 接口；本批审阅的 extension 也消费既有 runtime / opaque mutation 入口。façade 接线修复不等于迁移所有调用者，更不自动开启默认功能、授予 writer 或启动模型。[S09][S10][S28–S31]

### 2. 提案具体内容

production_facade_proposal/PROPOSED.patch 只涉及四个文件：

1. lib.rs 增加普通 mod production，公开 ProductionCognitiveStore 和 ProductionCognitiveStoreError。
2. 包 Cargo.toml 增加现有 workspace 的 hepta-paths 直接依赖；增加既有测试使用的 contracts、tempfile、tokio dev-dependencies。tokio 测试特征沿用相邻 hepta-memory 包现有 macros / rt-multi-thread 组合。
3. Cargo.lock 只修改 codex-hepta-cognitive-store 的依赖名数组，添加已存在且唯一的四个 package 名；不引入版本或外部新包。
4. production_tests.rs 将类型导入从父模块改为 crate 根导出，使原有真实重开测试同时覆盖公共导出接线。

原 production.rs、durable.rs、功能开关、数据库 schema、访问控制、恢复失败语义和全部 NDU 科学源保持原字节。四个完整 proposed postimage 与精确 pre/post SHA256、Git blob 和 patch 都在提案目录，便于 ROOT 复核。兼容性前提与两条窄验证命令写在 PROPOSAL_REVIEW_ZH.md；它们尚未运行。[P2]

## 二、默认 AppServer 的实际边界

Features::default 是空集合；with_defaults 和 from_sources 才按注册表及配置来源构造有效集合。覆盖顺序是基础配置、profile、override；normalize 只有 CodeModeOnly 到 CodeMode 的依赖处理。本固定源码中 ImageGeneration 是 Stable/default true；HeptaGovernance、HeptaTurnRecovery、HeptaMemory、HeptaMemoryReadOnly、HeptaCognitiveWrite 均为 UnderDevelopment/default false。MemoryTool、RealtimeConversation、RuntimeMetrics 也默认关闭。这是源代码默认值，不是对用户当前部署有效配置的观察。[S01，第 443–455、608–640、1330–1335、1444–1473 行]

MessageProcessor 传递并验证外部 hepta bindings，构造线程扩展依赖；HeptaEvidenceProcessor 受 Governance 开关控制。TurnProcessor 接受 typed input，转入 Core 的 start-or-steer；只在真正启动的新 turn 且符合条件时触发通用 memory startup。实时音频入口受 RealtimeConversation 控制，所做的是转发 frame，不是执行本项目的多模态特征编码器。Turn recovery 也有自己的显式开关及中断尾部、idle epoch 等条件。[S05，第 290–383、479–484、552 行；S06，第 462–615、1122、1224–1248、1607 行起]

typed config、tool schema 和接口存在不能替代实际注册、host binding 和 consumer 调用证明。Guardian 的自定义反序列化确实检查数值范围；其它字段上的 schema 范围注解，在本文件中不能单独当作运行时范围验证证据。这里没有为未追到的下游行为推定漏洞。[S02]

image generation 集成测试使用 mock SSE/HTTP 和固定小 PNG，覆盖保存、透明度、持久化恢复、429、编辑输入等接线。它们是明确的测试源，不能用于断言真实远端可用性、生成质量、性能优势或本批已测试通过。[S08]

## 三、从 HNMF 到模型输入的 producer / consumer 映射

| 层 | 本批确认的实际行为 | 尚不能据此声称的能力 |
|---|---|---|
| 输入到 turn | typed 文本、媒体与实时消息的路由；Core start/steer/recovery 接线 | raw 多模态到共同潜在状态的学习编码器 |
| HNMF 事件/资产 | 九类模态标签、span 单位/范围、预处理与特征摘要、来源和事件一致性校验 | 读取资产、生成 embedding、测得校准置信度或计算 NDU |
| 认知捕获/写入 | 文本抽取、字节精确 witness、来源/owner/scope 与显式 directive/CAS 写入 | 从任意图声视频自动抽事实、神经参数训练 |
| KG 提取 | 检查调用者给出的有界实体/关系 JSON | 从 prose 自动推理事实；原文明确不做这件事 |
| 检索 generator | owner-bound receipt、精确 generation、通道与完整性合并 | 名为 EncoderVector 就代表本模块调用了编码器 |
| generation-bound recall | Q32 加权合并、分数/OOD/覆盖门、同命题反向证据弃答、稳定 top-k | 全局 NDU portfolio optimization 或自动 OOD 校准 |
| engram | 给定冻结图上的两跳传播、最多四步同步 Q32 settling、稀疏竞争 | 收敛定理、学习出的突触、全模态大模型 |
| fast memory | 小矩阵 f64 normalized-delta 更新，checkpoint 与当前 snapshot 绑定 | 端到端基础模型微调或 NDU 目标训练 |
| prompt attachment | 挑选、预算、逐次使用前来源重验、文本 JSON 注入 | 编码器到解码器的统一 train/infer pipeline |
| assignment evidence | 候选/合法集/选择集/完整性/确定性 propensity 证据 | 自动完成因果识别、反事实覆盖或学习优化 |

HNMF 的区间单位包括 Byte、Pixel、Sample、Frame、AST、GUI、Event、JSON、Sensor 等；AssetManifest 能核对调用者提供的尺寸、采样率、时间基和 source span。MemoryEvent 的特征、objective、NDU digest 是绑定字段，不是由该 validator 计算的科学值。事件结构校验也不替代 owner 的 manifest admission。[S16]

cognitive/mod.rs 只对文本建立当前输入的完整字节 witness；非文本或 text_elements 会失去该写入 witness。记忆注入在每次物理模型发送前重验 exact source/content/hash/预算，失败会移除可选 attachment。Remember、Correct、Forget 的 Verified 含义是显式用户 directive 来源证明；它不自动意味着记忆在外部世界为真。KG extractor 明确声明不从 prose 推断事实。[S09][S10][S11]

federation 支持真实的并行 owner retrieval、显式 partial/failure coverage 和使用前再核。Combined 模式选首个 local 与首个 federated 各一条，在预算不足时回退 local，是固定规则；不是一个求解全局 NDU 的组合控制器。digest table 是损失为零的字符串去重，不是 embedding 压缩。[S12][S13]

## 四、已经存在的数值内核应获得准确的实现信用

### 1. Q32 engram 是真实有限递归，不是训练证据

engram.rs 自身明确是纯确定性内核，不拥有 store、encoder、clock、model 调用或 effect authority。它验证冻结节点/边和 generation，构造邻接索引，最多两跳展开；每一步以原 activation 同步计算 direct drive、leak、threshold 和带符号边贡献，再截断并执行每人口及全局稀疏竞争。上限是 4,096 节点、32,768 突触、四步 settling、448 活跃节点和 64 activation paths。[S36，第 1–5、37–43、747–983、1207–1300 行]

七个 population 名称确实进入动力学分组，但名称本身不证明已有七组训练出来的多模态参数。coverage 是 active support 占当前 admitted candidate 的比例；confidence 是对输入节点 confidence 的 activation 加权平均。资源字段统计符合条件的 edge-step 工作，不能替代主机 RSS、能耗或模型质量测量。有限四步也没有自动给出稳态或全局最优性。[S36，第 813–827、946–979、1335–1378 行]

### 2. FastMemory 有实际数值更新

fast_memory.rs 允许 key/value 宽度各 1..64，独立保存 f64 矩阵，执行规范化 delta 更新并将权重截到 ±8。predict / update 绑定当前 owner snapshot；update 还要求 exact expected state 和非零 support digest。代码明示外部 host 必须重验训练与 replay 资格，摘要不是认证。restore 必须给独立 owner anchor；reset 在允许的单调 generation 变化时创建零状态。[S37，第 26–44、120–365 行]

rerank 仅重新排列原 recall 已选中的结果，保持原门控及 receipt；不新添事实或放宽候选资格。这里应记为“实现了 opt-in 小型在线关联更新”，不能将其简化为完全没有学习，也不能扩大为已完成全模态 NDU 训练。文件还明确排除了 Titans reproduction 的声称。[S37，第 1–7、367–445 行]

### 3. Q24 与 continuation parity 的测试范围

Sequence Reader 集成测试真的调用 evaluate_sequence_heads_v3，使用固定 2×2 Text 特征和固定 Q24 head，检查两种顺序的不同输出、最终使用 gate、journal 恢复和 reconcile-only replay。其 encoder digest 是 fixture 身份；测试文首明确没有 Encoder、部署 issuer、Cell/Circuit lease 或普通 Agentd startup。memory 数是已知 payload 和 scratch 的大小，不是过程 RSS。[S40]

另两类测试核验 request/runtime/output identity、terminal 状态、512 维限制和 journal 的持久化/失败/重开。它们的数值与 telemetry 是 fixture。本批仅审阅，没有运行。[S41][S42]

v6 native continuation.rs 只计算标准化线性四头与固定零 STOP；Python 对比器消费调用者给定的 Torch 参考值，本身不运行 Torch。原生 CTMC benchmark 比较同一 Q/prior 下的传播与缓存矩阵指数，分开 import/setup/child costs，并明确不建立端到端经济优势。这些都是有限数值组件的适当边界。[S43–S45]

## 五、因果、置信度和 wire 证据的边界

decision.rs 将 enumerated、policy-legal 和 selected candidates 分开记录，重建普通 deterministic recall，或检查 engram 的 selection/disposition；还保留 generator Exhausted 与 LimitReached 的区别。这对真实研究有用。但 assignment_propensity=1 是“给定输入和确定性策略”这一动作的概率；下游 learned reranker 必须有自己的 propensity。causal_eligible() 只测试 source completeness，未检查反事实动作 overlap、随机化、outcome 或识别假设；调用者不能用该布尔值单独替代因果有效性论证。本批没有声称已发现某个具体下游错误使用。[S35，第 38–70、132–135、159–357 行]

wire.rs 对合同进行有界、canonical UTF-8 / integer JSON 与 decode/re-encode 校验。MemoryReadout 保留 ModelPrediction 与 SourceEvidence 的不同语义，来源重验并不把模型预测升级为事实。typed inventory 的 envelope 也不会重演全部缺失语义输入的运算。所有这些是协议与功能正确性的工作，不涉及密码强度或密码分析。[S17–S23][S38]

## 六、本批对原研究目标的直接影响

基于 encoder 初态、NDU 递归和输出 portfolio 控制的研究，可以复用这里的四类组件：明确来源/模态/单位的输入合同，generation-bound 候选与来源重验，有限数值记忆/Reader 内核，以及真实资源与选择证据的落盘边界。但必须另有实际数据生产者和训练闭环，将“摘要/标签/外部参数”替换为经过测量并可回放的计算过程。

本批尚未闭合的主要链条是：原始图声视频到共同状态的实际 encoder 与充分状态说明；NDU utility 与质量/成本的真实估计及 gradient 联接；动态 output action 与实际 decoder/worker 的一致调用；部署时 feature/bindings、writer 和模型版本选择；独立任务质量与成本比较。ROOT 已运行的有限 NDU、F32、树实验等结果属于其它冻结包，本报告既不推翻也不追加那些实验的成功声称。此次仅提供静态代码层的证据与接线提案。

HIA 的适配不能由这些 Rust/Python 数值函数的存在直接推出。协议/动作分配、张量/梯度、utility inverse 和资源/停止合同需要分别匹配实际后端。该边界已有独立 HIA 审阅包，本批没有调用 HIA，也没有借用原未知作业作成功证明。

## 七、验证、剩余覆盖与后续集合

元数据脚本仅用标准库读取原始 bytes、JSON、hash 和行区间，实际正常结束并通过 1,045 项元数据检查；不导入、AST 解析、编译或执行任何项目源码。最初一次元数据整理因为前三条旧 note 没有 references 字段而退出，尚未写 coverage；之后仅补入已经阅读的行引用并正常完成。HISTORY.json 保留这个过程，不隐藏失败。[I3]

本批新增分类为 38 implementation_candidate、11 test_or_test_support_source；其中 Hepta 前缀为 24 implementation、7 tests。按既有完整固定树分类递减后的剩余数量是全仓 implementation 3,718 / tests 1,993，Hepta implementation 457 / tests 564。其它类别没有重新分类。当前 693 是相同树上的源文件语义阅读累计，不能当作 12,636 文件全仓审计已经完成。[I1]

三个小包 hepta-cognitive-read、hepta-cognitive-store、hepta-memory-retrieval 的 implementation 文件在本累计范围已全部读取；测试、构建、真实部署和其它子系统仍需继续。NEXT_SCOPE_PLAN.json 固定下一批 50 个此前未读路径：hepta-memory 的 45 个 implementation 文件和五个与 store/recovery/production/retrieval 相关的测试，总计 1,554,765 字节。该集合只是后续静态阅读计划，阅读信用为零，没有启动新的实验或任务。[I4]

## 证据索引

- I1：CURRENT_COVERAGE.json；来源为 Batch13 coverage Git fc53382787c8ec6a0af41757d511c5e90a8d5ee7。
- I2：SOURCE_IDENTITIES.json、READ_SEGMENTS.json、REJECTED_READ_SEGMENTS.json、SOURCE_READ_NOTES.json；原计划 Git a13efcd1555170936295d58231241f314f36b922。
- I3：METADATA_VALIDATION.json、finalize_metadata.py、HISTORY.json；元数据成功记录 a21a8c。
- I4：NEXT_SCOPE_PLAN.json；完整固定树 metadata Git dd2065c4d76fe919e0f649046336ae1fd76b380a。
- P1：patch_prerequisites 中精确 Cargo/BUILD/lock 原件及 PATCH_PREREQUISITES.json；五个额外上下文文件不增加本批 49 件覆盖信用。
- P2：production_facade_proposal/PROPOSED.patch、PROPOSAL_MANIFEST.json、PROPOSAL_REVIEW_ZH.md 和四个 proposed postimage。静态生成记录 0afef9。

下表每个 S 编号均对应原固定提交内的完整文件；SHA256、bytes、完整读取区间及每件语义记录另见 I2。源码路径和 Git blob 是本报告事实引用的精确版本。

| 编号 | 固定源码路径 | 行数 | Git blob |
|---|---|---:|---|
| S01 | codex-rs/features/src/lib.rs | 1676 | 9a2a845642c6a8b7311f2aa23b573b66dfc8cb2d |
| S02 | codex-rs/features/src/feature_configs.rs | 458 | 43e6a4b50675df1b7aaf22feb8157f4594c3b825 |
| S03 | codex-rs/features/src/legacy.rs | 115 | 3e6df58ed1852665c58c3173550d18dbe43f2d06 |
| S04 | codex-rs/features/src/tests.rs | 770 | 2e10d91b14dd01de11dbd4c64cbc4c0bc745ef85 |
| S05 | codex-rs/app-server/src/message_processor.rs | 1772 | 88b1af7ee68e5a34d315f5d45ded33d8144d5fb7 |
| S06 | codex-rs/app-server/src/request_processors/turn_processor.rs | 1825 | 9fd203f3d16b03e5c7edafbdb45b63dc741badc5 |
| S07 | codex-rs/app-server/src/request_processors/thread_input.rs | 37 | 13f7dbe72bb96d4e6ac405b22f89a91ffa3d0727 |
| S08 | codex-rs/app-server/tests/suite/v2/imagegen_extension.rs | 963 | 51e5f9c567dc16c2c7c0bc6706f38dc13bb27878 |
| S09 | codex-rs/ext/hepta-memory/src/cognitive/mod.rs | 982 | db3dba13defba49f73a5006c8dafdd4e714b4c7f |
| S10 | codex-rs/ext/hepta-memory/src/cognitive/tools.rs | 1001 | 9114a6184e7793e907cc316fa4327348e107d143 |
| S11 | codex-rs/ext/hepta-memory/src/cognitive/kg_extractor.rs | 397 | 91282aea931e68599880e6a14b895dd0b64f000f |
| S12 | codex-rs/ext/hepta-memory/src/cognitive/federation.rs | 1510 | ebcccf3a6d5d32b451ef42b3ffa9086253c3de80 |
| S13 | codex-rs/ext/hepta-memory/src/cognitive/combined_digest_table.rs | 61 | b7ac8cc648c3172ee1b7b89fa1d30913b7100016 |
| S14 | codex-rs/ext/hepta-memory/src/cognitive/tests.rs | 920 | 614607fd4dddac15d5242c798c705f2c2c1327a1 |
| S15 | codex-rs/ext/hepta-memory/src/cognitive/tools_tests.rs | 805 | 5e38587ea8d0a41e936f6d4e771abc151571981c |
| S16 | codex-rs/hepta-cognitive-types/src/hnmf.rs | 859 | 11ba9e3062dd5e9bb99224c98dab7148421c25a4 |
| S17 | codex-rs/hepta-cognitive-types/src/memory_cell.rs | 186 | c5a313016f08297d7af6af4dcfd2a597180a5a7a |
| S18 | codex-rs/hepta-cognitive-types/src/memory_cell_values.rs | 98 | ddb89eb4301860feea242f6871cf9f60b44ed825 |
| S19 | codex-rs/hepta-cognitive-types/src/memory_inventory.rs | 198 | ca21cc7f7646b5d7dd640cacab742fec2866c12e |
| S20 | codex-rs/hepta-cognitive-types/src/memory_inventory_values.rs | 208 | d2947bcc69c8c16ce00d320137f2ad4990e8bed8 |
| S21 | codex-rs/hepta-cognitive-types/src/wire.rs | 369 | f8b1ebbe72f3cd5238a456dc7dc226a76a4fcc3c |
| S22 | codex-rs/hepta-cognitive-types/src/contract.rs | 140 | 9a08c9365b8b79fbb9f6a1a076d730b700eb5079 |
| S23 | codex-rs/hepta-cognitive-types/src/lib.rs | 282 | eeeb8d4e48d50f4f2238d24ef63791c9a79b0edf |
| S24 | codex-rs/hepta-cognitive-read/src/lib.rs | 193 | d09895e043521f48864cce46e183182a3794322f |
| S25 | codex-rs/hepta-cognitive-read/src/authoritative.rs | 645 | b188a755c78a6f73d06eb1848495d1babc479aad |
| S26 | codex-rs/hepta-cognitive-read/src/ids.rs | 346 | e56b2ef34038c35a0d7c179375ce21ad463f0347 |
| S27 | codex-rs/hepta-cognitive-read/src/v2.rs | 595 | 67135f3f56c4779fbd27568ee69c389a38522e5c |
| S28 | codex-rs/hepta-cognitive-store/src/lib.rs | 251 | d0f24956787fc1759c87966a68cfc697d4aa0ed2 |
| S29 | codex-rs/hepta-cognitive-store/src/durable.rs | 53 | 6ace80385bed98c5306a00b63898214887e435bb |
| S30 | codex-rs/hepta-cognitive-store/src/production.rs | 160 | b682ad0cc05f3194b98974a9b1de7aa3cf20449f |
| S31 | codex-rs/hepta-cognitive-store/src/v2.rs | 1760 | e9ec79e983aa4a125536f688e480293c8b7d3131 |
| S32 | codex-rs/hepta-memory-retrieval/src/lib.rs | 259 | b0acc2e43ddfac3b090b132f504cb14a3ef578c6 |
| S33 | codex-rs/hepta-memory-retrieval/src/generator.rs | 798 | 887967ffd37a57e596fc38a4d91aa9ace700e18f |
| S34 | codex-rs/hepta-memory-retrieval/src/generation_bound.rs | 1176 | adb9724984ed9df6a45109609e4f00d1b83c51eb |
| S35 | codex-rs/hepta-memory-retrieval/src/decision.rs | 418 | abee3e06c64ff468340e928a57ac50dc3bfcda9d |
| S36 | codex-rs/hepta-memory-retrieval/src/engram.rs | 1515 | 5c142d729393429b278596135c16a770f60793ee |
| S37 | codex-rs/hepta-memory-retrieval/src/fast_memory.rs | 454 | 3d11de6aa90f3b78d0afeb6f8632a640ecd6846c |
| S38 | codex-rs/hepta-memory-retrieval/src/memory_cell.rs | 53 | a9b29febd6f1b240d2d3d0403f2016016bddf40e |
| S39 | codex-rs/hepta-memory-retrieval/src/v2.rs | 99 | 40f8cbb4bd96c840b117f5dedace3ffc9fef3d69 |
| S40 | codex-rs/hepta-infer-worker-host/src/neuron_feature_sequence_integration_tests.rs | 239 | 5e9f989b2bb964e8139a0e58ae90c2d448d19455 |
| S41 | codex-rs/hepta-infer-core/src/neuron_feature_tests.rs | 169 | b424ac3b9cbb690cdaad9b142ac5803c5b8149a0 |
| S42 | codex-rs/hepta-infer-core/src/neuron_feature_journal_tests.rs | 325 | 15aafb7539ff6b48d1e2f81a22165b116ff48260 |
| S43 | tools/hcsn/unified_cell_r12_20261031/native/benchmark_native.py | 107 | 93cfa037cceacd3c9722447ba8c28849ff912e70 |
| S44 | experiments/multimodal_output_portfolio/v6/continuation_differential.py | 69 | c06fbfa0f3695e89d432ea4bad5c5b2dd3afb3d5 |
| S45 | experiments/multimodal_output_portfolio/v6/continuation_native.rs | 99 | 6fff03e3fc5b7955a43bfda0f20a3e45a3a359d5 |
| S46 | codex-rs/hepta-cognitive-types/src/memory_cell_tests.rs | 61 | e8dfbee07a4cea52e606618211d0f35adcb3d368 |
| S47 | codex-rs/hepta-cognitive-types/src/memory_cell_values_tests.rs | 64 | 860b1e98b111187d42d23b674604794424088ed0 |
| S48 | codex-rs/hepta-cognitive-read/src/lib_tests.rs | 234 | 29f0d431286206d1945bb093c8a39e591821d50b |
| S49 | codex-rs/hepta-cognitive-store/src/production_tests.rs | 61 | 405c430c7fddd8b0f1fc9f42989079bda635d6e2 |
