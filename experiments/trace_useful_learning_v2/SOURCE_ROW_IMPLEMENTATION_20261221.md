# Source-row 实现说明：真实 Replay 到原生 Cell readout

日期：2026-12-21。本文记录新增实现及实际测试证据；历史文件 `SOURCE_ROW_INTEGRATION_AUDIT_20261221.md` 保持原样。

## 1. 已闭合的具体断点

本轮已把一个真实 Memory Replay revision 的数值观察、冻结 Ledger 中原始认证 Decision 的选择、原生 `CellHeadRidgeLearnerV1` 拟合，以及现有 artifact owner 的发布与读取接成一条受检查的路径。
最终语义修订 v4 的 Agentd 集成目标实际通过 **15/15**。此前 v3 的 Intelligence 全部 library 测试实际通过 **100/100**；其后 Intelligence 仅有已复核的机械整理。两项均为退出码 0、跳过 0，但 **100/100 是 v3 的执行记录，不是 v4 的重跑结果**。
这比离线矩阵与 fitter 的数值互操作多验证了来源、撤回、发布、历史 ACK、owner 关闭重开与实际 payload 字节回读。

本轮实现严格限定为：**一个当前 Replay revision + 一个冻结 Ledger dataset + 固定 identity encoder + 确定性零 prior + 一次 action readout 更新**。
它没有实现任意外部 agent 轨迹接入、持续多代训练、全模型训练或 PoUW 的效用证明。

| 版本标识 | 值 |
|---|---|
| 准确源码基线 | `69be5a4083944f4bed5c1cc6077933b006afd23b` |
| 实际通过测试的 candidate-v3 完整补丁 SHA-256 | `46f828587092336560b2157436c3600b783d22f93104f4c349734d9051848c34` |
| 基线验证 | 原 Agentd `decision_replay_binding` 7/7 |
| v4 送测完整补丁 SHA-256 | `ad5442ff39f08a4685a9759e8a31cf6ee9e6cfe63393d47cbfd3124c738fdb54` |
| v4 实际测试的完整 Git tree | `e5954bba0d96985c284ced7a3e985aadcd26ede8` |
| 最终整理后完整补丁 SHA-256 | `530ef448a3626318f8db3dc2192e305e3a5837cc3b0d3f3391264ff369b2a86e` |
| 最终整理后完整 Git tree | `5dd083b3898d8160eb4eb46a186013dad83f0546` |
| 版本关系 | v4 通过后仅一个测试文件换行/尾逗号整理；15 个文件字节未变。独立历史 v3 记录另保留。 |

## 2. 源码入口与职责

以下链接以本文最终放置在 `experiments/trace_useful_learning_v2/` 为准。

| 相对源码路径 | 本轮职责 |
|---|---|
| [shared_ridge_profile.rs](../../codex-rs/hepta-agentd/src/shared_ridge_profile.rs) | 固定特征/动作坐标、identity encoder、零 prior、ridge contract 与规范 parameter scope |
| [shared_ridge_source.rs](../../codex-rs/hepta-agentd/src/shared_ridge_source.rs) | 实读 Replay、校验原始 Decision 关系、按 Decision ID 编译 rows、生成 provenance 与 frontier |
| [shared_ridge_cell.rs](../../codex-rs/hepta-agentd/src/shared_ridge_cell.rs) | 限制首跳 parent、对真实 Cell owner 调用原生 learner、生成候选 artifact |
| [shared_ridge_publication.rs](../../codex-rs/hepta-agentd/src/shared_ridge_publication.rs) | 原 owner 发布、冷读取重建绑定、预测前后复核、错误时关闭 consumer |
| [shared_ridge_error.rs](../../codex-rs/hepta-agentd/src/shared_ridge_error.rs) | 保留来源错误与已完成 publication ACK 的不同含义 |
| [cell_ridge_artifact_v2.rs](../../codex-rs/hepta-intelligence/src/cell_ridge_artifact_v2.rs) | 显式 V2 row-source metadata、精确 source union、V2 绑定与公开 API |
| [cell_ridge_artifact_owner.rs](../../codex-rs/hepta-intelligence/src/cell_ridge_artifact_owner.rs) | V1/V2 共用原 artifact owner、withdrawal registry、pinned candidate 与 fail-closed 读取内核 |
| [cell_ridge_artifact.rs](../../codex-rs/hepta-intelligence/src/cell_ridge_artifact.rs) | 保留 V1 数值绑定及 payload 行为，与 V2 显式区分 |

