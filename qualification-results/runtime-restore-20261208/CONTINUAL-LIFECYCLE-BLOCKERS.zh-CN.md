# 跨会话持续学习：期限、历史来源与当前权限

状态：2026-12-08，源码设计审计；本文件不修改任何底层权限契约，不表示新协议已实现或通过。直接核对的 readout 源码 epoch 为 `64ab770c417d7103f68be0ec5dbdb1c884af2e6b`。父线仍在独立执行固定原生 gate，不能把本设计混入该测试结果。

## 1. 当前结论

**目前的正常 readout 路径尚不支持全部原始授权到期后的跨会话持续进步。** 新 source session 只把旧成功 Replay 作为不可变前驱，再签发一个新的、有界、明确的使用授权；它不能跨越当前 namespace、Memory authority、Artifact issuer/CURRENT、祖先 manifest 和旧 producer credential 的所有有效期。即时完成 gen2→gen3 只能证明一条生命周期内的参数接续。

参数原件与“此刻允许训练/推理/采用”的授权必须分开保存与验证。签名到期不应删除已经发生的事件或参数历史；但保存了历史不能推出当前仍有使用许可。当前实现宁可拒绝，尚未提供完整的跨 epoch 历史认证与重新授权协议。

## 2. 已经分开的时间与仍然混合的约束

| 对象 | 当前实际实现 | 到期后现状 | 不允许的替代办法 |
| --- | --- | --- | --- |
| PROGRAM 的原 Observer/Generator 事件 | 原字节、原签名、真实 Ledger ACK、完整 Memory/citations | recorded 入口可以免旧操作签名的 60s 使用窗口，但仍要求当前信任和旧 credential 有效 | 把旧 `issued_at` 改为今日或重签历史执行 |
| 原 Dataset freeze | `VerifiedRecordedDatasetFreezeV1` 持原 receipt、原证据及实际 ledger binding | 原操作 TTL 可为历史；旧 producer 当前 expiry、trust、role 和 active source projection 仍必须通过 | 改旧 producer / expires 保持原 Dataset SHA |
| 每次 source Replay | 实际 Host Pending→SQL latest/MAX→Current，exact predecessor 与全历史 tombstone | 新明确 session 可从已到期但未撤回的旧 policy 描述追加下一 revision；还要求 Memory 与 authority 当前有效 | first-grant 覆盖旧 revision、调用方反序列化 use、自报 CURRENT |
| ModelUse / ModelUpdate | 两个独立实际 Registry lease，实际 callback 内最后源时间复验 | 到期后拒绝；新会话应分别签发新身份/新绑定的 lease | 延长原 lease、把旧 receipt 变 token |
| Artifact payload | 完整原参数、父 payload、全部来源与训练返回 | 可保留历史 bytes；旧 expired manifest 不再满足当前 owner/closure 门 | 把同 bytes 重新声明 authored-zero 或删祖先 |
| 研究 namespace | 固定原 root、IDENTITY、generation=1、外部 pin 与独立 floor | 原 root/credential 最多 1h；正常 `open` 拒绝新的 generation 或修改过的 identity | 重新 create 同目录、改 pin、重置 trust/witness/clock floor |
| 旧 readout 的数值 use | actual Memory、Ledger current cuts、Artifact/current/withdrawal 与 ModelUse | 旧源或任何祖先不满足现有门则拒绝 | 只看 payload SHA 或最后一代的新 Dataset |

“60s Dataset”需要精确表述：60s 是当前普通 Evaluator **操作签名**的窗口，`DatasetSnapshotReceiptV3` 自身没有一个独立的统一 60s TTL。receipt 内有 producer credential 的完整有效期；recorded API 目前也检查这个 credential 当前有效。

## 3. Ledger 的具体阻断

直接依据：`hepta-learning-ledger/src/{recorded_dataset_evidence.rs,recorded_dataset_writer.rs,recorded_observer.rs,dataset_receipt_v3.rs,production.rs,trust_distribution.rs,signed_evidence.rs}`。

