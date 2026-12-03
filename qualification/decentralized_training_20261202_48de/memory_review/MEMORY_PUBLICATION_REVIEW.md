# Memory 恢复发布的授权并发边界审阅

## 结论与证据范围

**`f9badfbb39878ba16c9364b96363da2fe2774092` 的 9 行补丁是有效且必要的重新检查，但它不是“撤权与 pointer rename 原子串行化”的证明。** 它拒绝第二次 `verify()` 已返回拒绝、或随后 `validate_for_agent()` 已观察到过期的恢复；第二次检查成功之后的外部撤权仍可发生在指针临时文件写入、fsync 和 rename 之间。恢复的 root 独占文件锁保护本地存储代际，未与外部授权撤销状态建立共同的提交边界。

实际产品包装器会在 pointer 发布之后再调用 `ProductionDurableWriter::open_with_live_verifier`。如果撤权在该重验时已可见，产品 host 构造失败，不返回 semantic mutation capability；但已发布的 pointer 没有回滚。这限制了竞态后果，不能将其描述成任意撤权后生产写入已经实证成功，也不能将 host 构造失败描述成 pointer 从未改变。

本审阅只读源码，没有修改 `/workspace/scratch/48de74c36f48/memory-fix`，没有编译、运行 native 测试或发出任何生产授权。`SOURCE_EVIDENCE.json` 记录 16 个源码文件的 Git blob、SHA-256、当前两份 test patch 的 hash、完整 Git 树查询及工作树状态。该目录是 sparse checkout：11,533 个 tracked 文件只有 147 个存在于工作树，因此实现/调用者结论来自完整 Git 树，不能只靠工作树 `rg`。

## 1. 实际调用链及实现来源

原本地审阅 pin 保留；下列网页链接使用公开提交 `2a6bbca9876835fe395aef4f51b480aebf2a023e`，其整个 `codex-rs` subtree 与原 pin 完全相同（`a6c784cfdd851096a1eba355be5000b3906dbd97`）。源事实未被重新归给另一套代码。

固定审阅版本：[`f9badfbb39878ba16c9364b96363da2fe2774092`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2a6bbca9876835fe395aef4f51b480aebf2a023e)。

| 环节 | 当前实际源码 | 能确认的作用 |
|---|---|---|
| 外部授权接口 | `hepta-memory/src/production_writer.rs:277–301` | `ProductionAuthorityVerifier::verify` 返回 `Result<(), String>`；存在闭包 blanket impl，没有返回 guard、reservation 或可消费的授权对象。 |
| 恢复入口 | `hepta-memory/src/cognitive_store_recovery.rs:122–286` | 初验 authority；持 root 独占锁复制/验证候选；最终重验；发布 pointer；返回 `CognitiveStore`。 |
| 指针发布 | `hepta-memory/src/cognitive_store.rs:1591–1654` | 创建临时 pointer，写文件名，文件 fsync，rename，目录 fsync；没有授权源参数。 |
| 产品 host | `hepta-agentd/src/production_writer_host.rs:258–296` | 先 recovery，再 `open_with_live_verifier`，再 mint sealed mutation capability。 |
| 后续语义写入 | `hepta-memory/src/production_writer.rs:1574–1719` | `verify_current_authority`；然后 BEGIN IMMEDIATE；在同事务 admit、semantic mutation、apply provenance、commit。 |
| SQLite owner fence | `hepta-memory/src/local_lease_outbox.rs:1480–1517, 2648–2678, 5065–5117` | 在同一事务中比较 active lease、owner、generation、token、authority/owner epoch、expiry。 |
| 产品挂载 | `hepta-agentd/src/config.rs:351–380`、`runtime.rs:184–223` | host 必须显式提供；检查 owner/spawn generation；runtime 复用同一恢复代际。 |

源码入口：[恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-memory/src/cognitive_store_recovery.rs)、[pointer 与 root lock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-memory/src/cognitive_store.rs)、[writer 与 mutation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-memory/src/production_writer.rs)、[产品 host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-agentd/src/production_writer_host.rs)、[local lease](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-memory/src/local_lease_outbox.rs)。

### 未找到可核验的生产 verifier 实现

