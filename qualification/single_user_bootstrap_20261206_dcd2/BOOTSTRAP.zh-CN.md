# 第一次真实单用户 self-imitation：现有 owner 初始化与最短闭环

审计基线为 `hepta-private-ci` `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`。以下是具体实施方案和代码依赖，不是已部署结果。所有新身份属于同一个真实 operator controller；不把两个本地 key、agent id、进程或 source context 当成两个独立用户。

## 可以合法创建的新 owner

| Owner | 现有正式入口 | 初始化与重启条件 |
|---|---|---|
| Learning trust | `activate_learning_trust(root, signed_distribution, None, now)` | 新 scope 的真实随机 root key，gen1 signed distribution；所有本地 signer 保持同一 controller_id。重启读取原分发和历史，不重新随机生成以掩盖旧状态。 |
| Ledger | `DurableLedger::create` + `LedgerWitnessStore::create` + `LedgerWriter::from_durable` | 两个新私有文件、相同非零 binding、独立 witness custody、两个目录 fd 同步；仅首次允许 create，恢复使用原文件。 |
| Input capture | `AgentdPredecisionInputOwnerV1::open` 与 `NativeTurnObservationOwnerV1::new` | 前者原文件+witness，在实际 runner 前捕获；后者只能由真实 worker live run 发布，不能 Deserialize 重建。 |
| Memory | `CognitiveStore::open(&fleet.agent(&agent_id))` | 新隔离 fleet root；`CognitiveAccess::agent_private` 是可信宿主的本地能力，不能从模型请求加载 owner 身份。 |
| ModelUpdate | `AuthorityLeaseRegistry::open_state_dir_with_trust` | 新 epoch1 的外部 frontier 用 `AuthorityLeaseFrontier::for_empty_epoch(1)`；注入受保护时钟和独立持久 CAS store。 |
| Training attempt | `CellHeadSourceSetTrainingJournalV1::open` | 固定 attempt_id、原文件、原 `AnchorWitnessStore`、真实 source grant bindings。冷启动 AdmittedUnknown 不重新训练。 |
| Artifact owner | `LearningArtifactOwnerService::open` | 新 `ArtifactOwnerTrustV1`、真实签名 writer lease、scoped withdrawal registry。初始 `required_current_head=None` 只适用于从未发布的 store；已发布后的重启必须带原外部 current head floor。 |
| FinalUse | `FinalUseAuthority::open_state_dir_with_issuer_keys` | 真实 issuer keyring、revocations、受保护时钟、独立 frontier。通过新 runtime 注入 authorizer；现有 CLI from_config 是 compatibility constructor。 |

新 trust root 不是伪造的“历史授权”：operator 在自己拥有的隔离运行范围内明确创建 gen1。它只授权自身控制的操作，不能声明第三方 provider 的内部权重、数据许可、独立收益或链上共识。

```mermaid
flowchart TD
    O["同一 operator：新 scope / gen1"] --> T["真实签名 trust + 原 Ledger/witness"]
    O --> M["真实私有 Memory owner"]
    O --> U["ModelUpdate owner + protected time/frontier"]
    T --> I["原 predecision + native live capture"]
    I --> J["实际 typed action 与原回合关联"]
    J --> M
    M --> P["Memory lock 内原 journal preview"]
    P --> U
    U --> C["同源重入：admit + 一次 fit + cold readback"]
    M --> C
    C --> A["独立 artifact publication/adoption 边界"]
```

## 首次闭环的实际限制

`hepta-learning-ledger/src/production.rs::ensure_independent_from_decision` 同时拒绝相同 principal、controller、credential chain 或 signing key 的 Generator/Observer。`append_reserved_outcome_v3` 也保留这一独立性。给同一 operator 建两个 key 并修改 controller 名称不合法。

而 `reserved_dataset_projection.rs::derive` 要求 `outcome_watermark > 0`；只有真实 InputReservation 和 Decision V3 的第一次运行仍返回 `OutcomeWatermarkRequired`。不能通过自签 Pending/Censored Outcome 绕过。首次单用户训练应使用已有直接 Memory Replay profile；旧 reserved dataset 验证保持原样。

## 最短执行顺序