这套实现没有增加 permission owner、替代 signer 或供调用方填写的 `authorized: bool`。
row-source digest 是元数据；是否仍可使用，仍由真实 Memory、Ledger 和既有 artifact owner 的当前状态决定。

## 3. 从观察到训练行：标签来源与坐标不能混淆

`NumericObservationRidgeProfileV1` 固定 Cell、按位置排列的 feature IDs 与 action IDs、Q24 归一化和正则化参数。
输入特征采用固定 identity 映射；本轮学习 action weights 与 bias，没有学习 encoder 或表征网络。
实际 generation-1 prior 的权重与 bias 由代码重建为零；辅助 value/uncertainty 输出保持零，未被校准。

Replay 内容采用严格 JSON schema；下面仅展示形状，Decision ID 必须对应实际认证记录。

```json
{
  "schema": "hepta.numeric-observation.ridge.v1",
  "feature_ids": ["feature-x"],
  "action_ids": ["read", "abstain"],
  "observations": [
    {"decision_record_id": "original-decision-id", "features_q24": [16777216]}
  ]
}
```

`deny_unknown_fields` 拒绝夹带调用方 target；标签由冻结 Ledger 中原始认证 Decision 的 `selected_candidate_id` 导出。
观察按 `decision_record_id` 匹配，而不是按 JSON 行位置配对；缺失、重复或额外 Decision 均被拒绝。
候选动作必须与固定 profile 具有同一唯一 ID 集合及同一基数。
one-hot 位置由选中 ID 在 **profile 有序 action IDs** 中的位置决定。

这一点由真实失败修正得到：Ledger 的 `normalize_event` 会规范排序 `candidate_ids`，其存储顺序不是模型坐标。
因此 v3 使用集合、基数与唯一性检查来验证候选成员，再通过 ID 映射到模型坐标。
原始排序行为可查 [ledger.rs](../../codex-rs/hepta-learning-ledger/src/ledger.rs)；对应编译逻辑见 `shared_ridge_source.rs`。

样本身份绑定原始 Decision record ID 与 event digest，不包含授权 revision。
同一观察续授权后可以改变来源凭据，但不会仅因授权续期被重命名为一个新训练样本。
当前输入另有限制：Replay 内容不超过 1 MiB，记录与关系数量不超过 4096；特征宽度不超过 64，动作数不超过 16。

## 4. 同一来源必须绑定同一训练目标与 owner frontier

`profile.parameter_scope()` 使用规范域绑定实际零 prior、Cell、有序 feature schema、**显式有序 action schema**、encoder、normalization 和 lambda。零 prior 绑定 Cell、encoder 和维度；同一 Cell 的相同动作数量可以具有相同零 prior 字节，不能仅靠 prior 字节区分动作 ID/顺序。
实际 Memory Replay grant 与 `AgentdSharedReplayHostV1` 必须使用这个 scope；一份有效 grant 不能被复用到另一个 Cell 或另一组模型坐标。
scope 仍遵守现有 Memory 的字符串长度边界，没有扩展权限解释器。

### 4.1 输入编码器与动作空间分别绑定