完整 Git 树中 `ProductionAuthorityVerifier` 的具体 impl 是 Memory/Agentd/Supervisor 的测试 verifier 和示例 `QualificationVerifier`。产品模块只接收 `Arc<dyn ProductionAuthorityVerifier>`。`ProductionAuthorityToken::from_verified_bytes` 与 `ProductionAuthorityLease::from_verified_parts` 的具体构造点也都是测试/qualification 示例；真正签名 grant 的 host 转换器、撤权入口及其并发锁不在本次审阅树中。

这不证明外部部署没有实现；它意味着本仓库的 9 行补丁及测试不能替外部实现证明撤权串行化。示例中固定字符串 token 和 Agentd 测试中的 `AtomicBool` 只用于资格测试，不能当作 production trust source。

另核对到 `hepta-cognitive-store/src/production.rs` 是残留文件，没有被当前 `src/lib.rs` 声明为模块；当前实际 façade 为 `durable.rs` 对 Memory 的 re-export。其旧的两参数 recovery 调用不能当作当前编译产品路径，也不能据此误报现行构建错误。来源：[lib.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-cognitive-store/src/lib.rs)、[durable.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-cognitive-store/src/durable.rs)。

## 2. 9 行补丁的严格保证

令 `V` 为最后一次外部 verifier 读取授权状态的时刻，`E` 为随后本地 expiry 检查时刻，`P` 为 `fs::rename`。当前有 `V < E < P`，没有建立外部撤权提交 `R` 与 `[V,P]` 之间的互斥。

以下调度与代码次序相容，且不要求异步 `.await` 出现在最后几行：

1. 恢复完成候选的 checkpoint/reopen/exact-cut 验证。
2. 最后 `verify()` 成功，lease 的本地 shape/owner/expiry 检查也成功。
3. 指针临时文件被写入；文件 fsync 或操作系统调度暂停本线程。
4. 外部 owner 提交撤权并返回确认。它没有使用 recovery 的 root 文件锁。
5. 恢复线程继续 `fs::rename` 并 fsync 目录，返回成功的 raw store。

这是可由源码导出的允许调度，**本轮没有执行 native 并发复现**。如果外部 host 已经在整个恢复调用之外持有与撤权共同使用的 guard，上述调度可被排除；当前接口和产品包装器没有强制这个前提，仓库也没有该生产实现供检查。

现有 `recovery_revalidates_authority_before_active_pointer_publication` 测试让第二次 `verify()` 直接返回 Err，能精确覆盖已经闭合的窗口：进入恢复时允许、checkpoint 后拒绝。它没有让第二次检查成功后再撤权，因此不能覆盖这里的剩余窗口。来源：[现有恢复测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-memory/src/cognitive_store_recovery_tests.rs)。

同样，expiry 是一个采样值。再把时间检查移动几行或增加一次检查都不会使“检查时未过期”自动变成“任意操作系统暂停后 rename 时仍未过期”。必须明确协议的授权线性化点，不能暗中延长 lease。

## 3. 现有 owner fence 能解决什么

### 本地 store fence

`CognitiveStoreOpenGuard` 对普通 open 持 shared lock，recovery 持 exclusive lock，成功后独占锁保留在新 store 生命周期中。它阻止遵守该协议的旧/新普通 store handle 同时进入；它不是外部 grant revocation 的锁。外部 `ProductionAuthorityVerifier` 没有接收这个 guard，也没有规定撤权必须先获得它。

### SQLite lease fence

语义写入在同一个 BEGIN IMMEDIATE 中执行 `admit_in_transaction` 与 `apply_in_transaction`。如果本地 lease head 已在同一数据库中变为 terminal 或更高 owner/generation，旧 handle 会被拒绝；并发事务由 SQLite 串行化。这部分是有效的本地 fence 消费。

但恢复复制的是 anchor 指定的数据库 cut。外部撤权发生后，copy 内的 lease head 可以仍然是原来的 active 值。仅比较 `authority_epoch == persisted_authority_epoch` 不会自动获知外部 epoch 已前进。当前 pointer 发布也完全没有调用 `LocalLeaseOutbox`，所以这条 fence 不能补上 `V→P` 的缺口。

后续 `verify_current_authority()` 确实减少风险：若它读取到撤权，后续语义写入拒绝；若外部撤权在其成功之后、SQLite 事务提交之前发生，而本地 head 未变化，也仍需要明确的 in-flight/撤权次序协议。不能把本地事务原子性扩大为外部授权状态与该事务共同原子提交。

## 4. 可复用的现有强边界，及最小兼容接法

