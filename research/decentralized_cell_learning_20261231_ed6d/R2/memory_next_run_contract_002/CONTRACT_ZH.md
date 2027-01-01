# 下一授权 RunStart 的选中 Memory Cell 版本表：candidate002 接口合同

基线：2448f2b538120938a0441955357dc4666dc6ae40。依赖已冻结 MemoryControl candidate001 的两份 neuron 源，逐字引用，不改原目录/原候选。positive002、gate003、Q12 profile001、materializer002 保持原样。本阶段冻结修正后的实现合同，0 Rust执行。合同001保留为已撤回model_tuple重释的历史草案。

## 实际生产调用点

ObjectiveRuntimeHost::submit → 已认证并持久化的 RunStartRecordV1 → AgentdState::start_canonical_intelligence（原 require_current_run_start、provider build/validate）→ AgentdIntelligenceProductRunnerV1::prepare_for_run_start → 原 bounded spawn_owner_work → 原七 owner 的 collect_neural_signal。

新适配只进入上述 NeuralSignal 阶段。它不在 provider.build 时抢跑模型，不在普通无认证 RunStart wire 或开发 prepare_for_composition 路径自动启用。原 canonical owner freshness / stage budget / final revalidation 保持；真实 Cell 完整提交摘要成为原 neuron.runtime stage output，因此进入原 canonical trace / 后继 stage。它不是额外后台观察器，不创建新scheduler或ledger。

## 接口和宿主职责

在现有 AgentdIntelligenceInvocationProviderV1 增加默认返回 None 的 opt-in 方法，返回 Arc<AgentdMemoryCellRunV1>。默认宿主不变；其实现由原可信host组合，wire不能传该资源或keys。AgentdState 在原 current RunStart 校验之后取得此资源，并核对它绑定的完整原record/agent身份；Runner通过新的crate-private专用入口带入该资源。公开的旧prepare入口拿不到它。

AgentdMemoryCellRunV1 绑定一个真实原RunStart，不是可随意改run_id的全局模型槽。构造器接收完整、有界、有序的Cell表、每Cell独立验证的模型selection、原snapshot/payload文件、HMCELL3 manifest、encoder、同一Cell journal/witness、原clock epoch/clock及逐Cell冻结input。参数来源仍是host，不是用户请求的内部结构。

独立 artifact selection 必须沿原 ArtifactSelectionVerifierV1→VerifiedArtifactSelectionV1→load_selected_candidate；新代码只消费opaque token，不构造selector或信任根。模型ArtifactManifest必须与真实payload、generation、objective、完整definition compatibility绑定；MemoryCellModelPort::from_bytes再核weights/head/manifest/runtime元组。该模型选择与Supervisor module selection不同：本切片不替换runtime模块、不借用bootstrap激活模块。

原已签 RunStartSnapshotV1.model_tuple_digest、prompt_registry_digest、artifact_set_digest全部保持原义。完整有序definition表改由独立Memory run support descriptor v1绑定原RunStart身份/全部snapshot值、clock epoch和table digest；该独立digest放入本profile每个Model artifact的已有support_digest，由原producer/独立selector签名覆盖，并按原ArtifactSelectionVerifier验证。compatibility_digest绑定每行完整definition；不能重标旧manifest/token。每行都需scope.agent_id / run_id / principal来源、source_frontier、objective和原source正文匹配；不同run在host映射中用不同journal/witness。旧run恢复仍必须使用原表和原输入。用新空文件冒充旧run恢复被合同禁止，测试要覆盖。

## 数值与状态

第一次fresh step要求原journal的每个scope无checkpoint、无pending；允许同一个冻结操作的已提交receipt精确回读。任何同scope不同operation或不同input不能作为新的initial step。新run按显式空状态初始化，不继承旧Sparse checkpoint，不调用Temporal genesis，也不修改旧writer definition。

实际调用使用已冻结MemoryControl适配的原 MemoryCellModelPort→Cell enter/prepare→infer→decide→commit。同RunStart的所有Cell都消费同一完整版本表；数值前核原CURRENT，原opaque缓存失败关闭；数值后的撤销/预算变化保留真实journal前缀并返回失败，不伪造NoUpdate或外部成功。

当前profile只提供advisory NeuralSignal，不颁发外部effect/actor执行权限。它不声称改变已有intuition评分公式，且不将Cell receipt转为可派发能力。后继用户行为收益、parameter proposal→独立selection自动闭环仍另行验证。

## 锁与失败恢复

原state authentication/RunStart验证时不持run-coordinator mutex执行模型；原Runner使用受限spawn_blocking worker，取消future不释放仍在运行worker的permit。

每个已装配Cell run有一个Mutex串行化原journal、模型和缓存；无await跨该guard。此阶段不取得Learning LedgerWriter，不引入Cell→learning-ledger反向锁序。CURRENT只读取既有artifact authority；不得由实现回调写learning ledger。缓存的CURRENT验证不宣称提供跨进程全局串行化或外部effect fence，遵守现有RevalidatingCandidate的read-only消费合同。

部分Cell已提交、后一个失败时，整个canonical阶段失败但已提交的真实前缀保留；重试首先回读原完成receipt，不能重复编码/forward。存在未决pending、成本丢失、未知I/O时保持ReconcileOnly，不能重新推理。原journal/witness恢复与clock epoch由实际host保留，新代码不另建恢复账本。

绝对RunStart截止时间与宿主Cell clock分别检查，不能用model generation代替Agentd generation，不能把宿主时钟换epoch当作延续。原输入source_frontier显式绑定RunStart源身份、模型表和clock epoch；换clock/table需新run，不能落入旧journal。

## 必要源码范围

- intelligence_ingress.rs：一个默认关闭的host opt-in方法，不扩wire。
- state.rs：仅在原真实认证canonical路径取资源并验证，旧兼容路径不取。
- intelligence_product_runner.rs / intelligence_product.rs：private stage资源传递；collect_neural_signal真实消费摘要进入原trace，预算与owner freshness继续走原实现。
- 新memory_cell_run.rs及独立tests：模型selection/load、完整表绑定、原Cell owner执行/回读和失败保留。
- lib.rs：最小明确导出；MemoryControl两源作为原字节依赖列明，不改冻结版本。

不改Cargo依赖、common/core/protocol、权限/签名库、生产默认启用状态或任何已冻结候选。

## 首轮关键拟测试（尚未运行）

1. 两个合成fixture经原签名库真实授权的新RunStart（不称真实用户），独立合法selection选中不同HMCELL3 bytes：各自完整表/manifest匹配，真实forward产生对应原Cell frame，原NeuralSignal trace消费这些提交摘要。
2. 原run retry返回原frame；下一run新版本不改旧run文件/definition/历史。新run无prior checkpoint，不能写成同run热迁移。
3. table/model/manifest/RunStart/agent或原source正文不匹配在forward前拒绝；缺selection或用旧selection拼新payload拒绝。
4. 真实RunStart current trust/epoch/fence拒绝路径在新模型工作前生效；未配置新opt-in默认保持原Sparse路径。
5. 原CURRENT撤销/失效和已pending不重跑；多Cell部分成功前缀保留，重试不重复forward。

## 当前执行面

H原pocket4 retained metadata与已知prep status只读查询仍返回tunnel_client_not_seen/404。无法取得原UNKNOWN stable key hepta-positive-parameter-candidate-freeze-001-ed6d的完整终态；未调用process_start，未重启。cloud只用于小源码/报告，无clone/build。候选冻结后仍需root静审，再按AGENTS完整受影响项目just test→scoped fix→fmt，不能借用任何旧58/10/9方法资格。
