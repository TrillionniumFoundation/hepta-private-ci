# Memory / SignedDecision 到 Q24 的 SourceUse adapter 接线方案

日期：2026-12-04。状态：**只读调查与待实现方案，不是已经实现或通过资格的生产 adapter**。

本文为 stage 3 保存接口、来源和测试边界。没有采集真实用户数据、授予生产权限、启动构建、训练或模型实验。源码只从本地 Git 对象及已保留的设计原件读取；没有在 GitHub API 配额耗尽后切换身份或端点。

## 1. 结论与最小切面

可复用的完整链是：真实 SQLite Memory Replay read → 原 Agentd learning sink 的唯一 ledger writer → 当前 dataset records → 原 Generator 签名的 Decision/Replay 关系 → tabular terminal 训练行。

现有链还没有完成“原始动作前观测 → 真正 encoder batch → Q24 action-only 行”的投影。`AuthenticatedDecisionRecordV2` 保存 snapshot/support commitments、原 Generator 身份和选中的动作；它不包含能够凭空重建全部决策特征的观测字节。[S1–S7]

建议先把新的 durable **单来源 raw** profile 接上真实 source adapter。保持 SourceSet/statistics-backed learner 对该 raw profile 的拒绝，再单独扩展多来源格式。不得把旧 journal 的单个 source authorization 字段改为一个代表所有 grant 的 opaque union digest。

stage 3 正在移植的较强 `with_model_update` 底座，应维持“原 ModelUpdate owner 消费实际 propose + completion persistence 闭包”的语义。SourceUse 与 ModelUpdate 是两种不同权限；前者由 Memory/ledger adapter 逐次读取，后者由真实 AuthorityLeaseRegistry/Verifier 核验。本文不把正在移植的源码当作已经编译测试通过。[B1–B4]

## 2. 固定审阅版本

源码调查基线是本地 commit `d2b83c515900ec7f7b67701344ea7ef72f12cb6f`，parent 为 `7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4`。该 baseline 包含此前 source-set/strict-retention 资格；这些结果不替新的 durable owner 或 source adapter 提供资格。

本文保留本地固定版本、Git blob 和原始字节 SHA-256，不假设该本地 commit 已能在远端浏览。`[Sn]` 指附录固定 Git 原件；`[Bn]` 指先前保留的 `implementation_base` 文件快照，单独记录 SHA-256，不伪装为已发布 commit。新 stage 3 diff 的安全性须另行审查。

## 3. 可直接复用的调用链与真实测试基础

| 环节 | 最小代码位置 | 可复用行为与范围 |
|---|---|---|
| 原 Memory current read | `hepta-memory/src/shared_experience.rs::{read_shared_experience,revalidate_shared_experience}` | 实际 SQLite owner 读，检查 consumer/workspace、Replay purpose、policy revision、memory revision/content、撤销及有效期。[S1] |
| Agentd 源宿主 | `hepta-agentd/src/shared_terminal_cell.rs::AgentdSharedReplayHostV1::read_source` | 使用原配置的 `Arc<CognitiveStore>` 与 consumer，不能由提交者提供一份 use receipt 冒充当前许可。[S2] |
| 单一 ledger owner | `hepta-agentd/src/intuition_policy.rs::IntuitionPolicyLearningSink::with_writer` | 短时同步借用原 `Mutex<LedgerWriter>`；不能把 guard 带进异步 I/O。[S3] |
| 原冻结 records | `hepta-learning-ledger/src/production.rs::{read_dataset_records,revalidate_dataset_snapshot}` | 读原 dataset 的实际 records，保留原 witness、当前 correction/revocation 和 producer 约束。[S4] |
| 完整签名 source relation | `hepta-agentd/src/shared_terminal_source_binding.rs::verify_decision_replay_bindings_v1` | 验完整 frozen records 和每个 Decision 的原 Generator、controller、key、credential、scope/epoch；不把 Decision support 改写成 Memory support。[S5] |
| 现有 bound training | `hepta-agentd/src/shared_terminal_bound_training.rs::fit_bound_from_source` | 先 bound/freeze，再取 records、验证关系，然后调用原 fitter；来源签名保留供之后复核。[S6] |
| 现有行投影 | `hepta-bellman-operator/src/owner_terminal.rs::freeze_terminal_cell_from_owner_v1` | 同一 state/objective/action set 下，Decision 选中动作配同 episode 的 terminal Outcome；非终态、单位不符、缺 record 或多个 outcome head 拒绝。这是 constant-state tabular profile。[S7] |
| 实际 runtime 顺序 | `hepta-agentd/src/shared_terminal_runtime.rs::Request::TrainBound` 分支 | async Memory read → sync writer/fitter → async Memory 与 ledger 复核；不给 source/model update 自动赋权。[S8] |
| 真实本地存储测试 | `shared_terminal_runtime_training_tests.rs::native_original_sink_to_bound_training_publication_load_and_current_use` | 实际 SQLite Memory、原 production ledger sink、签名验证、freeze、TrainBound、publication/load/current use、source revoke；来源与身份是明确测试 fixture。[S9] |