仓库已经有比 `Result<(), String>` 强的原语，位于 [hepta-contracts/src/final_use.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-contracts/src/final_use.rs)：

- `claim_final_use` 校验真实签名及精确 binding，并持久消费单次 nonce；不确定的效果不退还 nonce。
- `with_verified_effect` 在重新检查后持有 active-effect fence。相同 authority owner 的 `update_revocations` 在 fence 存续时返回 `DispatchInProgress`，完成后才能重试提交撤权。
- `dispatch_final_use` / `with_dispatch_boundary` 在短同步 callback 内持同一 revocation mutex，明确串行化局部不可逆边界。
- `with_verified_use` / `EnteredUseToken` 只线性化 entry，之后允许撤权继续。它们明确不能追溯取消已进入的效果，**不能被写成持有到 rename 的 guard**。

这些能力当前未接入 Memory recovery pointer 发布。它们只对同一个 authority owner/共享状态及遵守其更新协议的撤权路径成立；不能把一个本地 guard 当作全网任意外部 verifier 的锁。

### 推荐：增加受保护发布入口，复用 final-use owner

最小的兼容路线不需要新造签名系统或另一个撤权 registry：

1. 增加 `open_with_recovery_guarded(...)` 和显式 `RecoveryPublicationGrant` 输入，保留原 API 的较弱语义以兼容旧资格调用。生产 Agentd 新入口必须调用 guarded 版本；缺失许可时拒绝，不能降级调用原 API。
2. Memory 自己从实际 `layout + exact-current-cut + ProductionAuthorityLease + candidate filename` 推导 publication binding。绑定至少包含 owner、root/destination 身份、grant digest、authority/owner epoch、fencing digest、schema/state digest、candidate generation；不要只签一个抽象“允许恢复”的布尔值。
3. Host 使用现有的外部 `AgentdFinalUseGrantProvider` 或其同等真实签名服务获取该 binding 的单次 grant。Memory/Agentd 不生成 issuer 私钥或“临时生产 token”。
4. 将临时 pointer 的创建、写入和文件 fsync 拆为准备步骤；最终受保护段进行当前 lease 验证与 rename。可使用 `with_verified_effect` 包住 rename 和目录 fsync，使撤权提交明确返回 Busy；若使用 `dispatch_final_use`，callback 只包含短本地边界，不能调用会重新锁同一 authority 的 verifier 或等待网络。
5. 保留当前 rename 后失败的 `Indeterminate` 及 candidate-retention 语义。nonce 已消费后即使发布结果不确定也不复用；外部 owner 先 reconcile，再签新的 binding/grant。
6. 实际 `ProductionAuthorityVerifier` 的 lease 撤权和 publication final-use 撤权必须由同一个 authoritative owner 协调：撤权不能先对外确认成功，再发现本地 publication fence 忙。当前仓库没有这一 production adapter，所以单独接一个独立 final-use 对象还不能宣称闭合。

拟议接口只描述依赖，不是已编译代码：

```rust
pub struct RecoveryPublicationGrant<'a> {
    pub owner: &'a FinalUseAuthority,
    pub signed: &'a SignedFinalUseGrant,
}

// additive entry; exact binding is recomputed inside Memory
pub async fn open_with_recovery_guarded<V: ProductionAuthorityVerifier + ?Sized>(
    layout: &HeptaAgentLayout,
    requirement: CognitiveRecoveryRequirement<'_>,
    lease: &ProductionAuthorityLease,
    verifier: &V,
    publication: RecoveryPublicationGrant<'_>,
) -> Result<CognitiveStore, CognitiveRecoveryError>;
```

具体需要接线的位置是 `cognitive_store_recovery.rs` 目前调用 `publish_active_database` 的位置、`cognitive_store.rs` pointer prepare/rename helper、`hepta-agentd/src/production_writer_host.rs:266` 的 recovery 调用，以及 host 获得外部签名 publication binding 的输入。现有 `ProductionAuthorityVerifier::verify` 与现有 closure impl 可以不变；旧资格调用仍可编译，但不被默认为强语义生产入口。

如果真实 host 的授权体系无法使用现有 final-use owner，最小替代是新增 `acquire_publication_guard` 接口，返回生命周期覆盖最终检查与 rename 的 guard，并让所有相关撤权通过同一个 owner 排序。该方法应默认 Unsupported，绝不能默认执行一次 `verify()` 后返回空 guard。没有真实 adapter 时应保留这个 blocker，不用测试 `AtomicBool` 冒充实现。

