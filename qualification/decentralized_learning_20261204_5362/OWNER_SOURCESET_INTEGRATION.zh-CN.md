# 真实来源、SourceSet、持久化训练与运行时采纳：独立接线审查

日期：2026-12-04。审查人：独立研究/复核 agent。本文是只读源码审查与实现建议；没有启动模型、重跑 Rust suite、签发许可或改变生产运行时。除本报告外，未修改被审实现。以下结论固定于附录所列源码字节，不继承其他工作树或旧测试包的通过状态。

## 1. 结论与可立即实施的范围

**现有抽象足以作为一条真实接入链的组件，但三份代码不能直接拼接成已经闭合的端到端系统。** 本轮候选已实现有界 SourceSet 的数值 proposal；另一个研究实现具有原始尝试的持久化 owner 和真实 ModelUpdate lease 消费接口；现有 Memory、artifact owner、FinalUse 也各有独立的真实 owner API。缺失的是这些 owner 之间对同一个实际数据、同一个尝试、同一份 artifact 和同一次运行时替换的完整绑定，而不是再增加几个同名 digest。

本轮发现一个必须防止的版本倒退：**native checkpoint 的训练 permit 只二次读取 model readback 后直接拟合；implementation_base 已经要求在 `with_model_update` 的真实 owner token 消费闭包内执行拟合和完成持久化。不能用 checkpoint 整文件覆盖这个较强边界。**

最小可审实现应是一条受限的真实链：固定 feature ABI、固定 action 语义、有限来源、一个原始 attempt owner，读取真实 Memory grants 和原 ledger 记录，使用真实 kernel authority verifier，在同一个原文件/独立 witness 下保留 SourceSet admission 与完成结果。先产出可冷读的非授权候选；随后另接 artifact publication 和单 cell 的实际 route CAS。不能把一个纯描述 validator、一个可反序列化 receipt 或一次 `FrozenCellActionHead::from_bytes` 视为其中任何权限边界已经闭合。

## 2. 三个源码集合的状态

| 集合 | 固定位置 | 已观察到的内容 | 本报告可作的判断 |
| --- | --- | --- | --- |
| A：本轮候选 | `/tmp/hepta-work-53623e2a`，commit `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8` | SourceSet proposal、旧 aggregate retention、in-memory replay；Memory/authority/artifact owner 的仓库对象 | 本报告读取固定 git 对象。该提交不是 `main`；正在开发的 strict retention 不包含在该 commit 的结论内。 |
| B：durable owner/lease 研究实现 | `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base` | 单源 raw action-only training journal，含真实 `with_model_update`；agentd lease adapter | 是局部实现文件集合，不是可直接构建的完整 checkout。本报告没有运行其测试，也没有认定它已进入 A。 |
| C：native followup checkpoint | `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1` | Stage D 的 numerical recipe、dual fit、durable source composition；worker visible-answer capture 修复稿 | Stage D manifest 明写 `LOCAL_SOURCE_PLAN_ONLY_NOT_FORMATTED_NOT_MATERIALIZED_NOT_COMPILED`、`qualification_inherited=false`。worker 修复计划明写 `SOURCE_ONLY_NOT_FORMATTED_NOT_COMPILED_NOT_RUN`。不可称这些字节已通过原生测试。 |

C 的 `SOURCE_COMPOSITION_PLAN.json` 还明确：D2b 独立复核待绑定、D3/C3 worker stages 被排除、A-final 与 A-tested source digest 不同且 final 未重测。这些是来源记录中的事实，不是本报告自设的新审批规则。B 目录没有包含其所引用的全部前置文件；例如其 `cell_head_training.rs` 引用的 storage 与其 `cell_head_update.rs` 引用的 request module，不都在 B 的14个文件集合内。A 的固定 commit 也没有这些 training owner/lease 模块，不能把复制14个文件等同于完成集成。

## 3. 逐段链路：能复用什么、哪里不能硬接