v3 曾把 action IDs 放进 `encoder_digest()`，导致相同输入、不同动作空间的 router/child 得到不同 encoder 身份。v4 将该摘要限定为有序 feature schema、identity 变换域和 Q24 normalization，使不同 readout 能共享同一输入编码器身份。
动作 ID/顺序继续保留在 `HeadLearningContractV1.action_ids`、`ridge_prior_digest_v1` 及 Replay `parameter_scope()` 的显式 action schema 中；scope 内直接计算 `named_positions_digest`，未新增一个没有实现的公开 action-schema getter。

新增实际行为用例构造三套真实 Memory grant 与冻结 Ledger：原动作集合、更换动作成员、倒置动作顺序。它实际调用 `prepare_ridge()` 和原生 input binding，验证三者共享 encoder/零 prior 字节，但得到不同 contract 与 Replay target。交叉复用 grant 被拒绝；不同 feature 顺序也产生不同 encoder 并拒绝目标替换。
该结果建立 Circuit 共享输入表征的必要条件；本轮没有额外运行完整 `CellCircuitRoutePolicyV1` 组合路由或全图训练试验。

`PreparedSharedRidgeInputV1::source_frontier()` 精确等于 `row_sources.digest()`。
fit 与 cold load 都比对 `CellUpdateRequest.source_frontier`；仅仅让 Cell owner 接受了另一个 frontier，不能绕过来源绑定。
Agentd 新测试实际把错误 frontier 先交给真实 `CellPartitionOwner`，随后确认 host 拒绝 fit 且 Cell 状态不变。

首跳 parent 的检查同时覆盖完整 manifest 和由固定 profile 重建的实际 prior：

- parent 必须是 Parameters artifact、generation 1、`DatasetIndependent`。
- 来源列表与 predecessors 必须为空，不能声明 rollback。
- prior 对象须等于重建结果；manifest 的 `bytes_digest`、编码长度、schema 与 normalization 须匹配该 prior 的 head digest 与编码。
- 已声明训练来源、隐藏 predecessor 或换过 prior 字节的 parent 均被拒绝。

该限制使本轮不需要假称已重读任意历史训练链上的 grant。
artifact V2 本身支持保留父依赖；Agentd 此首跳入口主动拒绝有训练历史的 parent，二者的支持范围不同。

`fit_ridge` 在前后读取真实来源状态，中间调用原生 `propose_cell_update` 与现有 learner。
测试使用真实 `CellPartitionOwner`；得到的是候选更新，不是在 fit 内直接安装参数。
无更新结果按 `NoUpdate` 返回；来源失效时不把候选视作可发布或可使用的成功结果。

## 5. V2 增加行来源绑定，继续使用现有 artifact owner

V2 的关键类型是 `CellRidgeRowSourcesV1` 与 `CellRidgeArtifactPinV2`。
前者包含 `numerical_snapshot_digest`、`row_manifest_digest`、`source_dataset_digests`，后者包含原 V1 numerical pin 与该 row metadata。
row manifest 绑定实际 Memory support、冻结 Ledger dataset、原认证关系、数值 contract/snapshot 以及规范化后的特征与标签。

manifest 的来源集合精确为以下并集，排序去重：

`parent.source_dataset_digests ∪ {numerical snapshot} ∪ row_sources.source_dataset_digests`

当前 host 的直接 row sources 是实际 Memory support digest 与 Ledger dataset digest。
构造器拒绝零 digest、空 source list 和超过 64 项的输入；完整依赖并集仍不得超过 64 项。
数值 snapshot 必须与原生 learner/update 的 dataset digest 一致；V2 检查元数据绑定，Memory/Ledger 来源真实性由 host 重读提供。

V2 使用独立 row-source 与 artifact-binding digest 域，把原 V1 数值绑定和规范 row metadata 一起绑定。
V1 保留原算法与 head payload 格式；发布和读取使用显式 V1/V2 API，不能靠猜测版本互相接受。
V2 是来源 metadata/API 的版本，**不是已经实现了持久化 pin codec**。