这些是可复用的真实组件调用，不是证明外部 teacher 轨迹已进入 Q24 生产训练。

## 4. Source identity 与 grant 必须做两套映射

### 4.1 数值来源身份

source-set 的 `source_context_digest` 承诺原 `source_scope`、共同 consumer head scope、parent/binding、route/action semantics 与 target recipe。contribution 还保留 row identities 与 moments。[S10,S11]

它回答“这份数值贡献按什么来源解释”。它不回答“哪一个真实 owner 现在允许谁使用这些数据”。

### 4.2 当前授权身份

真实 source permission 至少同时绑定：Memory owner、policy ID/revision、source memory ID/revision/content、consumer agent/workspace、Replay purpose、parameter scope、artifact consumer、当前有效期/撤销状态。[S1]

ledger provenance 还需绑定：原 ledger/trust/objective 域、record ID/event digest、原 Generator 的 principal/controller/key/credential/epoch、Decision support 与 source-support relation。[S4,S5]

因此 adapter 要保存并验证两层明确关系：

1. **row / Decision / observation → 数值 contribution / source context**：此 row 的 action、feature 输入、encoder 解释和来源分组来自哪份原件。
2. **这些原件及其使用 → 当前 Memory grant / ledger trust / ModelUpdate authority**：哪个真实 owner 允许当前 consumer 在哪个范围里处理它们。

不能把 `source_scope.principal_digest` 与 `Memory.owner_id`、Generator ID 或一个随机 key digest 直接等同；这些类型属于不同角色，映射须来自已有可信宿主配置或被原 owner 认证的关系。一个 source context 可能含多个 source digest；一个 grant 也可能被多个 context/run 引用。任何第一版“每 context 只接一个 grant”的限制都必须是显式 profile 约束，不是假装两者天然一一对应。

### 4.3 完整覆盖与去重

旧 `verify_decision_replay_bindings_v1` 是单个 source use 加完整 dataset 的验证器。它要求 records 的 event-digest 集合与 snapshot 完全一致，并要求每个 AuthenticatedDecision 恰有一个 relation。不能拿联合 dataset 的子集配原完整 receipt，也不能为通过旧 helper 自签一个新 snapshot。[S5]

多来源阶段的合法选择是：

- 每个来源有自己原始完整 dataset 与对应 reader，分别复用旧验证器；或者
- 新增明确 multi-source verifier：验证一次完整 record union，再逐 Decision 绑定对应的实际 source grant 与原 Generator 签名，最终验证无遗漏、无重复和全部 grant 覆盖。

旧 helper 不放宽。不要仅按 caller 可重命名的 row ID 去重；至少在实际 ledger/trust 域内按原 event 身份检查。同一事件换 row ID、run ID 或 contribution 不能变成新的独立事实。若将来允许一条原事件生成多种增强行，需要另行承诺 deterministic projection/augmentation 规则，不能把增强数当新用户或经济贡献数。

## 5. Memory / Decision 到 Q24 行的缺失部分

### 5.1 不得从 digest 编造观测

`AuthenticatedDecisionRecordV2` 有 `run_snapshot_digest`、`policy_digest`、`support_digest`、candidate IDs 与 selected action，没有原始 prompt/tool observation 全字节或 Q24 vector。[S12] 不能把非零 digest 解读成真实特征，也不能从 terminal Outcome 或事后总结反推出当时输入。