| 链路 | 已有真实组件 | 当前不能直接拼接的原因 | 最小接入要求 |
| --- | --- | --- | --- |
| Memory source owner → 实际训练行 | `CognitiveStore::read_shared_experience` / `revalidate_shared_experience`，按真实 consumer、workspace、purpose、policy revision 验证 | `SharedExperienceUseV1` 是来源数据用途的 owner-produced observation；它不授权更新模型。Cell row 的 `source_digest` 与 `source_scope` 不能自动解释为 Memory 的 owner、policy 或内容关系。 | 原 owner 读取所有实际依赖；核验每行与其 Memory/ledger 来源、feature 输入与 target recipe 的关系，保留完整可复核证据。 |
| Source use → ModelUpdate | B 的 `CellHeadModelUpdateLeaseV1` 使用 `AuthorityLeaseVerifier`，不持有发行权 | 原 lease scope 只描述一个 supervision 和一个 source owner/auth pair，operation class 是 `cell.head.fit.action-only.v1`；SourceSet 的所有来源不在旧结构中。 | 新 profile 精确绑定全部来源描述/授权依赖、原 parent、数值配方、完整数据、参数 mask 和预算；通过现有外部 owner 正式签发，adapter 只验证/消费。 |
| SourceSet proposal → durable admission | A 的完整 union 校验、独立 source-set profile；B 的两帧 journal + witness | B 明确拒绝 moments-backed learner；旧 input/wire/domain/context/预算都只接受单源 raw。 | 新的完整 SourceSet admission profile；不能只删掉 `statistics.is_some()` 拒绝条件。 |
| durable admission → 真正拟合 | B 的 `with_model_update` 将 `propose` 和 completion persistence 包在 owner token 消费内 | C 仍是只读 readback 后直接 `propose`；二者 trait API 与行为不兼容。 | 保留 B 的闭包边界；所有失败/崩溃保留 unknown 或原完成结果，不从冷 receipt 复活 permit。 |
| 完成 artifact → 发布、冷读 | `LearningArtifactOwnerService`、`VerifiedCurrentRegistryViewV1`、`RevalidatingCandidate` | 当前 `shared_terminal_publication` 硬编码 `TabularOperatorArtifactV1`、其 profile/dataset/sensor pins；不是 dense head 发布器。 | 独立 dense-head publication adapter，实际 bytes、manifest、owner registry 和 SourceSet lineage 一致。 |
| 冷读 → CellAction runtime adoption | `FrozenCellActionHeadV1` 可校验/冷装载数值 artifact；通用 CellSplit 协议描述真实 CAS | A 中 agentd/runtime/control-plane/infer-worker-host/intelligence 没有 `CellActionHead`/`FrozenCellActionHead` 实际引用。数值 port 没有 registry/current grant/route CAS 参数。 | 创建实际宿主 adapter 和受 generation fence 约束的 route CAS；保留 old owner quiescence，不能用重建对象代替确认旧 backend 停止。 |
| adoption / effect → FinalUse | 已有 `FinalUseAuthority`、签名、nonce、revocation、dispatch boundary | SourceSet candidate、ModelUpdate token、发布 receipt、选择结果都不是 FinalUse。现 CellSplit 的 `cutover_with_final_use` 是宿主 trait 契约，具体 dense-head CAS adapter 缺失。 | 外部签发精确 effect binding，在实际不可逆 route CAS / dispatch 边界消费；不在 no-op 中消费后到闭包外做替换。 |

本表各行的“已有”不表示已有组合测试，也不表示具备当前部署中的真实用户授权。

## 4. 来源 context 不等于用户、Memory owner 或 grant

A 的 SourceSet 以 `CellActionHeadTrainingSpecV1` 的 source_scope、route policy、action semantics、target recipe 定义声明的 source context。它允许同一 context 的 shards 合并；每个 shard 的样本可以有不同的 `source_digest`。它没有“用户注册”“grant 查询”或“每 context 只对应一份 Memory”的内建含义。

因此以下等同均不成立：

- 16 个 source contexts = 16 个独立用户。
- 一个 source context = 一个 Memory owner / 一个 grant / 一个 Memory revision。
- `source_scope.principal_digest` = Memory `AgentId` 的某种默认 hash。
- Cell 样本的 `source_digest` = `source_support_digest()` 或已签 Decision relation。
- 相同 digest = 来源数据独立、标签真实、用户允许模型更新。

正确的接入数据模型需要两个不同集合：**数值来源分组**与**真实授权依赖**，再加完整的 row→依赖关系。同一 Memory 可以支持多个 run；同一 run 也可以依赖多个 Memory policies。

