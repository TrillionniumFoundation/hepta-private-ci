# 输入预约 Stage A 独立源码审查

## 结论与身份

在以下固定源码范围内，未发现 P0/P1 或阻断进入原生资格门的功能问题。此结论是只读源码审查；我没有运行编译、测试、格式化、fix 或任何 Ledger 写入，也没有修改作者的 12 个 Rust 文件。尚不能把“有测试代码”表述为“测试通过”。

- 作者工作区：`/tmp/hepta-learning-next-5362-v1`。
- 父提交：`266e3644dc02f13bfdf39193f2b6f9666780c788`；父树：`8eef45e88a9d909b04198aadab1bd15102257f61`。
- 原始草稿清单：`qualification/input_reservation_stage_a_20261204_5362/DRAFT_SOURCE_MANIFEST.json`，SHA-256 `b246339abaf1592ddf9e4edc798d58a46a7ec1c9ad628acc1846dd2855df78fe`。
- 清单中的 12 个新 Rust 源、1 个阶段说明及 13 个继承资格源均逐字节 SHA-256 / 长度匹配，共 26 项。继承资格不自动成为本次新组合的原生资格。
- 作者声明的原生初始树为 `23b7f899d9e112b366320fa31c11e2e4b840df77`；本审查核查的是清单锁定的实际文件与父版本差异，没有把这一未运行树称为已测树。

本次明确关闭的是“原 Ledger 完整历史中的预约唯一性、旧事件互斥和格式边界”这一子项。生产签名预约入口、真实 witness ACK 后首次 live token、一次 worker entry 和新完成事件仍属于后续工作。

## 一、永久索引与精确重放

`input_reservation_core.rs` 的 `validate_input_reservation` 同时检查永久 `decisions` 和 `input_reservations` 索引；这两个索引均由原完整事件链建立。任何历史 V1/V2 Decision 都会排斥该 episode 的预约，预约也会排斥另一预约。旧 `validate_decision`、`validate_authenticated_decision` 在既有检查前显式查询预约索引，完成反向排斥。

`index_record` 在预约成功追加时仅建立 episode → 原 record ID 映射。Revocation 和 Unlearning 更新其原有撤销集合，不删除预约或 Decision 索引。因此，更换 record ID、签名 key、预算、生命周期 generation 或 trust generation，均不会通过撤销而再次获得一个新的同 episode 槽位。

`prepare` 先规范化并计算完整事件摘要，再按 record ID 查原事件。字节内容完全相同的重放返回原 `IdempotentReplay` receipt，不执行新追加；同 record ID 改内容仍返回 `IdentityConflict`。只有不存在的事件才进入当前 head 与唯一性检查。这一顺序允许合法历史重放，包括预约后来已撤销的情形；它不表示当前授权，也没有创建执行许可。

`historical_input_reservation` 通过上述私有索引返回原链只读引用，显式允许已撤销历史。方法不返回 mutable record，不更新 head 或 witness，也不创建 token。该名字与注释清楚区分了历史事实和当前活动投影。

## 二、predecessor、冷恢复与 checkpoint

新增预约的 `context.predecessor_chain_digest` 必须等于 core 当前 head；空链唯一合法 head 是零。该字段本身还进入新事件的完整编码，因此不能在保持事件摘要的同时更改它。

`LearningLedger::from_snapshot` 从空 core 按序重新执行 append，并逐记录比较完整 `LedgerRecord` 及最终 head。它不会直接反序列化一个可由调用方指定的预约索引。

原 `DurableLedger` 路径未改动：回放在完整帧校验后执行 core.prepare，再要求 fresh Appended 和重新编码的完整 frame 与原 bytes 完全相等，之后才 apply；原 acknowledged anchor 验证和不完整尾部处理次序保留。新增事件因此参与原链重建，而不是独立维护一个可遗漏撤销历史的 sidecar 索引。

checkpoint 仅新增 event_kind = 10。构建仍先完整恢复 LearningLedger；验证仍重建后比较整个 checkpoint，没有把它升级为独立可信的“已用状态”。已撤销预约保留 entry 且 active = false，不改变永久索引。

新增真实文件测试在同一个原 DurableLedger 文件写入预约与撤销，再关闭、inspect、recover、exact replay、拒绝 replacement，最后比较整个文件 bytes 未改变。它是有区分力的冷恢复测试草稿；本审查没有执行它。

