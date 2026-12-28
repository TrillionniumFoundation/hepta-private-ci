# gen4 持续训练的最小真实接缝：只读设计

基准：Stage9 本地交付 4a960166a2db059433eb60dc6aae7bcdfac9ff40，codex-rs tree 2594fa38a5625e9fe744d445882c08b92435a6f9。本文件是源码设计审查，尚不主张 gen4 已运行。本轮 read-only 源码副本在 gen4-readonly/；Stage9 最终源在 source-authority-20261207/evidence/final-source/。

## 要证明的单次推进

真实已签 A+B 的 gen3，在新 CURRENT 下由 A/B 原 owner 分别授权；新来源 C 另有当前 Replay 和 exact ModelUpdate。用真实 strict journal / learner 做新 fit，形成 gen4 的实际 publication 与 ACK。丢弃易失 publication / prepared objects 并重开原 journal / Artifact owner 后，使用 gen4 必须取得 A/B/C 三个原始 registry 的现行 ParentUse；独立撤销任意一个都拒绝模型回调。

这只证明两来源 gen3 → 三来源 gen4 的一次继续训练，不证明任意深度、任意起点、跨用户、跨机或者 Foundation Model 泛化。

## 当前源码中明确挡住它的地方

| 接缝 | 实际源码与限制 | 为什么不能绕开 |
|---|---|---|
| 预览工作之前的权限 | cognitive_current_cut_aggregate.rs:65–72 要求非零 exact successor_work_digest；cell_head_source_authority_consumer.rs:149 起的 with_parent 复核该 work。 | 原 strict preview 又必须先读 parent 和新来源。填一个自造 work 先取 ParentUse 再换真实 work，会改变授权对象。 |
| Prepare 仅支持单来源 | cognitive_current_cut_parent_preparation.rs 的 CellHeadParentPreparationEntryV1 保存一个 CellHeadParentUseOriginV1；cell_head_prepared_successor.rs:63 的 prepare_successor 只实现在普通 CellHeadPublishedShadowV1。 | Stage9 的 CellHeadSourceAuthorityShadowV1 故意不暴露普通 shadow，不能拆掉 A/B wrapper 去走 B-only Prepare。 |
| 原 metadata + 新 Replay 的混合锁 | hepta-memory/shared_experience_origin_replay_pair.rs:29 只接一个 SharedOriginOwnerV1 和一个 SharedReplayOwnerV1。 | 全 metadata helper 虽可多来源，却不能产生 fresh Replay entry。简单嵌套 A/B 两锁再拿 C 会丢失统一 Current/SQL 排序及总预算。 |
| Host 联合 borrow 固定两域 | cognitive_current_cut_derived_pair.rs 的 CellHeadParentReplayEntryV1 只有一个 parent entry 与一个 fresh entry；aggregate entry 只收两份 metadata。 | 新 fit 的每次 source / ModelUpdate 回读都必须继续检查 A/B；不能把两次独立成功或一个聚合 bool 拼成三 owner 当前性。 |
| 私有 PreparedWork 固定普通 origin | CellHeadPreparedSuccessorV1 保存普通 parent origin / request / private strict preview；run_prepared_successor 只接上述二域 pair。 | 外部 JSON 无法合法构造 preview 或替换其 parent/work；应新增 aggregate prepared type，而非给旧 type 公共字段。 |
| 完成与 publication 明确固定 gen3 | cell_head_source_authority.rs:65 拒绝 generation != 3 或 closure.len != 2；domains() 返回长度2；seed 只证明固定 gen1 和第一次 gen2 completion。 | 改常量不能证明 A/B 的义务在下一代仍完整。新 child 必须从已验证的真实 parent descriptor 获取 A/B，再追加当前 C。 |
| Signed profile 固定 two-domain | cell_head_artifact_publication.rs:232 的 source_authority_root 分支固定 hepta.cell-head.source-authority-two-domain.v1。 | 不能把三来源根塞进两来源 schema。应显式增加私有 ThreeDomain commitment variant，保留旧 bytes/profile 语义。 |
| 后代使用仍固定两 leases | CellHeadSourceAuthorityEntryV1 / AdmissionV1 用 [lease; 2]，postchecks 也固定两份。 | gen4 最后一次读必须真正检查三原 registry；不能只证明 C 的本次训练合法或只复用 A/B 的旧 grant。 |

## 可直接复用的 Neuron 接口

CellHeadSourceSetTrainingJournalV1::preview(learner, request, binding) 从真实 learner material 构造不可 Deserialize 的 CellHeadSourceSetTrainingPreviewV1；输入包括 parent artifact、binding、CellUpdateRequestV1、strict source rows、source grants 和预算。preview 的注释已要求读 parent / 数据及预处理时具有当前授权，未来 ModelUpdate 不追认这些前置工作。

admit(...) 重新生成 preview、回读每个 fresh source、取得 exact ModelUpdate，写 admitted intent；permit.run() 再次回读实际 source / model update，在原授权回调中运行 learner 并写 completion。with_completed_readback(...) 只能读原已完成的 journal，返回值不是新授权。

CellHeadMemoryReplayEntryV1::require_training_preview 精确检查 parent generation 和 next generation、实际 rows、target、fresh grants。with_additional_current 允许真实 Host owner 加入一个私有当前性检查，之后每次 fresh source / ModelUpdate 使用都检查它；这正是把 A/B 当前性嵌入 C 训练回调的复用点。该能力是 crate-private，不能开放为调用者传布尔。