发布、文件回读、withdrawal 和消费仍调用同一个 `LearningArtifactOwnerService`、现有 registry 与 pinned candidate 检查。
新增 `acknowledged_receipt` 先验证准确 candidate/request，再查询真实 owner 的历史 ACK。
改过 payload、row manifest 或 source claim 的请求不能借历史 ACK 获得认可。
对应实现与测试见 `cell_ridge_artifact_v2.rs` 及 [cell_ridge_artifact_v2_tests.rs](../../codex-rs/hepta-intelligence/src/cell_ridge_artifact_v2_tests.rs)。

## 6. 当前可用性、历史 ACK 与关闭语义

`prepare_ridge`、`fit_ridge`、`publish_ridge`、`load_ridge`、`predict_ridge` 均有真实来源复核。
Memory 通过 host 重新 `read_source` 并要求当前 receipt 与原 receipt 完整相等；Ledger 重新读取冻结 dataset 并验证原 Decision/replay 关系。
这不是只验证一份复制出来的 grant 或缓存的授权布尔值。

发布前来源失效且无既有 ACK 时直接失败，不新建 publication。
若同一准确请求已经被 owner 确认，来源失效时返回携带原 ACK 的 `PublicationAcknowledgedSourceUnavailable`。
发布完成后来源复核失败也保留 ACK，便于调用方正确知道发布曾经发生；该错误不赋予继续预测的资格。

`load_ridge` 使用真实 Memory/Ledger 重建 rows，**不重新拟合**，再逐项比对 row metadata、数值 binding、Cell scope 与 source frontier。
随后从原 owner 的实际 snapshot/payload 文件读取，并执行来源后检查。
测试关闭再重开 Memory 与 artifact owner，读取实际文件，确认结果吻合；撤回后重开也继续拒绝加载。

`predict_ridge` 在第一次 `await` 之前执行外层 `Option::take()`。
只有来源前检查、原 owner 的当前消费检查、固定 encoder/head evaluate、来源后检查全部成功，才把内部 consumer 放回 `Some`。
错误或 future 取消会留下关闭状态；后续退回旧 `now` 不能复活已关闭的 consumer。
该接口只做固定前向与 readout，没有执行任意调用方 callback 或外部副作用。

仍需区分时间边界：这是与既有 host 一致的 **fixed-now library API**。
Memory 重新读取真实当前 owner；Ledger/artifact 检查使用调用方传入的同一个 `now`。
本轮没有增加在异步 I/O 前后重新取时的 native route，也没有证明跨实际时钟推进的 callback/use 原子性。

## 7. 实际测试矩阵

| 执行范围 | 结果 | 解释 |
|---|---:|---|
| 未修改 69be 基线：Agentd 原 `decision_replay_binding` | 7/7 | 基线可运行证据 |
| candidate-v3：Agentd `decision_replay_binding` | 14/14 | 7 个原测试 + 7 个新增 source-row 测试 |
| candidate-v3：Intelligence 全 library | 100/100 | 含 3 个新增 V2 owner 测试；独立历史 revision |
| candidate-v4：Agentd `decision_replay_binding` | 15/15 | 7 个原测试 + 8 个新增测试，含实际 prepared contract/Replay scope 隔离 |

上述成功执行均为 exit 0、skipped 0；不是全 workspace CI 通过声明。
测试遵循仓库 `just test` 入口。测试命令耗时不能当作训练吞吐或相对 BP 的加速证据。

Agentd 新测试位于 [shared_ridge_replay.rs](../../codex-rs/hepta-agentd/tests/support/shared_ridge_replay.rs)，fixture 位于 [shared_ridge_fixture.rs](../../codex-rs/hepta-agentd/tests/support/shared_ridge_fixture.rs)。
集成目标由 [decision_replay_binding.rs](../../codex-rs/hepta-agentd/tests/decision_replay_binding.rs) 引入。