## 三、tag 10 编码与旧字节兼容

新 codec 与 encoder 逐字段顺序一致：record/episode、完整 context、Generator 身份及 trust/authentication 元数据均被编码；整型使用与现有格式一致的 big endian，StableId 使用原长度前缀和 Reader 校验。解码器维持严格尾随拒绝；所有严格前缀失败的测试覆盖也存在。

我作了两项精确静态字节比较：

1. 从新 `durable_codec.rs` 只移除新增的子模块声明及 tag 10 arm，剩余整文件与父提交完全相同。
2. `ledger.rs` 中十个既有 event encoder helper 与 `digest_chain` 的完整函数体均与父版本逐字节相同；tag 0..9 显式数值映射、原 event/chain domain 和字段调用顺序不变。

这证明此次 diff 没有改写旧事件 codec；不是另跑一套模拟 codec 的测试结果。旧 Decoder 不识别未来 tag 10 仍会拒绝，而新版按独立 arm 解码，没有旧 Decision fallback。

新 context 的 request/run-context 长度各为 1..65536；不将这两份原 bytes 复制进 Ledger 事件。固定元数据和有界 IDs 不扩大原单事件 64 KiB 门槛，也未扩大账本 record/byte 限制。七 owner 完整输入、运行总 RSS 和原输入真实性都不在此长度检查的保证内。

## 四、数据集、episode、unlearning 与 Memory Replay

`production.rs::derive_dataset` 未修改，仍只由实际 active AuthenticatedDecisionV2 选出 episodes，之后只收集相应 Decision、AuthenticatedOutcomeV2、CreditBatchV2 的 event digests。新增预约既不能单独令 episodes 非空，也不进入旧 source-record 集合。

`protocol.rs::LearningEpisodeV1::from_snapshot` 仍要求 active authenticated Decision 和完成 Outcome。预约未进入 decisions 索引，旧 Outcome 与 Credit 也不能借预约满足其前置条件。新增测试对此检查了 Outcome 拒绝、无 active authenticated Decision、episode 转换失败和 dataset freeze 失败。

预约可被普通 Revocation 撤销，但新 `validate_unlearning` 显式拒绝其作为 dataset→artifact Unlearning source，避免预约元数据被错误当成训练来源。RetrievalAssignment 仍属于独立输入事实，允许在同 episode 预约前后存在，没有被错误加入 Decision 永久索引。

Agentd 新增 `verify_decision_replay_bindings_v1` tag 10 显式拒绝分支；原 `DecisionReplayBindingV1::for_decision` 只接受 AuthenticatedDecisionV2 的 typed guard 保留。普通调用者不能因为已有一份 Memory Replay access，就将预约变成旧 Decision relation。

新增集成草稿确实使用 CognitiveStore/SQLite Source、Memory revision、当前 Replay grant 及 revalidate_shared_experience，随后把原 pure core 链上的预约传给 for_decision，精确断言拒绝，且保存原 snapshot 不变。

一个非阻断覆盖限定：这个新增集成案例直接击中的是既有 for_decision typed guard，尚未直接执行此次新增 verifier 的 tag 10 arm。该 arm 在源码上明确拒绝，正常原 dataset producer 本来也不产出预约来源；因此目前未发现功能漏洞。但资格描述应限定为“真实当前 Memory Replay 不能通过 typed relation constructor 将预约解释为 Decision”，不能把这一个案例写成所有 public verifier 路径都已动态击中。

## 五、认证、owner 绑定与下一阶段必须保留的约束

这里的 `AuthenticatedInputReservationRecordV1` 是公开 pure-core 数据。非零 authentication_digest、Generator 字段、trust generation 和 profile 摘要检查不构成验签；作者模块与 README 已明确说明。没有新增生产 LedgerWriter append 入口，DurableLedger 的原 raw append 仍为 crate-private；历史 qualification-only 写口没有因此成为生产入口。

`context.ledger_binding` 当前只进行非零结构校验；它没有在 pure core 中与一个真实 owner 的绑定作认证比较。原 DurableLedger 继续验证自己的 header binding，两个层次不能混称“已验证同一真实 Ledger owner”。后续生产 writer 必须将来自同一 owner 的实际 binding、RunStart、capture、snapshot、budget、lifecycle、当前 trust/Generator 一并核验，再按新的签名域追加。