1. 新 operator scope 初始化真实 trust/ledger/Memory/ModelUpdate owners；保留原 key、scope、gen1、独立 witness 和公开指纹。先授权捕获、编码和预处理，不能在读完用户内容以后用 ModelUpdate lease 倒补授权。
2. 在模型调用前冻结实际结构化 predecision 输入和候选动作集合；通过真实 worker 调用取得私有 `NativeObservedTurnV1`。保留实际 request id、原请求字节、原 terminal DTO、完整 settled output 和相关 Decision 记录。
3. 用明确的 typed action task 解析本次真实 teacher 输出，验证只属于本次冻结候选集合。必须将 private capture 与原输入关联；一个外部非零 digest 或 `teacher_label()` one-hot helper 不证明该关联。这里不从自然语言成功标志推导收益。
4. 在原 Memory owner 中 `append_source` 写入真实行及原始关联的来源，`remember_memory` 保存 typed rows 的原 bytes；只对自己实际拥有、已获处理授权的行创建 `grant_shared_experience`，purpose 使用 `CellHeadMemoryReplayTargetV1::purpose`。使用 `CellHeadSourceRowsViewV1::to_memory_shards` 的现成格式。
5. 将原 stores 和实际 grants 作为 `SharedReplayOwnerV1` 传入 `with_cell_head_memory_replay_v1`。第一次同步 callback 内创建原 strict journal 与 preview，然后释放 Memory locks。
6. 管理员根据 `cell_head_source_set_model_update_binding_v1(&preview)` 取得准确 scope/payload binding，`AuthorityLeaseRegistry::put_lease` 创建 revision1、expected_revision0 的真实短期 lease。训练代码只获得 `registry.verifier()`，不能自行扩大 lease。
7. 用同一 stores/grants/budget 重入 Memory callback；`entry.authorization(&model_lease)` 围住同一个 `journal.admit(...).run()`。原 source revision、内容、grant、模型 parent 或 preview 改变时拒绝。
8. 保存原 training completion 和 source_postcheck，冷打开同一 journal 读取 candidate 或已发生的不确定状态；不因超时/传递失败新造 attempt。首个验收是“真实单用户输入→真实 teacher action→真实源授权→正式 ModelUpdate→一次 candidate→冷读取”，随后独立验收 artifact publication/adoption/FinalUse。

这个路径保留真实 source 权限与 action-only 训练约束，不把直接 Memory source 说成已通过 reserved Decision dataset 的完整认证。结构化 action router 的训练也不等同于训练语言基础模型。

## 时钟与 frontier 的实际新代码需求

有限全树检索发现，生产源只有 `SystemAuthorityClock` 实现；其他 Fixed/ManualClock 和 MemoryFrontierStore 位于测试。`authority_trust.rs` 明确将 SystemAuthorityClock 标为 compatibility/testing。因此新隔离 runtime 需要真实 host 实现，而不是换标签或使用 test issuer。

最小宿主实现可以针对明确的诚实 operator、本机私有目录威胁模型：外部 custody 与 local authority 目录分离，持久 CAS、原文件身份、目录 fsync、重启 floor 严格比对；时钟从明确的受信宿主启动授权锚点向 OS monotonic clock 投影，异常/重启不确定性拒绝并由原 owner 恢复。它不能声称第三方可验证的硬件时间 attestation，也不能防同时回滚整个宿主和外部 custody。若要求这些更强性质，需要真实硬件或独立远端时间/frontier owner。

本轮具体实现分工已经收敛：root 正在新增 `hepta-contracts/src/authority_frontier_file.rs` 的 `FileAuthorityFrontierStoreV1`，用独立私有目录 fd、单 owner 绑定、fresh-only 创建、原文件排他锁、append-only 校验帧和 fsync CAS，并在不确定写入后 poison。该组件将同时供正式 ModelUpdate 和 FinalUse 注入；此处记录实现方向，不提前宣称测试或部署通过。它闭合的是 local authority directory 被回滚时的 frontier 检测，外部 custody 自身仍须保留。Clock 仍单独列为待落实的受信宿主输入，不能因 frontier 已存在就称时间已认证。

`AgentdIntuitionPolicyHostV1::new_product` 可以用上述原 writer 和 verifier 建立，但 pins 必须来自实际 scorer/calibration/OOD/model artifact，而非随机占位 digest。`IntuitionPolicyLearningSink` 必须与产品 host 共享同一 Arc 身份。普通 worker CLI 仍未替代这些初始化，`SharedTerminalRuntimeHandle` 仍是进程内 mpsc；新 runtime 必须实际嵌入它或实现真正 owner transport，不能把 handle 序列化成 flags。

## 当前验收边界

可立即实施：新 owner 初始化、直接 Memory action-only self-imitation、原 journal 冷恢复和单用户 candidate。尚需真实结果：typed predecision/capture causal join、protected clock/frontier host、实际 native owner bootstrap、candidate artifact publication/adoption。独立 Outcome、多用户收益、PoUW、foundation model emergence 均不由这个单用户 profile 推导。