| 新 Agentd 测试 | 验证的实际边界 |
|---|---|
| `actual_memory_rows_native_fit_publication_and_cold_use_close_on_revoke` | 按 Decision ID 配行；真实 fit/publish；owner 重开字节回读；改 profile/frontier 拒绝；真实 Memory 撤回后关闭、拒绝重载并保留历史 ACK |
| `retained_rows_and_fitted_candidate_cannot_cross_revoke_and_restart` | 撤回并重开后，保留的 prepared rows 不能 fit，未发布候选不能 publish；Cell/registry 不变 |
| `exact_decision_row_membership_and_fixed_semantics_are_required` | 缺失、重复、额外行，改 feature/action 顺序及夹带 target 均拒绝；Ledger 原记录不变 |
| `first_hop_rejects_declared_history_and_mismatched_parent_bytes` | 有训练来源、隐藏 predecessor、不同 prior 字节在 Cell 变更前拒绝 |
| `replay_renewal_changes_row_provenance_without_renaming_original_samples` | 实际续授权后数值 snapshot/payload 相同，row provenance 改变；不制造新样本身份 |
| `expired_relation_closes_consumer_before_inner_use_and_retains_historical_ack` | relation 到期而其他 owner 仍有效时关闭；旧时间不能复活；原 publication ACK 仍可识别 |
| `valid_grant_cannot_target_another_cell_or_an_unrelated_owner_frontier` | 有效 grant 不能换 Cell；已被真实 Cell owner 接受的错误 frontier 仍被 host 拒绝 |
| `shared_features_keep_action_contracts_and_replay_targets_distinct` | 相同有序 features 可共享 encoder；实际原始 Decision 和当前 Memory 准备出的不同动作/动作顺序有不同 contract 与 scope，交叉 grant/feature 顺序替换拒绝 |

Intelligence 新测试使用原 owner fixture，其来源撤回是 artifact registry 层测试，与上表的真实 Memory grant 撤回分别覆盖。

| 新 Intelligence 测试 | 验证的实际边界 |
|---|---|
| `explicit_v2_owner_cold_readback_and_withdrawal_preserve_historical_ack` | 保留父依赖；显式 V1/V2 互拒；实际发布/文件回读；改 payload/row binding 拒绝；withdrawal 后消费与重载拒绝，准确历史 ACK 保留 |
| `row_manifest_and_source_substitution_reject_without_publication` | 替换 row manifest/source claim 不能通过原请求，registry 不增加 publication |
| `row_binding_canonicalizes_sources_and_bounds_the_complete_union` | 排序去重；零 digest、snapshot 不一致、完整 union 超过 64 项拒绝 |

## 8. 保留失败记录与证据摘要

candidate-v2 不能记为通过：Agentd 只有 8/14，Intelligence 因 `assert_eq!` 宏歧义未能编译。
前者暴露了把 Ledger 规范集合顺序误当模型坐标的问题；v3 修正为集合校验与按固定 profile ID 定位。
后者通过明确断言宏导入修正。失败记录应与 v3 成功证据同时保留，不能用新结果覆盖旧失败。

| 收据或日志标识 | SHA-256 |
|---|---|
| `candidate-v3-agentd-tests` 日志 | `b32a6574c945fe44d083a716ece5ed2e69908186eb9d3099f58d23a78d9c586e` |
| `candidate-v3-intelligence-tests` 日志 | `027170b87dd16f8692e5a52db70fa83d67aaa7f930e756eea66a6a4328770a1a` |
| `candidate-v3-test-summary.json` | `01cf13f98e3249d385c8882cb9b4d63361f7bba281a7d4ca5fa4cd71a1b5d71f` |
| `candidate-v4-agentd-tests/test.log` | `53b02c077f30e0ff2fa49caa01e91cfb77c054baed24ba6761779fb2768a81a7` |
| v4 后 `just fix -p codex-hepta-agentd --locked --offline` 日志 | `ee0cb48851da1719910d24359fff249ed62280c2141d783b5e05793ac4eae1f1` |
| v4 后 `just fmt` 日志（空日志，exit 0） | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| v4 送测到最终机械差异 | `a1401c52c0da257899b6f5180f0f16d2b3b4f54d8aecbc74845c7f117b9e1eb4` |