同样，序号非零、scope/context 摘要和 predecessor 正确，只证明记录在这个有效纯内容链中的结构一致性；不能证明没有更早执行过物理计算。全局跨恶意机器 exactly-once、原 owner 路由、独立不可回退 witness、真正 worker 入口消费和 UNKNOWN 不重铸 live permit 仍需后续整条私有路径。

旧 ACK-only recovery 仍仅支持原 AuthenticatedDecisionV2 / AuthenticatedOutcomeV2，其他事件返回 UnsupportedOriginalEventKind，没有把新预约自动当作可重铸权限的旧事件。对未来预约的 ACK-only 接线必须另立协议，不应删去这一 guard。

## 六、资格建议与审查范围

当前无需要在进入原生门前强制修复的 P0/P1。按原计划运行 Learning Ledger 项目和 Agentd decision_replay_binding 集成目标，能够覆盖新增 enum 对两个实际项目的编译与行为影响；保持 retries = 0，并保留初次失败及修复身份。此次只读审查未新增或要求任何长任务，也没有启动额外全工作区回归。

若 fmt/fix 改变公开 API 或行为，需要对其真实 delta 复审；仅机械格式变化可以通过固定来源和逐字节差异明确关联。原生结果和最终源绑定应由唯一 gate owner 出具。

### 实际审查的 12 个新 Rust 文件

| 文件（相对仓库根） | SHA-256 |
|---|---|
| `codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs` | `a3b761fee9c40f4a13e9431ec486dba3d0e66bf892739df55fe30a8bcc9d6777` |
| `codex-rs/hepta-agentd/tests/decision_replay_binding.rs` | `87ca1870d2d15dabe5679ad05c5f87964314e13802342ab0e6498e99357d91b2` |
| `codex-rs/hepta-learning-ledger/src/checkpoint.rs` | `7a4cec4051931f61f68f12554a8b2d0328ff937cc4a1ee14eb9b293cce33eae9` |
| `codex-rs/hepta-learning-ledger/src/durable_codec.rs` | `d83ccf7f21951bbece3f81a90f6f6dca33870316b6b6dcd3739e5e23368b5ee0` |
| `codex-rs/hepta-learning-ledger/src/error.rs` | `c7a96d11f85e06d7a3ea1b48ecdf44a7e81bff9c1268578e1f0ca0a4d19ced0d` |
| `codex-rs/hepta-learning-ledger/src/input_reservation.rs` | `246082848a527540d7780e083474405bca33b35c199a5a26aa0f4092a28e9b36` |
| `codex-rs/hepta-learning-ledger/src/input_reservation_codec.rs` | `5722ce4587b0a6fc6a121014fd2ba39b5ae9fa280b8e86a916f40e0eabccc56b` |
| `codex-rs/hepta-learning-ledger/src/input_reservation_core.rs` | `705cf984f6bc6a83d40effd55bcbf8d211c5fd5805b88ccc164eaf94a1d38698` |
| `codex-rs/hepta-learning-ledger/src/input_reservation_tests.rs` | `fad2828d804a5af5239b6e35372f1abcb11fea37edeb0cb3651f361d866b1d38` |
| `codex-rs/hepta-learning-ledger/src/ledger.rs` | `837506b94921540fe1fc5a3b4f6c2c87d75365afe2115a69511b56ffce3507da` |
| `codex-rs/hepta-learning-ledger/src/lib.rs` | `d9af618028903287cad71c2df3f442cc86c6e112ffdc9954680015c9499dd565` |
| `codex-rs/hepta-learning-ledger/src/model.rs` | `c99ace454b3b1bf91c3613571a8773b82e4e1e72b6fec77bfde77b9d61fdc2c9` |

### 保持原字节的关键下游来源

- `production.rs`：`dbeed43a3393711f4ffe757e5127f9937be6820153fbd8008f95a0ee08f46db6`。
- `durable.rs`：`95123272b49326c1a485792e954f8aee8cc5f94af1654ca41e7dcbaa7bd19023`。
- `protocol.rs`：`cf455d3595ff482a53c541bc5af378601a143ff79b133da1631c6bb81a493a58`。
- `dataset_receipt_v3.rs`：`534799c43eb6cab7ede909139338efdd38fc024611284160b2959f9342980c78`。

以上四个文件均已对父提交作完整 byte equality 比较。报告只记录这个固定草稿的审查结果；没有继承 Circuit 或 SourceSet 阶段的测试资格。