为控制第一版范围，可以明确限定“每个规范化 contribution 仅使用一份真实 Memory Replay grant，且每行都有完整可验证的 Decision/来源/投影关系”，不满足就拒绝。该限定必须由真实 adapter 验证，不能通过重新给 scope 起名实现。通用版本则应保留规范化 dependencies 集合与每条 row 的非空依赖列表，而不是把一个总 hash 放进旧的单 source 字段。

### 4.1 现有签名关系还差哪一段

A 的 `DecisionReplayBindingV1` 已绑定：原 DatasetSnapshot、原 authenticated Decision 的 record/event/support、Memory owner/policy/revision/support、consumer workspace、parameter scope、artifact consumer。`verify_decision_replay_bindings_v1` 使用原 ledger owner 的 trust 和 Generator 身份验证完整关系集。这是可以复用的真实基础。

但这个结构没有 CellHead 的 row ID、raw encoder input、feature digest、candidate 顺序、one-hot target recipe。`AuthenticatedDecisionRecordV2` 提供 selected candidate，却不能自动证明这就是外部 teacher 最终回答，更不能证明调用者提交的某组 feature/targets 由该 Decision 合法推导。

最小补全应选一种明确、可执行的投影：读取原 owner 记录，按已声明确定性 recipe 校验输入与 ordered action label；需要外部证明的部分，由原 Generator 在已有激活 trust 下签发新的 row relation，包含实际 row、Decision event、Memory dependency、input/feature recipe 和 target。adapter 不生成签名，也不把 opaque `source_digest` 代替这项核验。

C 的 `NativeVisibleTeacherAnswerV1` 只是实际成功 terminal settle 之后的可见最终 action 答案，2..16 actions profile 会改变输出 schema。`NativePassiveVisibleAnswerV1` 保持原请求、只捕获有界可见最终文本，文档明确不声称隐藏推理、完整工具轨迹、正确性、Replay 或 training authority。两者均不能直接充当已签训练行。worker 修复稿没有进入 A 的固定 HEAD，且其 checkpoint 尚未编译运行；不能拿它声称“已从所有 agent 无侵入采集完整轨迹”。

## 5. Durable API 的精确不兼容点

### 5.1 learner material 与源集合

B 的 `training_admission_material()` 返回：

`(&CellHeadArtifactV1, &[u8], &CellActionHeadBindingV1, &CellActionHeadTrainingSpecV1)`。

它在 `target_channels != ActionOnlyOneHot || statistics.is_some()` 时拒绝。其 learner 另外保存 `admission_material: Vec<u8>` 和一个 `action_context`；A 的 source-set learner 没有完整对应的 durable material 接线。不能把 `sources.source_contexts().next()` 填到单 supervision 中，因为那会丢掉其余来源的语义与授权依赖。

### 5.2 input / owners / readback 的 cardinality

B 的 `CellHeadTrainingOwnerBindingV1` 只有一对 `source_owner_id`、`source_authorization_id`。`CellHeadTrainingInputsV1` 只有一个 `supervision`。`CellHeadTrainingAdmissionV1` 只有一个 `source_use`。其 `validate_auth` 要求单个 `current_frontier == request.source_frontier`。

新 SourceSet profile 必须完整保留真实依赖与各自 current observation，并且给 request 的 source frontier 一个明确、规范的集合编码。不能把多条 current observations 临时折叠成“某个虚拟 owner 的一次 readback”，这样会隐去原授权边界。规范 hash 可以用于内容身份，但不能代替每个真实 owner 的当前读取。

### 5.3 domain、base identity 与 cold 验证

B 的 material decoder 固定要求 `hepta.cell.action-only-onehot.update-dataset.v1`，而 A source-set 使用 `hepta.cell.action-only-onehot.source-set-update-dataset.v1`。B 的 `validate_inputs` 从单 supervision 重算 context，要求 `request.base_bundle_digest == context`。A 的 proposal base 则是独立 update profile、完整 source-set context 与 source-set digest 的组合。

新 wire 必须 profile 分域并确定全部字段。冷 decode 可以验证 row values、feature digest、targets、row→source assignment、精确 i128 moments 与 source-set commitments；**它不能反序列化出新的 `SharedFeatureBatchV1`、learner、live permit 或 live source/model authority。** 历史原始结果与重新获得当前执行权必须继续分离。

### 5.4 两份 preview API 也不相同