1. `VerifiedRecordedDatasetFreezeV1::authenticate` 用原 `evidence.issued_at` 验原签名，再 `revalidate_owner_context` 复验真实当前 owner。`revalidate_current_owner` 又查实际 binding、原 Dataset 的源记录当前仍 active、原 prefix ACK 与完整 backend/witness。它不授 Replay/ModelUpdate。
2. `RecordedDatasetCurrentCutV1::recheck_current_time` 明确调用原 producer `validate(now)`。旧 credential 到期会拒绝，即便事件历史与参数文件完全完整。这是现有合同，不能偷偷放宽。
3. `DatasetSnapshotReceiptV3` 的 digest preimage 包含 producer 的 principal、credential chain、key、scope、authority epoch、authenticated_at、expires_at。给同源换当前 credential 会得到**新的** Dataset identity，不能把原 D1 digest 偷换成新 D1。
4. 历史 Observer 与 freeze 的原签名目前由**当前 verifier**在原 issued 时点验证。即使新 distribution 合法激活，新的 activation window 未必覆盖旧 issued；完整 trust/role/credential 的改变也会使旧 recorded opaque 失效。此外 opaque 原 token 自己保留的 `activation_window` 也在每次 `revalidate_owner_context` 要求当前有效，不能靠保存旧 opaque 跨过原 window。这是一个必须显式版本化的跨 epoch 阻断，不是缓存失效问题。
5. `LedgerWriter::rotate_trust` 已存在正式同 root 的 successor distribution 入口，调用 `activate_learning_trust(..., Some(previous), now)`，要求 generation 恰好+1、authority epoch 不倒退、有效 root、scope 与签名正确。它并不实现 root ceremony，也不保证旧 opaque 可以跨 trust 使用。
6. `activate_learning_trust` 将 root 的有效期/撤回纳入 root digest。旧 root 过期或改字段不能原地续命；不同 root digest 会得到 `RootRotationRequiresCeremony`。本次没有找到可供当前 research normal CLI 使用的该 ceremony 实现。

## 4. 正常 research factory 的额外阻断

直接依据：`hepta-agentd/src/{research_learning_identity.rs,research_learning_namespace.rs,research_readout_source_parent.rs,research_readout_artifact.rs,research_readout_source_originals.rs,fresh_goal_error_source_history.rs}`。

原 namespace 的 `IDENTITY` 同时承诺稳定身份与一次有界 enrollment。当前外部 pin 强制 generation=1，scope/binding 又依赖完整 identity digest；因此不能简单修改 identity、换分发并继续把原 ledger 当原 binding。原 trust、clock 与 witness 都有独立持久 floor，缺失或分叉必须拒绝。

`same_parent` 对原 source session 的 parent observation 要求除观察时间之外完整相等，包括原独立 floor/current authority 描述。合法的 authority successor 也不能在这里被当成原相同 observation；新协议需要保留原 observation 并明确证明 authority 连续性，不能删比较项。

当前 source successor 明确只接受已完成的 V2 session 及同一个 gen2 parent。V3 session、gen3 parent 以及 gen4+尚未实现完整 decoder/authorization 路由。数值 V2 容器能够有界递归保存父参数，不等于正常 source factory 已具任意代续接能力。

Software feedback Memory 的原 `valid_to` 为 `None`；这与 Tool 接收时设置的有限 Memory retention 不是同一语义。即便软件正文未过期，整个 Memory authority 的短 lease/revision 与 normal factory 的打开规则仍是单独门槛。Tool 的已过期原正文不能因本软件路径较宽就继承新权限。

## 5. 建议的新协议必须保持的四种事实

下列名称是设计占位，不是已存在 API，也不能供调用方自行构造 opaque token。

**历史真实性 `RecordedSourceHistory`**：保留原完整签名、原 root/distribution/enrollment、原 issued 窗口、原 Ledger binding、原 ACK prefix 与原 source bytes。由真实 owner 从有独立 floor 的历史链重建；验证原签名确实在当时有效，不能用调用方选择的任意旧 trust 文件。

**当前来源资格 `CurrentHistoricalSourceAttestation`**：由此刻合法的新 authority 明确签发，绑定原历史 identity、当前 Ledger 活动投影、完整 correction/revocation/withdrawal 前沿、当前 trust generation、消费 scope、session 和短 expiry。它陈述“现在允许对此已核历史来源进行这个用途”，不重签历史执行、不增加新实验/科学 N。它不能越过任何真实 terminal tombstone、Dataset withdrawal 或已被明确否定的历史来源。

**当前资源授权**：实际 Memory read/Replay、ModelUse、ModelUpdate、Artifact writer/head、Selector/activation 各自仍需独立当前凭证与原 owner 的真实入点。历史证明不转换成这些 token；一次当前 attestation 也不等于整个训练计算不可撤回。

**完整参数来源**：原模型/payload/manifest/Dataset IDs 永远不重写。若重新冻结相同历史记录得到新 Dataset identity，必须同时保存原 D1 与新 attestation/D2 的完整关系；子模型仍承诺全部实际历史训练 Dataset，并逐一解析当前撤回。不能只保留新叶节点来遗忘旧数据权利。

## 6. 最小可审开发顺序