第一版 adapter 需明确一种 **动作前观测的有界 producer schema**。该 schema 指定原 Memory/source revision 中哪些字节是该 Decision 的观测，以及它们如何与原 snapshot/support 关系相接。若只有终态输出或没有原始输入映射，应拒绝形成 Q24 行；不会用常数/随机向量填补缺失原件。

原 Generator 对 Decision/Replay 关系的签名可证明原 actor 对关系作过承诺，不自动证明外部 teacher 隐藏状态、时间因果真相或未登记的所有曝光。因此报告保留 provenance 与科学真实性的区别。

### 5.2 固定投影与标签规则

最小 Q24 action-only profile 固定：

- parent artifact、encoder/feature ABI、consumer head、generation；
- canonical observation projection 与最大解码字节数；
- 原 action vocabulary 的稳定排列及 action semantics；
- one-hot target recipe，只从原 Decision 的 selected candidate 派生；
- row/event/source assignment 与原 Memory/ledger 关系；
- training/retention role，排除所有训练 row/input 对保留集的重用。

真实 encoder owner 对原观测字节产生 `SharedFeatureBatchV1`，随后构造 `CellHeadFitSampleV1`。该 batch 的字段私有；存下来的 vector 不是 encoder capability。`SharedEncoderOwnerV1::new` 本身也明确不认证真实 driver/runtime，因此 production adapter 仍需受信 driver 配置，不能把测试 driver 的存在当成跨节点执行证明。[S13]

如果数据/target 不是固定 one-hot action 语义，不应伪造 value channel 或把 reward 值塞进 action label 以复用此 profile。将来增加 action-value 需要独立 target recipe、量纲及验证。

### 5.3 将真实投影绑定到 journal 实际输入

adapter 应持有由上述 owner records 实际产生的不可变 projection 与完整关系材料。journal 的实际 `CellHeadTrainingUseV1.inputs()` 必须与该投影的 parent、binding、supervision、raw observations、request/budget 精确相接。[B1,B2]

仅比较 submitted `use_digest` 不足。可以比较由可信 adapter 自己从真实 rows 构造的 canonical bytes/hash，但不能由调用者同时指定“期待 hash”和训练 rows，然后将自洽性当授权。

SourceUse 两次检查都重新读取真实 owner；不可变数据缓存不替代 current grant。新 SourceSet 持久化要保留每个 context 的实际 source/row 关系与完整 authorization 集合，不能继续使用旧 raw codec 的单个 supervision/单 owner 字段。

### 5.4 已有的真实 ObjectiveStart 观测与更精确的最小 producer 落点

进一步核查发现，原代码并非完全没有动作前字节。`objective_runtime.rs::submit` 在真实 AuthBus 核验、RunStart durable publication/readback、当前 trust 复核之后，先调用 private constructor `AgentdObjectiveInputOwnerV1::observe`，再进入 `start_canonical_intelligence`。`AgentdObservedObjectiveInputV1` 保留完整 objective semantic/protocol bytes、原 publication sequence/record/chain digest；它没有公开 wire constructor。[S16,S17,S23]

`objective_input_replay.rs` 已有显式源 owner 的 `save_for_replay`，写原 Memory source 和 exact revision；`admit_replay` 要求已有 Replay grant、consumer 与 exact memory/content；之后 `read_observation` 每次执行实际 `revalidate_shared_experience`。这些是可复用组件。其现有能力只描述历史 authenticated objective，既不是 token/tool trace，也不是完整决策输入；JSON 文档不能还原 private observation capability，进程重启后的恢复仍须回到原 RunStart/owner 认证边界。[S18]

完整的 `CalibratedDecisionRequestV1` 出现在 `state.rs::start_canonical_intelligence`：`provider.build` 和 `invocation.validate` 之后、`runner.prepare_for_run_start` 之前。此时宿主仍持有尚未送入 canonical decision 的完整请求。`prepare_v3` 随后生成可由原 Generator 签名的 `ProductionDecisionV2`，`commit_v3_with_clock` 在唯一 learning writer 内验证原签名并 append；现有 signed Decision 保存输入 commitments，未持久保留这份完整 request。[S3,S19–S22]