B 的 preview 提供 `digest()`，B 的 agentd lease adapter 调用该方法。C 的 preview 改为 `use_digest()`，并提供 `fit_profile()`。C 的数值 binding 增加 `for_numerical_shared_features` / `input_recipe`，其独立 digest 不能当作旧 sparse input recipe 重新解释。

跨版本移植至少需要显式消解：preview 方法名、数值 recipe、raw/dual/moments fit profile、材料 domain、statistics enum、source dependencies、预算重算和 storage completion。不能以“类型同名”判断兼容，也不能为减少改动而接受两种 domain 却不再验证实际 producer recipe。

## 6. 缓存 readback 不等于 consumer-entry lease

B 的 `CellHeadModelUpdateLeaseV1::read_model_update` 在 admission 时 `verify_use` 并只保留观察，丢弃当次 opaque token。`with_model_update` 再从原 `AuthorityLeaseVerifier` 获取当前 token，观察该 token 的精确 lease snapshot，并在 `with_verified_use` 内执行传入的实际 fit-and-persist closure。该 verifier 不具有 put/revoke/issue 权限。

C 的 `CellHeadTrainingAuthorizationOwnerV1` 缺少 `with_model_update`。其 `run()` 执行两次 readback 比较后直接 `learner.propose`，没有让原 authority owner 的 opaque token 覆盖真实消费边界。把 B 的 lease read 方法适配给 C，最多证明读取时存在权限，**不能保留 B 已实现的 ConsumerEntry 语义**。

精确可反驳的时序是：read 返回 live observation → lease 被撤销/过期/替换 → 调用 `propose`。B 在最终 entry 重新验证并拒绝；只实现 C 的 readback 比较不能阻止 read 之后发生的这个变化。代码中一个可信 mock 可以主动在 read 后撤销来测试该差别，不需要跑任何模型。

还要保留三项界限：

1. `LeaseVerifiedUseToken` 不能 Clone/Serialize，但一般 lease 不是“全局仅使用一次”的付款 nonce；再次验证同一 live lease 可以取得新 token。原 attempt 只执行一次仍依赖唯一 journal 原文件、文件锁、原 attempt ID 路由和独立 witness。复制文件不是所有权迁移，也不能成为第二次训练获益凭证。
2. ConsumerEntry 授权开始，之后 revocation 不会抹掉已经发生的训练。完成事实仍要持久化；之后 publication/adoption/use 必须重新验证。
3. source owner 与 model owner 的逐个读并非跨 owner 原子事务。Memory 现有 API 没有把多个 source grant 与 model token 联成一个原子撤销点。第一版若采用“每个 owner 在各自边界当前有效”的语义，必须如实声明；若要求更强的共同开始时刻授权，需要原 source owner 提供实际 start-use/guard 协议，不能从缓存 receipt 发明 guard。

B 的 agentd 测试使用真实 authority registry 文件和真实 verifier，但 `read_source_use` 明确是 `FixtureAuthorization` 的 authored-row fixture，且 protected clock/frontier 也为测试夹具。那些测试不能作为真实 Memory source owner 已接通的证据。

## 7. moments、预算与许可时间边界

令 \(p=d+1\)，action 数为 \(k\)，训练行数为 \(n\)，保留行数为 \(r\)。A source-set proposal 的 solver 模型为：

\[
S_{moments}=kp+\frac{p^3-p}{6}+(p+k)p(2p-1),
\qquad
S_{proposal}=S_{moments}+2r(k+2)d.
\]

B 的 raw material verifier 则额外加 \(np(p+k)\)。直接把 A 的合法 request 送入旧 decoder，会产生预算不一致；仅把预算调大也没有修正 domain/source authorization 缺失。

更重要的是，A 的 `from_samples` 已在构造 SourceSet 之前读取 feature/targets 并累计 moments，`from_contributions` 已合并 moments。它们发生在 learner proposal 和 B 的 lease admission 之前。由此必须作出明确的产品语义选择：

- 若 ModelUpdate 权限限定为“改变参数的实际拟合”，源数据的读取、编码、统计预处理必须预先受真实 source use 和宿主处理预算覆盖；不能声称这些工作也在 model lease 的 consumer closure 内。
- 若政策要求所有用于训练的数值操作均受 ModelUpdate entry 保护，必须先从**已被允许读取的原数据与确定配方**构造 intent，拿到明确 lease 后在消费闭包内构造 moments、求解和完成持久化。当前“先构造 moments-backed learner，再生成 exact preview”的生命周期不能满足这个更强承诺。

