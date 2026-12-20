# 第 6 批全仓语义审阅：模态特征、数值消费者与训练产物

## 结论与证据范围

冻结源码提交为 **9b849ab60cb26677831b3fcac409317093e9585e**，根树为 **87bc796d1993c52fb13ebd1a45edd7b0cc446af2**。本批完整读取 **48 个新文件、20,892 行、785,875 字节**，其中 **44 个实现候选文件、4 个测试/支持文件**。254 个先前已审路径逐一以同一 Git blob 和字节数继承，累计覆盖 **302 个路径**。562 项保存字节与覆盖账本校验正常结束；它们只是元数据验证，不是 Rust 测试或科学实验。[覆盖账本](CURRENT_COVERAGE_V2.json)；[身份校验](IDENTITY_CHECKS_V2.json)；[逐文件全文审阅记录](READ_NOTES_V2.json)。

当前源码支持如下准确判断：项目有真实的 Q24 矩阵投影、多坐标 Cell 数值头、固定小模型参数加载、候选参数落盘与当前性校验；这些实现分布在不同消费者和显式 host 组合中。它们还不能共同证明“默认产品入口已实现文字/声音/图片/视频 → 学习 Encoder → 多输出生成 → 全局动态 NDU 最优化 → 新参数供下一任务使用”的完整闭环。本批仍未完成全仓语义审阅：Hepta 范围剩余 **651 个实现候选、592 个测试/支持文件**，另有文档、配置、示例与数据。[完整覆盖账本](CURRENT_COVERAGE_V2.json)。

本批没有运行仓库代码、AST、编译器、Rust 测试、模型或优化脚本，没有调用 H、Colab、Kaggle，没有移动 Git ref，也没有改写冻结的 Torch 科学包。下文说“实现了某函数”仅表示已读到其完整源码；测试中的固定值和 mock 不被升级为实测结果。冻结48件之外的先前结论以精确 blob 继承，不重新计数。

## 新增覆盖与已完整阅读的实现目录

| 目录 | 本批新全文文件 | 当前实现候选全文覆盖 |
|---|---:|---:|
| hepta-agentd | 15 | 46 / 83 |
| hepta-infer-core | 10 | 15 / 15 |
| hepta-infer-worker-host | 5 | 35 / 35 |
| hepta-learning-artifacts | 15 | 15 / 37 |
| hepta-learning-ledger | 2 | 2 / 25 |
| hepta-neuron | 1 | 51 / 51，沿用先前实现全文覆盖 |

目录覆盖是源码阅读进度，不能被解释为所有测试执行通过、运行时已接入或科学目标完成。infer-core 还余9个测试/支持文件，infer-worker-host还余25个；neuron余50个。44 个实现文件包含部分内嵌测试，分类沿用原库存口径。[分类与目录计数](CURRENT_COVERAGE_V2.json)；[48件精确身份](SOURCE_IDENTITIES_V2.json)。

## 1. 原始模态输入与 Encoder：必须区分三种现状

### 1.1 真实原始输入小模型：PenDigits