因此最小新 profile 可限定为 **structured predecision-input**：记录这一次宿主实际传入的 request（决策 ID、state/objective/policy、sequence、完整有序 candidate 数值和 completeness/calibration/OOD/assignment），并绑定原 typed ObjectiveStart、原 agent/spawn generation、canonical snapshot、固定 producer schema。候选 utility/confidence/OOD 数值确实是策略入口已知输入，然而它们不等于生成这些数值的全部用户 prompt/tool 轨迹；不得把这条 profile 的成功表述成通用自然语言 foundation model 学习。

建议的最小代码变化与审阅要求如下：

1. 在上述 canonical 调用点消费已有 private ObjectiveStart observation，构造新的 private typed predecision capture；创建发生在 canonical runner 与 authenticated policy 决策之前，禁止结果/terminal Outcome 成为输入。完整 canonical payload 与 bytes 上限一起固定，不能只存若干 caller-claimed hashes。
2. 将 exact capture 接入原源 owner 明确 save 动作及 purpose-bound Memory sharing；没有显式 save/grant 时只是缺少可训练材料，不自动颁发权限或改变普通 Agent 请求。原 optional capture 容量拒绝也不应悄悄变成常量输入。
3. 在已有原 Generator 签名关系边界上加入明确的版本化 capture↔Decision 关联：至少核 exact run/agent/generation、canonical snapshot、原 Decision record/event、原 source revision/content、完整候选排列与 selected action。两个不同的 RunStart/canonical snapshot digest 不能因名字相似被当成同一个对象；需要显式 cross-reference。若旧关系的签名 payload 不足，应新增 versioned relation，不改旧 receipt 的解释。
4. 从持久原件恢复时验证原 RunStart publication、Memory revision、原 signed Decision/关系、actual raw capture bytes 和当前 Replay；不是反序列化一份 JSON 就铸造 private capability。缺项、错 run/agent、事后 Outcome 伪装输入、撤回、内容改变或原 owner 不可用都拒绝训练。
5. 这个 source-binding 闭合单位仍不含 Q24 semantic encoder、ModelUpdate issuance、跨用户收益或 PoUW。其最小 native 测试应在原 AuthBus/RunStart、SQLite Memory、实际 signed ledger 与 source revocation 上执行；随后再与同一 durable/model owner gate 组合，避免另开重型并发编译。

这部分现在是待实现设计。后续实现放在独立 checkout，不能把本段当作已经具备可运行 producer 或通过资格的声明。

## 6. async / sync 桥接及撤销语义

### 6.1 最小宿主安排

Neuron 当前训练 journal 的 authorization trait 为同步接口；Memory 的原 owner API 为 async。不要让同步 `read_source_use` 直接返回在之前 async 阶段读过的缓存 receipt。[S1,B1]

候选实现可采用：

1. Agentd 有界命令队列接收一个完整、固定的训练 intent；先校验 runtime generation、任务边界和资源上限。
2. 在有明确并发上限的 `spawn_blocking` 任务内持有 journal、learner 与组合 authorization adapter。借用关系在该任务内部构造，避免向 blocking 任务传悬空 permit。
3. 每次同步 `read_source_use` 使用宿主提供的同一个 Tokio `Handle` 驱动真实 Memory async read/revalidate；不能在普通 async runtime worker 内直接阻塞 `block_on`，也不能偷偷新建另一个 runtime/另一个 Memory 数据源作为 fallback。
4. Memory 操作完成后，才短持 `IntuitionPolicyLearningSink::with_writer` 验原 dataset、signed Decision 关系与 projection。所有必要 readback 来自原 owner。不得持 ledger writer mutex 跨 await；无法读取即拒绝，不回退缓存。[S3]
5. admission 与 `permit.run()` 的 SourceUse 调用均走这条实际 owner 读取路径。等待 owner 锁后再采样有效时间，按 Memory seconds、ledger/model owner 的既定时间单位分别检查。
6. `with_model_update` 使用原 `CellHeadModelUpdateLeaseV1` / AuthorityLeaseVerifier 的实际消费入口，闭包内部做真正 propose 和 completion persistence。不能先消费一个空闭包，再在外面训练。[B1–B4]

这是待实现并需编译/调度测试的宿主方案，不声称现有 trait 已经接上异步 Memory。具体 Send/lifetime、blocking 池数量、超时和 runtime shutdown 行为由实际实现验证。