1. **先证明旧对象会正确拒绝。** 固定一个新的普通 namespace，完成参数/ACK 保存，实际等待短源或 credential 到期，确认旧令牌 0 数值/0效果；从 read-only 原件仍能完整恢复参数与原事件事实。这不改变当前契约。
2. **稳定身份与有界 authority epoch 分开。** 为后续版本设计 immutable namespace/ledger/storage identity 与独立 current enrollment envelope。迁移必须承诺原 V1 identity、所有独立 floors 与实际 backend/witness；不是新 genesis。当前 factory 不改字节即可先拒绝未实现迁移。
3. **实现明确授权的连续性 ceremony。** 同 root 尚有效时可复用原 `rotate_trust`，但必须有持久 distribution history、独立 generation floor 与崩溃恢复。若所有原 root 权限已到期，只能依据另一个仍合法、外部明确信任的 continuity authority 或经正式外部授权的 ceremony；旧过期 key 自己签一份新窗口不够。当前系统没有此入口时保持 HOLD。
4. **增加窄历史验证类型。** 使用原历史激活链验当时事实，再由实际 current issuer 产生新的 source attestation；与 `VerifiedRecordedObserverV1` /原 freeze API 保持类型隔离。加入同 key 不同 credential、旧 root revoke、改历史 trust、不同 ledger ACK、trust rollback 等真实反例。
5. **Memory authority 与 Replay successor分别推进。** 新当前 authority 与新使用 session 均要绑定同一真实 store/owner/cut；旧已撤回 policy 永远不能续。有限 retention 的 expired Memory 不通过 use-session 自动修改，须在真实 owner 权限下另行明确处理内容保留合同。
6. **Artifact 采用新的明确生命周期版本。** 完整历史 ancestry 继续承诺原 manifest/payload；每次新使用核实际 signed CURRENT、最新 withdrawal union 与当前授权。旧 V2 的 `expires_at` 继续按旧语义检查，不能通过把字段解释成“历史”绕开；新版本另给当前可用性证据。实际 publisher/reader均需独立类型门。
7. **才做跨进程 gen3→gen4 与新任务使用。** 同一稳定模型族、完整父参数、不同已授权 session、当前所有祖先来源、原预算，保留旧任务能力与全成本。连续学习与正式采用分开验收；独立校准/收益证据不由 lifecycle 成功替代。

## 7. 最低验收矩阵

| 实际场景 | 必须观察到的行为 |
| --- | --- |
| 旧 operation 签名到期，原 credential/root仍有效 | 原 recorded 历史可读；新的操作仍需新签名与新权限 |
| 旧 credential 到期但无正式跨 epoch 授权 | 当前使用拒绝，参数/事件原件不改 |
| 合法 authority successor，原数据未撤回 | 新协议可给新的有界 source use；原签名/expiry/revision原样保留 |
| 已 revoked 的 Replay、Memory tombstone或Dataset withdrawal | 新 session/新 credential也拒绝，不复活 |
| 只有叶节点新的 Dataset有效，任一祖先撤回 | 新模型当前使用拒绝，完整模型历史保留 |
| 旧 alias pin/旧 trust generation/未ACK backend进度 | 拒绝；不能使用缓存 current 或新的空 witness |
| 实际数值/发布已返回后后置撤回 | 保留原标量/steps/成本/ACK，当前可用性拒绝，不盲重试 |
| 新 generation 本体完整但 current证明缺失 | 可作为 unadmitted 历史原件读取；0数值/效果/采用权限 |

这里没有把延长 TTL 作为修复。短使用窗口本身可保留；缺少的是可恢复的稳定来源历史、正式 authority 连续性与每次用途的当前授权之间的完整接线。

## 8. Artifact 独立复审补充

`LearningArtifactOwnerService::acknowledged_publication_receipt` 与 `acknowledged_pft_publication_receipt` 是实际可复用的历史原 ACK 读取接口；它们不是新的当前 candidate 权限。`ArtifactOwnerCurrentReaderV1` 发现历史 CURRENT 时按原 issued 时点验证历史记录，最后那个 head 仍须通过真实当前 signer/时间/floor。当前 gen3 cold 与 `source_parent` 又逐个检查祖先 manifest 的 created/expires，不能只刷新最后一次 Replay 来绕过它们。

`owner_current_reader.rs` 的历史链按 `witness.predecessor_head_digest` 分组，某一 predecessor 有多个候选就报 `CurrentHeadFork`；路径沿真正 registry chain digest推进。因此反复为同一不变 registry digest 签更晚 expiry，不是已经可用的无限续期机制。新版本 current-use 需要自己的单调 authorization epoch/nonce/independent floor，明确绑定不变内容 frontier、真实当前 authority 与全部祖先/Dataset撤回闭包；原 publication ACK、CURRENT head和V2 manifest都不回写。

独立只读复审没有发现当前 gen3 publisher/cold 新增的 ACK 丢失或 RefCell重入：publish在 actual source/writer最后时间门后直接调用原 owner，archive/floor/artifact/source各 Result保留；cold确实核原root、完整父payload、三份fullV2与独立CURRENT/floor。这个结论只是源码审计，不能代替父线尚待执行的真实门禁，也不能提升为跨期授权已实现。
