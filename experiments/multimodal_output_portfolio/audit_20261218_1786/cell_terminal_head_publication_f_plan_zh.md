# F：真实 terminal critic 的 owner 发布、文件重开与只读评价

设计基线：E `d8a26c1aac33956999375a1846f766b493e242ca`。本文只做接口与边界设计，未实现 F、未运行拟合或原生测试。F 延续 E 的单条 owner-derived、eta=0、固定 feature、selected-action terminal mean profile。

## 1. 直接复用现有 owner

- `hepta-agentd/src/shared_terminal_publication.rs`：V2 manifest 与实际 payload 绑定、完整 V1 compatibility manifest、`load_pinned_candidate` 与 `RevalidatingCandidate`。
- `shared_terminal_cell.rs`：发布前后来源复核、已提交后来源失败保留原 ACK、失败后关闭只读 consumer。
- `hepta-learning-artifacts/src/owner_service.rs`：`publish` 的 Prepared→PayloadDurable→RegistryDurable→WitnessDurable→Acknowledged、已有 writer fence、同 operation 恢复及纯历史 `acknowledged_publication_receipt`。
- `pinned.rs` 与 `owner_service.rs::revalidate_current_registry_view`：完整 manifest/快照/字节 pin、当前 registry 前缀及 eligibility、等待后的签署 head/owner/时间检查。
- `admission_v3.rs`：发布时绑定精确 withdrawal head；`closure_v2.rs::DatasetWithdrawalRegistry::admit_manifest`：后来使用时检查当前 dataset eligibility 与 manifest 有效期。
- 已有 `CellHeadPayloadPinV1`、head payload 编解码与真实 `CellHeadV1::evaluate`。

现有 tabular 包装固定了 TabularOperator 类型。F 新增 head 适配模块，调用同一 owner/loader；不另造 registry、签名者、lease、grant 或文件持久化协议。

## 2. 最窄模块与接口

在固定 E 的独立 sparse worktree 中新增 `cell_terminal_head_publication.rs`，作为 E 子模块读取其私有 `frozen/profile/numerical/source_after`。E 仅增 module/re-export 声明，行为代码不改；lib 仅增导出。必要时拆 binding/runtime，每个实现模块小于 500 行，测试独立。

建议四个入口，长参数列表沿 E 使用真实 owner 引用，不接受 caller-supplied validation boolean：

1. `CellTerminalPublicationDescriptorV1::from_attempt(&CellTerminalHeadFitAttemptV1)`：只接受 `attempt.result()` 成功，提供 exact payload、head pin 和确定 manifest 绑定供既有 authority 审核/签署；不重新拟合。
2. `AgentdSharedReplayHostV1::publish_cell_terminal_head_v1(attempt, cell, definition, learning, artifact_owner, request)`：校验 E 候选与现有 `LearningArtifactPublishRequestV1`，前后重新读来源，调用同一 `owner.publish`，返回原 ACK 与加载 spec。
3. `load_cell_terminal_head_v1(fresh_row, load_spec, snapshot_file, payload_file, cell, definition, learning, artifact_owner)`：从实际 owner 文件恢复完整 head；不要求原 fit/candidate/Published handle 仍在内存中。
4. `evaluate_cell_terminal_head_v1(model, batch, cell, definition, learning, artifact_owner)`：当前来源与 registry 检查后，调用原 head evaluate，返回 `CellHeadOutputV1`。

`LoadedCellTerminalHeadV1` 的 decoded head/cache/source fields 私有。这个包装只提供需重新检查的只读数值入口，不构成 action selection、FinalUse、CellUpdate 或 policy activation。

## 3. 确定的 manifest 绑定

使用 `ArtifactKind::Parameters`、`ProvenanceModeV1::DatasetDerived`。完整 V2 manifest 精确匹配：

- payload bytes、bytes digest、encoded size 与 candidate generation；保持已有 canonical head 格式，不增加第二种 head 编码。
- 唯一 `source_dataset_digests=[frozen.dataset.snapshot.dataset_digest]`；objective、normalization 与 E contract 相同。
- compatibility 绑定完整 E profile（contract 加 behavior/run/delay），覆盖动作顺序、prior、feature schema、单位与 generation。
- 显式 head payload V1 schema；head semantic digest、fit digest、statistics digest、原 prior digest 均进入 lineage。
- 专用 domain 的 source-closure digest，覆盖原 Decision sample ID、原 Outcome event digest、dataset、E profile、完整 Replay binding canonical payload/evidence/signature，以及 Memory policy/revision/support。不得只 hash target 数值。

复用 `decision_replay_binding_payload_v1` 与 evidence signing bytes 形成确定 fingerprint；真实性仍由 E/D 的当前 owner 检查完成。statistics digest 用原数值核重建，不重新求解。完整 V1 compatibility manifest 的 `support_digest` 必须是 V2 `manifest_digest`，不能换成 dataset/source/head/payload digest。

训练代码、critic runtime/device、producer、artifact ID 与时间窗由可信 host composition 提供真实声明并纳入完整 V2 pin。F 不从 gated worker receipt 推断 critic 的设备、CPU、RSS 或 working bytes。原 owner 继续核 producer 与 writer lease。

E prior 只是合法 CellHead，不代表已注册 artifact。F 首发 profile 只接受空 `predecessor_ids` 与 `rollback_predecessor=None`；prior/profile 语义 digest 进入真实 lineage，不凭空填写 artifact 前驱 ID。请求的 `expected_registry_predecessor_head` 则来自实际 owner 当前 registry，不能因为 head 首发就擅自填 ZERO。后续 artifact 前驱/回滚需独立的真实注册依据。