因此这条固定 14/2 qualification 的 gen4 本身不需要改 Neuron 求解器或训练 journal；需要补齐 Memory / Host / Artifact 之间的授权组合。Root 的 1024-feature dual ridge 是独立数值 profile 任务，不能与此权限资格混成一个 PASS。

## 最小可独立实现的阶段 M1

增加 Memory 的 with_shared_origins_replay_v1：

- 输入：consumer、fresh Replay purpose、非空 inherited metadata owners slice、一份真实 fresh Replay owner、一个总预算、同步 callback。
- 总 source grants <=16、内容 <=16 MiB、elapsed <=30秒；每个 inherited origin 精确匹配其原 owner / consumer，每个 fresh expected use 精确匹配原 owner / consumer / Replay purpose。
- 所有 DB 必须 canonical、regular、single-link、不同 dev/inode。按所有 (agent,path) 一起排序取得 BEGIN IMMEDIATE，不能分成旧来源锁与新来源锁两轮。
- 在同一 deadline / remaining-content 预算下，旧来源只读当前 metadata，新来源真正 read_evidence；callback 接收到按输入索引保留的 metadata entries 和真实 SharedReplayConsumerEntryV1。
- 每条 inherited metadata、fresh Replay、release 的后验分别返回，已进入的 callback outcome 不覆盖。所有错误与 elapsed 超时保留。
- 不签发 Prepare / ParentUse / ModelUpdate，不延长旧 Replay，不制造模型谱系。旧 single-origin pair API 保留。
- 新 production 文件约 180–240 行；出口改动十余行；测试独立文件。此阶段可单独编译/测试并安全 review，没有 Agentd/Neuron/Chain 变更。

必要实际测试：三 DB 正路径；A/B/C 各自独立撤销；A/B 真正到期的旧 Replay 不可用而 metadata 仍可被后续独立用途检查；三份合计内容预算；别名/重复 DB；输入顺序不同的并发 writer；deadline 后返回值和所有独立 postcheck；callback 内禁止异步 writer reentry。测试应重用真实 SQLite fixture，不模拟权限 bool。

## 随后的 Host / Artifact 阶段

H1：单独的 aggregate Prepare purpose。A/B 两原管理员各签完整已签 gen3 origin、preparation intent、consumer、CURRENT、资源 bounds；不授予训练。原 tagged child ACK 和 descriptor under current Artifact 仍要核验。联合 A/B Current + C Replay Current / metadata writers 采用同一全排序与总 deadline。

H2：新的 private CellHeadSourceAuthorityPreparedSuccessorV1。只可由 H1 callback 调原 strict preview 创建，保存完整 gen3 origin / root / selected CURRENT、真实 preview、准备 lease digests。释放锁后，A/B 分别为该 exact work 签新 aggregate ParentUse，C 为原 strict preview 签 ModelUpdate；重新获取全部 owner，再消费 prepared 值一次、重算实际 preview 精确相等、原 journal admit/run。旧过期 grant 不续命。

H3：从真实已验证 parent descriptor 生成三来源 child commitment。必须 child obligations = parent obligations A+B 的完整有序继承 + fresh C 原 owner/origin，绑定 parent manifest/root、candidate artifact/binding、completed-use 与 gen4。C 若与 A/B 同 owner/数据库或重复来源，首轮明确拒绝，不先发明合并语义。引入独立 ThreeDomain signed profile；普通 Completed / Published 提取口保持私有。

H4：真正三原 owner 的 gen4 使用。每次三个 registry 分别新签绑定完整已签 child、consumer、work、CURRENT 的 ParentUse；重开原 Artifact owner/journal 后从实际 ACK 恢复。只做三路读取而未先通过 H2 的 fresh gen4 fit，不计为本目标闭合。

每阶段都保存 frozen contract、实际 source identity、所有 failed attempts、真实 runtime logs。只在最终完整路线跑新三来源谱系后声称 gen4 接缝闭合；M1、H1 或类型编译通过都不是替代证据。

## 最终资格必须包含的负控

1. A/B 的 Prepare 不能当 ParentUse，ParentUse 不能当 C 的 ModelUpdate；缺一个原 owner grant 即拒绝。
2. preview 后更改 work、CURRENT、consumer、parent bytes/root、source order 或预算，必须在 fit 之前拒绝。
3. 同一 private prepared work 不可重复 admit/run；原 journal 的 admitted/unknown/completed fence 保留。
4. gen4 真实 ACK 的 C-only、A+C、B+C 恢复均拒绝；删掉任意 inherited A/B 也不能重签得到同一个合法 root。
5. 干净独立谱系分别撤销 A、B、C，另外撤销 baseline / gen3 parent Artifact，确认正确边界在模型 callback 前拒绝。
6. callback 内原 lease revision 变化不能抹掉已经进入的结果，所有来源后验独立可见。
7. 旧 Current 或旧 aggregate lease 在 Artifact registry 前进之后不能自动继续使用 gen4。
8. 原 owner/journal 恢复必须依赖真实保存记录；只重建 serde 描述或复用易失 Published 不算恢复资格。

当前未改 gen4 生产源码。M1 是可安全独立推进的下一最小阶段；完整 gen4 仍待 H1–H4 的真实集成。