### 6.2 Source read 与 ModelUpdate entry 不是同一个事务

原较强 trait 已明确：顺序检查多个 owner 不是原子撤销事务。真实 ModelUpdate ConsumerEntry 只授权这一刻开始的 bounded work；之后撤销不能抹去已经发生的训练尝试。[B1–B3]

不能因为前后各读一次 Memory，就声称源撤销与数值开始也被原子地线性化。如果新 profile 要求这一更强性质，需要 Memory owner 自己提供可信的 fenced operation-entry/callback 或等价能力；adapter 不能自己铸造“仍然 current”的 token。

至少应在进入同步消费边界前检查已读取 source 的时间窗口，并在后续 artifact publication/load/adoption/use 时重新向真实 owner 检查当前撤销。单独复核 expiry 只能处理时间，不能发现读取之后发生的 policy revision/revocation。

另外，moments 累积已经是在处理训练数据。如果授权政策要求整个数值训练处理都在 ModelUpdate entry 之后，SourceSet 应先形成 raw intent，在该消费闭包里构造 moments、合并并求解。仅给最后 solve 加 lease 不覆盖前面已经发生的处理。

### 6.3 取消、失败与重启

`spawn_blocking` 已经进入的工作不会因为调用方丢弃 await 就自动消失。原 Agentd runtime 同样说明 lost reply 需通过 durable owner reconcile，不能把它当未执行后再建 operation。[S8]

应固定以下语义：

- 未成功进入授权 consumer：不得拟合、不得伪造 completed/candidate；保存的状态按新 journal profile 表达原有事实。
- 已进入：即便 caller 取消、source/model authority 随后撤销，也保留 original attempt 的真实结果或 unknown 状态。
- crash 后 `AdmittedUnknown`：不自动重训、不按文件缺失改成 Empty；要求原 owner 恢复/核对。
- Completed 冷读：返回原始 completion/candidate bytes；当前撤销另行决定能否再使用，不重写历史结果。
- 同 journal/同 authority store 的并发 writer：通过原文件锁、witness/CAS 与 operation identity 拒绝，不靠进程内 boolean。
- 完整读取/恢复失败：拒绝；不清空文件、不降级到无 witness，也不假装旧 source grant 仍有效。

## 7. 最小代码落点与编译依赖

建议在 `hepta-agentd/src/` 新增独立 source adapter 模块，组合已有 `CognitiveStore`、`IntuitionPolicyLearningSink`、完整 signed relations、固定 projection 与 `CellHeadModelUpdateLeaseV1`。不把 SQLite/async 依赖拉进纯数值的 `hepta-neuron`，不另建第二个 learning writer。

现有 agentd Cargo dependencies 已含 neuron、memory、learning-ledger、contracts、Tokio、Ed25519、Serde、SHA-2；dev dependencies 已含 SQLx、tempfile。[S14] 该最小 adapter 没有明显需要新增 Cargo dependency 的地方。若实现引入 include_bytes/include_str/新的外部 fixture，要同时核 Bazel compile_data；不能因 Cargo 单独通过漏掉原构建资源边界。[S15]

实际动作前 observation producer schema、可信 encoder driver 和跨角色 principal mapping 尚无可直接替代的原件时，应让 adapter 明确拒绝。这些缺口不能由一个 signed relation 的 digest 或既有 tabular training 成功自动填满。

## 8. 最小而有意义的 native integration test

测试可以使用明确声明的测试身份、测试签名 key 和小型确定性 encoder，但必须经过真实 SQLite、原 ledger、原签名验证、实际 AuthorityLeaseRegistry 文件与原 journal；不得用总返回 true 的 source adapter 代替接口。测试通过只说明边界实现，不说明真实外部用户收益。