不要用一个新的哈希 validator 掩盖该差别。它会引入新的前置计算，而不会把已经发生的计算移动到权限边界之后。

proposal 的 `maximum_elapsed_micros`、MAC 与 working bytes 只覆盖其声明的内部路径；不包含 Memory/ledger I/O、外部编码器调用、row 签名核验、moments 预处理、输入复制、journal fsync、witness CAS、发布或 FinalUse。新 host 应有独立总预算，明确容纳：依赖数/读取行数、原输入 bytes、驻留 source/retention arrays、签名验证数、编码器调用数、预处理 MAC、solver MAC、journal/frame bytes、端到端 deadline。不要把 `executed_steps` 解释为物理算力 meter。

Memory policy 使用 Unix 秒，model authority 使用 Unix 毫秒，learner 使用单调 elapsed 微秒。转换须有范围检查，保持各自原 clock 的语义；不能用 caller 给的 `now` 或过期的 cached readback 替代真实 owner 的最后时钟核验。

## 8. 最小可审实现顺序：每一步接真实组件

以下是建议的实现切面，尚未实现，不能列入已关闭项。每个切面应先解决一个真实剩余风险，避免复制整套未测试 owner 或只增加声明性 validator。

### 8.1 先恢复可靠的 durable 原型底座

在固定 A 上显式移植 B 的 original-attempt journal 与 **with_model_update**，逐个补齐其依赖的 request/storage/action-context 文件；保留 A 的 `UpdateStatistics::{Single,SourceSet}`。如果采用 C 的 numerical recipe/dual 部分，只吸收对应行为，不覆盖 B 的权限消费接口。先取得一条单源 raw original-owner 的实际通过路径，确认新代码与真实 kernel authority verifier 同时编译和执行，而不是分别拿旧测试作证。

### 8.2 SourceSet durable 作为该真实路径的独立 profile

在实际 learner 内部派生完整数据材料，存储所有规范化 contributions 的 supervision/context/statistics digest、完整 row assignments、raw training/retention observations、parent/binding、fit profile 和预算。资料必须源自实际私有 source set 与实际 learner，不接受 caller 写的“等价”摘要。新 profile 的冷验证重算所有内容承诺，不生成 live 能力。

将这份材料真正接入 journal `preview → admit → live permit → with_model_update → propose → completion fsync/witness → cold readback`。纯 preview/material 只能作为这条接入的一个实现组件，不能单独称 durable admission 或授权 blocker 已闭合。

严格逐来源 retention 若同时加入，应把规范化 source 分组、paired row 分配和其策略一起写入该 profile；不能只保存 aggregate retention 并在报告中换成逐来源保证。

### 8.3 原 Memory owner 的真实接线

以第一版有限政策实现 agentd async orchestration：保存真实 `CognitiveStore`/consumer access、每个原 policy key，以及原 ledger owner/trust 的依赖。admit 与 run 前都从原 owner 异步读取/重验，不以“预先缓存的 SharedExperienceUse”实现 sync trait。

现 Memory I/O 是 async，而 B authorization trait 是 sync；二者需要显式异步宿主层或异步来源接口。不要在 async runtime 中无约束阻塞，也不要提前 await 一次后把不可再读取的缓存包装成 live authorization。数值 fit 与 fsync 可在有界执行器中运行，但真实 model lease 的同步 ConsumerEntry 必须直接包住实际消费闭包。

第一个集成测试可以使用真实 SQLite `CognitiveStore`、真实 LedgerWriter 和真实 AuthorityLeaseRegistry，在测试里由明确 fixture owner 写入/授予/撤销其自有样本。它可以证明 owner API 接线，而不能声称取得生产用户数据许可。产品环境没有 grant/owner/受保护时钟时，应保留实际拒绝行为，不自动发行许可。

### 8.4 dense-head 发布、运行时替换与 FinalUse

先用现 artifact owner 的实际 bytes/manifest/current registry 路径建立独立 dense-head publication/reload adapter，完整 lineage 包含训练 completion、父 artifact、dataset、SourceSet/dependency commitments、feature ABI、target/route recipe 与保留策略。source 当前性在发布、装载、每次获准使用边界重验；撤回后不继续提供 usable runtime handle，但已确认发布 receipt 仍作为历史事实保留。