[hepta-agentd/src/hcsn_pen_model.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 实现了可执行的窄消费者：

1. 读取当前 Memory Replay source use；
2. 通过 artifact owner 的当前 registry 与完整 V2 manifest 校验既有候选；
3. 加载严格固定 **10,664 B** 的 HCSNPD01 payload，绑定 normalization 的实际参数字节；
4. 对 **16 个原始坐标 u8** 调用已加载模型，执行 **24 个 Cell / 10 个 logits** 的 PenDigits 分类；
5. 每次使用复核当前 source、manifest、trust、registry，失败后丢弃可用缓存，要求显式重载。

这条路径说明已有真实参数消费者；它的输入是固定笔迹坐标、输出是十类 logits，不代表四种通用模态的预训练 Encoder 或任意输出生成器。loader 注释及流程都要求 producer 已经发布精确模型，loader 不补造训练证据，也不授权 adoption。它在 Agentd 的公开库表面导出，但是否调用仍依赖显式 host。

### 1.2 通用特征消费合同：输入已经是特征

[shared_feature_snapshot.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/shared_feature_snapshot.rs) 和 [shared_feature_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/shared_feature_v2.rs) 的真实工作是保存、共享和约束 **已经给出的 Q24 向量**。宽度上限512，数值范围为±8Q；scope、generation、epoch、preprocessing、完整input/frontier等绑定必须一致。V2保留退役但仍被Arc读者持有的向量记账，不能以移出索引冒充释放内存。resident bytes是数值payload记账，不是OS进程RSS。

[pinned_projection_v1.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs) 真正计算 supplied dense weights × supplied Q24 features，使用i128累加、ties-to-even量化与边界拒绝。源宽度≤1024、Cell宽度≤512。它既不加载预训练Encoder，也不产生原始token/patch/frame/audio序列。其project_into_cache输出V2 pooled snapshot，不能自行冒充保留mask/坐标的V3 feature sequence。缓存命中仍在插入前做投影数学；相同输出Arc的复用不等于省掉Encoder或矩阵计算。

全模态路线仍需把具体Encoder的权重、tokenizer/采样/patch布局、mask/时间/空间坐标、normalization、量化与序列预算接到同一实际消费者。已有identity字段提供绑定位置，字段存在不会完成这些数值适配。

### 1.3 名称包含 encode 的参考构造器

[cell_batch.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/cell_batch.rs) 中 ImmutableFeatureSnapshotV1::encode 将输入字节及encoder标签哈希为8个整数特征；其整数dot/bias没有Q24 rescale。这是路由/一致性参考路径。with_delta只是按调用者给出的整数构造新不可变head，不是训练器。

本批multimodal_stem_tests仅覆盖预给定text/image特征的线性投影、缺失mask与身份等测试。Jina、ModernBERT、Matryoshka等测试标签不证明真实对应模型被加载；4096个逻辑reader共享一个Arc的fixture也不证明4096次模型forward或性能收益。[相关测试身份与记录](READ_NOTES_V2.json)。

## 2. Q24 数值头、批处理与实际费用

[model_worker_gated.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs) 包含真正的CPU Q24门控和双dense输出，加载时绑定完整参数目录，最多4096个head、每head262144个参数、总tensor payload上限512MiB。它使用已经准备好的特征，参数加载后不变。该实现是crate私有的qualification接口，不会因为出现在仓库就成为外部默认模型backend。

[model_worker_batch.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-worker-host/src/model_worker_batch.rs) 对1..32请求使用一次backend batch入口，要求distinct reservation和兼容模型/编码器/完整payload，后dispatch不确定结果会使worker不可用。gated backend的内部batch仍逐head执行确定性标量代码；没有据此认定GPU融合、向量化GEMM或吞吐提升。

费用字段的语义同样必须按实现读取：observed_memory_bytes记录自有tensor bytes，不是RSS；每row保存整批elapsed不能再当独立请求耗时相加；较早SharedWorkerPoolV1::drain在出队时就增加groups_committed/activations_committed，未调用数值头或WAL，不可拿这些名字证明实际提交。[cell_worker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/cell_worker.rs)。

durable_control与neuron_feature_journal另有真实owner锁、有限journal、Pending/Assigned/terminal状态及完整特征/measurement记录。它们提供实际调用的持久化落点，不会替代外部reservation、admission或数值producer。pending/unknown不能折成零费用。sequence_reader_provider_integration_tests静态串起artifact→provider→FinalUse→两份WAL，但它依然是显式构造authority与fixture输入的测试源码，未在本批执行。[逐文件细节](READ_NOTES_V2.json)。

## 3. 训练结果、参数落盘、选择和下一任务使用是四个不同步骤

| 层次 | 本批观察到的实现 | 不能由此推出的结论 |
|---|---|---|
| BP/PFT训练hand-off | 完整candidate/receipt/evidence bytes、独立admitted binding、覆盖计数、源checkpoint与dataset谱系校验 | 导数正确、求解器收敛、独立评测或NDU增益 |
| 参数存储 | create-only文件写入、full payload复核、file sync；owner-managed PFT路线再同步目录 | 全张量数值布局自动适配、模型自动加载 |
| artifact发布/选择 | 分阶段发布、恢复原operation、独立CURRENT与selector校验 | 公开接口即默认启用；选择即activation |
| 下一任务使用 | coordinator要求Selection和真实NextUse/RetainedModelNextUse receipt | 状态机自己运行trainer、评测或model forward |

### 3.1 Hand-off是证据绑定，不是数学验证器

[hcsn_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs) 只接受规定BP rule、完整step/parameter/cell计数与实际payload一致的handoff，绑定2..16逻辑Cell。源码明确不把receipt当导数正确或NDU gain证明。

[pft_boundary_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) 是不同的local-constraint solver合同，绑定2..16 owner、Converged状态、预算与完整参数记账，以及solver/linear/forward/receipt四类留存证据。调用前必须由admitted host独立核线性primal/metric-dual与部署非线性forward。它没有执行这些数学检查，也没有将PFT重新命名为BP。

### 3.2 有实际参数bytes存储，也有只保存引用的内存owner

[pft_parameter_shards.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) 按canonical owner顺序验证全量分片bytes，支持float32/64 little-endian，每片最多64MiB，总参数数目必须与冻结工作相等。layout digest必须由先前admission绑定模型实际named tensor layout。

[pft_parameter_shard_storage.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/pft_parameter_shard_storage.rs) 确实写全bytes并重新打开验证。owner-managed Unix路线先复核所有payload，再逐文件create-only/幂等核对并同步，最后同步目录；历史capability API只承诺单文件完成，跨文件部分失败仍需owner协调。加载前校验总payload预算，并返回全量owned bytes；32KiB哈希scratch不能被表述成全模型只占32KiB。

相反，[cell_parameter_bundle_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs) 是有界Vec/BTreeMap内存CAS，保存base/adapter/head引用、精确继承与新generation回滚。它没有磁盘write/fsync/reopen。Cell bundle与cutover plan绑定了重要语义，但不能靠journal或receipt名称认定参数已持久化。

### 3.3 正式artifact owner是调用协调层，不是trainer

[owner_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/owner_service.rs) 完整路径为：request/bytes验证与preview → mode marker/Prepared → sidecar保存 → payload/registry/witness阶段 → ACK；失败进入原operation的recovery fence，terminal retry查历史receipt而不重新执行训练。服务调用既有host实施I/O。本批完成service、storage、publication与current reader正文，**没有把尚未全文读的owner_host.rs也计入覆盖**。

[selection.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/selection.rs) 将独立selection与artifact发布分开，返回仍需每次fresh CURRENT校验的immutable consumer。所见标准签名库调用只用于功能与互操作阅读，没有进行密码分析。

[learning_iteration.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs) 是七阶段receipt协调器。Training观测包含candidate bundle、steps、milliseconds与bytes；coordinator不计算这些值。NoUpdate也必须经独立Selection及不同任务的RetainedModelNextUse才完成，不能用“维持现状”跳过后继使用证据。

## 4. 默认 Agentd 入口与历史文件

[app_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/app_runtime.rs) 将Agentd嵌入Codex App Server，明确开启治理、turn恢复和memory read，附加prompt runtime host。生产cognitive mutation需显式恢复的host能力或相应编译profile；默认配置中的ranker、production writer、objective-input observer等为None，运行时只在显式配置后附加。该入口并未调用本批gated/PFT/四模态encoder的训练pipeline。[继承入口的精确身份](INHERITED_ENTRY_ANCHORS_V2.json)。

production_writer_host写的是cognitive memory/KG与外部operation outbox，不是神经网络optimizer state。cognitive_context_core的真实链为SQLite查询→完整候选准入→可选HNMF recall→可选tabular rank→materialize最多4条文本→context plan与learning assignment。cognitive_sensor_id按精确query字节产生ID，未见query则全次排序abstain；这是tabular policy的有界消费者，不是学习embedding。[cognitive_ranker.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/cognitive_ranker.rs)。

旧objective_ingress.rs和objective_dispatch.rs仍在树中，但已审lib.rs不声明它们。旧ingress引用的LedgerEvent::RunStart在当前public LedgerEvent中已不存在；当前正式objective_runtime使用独立DurableRunStartJournal，并以path属性接入objective_input.rs。这里应记录“历史源码与当前集成路径不一致”，**不能直接宣布默认构建失败，也不能将旧入口计成已集成产品能力**。[当前LedgerEvent](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-learning-ledger/src/model.rs)；[当前Agentd入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-agentd/src/lib.rs)。

新增读完的infer-core独立bin只打印需要真实reservation/worker owning host并exit64。runtime_codex的quarantine及thread lifecycle模块管理unknown effects和process-local观察，不会提供Encoder、trainer、自动重发或provider终态oracle。[hepta-infer-control.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/hepta-infer-core/src/bin/hepta-infer-control.rs)。

## 5. 已形成的窄修复提案：策略复核不应伪增排序指标

已确认的静态问题是cognitive_context::current_ranker_policy_digest使用空items调用rank，rank对空列表仍走成功分支并增加rankings_applied。一次真实context read已经在core做过一次用户排序，wrapper又增加一次；后续final-use策略复核还可再次增加。这样会抬高“实际应用排序”计数，压低unsupported_abstentions相对成功次数的比值，干扰使用该指标评价策略覆盖。这个结论直接来自两段完整源码，并非运行后的统计结论。

提案新增crate私有current_policy_digest(owner,generation)，沿用require_identity与with_current，返回同一固定policy digest；wrapper调用它代替虚构query的空排序。没有删除CURRENT/失效后显式reload/identity门，也不改实际排序、概率、Cell数值或科学脚本。

| 提案文件 | 原始Git blob | 提案Git blob |
|---|---|---|
| cognitive_ranker.rs | cd0a1860b11c33c152b3d59ad331c3bb311924fc | 5e82b14c14d62fa20dc327b13996c43e3ba0e801 |
| cognitive_context.rs | 3fc00b99c1f4a63e35712b4307f782179c815471 | 338f0238be29c589f0c562acfecef141ad424af1 |
| cognitive_ranker_tests.rs | c15d62fce8609e13f1784d52532b7ed41b43a3ae | 1a5cc349f3b206c6b5811e17270f2985e1269b43 |

[精确提案patch](PROPOSED_METRIC_FIX.patch) 为4,567 B，Git blob **1dc939d8d7534662d6a738493822721b5ec01b6b**。[提案合同与完整身份](PROPOSED_METRIC_FIX.json)。新增回归断言验证：纯policy复核不增加ranking指标；generation/current-view失效门不变；实际SQLite context read只增加一次应用排序计数。**代码和测试均未编译/运行，提案未合并，因此该修复尚未闭合。** ROOT可在自己的受限验证流程中处理，不能从静态diff宣布测试通过。

## 6. 对用户原目标的具体剩余门

| 门 | 本批已确定的基础 | 仍需明确完成的证据 |
|---|---|---|
| 四模态初值构造 | Q24 snapshot/sequence/stem、完整identity绑定、固定Pen raw模型 | 每模态真实原始payload→实际Encoder参数→带mask/时间/空间布局的初始forward state；缺模态和跨模态对齐验证 |
| 多output generation | 多head数值消费者与现有外部runtime接口 | token/audio/image/video各输出过程、停止/长度/资源状态与跨输出耦合的实际decoder |
| 动态全局NDU | 已有控制/receipt/冻结credit基础，实际费用有记录位置 | 冻结同一单位与风险profile，基线/候选同样实际成本和反馈可用时点，动态policy改善的独立数值证据 |
| 训练producer与权重写回 | BP/PFT handoff、完整分片存储、版本化bundle/selection | 实际算得的更新进入完整checkpoint；非目标权重保持或明示全张量变更；严格重新加载后新任务实际使用 |
| 产品集成 | 明确opt-in host与独立owner分工 | 将选定模型/Encoder/solver consumer接到正式请求入口，不从测试fixture、字符串标签或public export推断接通 |
| 可观测性正确性 | metrics伪增问题有窄提案 | 受限编译与两条必要回归验证后再决定合并 |
| 全仓语义覆盖 | 同blob继承302路径；neuron/infer-core/infer-worker-host实现正文已覆盖 | 余651个Hepta实现及592测试/支持文件逐批全文阅读，优先artifact host、ledger producer、objective/bellman与各实际adapter |

这些门需要分别以数学、实际计算或源码接入证据关闭，不能用某一层的receipt数量替代另一层的工作。HIA若承担类型/预算/谱系及owner组合描述，需要指向真实Encoder和求解器backend；本批未新增审阅HIA编译器或运行时，因此不对其已实现能力增加证据等级。

## 7. 复核、历史与交付方式

V2元数据脚本只读保存的Git树、原覆盖账本、原始源码字节及人工全文笔记，计算SHA-256/Git blob与集合差。原45件中间账本、helper、笔记仍保存；补读3个剩余入口/运行时文件后得到V2的48件/302路径。两次元数据正常终态分别为8b5f47与d13f9e；提案byte/diff元数据终态e266ba，完整patch回读7784aa。

所有研究运行及Torch终态由ROOT负责；本报告不猜测它们的结果。DELIVERY会列出正常create_blob后完整fetch_blob相等的不可变Git对象，ROOT仍是唯一ref writer。历史读取输出截断及一次无效apply_patch请求均在[AUDIT_EXECUTION_LOG.json](AUDIT_EXECUTION_LOG.json)保留，未把失败呈现为成功，未读内容在补读前未进入coverage。48件原始源码以SOURCE_IDENTITIES_V2中的既有仓库Git对象为准，PROPOSED目录是明确标识的未运行静态修复副本。