| 测试 | 必须经过的真实路径 | 要观察的结果 |
|---|---|---|
| 原 owner→raw Q24→completion | 创建真实 SQLite source/revision/Replay grant，原 signed Decision append/freeze，真实 row projection，实际 model lease，原 journal/learner | 数值 consumer 恰进入一次；raw rows/labels 从原件派生；保存并冷读相同 completion/artifact。 |
| 真实 source 撤销 | admission 后由同一 Memory owner revoke 或修改 policy/source revision，再 run | 第二次读确实触达 owner；不拟合；不把缓存 receipt 当许可；保留原 admission 事实。 |
| Source owner 不可用 | 第二次实际 Memory read 失败 | 拒绝，既不 silent fallback，也不发布候选。 |
| 等锁后过期 | 让实际 writer/调度等待跨过已读 source 的有效窗口 | 使用进入时的真实时间拒绝；不能用等待前 timestamp 延长权限。 |
| 原件/行不匹配 | 改 raw observation、projection、feature input、label、parent/ABI 或缺一个原 relation | 在数值 entry 前拒绝；只重算 hash 不可通过。 |
| 原集合完整性 | 联合 dataset 被切子集、Decision relation 重复/遗漏、同 event 换 row ID | 拒绝；不伪造 per-source snapshot。 |
| ModelUpdate entry 变化 | 原 registry revoke/expire/replace 发生于 admission 与真正 consumer entry 之间 | 真正 `with_verified_use` 拒绝，consumer 不被调用。 |
| 进入后撤销/丢 reply | 真正 consumer 已进入，随后 owner revoke 或 caller 丢 await | attempt 事实仍被保存/可恢复；以后 artifact use 拒绝；不重复训练。 |
| 冷恢复/并发写 | 独立进程打开同 journal/authority state；在 admission/completion 边界 crash 并冷读 | 原锁与 witness 阻止双写；unknown 不自动重试；completed 字节保持相同。 |

优先运行原 `just test` 入口下专门新增的 source-adapter integration target，随后只补相关现有 owner/source regressions。首次资格无需启动真实 provider、整套 app-server 或长时间 GPU 训练；若新 target 依赖实际 process binary，须如实准备该 binary，而不是让缺 binary 的失败被当成 adapter 执行结果。

本轮没有运行这些测试。正在移植的 raw durable owner 也不能继承历史资格；编译失败、filtered/helper test 数和真实 child-process 覆盖须分别保存。

## 9. 已找到的 agentd native cache 记录

历史 target 位于 desktop：`/home/qian-qi/hepta-native-capture-cdaf-target`。实际记录包括：

- `cdafc81bdfe1/chain-audit/capture-final-evidence/combined-54e6f3-results.json`：旧 source commit `444b72a1947184c1250dbaa112cf790780e79927` / tree `54e6f3fef1c9ae233fc335e5417ce11f0d13b714` 有 agentd 22 项 lib、15 项 process 通过记录。
- `cdafc81bdfe1/neuron-audit/model-update-first-failure/preparation.json`：记录同一 target 随后交给 ModelUpdate source 使用；工具链 Rust/Cargo 1.96.0、just 1.51.0、cargo-nextest 0.9.137。
- `cdafc81bdfe1/neuron-audit/MODEL_UPDATE_NATIVE_CHECKPOINT.md` 与 interrupted-qualification README：原 job `1a240986a56-e37d-8fea`、key `hepta-model-update-cdaf-initial-fix-v2` 后续 launch/cancel 仍无可信终态；记录当时没有改变 source/cache。

这些文件在本地 `/workspace/scratch/` 下，精确文件 SHA-256 见附录。它们证明曾有 warm agentd graph，**不证明缓存现在已空闲、仍完整或可独占**。root 应按原 host/job 和当前 owner 状态只读核实后再决定复用；不要把旧 cache 当当前 qualification。本文未访问/修改该远端 target，也未发起新 compiler key。

## 10. 接线阶段的交付边界

第一阶段可关闭的是：同一个明确 raw profile 的 source adapter 使用了真实 owner、签名 Decision 与实际 projection，并且原 durable attempt/ModelUpdate consumer 得到针对性 native 验证。

它仍不证明真实用户 A→B 的独立 holdout 收益、不授予 adoption/FinalUse、不证明统计合并后的历史遗忘，也不授予链上学习奖励或共识资格。完成 raw adapter 后，SourceSet 的多 grant schema、完整 row assignment、前置 moments 授权和严格逐来源 retention 需要独立 profile 接入，不能悄悄穿过旧 guard。

## 附录 A：固定 Git 源码

以下是本地审阅 baseline 的原始字节，不等于新 stage 3 改动的测试结果。