## 4. 发布与原回执保全

先做确定性 candidate/request/manifest 绑定，再调用 E revalidation。全部当前时间沿 E 使用真实 `authbus_ingress::now_ms`，不沿旧 tabular 的 `Fixed(request.now)`。等待后重新取时，发布前只更新请求的观测 `now`；admission、admitted_at、签署 CURRENT 及其他签署内容保持原样并由 existing validators 核验。

若来源前置检查失败，仍可用原完整请求做 `acknowledged_publication_receipt` 纯历史查询。已有 ACK 时返回结构化 `PublicationAcknowledgedSourceUnavailable { receipt, source }`，不能把已提交事实改说成未执行；查询不授予当前使用权。

当前来源成立时只调用一次 `owner.publish`；lease、CURRENT、withdrawal head、实际 payload/registry/witness/fsync 顺序全部交原 owner。F 不重签、不补 checkpoint、不换 operation ID。

发布后再次检查 Memory、当前 Ledger projection/Generator relation 与 Cell 历史。失败时保留原 ACK 与失败原因，不返回可用 model。owner 本身返回未知/恢复错误时保留原错误及 `recovery_required`；F 不自动重复训练、推理或发布。调用方保留原完整请求用于 ACK 查询与原同 operation 恢复。

## 5. 文件重开与完整进程恢复的边界

`CellTerminalHeadLoadSpecV1` 是调用方独立保留的 exact expected values，不是 authority token：包含完整 V2 manifest、head payload pin、source-closure/fit pins、预期 artifact-owner trust/storage/withdrawal scope。所有字段与当前 owner、manifest 和 fresh E row 对读。

E 的 private frozen/profile 尚未持久化；现有 artifact owner 也没有“仅给 artifact ID 即恢复全部 E profile、dataset receipt 和 Generator 签名”的接口。F 明确只实现 artifact owner/文件重开后的完整 head 加载，**不声称完整 daemon/process 恢复**。host 必须保留或另外取回原声明与签署输入，并通过 E 重新 freeze；不能从 payload 自报内容建立来源权限。

加载步骤：

1. 当前真实 owners 重新获得或复核 E row，重算 source closure，与 spec/manifest lineage 比较。
2. 核完整 V2/V1 manifest、预期 owner trust/storage/withdrawal scope；当前 dataset 必须仍 eligible。
3. 从 `owner.current_registry_view(actual_now)` 取 opaque current view，以 exact receipt 和独立打开的真实 snapshot/payload 文件调用 `load_pinned_candidate`。
4. 对读完整 registry manifest，以外部 exact head pin 调用原 decoder，权重与 bias 全部来自文件；不能从 payload 自报摘要生成 expected pin。
5. I/O 后重新读来源、重新取时并检查当前 owner view；通过 `RevalidatingCandidate` 的当前前缀/eligibility 检查后才返回模型。

发布 V3 要求 admission 的 withdrawal head 精确相同；后来 load/evaluate 检查当前同 scope 的 dataset eligibility，不把无关 dataset 的合法 withdrawal frontier 延长误判为本 artifact 失效，也不能忽略本 dataset 撤回。可复用当前 `owner.withdrawal_registry().admit_manifest(manifest, now)` 做纯检查。

## 6. 每次只读评价

先从 handle 取出 cache。Memory 撤回、Outcome 更正、Generator 关系失效、Cell 历史失败、时钟错误、withdrawal 或 registry 检查失败均关闭该 handle，恢复需显式重新加载。

来源异步读完后获取新的当前 registry view 和真实 clock；最后一次等待/I/O 后调用 `owner.revalidate_current_registry_view`。随后在当前 shared owner borrow 下，以 `cache.with_current` 执行同步且有界的原 head evaluate；generation/cell/encoder/width/output domain 与负 uncertainty 检查继续由原实现负责。

这些是顺序 current observations，不是跨 Memory/Ledger/Cell/registry 的分布式原子锁。数字输出不越过已有采用/FinalUse 边界。

## 7. 必要验收

- 复用 E 的真实 Cell/Memory/Ledger fixture 和原 artifact owner/签名 fixture，完成 fit→外部 authority 请求→真实 durable ACK；drop 原 attempt/candidate/owner，重开实际 owner 文件，复用明确保留的声明/签署输入重新 freeze，再从 snapshot/payload 加载。完整 head 与真实 evaluate 相同，driver call/训练次数不增加；明确这不等于全部私有来源已持久恢复。
- payload、dataset/source closure、head/gen/encoder pin、scope 或 V2 manifest 错配时拒绝；确定性发布前错误不得留下新 Prepared/registry 记录。
- 实际 Memory 撤回或 Ledger correction 后 load/evaluate 拒绝；原 ACK 仍可按原请求查询，不重新训练或追加发布。
- 已 ACK 后来源失败分支保留 exact receipt；未完成/未知 owner 错误保留原 recovery fence，不另建 operation。
- 当前 registry/签署 head/trust/storage 不符或过期，不回退旧 cached view；实际 payload 文件篡改被 owner-pinned loader 拒绝。
- owner 当前 dataset withdrawal 阻止读用；无关 dataset 的合法 frontier 延长保留本 artifact 资格。数值数据与凭证标为 fixture，不称自然媒体训练或生产 activation。

F 关闭 trained-head 字节的真实持久发布、文件重开与受当前来源约束的只读评价。训练预算 owner、完整费用计量、daemon wiring、多样本流、完整来源恢复以及 critic 到 actor 的接受/采用不在本块范围。