### 过期语义必须单独说明

上述 guard 串行化的是撤权提交。它不会停止时钟，操作系统也可能在 guard 内暂停。如果策略要求“到绝对 expiry 后连已经进入的 rename 都不得完成”，单纯 RAII 或重复时间读取无法提供该硬实时保证。应由真实授权 owner 明确采用已有 final-use 的 entry/dispatch 线性化语义，或提供允许进行原子 effect commit 的权威服务协议；不能静默把原 lease 延长。此语义选择必须进入 signed scope 和部署契约。

## 5. 可复现的并发测试计划

不需要长 soak。使用两个线程和 channel/barrier 固定因果次序，测试 hook 以 canonical root 为键，避免并行测试互相阻塞。下列为应新增的实际 Rust 边界测试计划，本轮没有执行，也不替代真实 grant/revocation host 的集成资格。

| 控制 | Hook/调度 | 当前代码预期与修复目标 |
|---|---|---|
| 已闭合窗口 | 第二次 verifier 返回拒绝 | 现有测试应通过：pointer 不变，candidate 清理，AccessDenied。 |
| 暴露 V→P 剩余窗口 | 在 pointer 临时文件 fsync 后、实际 rename 前发信号；另一线程使测试 verifier 撤权并确认；再恢复 publisher | f9bad 源码允许 raw recovery 成功且 pointer 改变。它应作为当前失败的强语义回归，不能标记为 production exploit 已运行。 |
| 产品包装器限制 | 相同调度，通过 `AgentdProductionWriterHost::open_with_recovery` 进入 | 后续 live-verifier 检查应使 host 构造失败、没有 mutation capability；同时明确断言 pointer 已变，防止把“拒绝 host”误写成“未发布”。 |
| 撤权先赢 | 完成准备后，在 guarded admission 前允许撤权成功提交，再继续 | guarded admission 拒绝；没有 rename；pointer 不变。 |
| 发布先赢 | 进入真实 final-use effect guard 后暂停；同 owner 的 update_revocations 尝试更新 | 必须返回 DispatchInProgress，不能确认撤权成功；释放 publication 后重试撤权成功，序为 publication→revocation。 |
| lease/head 独立性 | 测试 verifier 撤权，但保持 local lease head 不变 | 说明本地 head equality 本身不能得知外部撤权；再以单独控制改变 local head，旧 handle 必须拒绝。 |
| binding 与单次性 | 改 candidate/cut/fence/owner 或复用 nonce | 签名/binding/nonce 拒绝；失败不更改 pointer。 |
| 过期与异常 | 注入受保护 clock 在 admission 前过期；callback 异常；rename 后目录 fsync 失败 | 过期禁止进入；异常释放 active fence；rename 后不确定保持 Indeterminate 且不删除可能 active 的 candidate。 |

测试应复用当前 `seeded()`、真实 `CognitiveStore::open_with_recovery`、真实 `publish_active_database`、现有 contracts final-use 测试支持；只有授权输入在 unit test 中是明确标记的 fixture。生产资格必须改用实际 host 的签名来源和撤权 API，记录其成功提交/Busy/拒绝次序，而不是将 fixture 的布尔值当作外部权威状态。

现有 contracts 已有 `synchronous_final_use_rejects_a_concurrent_revocation_commit` 与 `async_final_use_fence_survives_pending_and_releases_on_cancellation`，可作为复用原语的基线，但它们并不自动覆盖 Memory pointer callsite。来源：[final_use_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2a6bbca9876835fe395aef4f51b480aebf2a023e/codex-rs/hepta-contracts/src/final_use_tests.rs)。

## 6. 本轮可使用的完成状态

- 已闭合且不应撤销：checkpoint 后重新读取授权/expiry，并在明确拒绝时不发布候选。
- 已确认的边界：post-check 外部撤权与 pointer rename 没有共同 fence；后置 product writer 重验会阻止一部分 capability 获取，但不回滚 pointer。
- 有现成可复用原语：contracts final-use 的真实签名/nonce/guard；当前 recovery 尚未接线。
- 仍需真实来源：外部 production verifier、lease 撤权与 final-use owner 的同一权威提交协议、对应 host 集成并发资格。没有用 synthetic token 填补这三项证据。