| 编号/路径 | Git blob | SHA-256 |
|---|---|---|
| S1 `codex-rs/hepta-memory/src/shared_experience.rs` | `1f366b67081391288a25ab5ea7173e80b25a8414` | `a64fb342dd55a1a69d9d6a759aeb6db549de87d0e3ab5495e045779bd8df6b2a` |
| S2 `codex-rs/hepta-agentd/src/shared_terminal_cell.rs` | `cf41ee70b14473f8c590e3b593b0021642268709` | `922161f7e21e82a2034423b5b20081dffa30e853086baaab4ec1e49b9b95bb66` |
| S3 `codex-rs/hepta-agentd/src/intuition_policy.rs` | `1cb7ac1d96134ea35f5fda4aaaab702f40376461` | `cbe97ed31ecf6a3d9da72f8c0903b9bb4793f3683cae7e6dccfa114cad1c57c7` |
| S4 `codex-rs/hepta-learning-ledger/src/production.rs` | `9b45e099134fb06df367fd13eac87f06f26f4980` | `dbeed43a3393711f4ffe757e5127f9937be6820153fbd8008f95a0ee08f46db6` |
| S5 `codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs` | `3ba1e4ceaf696293b124931baeb001e7accae34e` | `75b2f6ee92f16c703f6cc61316fcd888670275157b39c429b4eec8d829782eaf` |
| S6 `codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs` | `50621d381ddb58eb795039694fb776761f164855` | `5eb7176389c41cfee63c6ffc41c8cf2dfe712b31e6a226fc10d3f21110c53fd7` |
| S7 `codex-rs/hepta-bellman-operator/src/owner_terminal.rs` | `a66b1b9098116911a79ffee154caa8c94e857ce2` | `5a2687e0610e687e86c2a06ea7a107dea7fdc1da2963182107d0e8b6b8f37d12` |
| S8 `codex-rs/hepta-agentd/src/shared_terminal_runtime.rs` | `6a265ec0890e4b8abc2e9facfd485a4b05428c58` | `269458ee7bf70ce8232f177a72dab8dc28a177e3d3ef5b525ba3e684920f2f8e` |
| S9 `codex-rs/hepta-agentd/src/shared_terminal_runtime_training_tests.rs` | `ccc56d73b7b6be7f788dab81aca225693f13f908` | `73a1570e9f96a8f78b6b0f0c4c399fb2cc27e6d8618f57c1c552418d5ca36fdf` |
| S10 `codex-rs/hepta-neuron/src/cell_head_update_action.rs` | `6daadaaf7132337ea1db5bfdd20f8bf87cb8406b` | `8d39f77842d9aa2a8a5291e476dee58fc5a14024999336fed6d1dbfd92c60890` |
| S11 `codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs` | `a44c8732b1ee3fbd4c3bd875ce2b7c3ff338827e` | `2e17261ec10cd9a100bb43b35ddf713ee39cf42dcb44f21e03a460ac3f237090` |
| S12 `codex-rs/hepta-learning-ledger/src/model.rs` | `ebdec3db9e6c28a7abacffc332d37c0fd6e2e22d` | `fb5aa0c5716d1f75ec424dee4951a1f9b610225af6d0de2538ed4664cf7f2ad8` |
| S13 `codex-rs/hepta-neuron/src/shared_encoder.rs` | `598a42a83df65c920d05923ab717a0b7337661b8` | `2d0cc4833ea13c2c804796dc158312fd3e38e9e7347ac6eef592b0ee7cda2000` |
| S14 `codex-rs/hepta-agentd/Cargo.toml` | `62071ab0c14f22e0aef3224efdcd5842ca599251` | `1c28135ab6f032e422c83be5be66b5ab4d51ca22bca931e95f576813f70907e0` |
| S15 `codex-rs/hepta-agentd/BUILD.bazel` | `214cf7e4816da92da7bf18a8a49f78a056791fdd` | `997cc497f51b4ee9646f78a56e94c52475ecef667c73eb2506d355340622fadb` |
| S16 `codex-rs/hepta-agentd/src/objective_runtime.rs` | `1bbc54f28975f1939e280148407cb366ef4408ff` | `e4af7c80ead6152025df10e25032d26620f4fec85697ec46f683f952d6fc0780` |
| S17 `codex-rs/hepta-agentd/src/objective_input.rs` | `b50346687a142d8a50bdbc8bb7b2d6d32973c788` | `4dd0bb03739f752972fa0dc34f56a7d9a8e58468b39faffb6f33c2abdfe5dbc8` |
| S18 `codex-rs/hepta-agentd/src/objective_input_replay.rs` | `32dc0fa79b03d891b1a00e8e345f294eef48503b` | `69cad94703630c3f3e06f9472ee5b08a16097e1751507a1e30f3b2b5921185bd` |
| S19 `codex-rs/hepta-agentd/src/state.rs` | `7a95f606d1ee2f32a920fe719cc9108394a5e675` | `452a49c3b692797931eabb72e2951c236f94bad67db6cb0cf3671ee477a8a86a` |
| S20 `codex-rs/hepta-agentd/src/intelligence_ingress.rs` | `ffbe3b17e4dd1926ba87dfeea7764c9b30ff08e4` | `81ac1f8798c0825c2866a46bc241c1dc5d1c89ba05592e0e8d7ae6ea8074b689` |
| S21 `codex-rs/hepta-agentd/src/intuition_policy_serving.rs` | `f8d08d48765f5e824387b93587606434690bad24` | `328769e79373dc53e65a5e542f91c716c68e784d32e2f9d153e8dd3bd0199344` |
| S22 `codex-rs/hepta-intuition/src/calibrated.rs` | `0b2246ca8bc35b66d76b426c69f4417c2ec7d097` | `a1b0ede63397b26c7ac529b7e19b60cd65cf96ed4067f18ffd94dfca668fe7d9` |
| S23 `codex-rs/hepta-learning-ledger/src/run_start.rs` | `adf96585c3efb947e35ae73cc096ca1d18d40a78` | `1c1c9bad58a8e3b725a4f23639f6b4fa704fce641c7ffe61c46b4e99bbc0a6f3` |