第一版只做同一 cell、同一 feature ABI 的 generation 替换，避免把拓扑拆分/状态迁移混入本切面。真实 owner 必须比较预期旧 generation/head/artifact、验证当前 selection 与所有来源依赖，并在实际 route CAS 边界消费独立 FinalUse。`FinalUseBinding` 必须覆盖目标实例/route、operation ID、旧新版本、payload、consumer 和所依赖的候选/selection 身份。成功冷加载不代表旧后台已 quiesce；已经 indeterminate 的 backend 必须继续 fence。

已有 `CellSplitExecutionPortsV1` 提供相同的职责约束，但具体 adapter 仍需真实实现。重放 publication receipt、ModelUpdate lease、source Replay grant、evaluation digest、selected candidate 都不能替代该 FinalUse。

## 9. 针对剩余风险的必要反例测试

这些是未来真实接线必须回答的验证点，本报告未执行它们：

1. 两个来源都授权；只撤销非首来源，admit/run 在 numerical entry 前拒绝，且不产生新 fit receipt。保持总 moments 不变的来源重新分配也不能复用旧许可。
2. 一个 source context 下存在两个 Memory dependencies，漏掉其中一个 grant 必须拒绝。反过来，相同 Memory 被两个 context 使用，不得被奖励路径当成两份独立 useful work。
3. model lease 在 admission 后、最终 ConsumerEntry 前过期/撤销/换 epoch，实际 fit 次数为0；仅改 readback 返回值不能进入真实 verifier。
4. 在真实 entry 后、completion fsync/witness 前崩溃：cold reopen 保留准确 Unknown/原完成事实，不能复活 permit 或自动重新拟合。另一原文件映射不得悄悄获得同 attempt 的第二次执行权。
5. SourceSet 用旧 raw domain/lease/profile，或用 raw MAC budget 口径冒充 moments 口径，必须拒绝错误解释；宿主预算包含授权和 durable I/O，不把 numerical bound 当总成本。
6. source 在发布/装载/实际 use 前撤销；发布已确认仍有 receipt，但 usable handle 或 route CAS 被拒绝。相同 artifact bytes 不允许跳过原 lineage/current source 检查。
7. 冷加载数值候选后，没有独立 selection/FinalUse 时，实际 route CAS 次数必须为0；给正确签名但错误旧 generation/目标实例/payload 的 grant 也必须为0。
8. 复用 C 的 numerical recipe 或 teacher/passive capture 时，验证其来源、配方、实际调用路径与新最终源码字节；不能继承 C manifest 明确否认的编译/测试状态。

## 10. 当前可关闭与不可关闭的措辞

可准确报告：A 的 source-set proposal 内容绑定已实现；B 提供可复用的 durable owner / actual ModelUpdate consumer-entry 原型；跨版本移植已发现明确不兼容并给出最小接线位置。

目前不能报告：真实多用户来源授权已接通、SourceSet 已 durable admission、生产 CellAction runtime 已采纳、FinalUse 全链已运行、全流程 moments 计算均受 ModelUpdate 保护、16 contexts 等于16独立用户、原始日志/哈希证明 useful work、C checkpoint 已通过构建测试。

## 附录 A：可复查的源码定位

下列 A 文件均固定从 git commit `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8` 读取，未依赖随后工作树编辑。对稀疏 checkout 中未落盘的文件使用 `git show <commit>:<path>`；这些不是“文件缺失即不存在”的判断。

关键符号：