摘要收据将两次成功执行与同一个 v3 patch SHA 关联；原始收据标识为 `candidate-v3-{agentd,intelligence}-tests`。
首轮 `just fix -p codex-hepta-intelligence -p codex-hepta-agentd --locked --offline` 与 `just fmt` 均 exit 0；独立逐文件审阅记录见 `SOURCE_ROW_POSTFIX_REVIEW_20261221.md`。随后 encoder/action 解耦作为 v4 新语义修订重新执行 Agentd 测试，15/15、exit 0、0 skipped。

v4 成功后又执行 `just fix -p codex-hepta-agentd --locked --offline` 与 `just fmt`，均 exit 0。最终 16 文件中 15 个与送测字节完全相同，只有 `shared_ridge_replay.rs` 的新测试有换行/尾逗号变化，没有断言或执行顺序改变。两轮 Clippy 触及的无关 `compaction_checkpoint_host.rs` 两处冗余闭包修正均单独记录并排除，最终候选不包含该文件。按仓库要求，没有为机械 fix/fmt 再重复测试。

复现使用原仓库 Rust 1.96.0、原 Cargo.lock、原默认 feature/profile/nextest 设置，`CARGO_BUILD_JOBS=8`。未新增依赖、改权限、改冻结实验协议或数值 `HeadStatistics` 算法。完整 69be 源码导出已按 Git blob OID/文件模式核验，不是用另一提交替代基线。

交付补丁拆成 8 个顺序审阅单元：owner 提取、V2 metadata、owner tests、profile/scope、source rows、fit/publication/use、真实 fixtures、8 个集成测试。生产逻辑块均少于 500 行增删（提取块为 619 行机械移动/委派）；最后的测试块为 723 行。`patch-series.json` 与 `baseline-blob-requirements.json` 给出每块 SHA、6 个原文件所需 baseline blob OID 及 10 个新增文件的 absent 状态。完整固定基线上的逐块应用与最终 tree 对照另有 `native-patch-apply-receipt.json`。分块不是声称每个中间状态都另跑了测试；执行测试的对象是完整 v3/v4 候选。

## 9. 对原目标仍然开放的边界

- **持久化恢复：** `SharedRidgeRestorePinV1` 目前是保留在进程内的 typed pin，原 publication request 也由调用方保留；没有 durable restore envelope，也没有新进程自动重建 admission/恢复的测试。现有 dataset/runtime protocol 是有损投影，不能冒充完整 pin codec。后续跨进程增量单独交付。
- **native 调用链：** 已有 library 接线；尚未接入带动态时钟、异步边界与短 Ledger callback 的 native runtime route。
- **外部轨迹接入：** 本轮输入是明确 schema 的数值观察及已有认证 Decision，不覆盖任意第三方 agent capture、token/tool 轨迹语义或其独立授权适配。
- **长期训练：** 只支持零 prior 的首跳更新；多 revision、多来源、跨代 parent 的历史 grant 重读与撤回传播尚未闭合。
- **模型能力与效用：** 原生 ridge readout 的来源正确性不等于准确率提升、泛化、独立有用工作验证、PoUW 奖励合理性或 FinalUse。
- **最终体系：** 本轮未证明 BP 可被普遍替代、foundation model 能由这些 readout 自发形成，也未提供 Neural Circuit/HIA 的效用或大规模并发结论。

本轮可复核的推进是：来源从真实 Replay 到数值行、从原生 learner 到现有 artifact owner、再到受当前来源检查的预测，已在上述限定内由真实 owner 集成测试贯通。
超出这一限定的事项继续按未完成记录，不能从 v4 的 15/15 或历史 v3 的 100/100 推导为原始长期目标全部闭合。