## 附录 B：较强 owner 底座的保留文件快照

来源目录：`/workspace/scratch/cdafc81bdfe1/research-theory/exact_training_owner_design/implementation_base/`。这些原件用于理解接口及消费边界；不把旧 snapshot 或它的测试源码当 stage 3 已通过的资格。

| 编号/路径 | 原始字节 SHA-256 |
|---|---|
| B1 `codex-rs/hepta-neuron/src/cell_head_training_types.rs` | `07b214758aa539d1037cc47e3ea0523fdebbac6e2009fca35a0771ae4443cc59` |
| B2 `codex-rs/hepta-neuron/src/cell_head_training.rs` | `6c27a092655dcf3fbb0e0761bd417fabd8205892ad33f0b3883884158c5dd525` |
| B3 `codex-rs/hepta-agentd/src/cell_head_model_update_lease.rs` | `3d0f4308503371677085765fb570c32b4d31422bf44fb7aa9585f89de1f53b61` |
| B4 `codex-rs/hepta-agentd/tests/cell_head_model_update_owner.rs` | `5b5fbcf3d876e64a3c1041076f9192c2baecb554d305dac68c8fb1bc7343447e` |

## 附录 C：缓存历史记录

| 本地原件 | SHA-256 |
|---|---|
| `/workspace/scratch/cdafc81bdfe1/chain-audit/capture-final-evidence/combined-54e6f3-results.json` | `96caf593a344b2ccf962485edea4f08062171138d6eb8d083407e6a9807de2a0` |
| `/workspace/scratch/cdafc81bdfe1/neuron-audit/model-update-first-failure/preparation.json` | `5ec6697300d161c3f171a5fbe4db8e4b7cd1cd481ce3017f89b264f96db61a19` |
| `/workspace/scratch/cdafc81bdfe1/neuron-audit/MODEL_UPDATE_NATIVE_CHECKPOINT.md` | `884ed5717a61260b1a41b51e34a6fdc2c84061e87e9a74ce3ecd00b4bc0397a0` |
| `/workspace/scratch/cdafc81bdfe1/neuron-audit/model-update-interrupted-qualification-v1/README.md` | `cb14b5ce3b8298b26496f75ddd6bac1d54e6114f7a3c75c2373de76e25129a41` |