- A `hepta-neuron/src/cell_head_update_source_set.rs::new_for_action_only_source_set`、`cell_head_action_only_source_set.rs::{from_contributions,validate_update_inputs}`。
- A `hepta-memory/src/shared_experience.rs::{SharedExperiencePurposeV1,SharedExperienceUseV1,CognitiveStore::read_shared_experience,CognitiveStore::revalidate_shared_experience}`。
- A `hepta-agentd/src/shared_terminal_source_binding.rs::{DecisionReplayBindingV1,verify_decision_replay_bindings_v1}`。
- A `hepta-agentd/src/shared_terminal_cell.rs::{AgentdSharedReplayHostV1,publish_with_ledger_check,load_with_ledger_check,predict_with_ledger_check}`。
- A `hepta-agentd/src/shared_terminal_publication.rs::{PreparedTerminalPublicationV1,LoadedPublishedTerminalV1}`。
- A `hepta-agentd/src/shared_terminal_runtime.rs::ResidentValue` 仅 Terminal/PenPhase；`cell_split_owner.rs::CellSplitExecutionPortsV1::cutover_with_final_use` 是宿主契约。
- A `hepta-neuron/src/cell_action_head.rs::FrozenCellActionHeadV1::from_bytes` 是数值冷装载；`cell_update.rs` 明确不改变 live weights/adopt。
- A `hepta-contracts/src/authority_lease.rs::{AuthorityLeaseVerifier,LeaseVerifiedUseToken,with_verified_use}`；`final_use.rs::{FinalUseBinding,FinalUseAuthority,claim_final_use,dispatch_final_use_with_witness}`。
- B `cell_head_update.rs::training_admission_material`；`cell_head_training_codec.rs::{validate_inputs,validate_auth}`；`cell_head_training_material.rs::validate`。
- B `cell_head_training_types.rs::CellHeadTrainingAuthorizationOwnerV1::with_model_update` 与 `cell_head_training.rs::CellHeadTrainingPermitV1::run`。
- B agentd `cell_head_model_update_lease.rs::{cell_head_model_update_binding_v1,CellHeadModelUpdateLeaseV1::with_model_update}`；tests/support 的 `FixtureAuthorization::read_source_use` 明文是 authored fixture。
- C `cell_head_training_types.rs::CellHeadTrainingAuthorizationOwnerV1` 缺 `with_model_update`；C `cell_head_training.rs::run` 直接在 readback 后 propose。
- C `cell_action_head.rs::{for_numerical_shared_features,input_recipe}`；C 两份 worker capture 源码顶部明确非授权、非完整轨迹的范围。

以下附录哈希由本轮实际读取的完整源码字节计算。

## 附录 B：完整字节身份

### HEAD9eb

| 精确位置 | bytes | SHA-256 | git blob（若有） |
| --- | ---: | --- | --- |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-neuron/src/cell_head_update_source_set.rs` | 2319 | `e8daf2856d1ef9bc4970006fe33a544e4315e24f00682c44f0d9f2dbebcf2ffe` | `89127ba4ee5ca085c083c7bc2a6d4bd95ca2a754` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs` | 11437 | `2e17261ec10cd9a100bb43b35ddf713ee39cf42dcb44f21e03a460ac3f237090` | `a44c8732b1ee3fbd4c3bd875ce2b7c3ff338827e` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-neuron/src/cell_head_update_data.rs` | 11026 | `ecf0a8eac9044c1392d067e5628e74021b17e87c5e267b8329a68140a2834b69` | `ed6c9c3f82c5faa6c783d06a4f9d2e61ca4880be` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-neuron/src/cell_action_head.rs` | 12953 | `d2004335b2f12cb5c6a10e810e7f9e01f8ff0a8cfe3bd6b7123f1dfd94be30d3` | `48e4dd5d265799514f03e46f862d3157a77f2221` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-memory/src/shared_experience.rs` | 17791 | `a64fb342dd55a1a69d9d6a759aeb6db549de87d0e3ab5495e045779bd8df6b2a` | `1f366b67081391288a25ab5ea7173e80b25a8414` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs` | 11636 | `75b2f6ee92f16c703f6cc61316fcd888670275157b39c429b4eec8d829782eaf` | `3ba1e4ceaf696293b124931baeb001e7accae34e` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-agentd/src/shared_terminal_cell.rs` | 21017 | `922161f7e21e82a2034423b5b20081dffa30e853086baaab4ec1e49b9b95bb66` | `cf41ee70b14473f8c590e3b593b0021642268709` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-agentd/src/shared_terminal_publication.rs` | 10136 | `aeafc6a7f6a2d1444d09fb99c0896f9b53cab1d8e8f39e53b93a23bc0882f4e4` | `4874812018a376e582a6644accd0a3924ccd7c43` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` | 19217 | `269458ee7bf70ce8232f177a72dab8dc28a177e3d3ef5b525ba3e684920f2f8e` | `6a265ec0890e4b8abc2e9facfd485a4b05428c58` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-agentd/src/cell_split_owner.rs` | 35896 | `d1b70532c6bd14ca50e3518583dd1c220fc60e80c80efeadff3b39a2360e848d` | `60e66fe5b1ecbbd8e2b63f137fa645f56c17771f` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-contracts/src/authority_lease.rs` | 63110 | `c3864e57fa413723d99a3bc69fc741d78aa460f3f30668b2c4fc17b6414d790c` | `2de127a11228844d2ef0f446c84399830b1983cc` |
| `9eb5d3285cce5b2110fbd3ad99fafeec70480ca8:codex-rs/hepta-contracts/src/final_use.rs` | 38020 | `0c15ccb2541340cf48a790fdb2019334859f5bb36d984453bd57b4177bac14aa` | `3cc75fab4185789514e4ecc7522e52f1ca59249f` |

### implementation_base

| 精确位置 | bytes | SHA-256 | git blob（若有） |
| --- | ---: | --- | --- |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-neuron/src/cell_head_training_types.rs` | 8170 | `07b214758aa539d1037cc47e3ea0523fdebbac6e2009fca35a0771ae4443cc59` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-neuron/src/cell_head_training.rs` | 9164 | `6c27a092655dcf3fbb0e0761bd417fabd8205892ad33f0b3883884158c5dd525` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-neuron/src/cell_head_training_codec.rs` | 11160 | `aaf2120052494572c9695954e5540e6b275d10af8121761eb0350a8bca215148` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-neuron/src/cell_head_training_material.rs` | 5082 | `448e8483923ab128bf43fe46776e60d2afa806cac089427eab38fc5ed03e91c1` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-neuron/src/cell_head_update.rs` | 15465 | `11b962501b580883187b346d5f4263329f9ad4800ccf748019083a916148c4d0` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-agentd/src/cell_head_model_update_lease.rs` | 9195 | `3d0f4308503371677085765fb570c32b4d31422bf44fb7aa9585f89de1f53b61` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/codex-rs/hepta-agentd/tests/support/cell_head_model_update.rs` | 12656 | `4bc6530c35abca34059d40f931fc06aa16dc5246bfdafec1353b601a52aeaaf1` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |

### checkpoint

| 精确位置 | bytes | SHA-256 | git blob（若有） |
| --- | ---: | --- | --- |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/training-stage-d-native-composition-v1/composed-selected-candidate/codex-rs/hepta-neuron/src/cell_head_training_types.rs` | 7843 | `8eabcc191b6d9a6fc566bf950b29a81ebbc96ca6649e7ad6ceadbd6b8b80055f` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/training-stage-d-native-composition-v1/composed-selected-candidate/codex-rs/hepta-neuron/src/cell_head_training.rs` | 10245 | `e11f9dd363fdb4c9e6cf93dda6f4ee4c828d349b75db6dab20d1995f0cbea453` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/training-stage-d-native-composition-v1/composed-selected-candidate/codex-rs/hepta-neuron/src/cell_head_training_storage.rs` | 8319 | `e52d8ae3ad22ad16d6a9bf7fda62e3e36024b48c8666fc9c69d2e4cbbe0d2049` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/training-stage-d-native-composition-v1/composed-selected-candidate/codex-rs/hepta-neuron/src/cell_action_head.rs` | 16339 | `ba743bfd323c0740ad8038e42687e40f028c038b92caac157564dab55a0244e5` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/training-stage-d-native-composition-v1/PLAN.json` | 3978 | `af39488c6bc985a6e2a90d03f21d0010d01a4bb914aff42b177a7571de9bbaae` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/training-stage-d-native-composition-v1/SOURCE_COMPOSITION_PLAN.json` | 52179 | `766b99ea70c38f10fe5a11feb26b3a6bcf28c7900821b7943074adef4594ff92` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/worker-stable-id-api-source-fix-v1/PLAN.json` | 3801 | `d5c46d21644bb4a6f5da6d294f6d30d8d843a6195bed3ba671a8431c059c0e37` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/worker-stable-id-api-source-fix-v1/source/codex-rs/hepta-infer-worker-host/src/native_passive_output.rs` | 8218 | `53c3cc4d790039d9a2e592cb9a76e8e5308a92fdb83408880b983780dd843702` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
| `/workspace/scratch/3f50abfcc071/recovery-20261204/native-followup-checkpoint-v1/worker-stable-id-api-source-fix-v1/source/codex-rs/hepta-infer-worker-host/src/native_teacher_capture.rs` | 9267 | `23f466c6eaf07022c2c64b252502544083b1b9d09176c725e14c42e2184e5cab` | 本地研究/checkpoint 字节，无本报告认证的提交身份 |
