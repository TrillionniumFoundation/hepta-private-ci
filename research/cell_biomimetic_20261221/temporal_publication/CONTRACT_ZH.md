# A5b：真实 temporal 完成记录到原生 action-head 工件发布

日期：2026-12-21。实现已映射到现有 `codex-hepta-temporal-durable-research`：`research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/` 中的 `publication.rs`、`publication_lineage.rs`、`publication_fixture.rs`、`publication_tests.rs`，由同目录 `lib.rs` 显式导出。本目录保存合同、冻结输入、原始证据与复现说明，不再维护第二份 Rust 实现。V2 的 as-tested 输入已实际通过 22 个普通测试及 2 个继承的独立 cold 测试；随后 `just fix`/`just fmt` 均成功，最终源码未复测，须与测试时字节分开理解，详见 [README_ZH.md](README_ZH.md)。

## 1. 有限目标

将原 durable Completed/Candidate 的真实 HEPTACH1 head 转成 native `CellHeadArtifactV1`，保留材料、完成记录和两种编码的关联；按训练前已绑定的 action/encoder 合同构造 action-head publication manifest；用宿主预先签发的请求调用真实 `LearningArtifactOwnerService::publish`；保留实际 ACK、历史 ACK 读回以及独立来源/工件后检。随后从已关闭重开的真实 Artifact owner 读取原文件，确认 native payload 与 action binding 相同。

本切片不生成 ridge fit，不重新训练，不创建新 journal，不签发生产权限，不自动选择或激活模型。描述性 SSE 不是独立质量准入。直接调用 `FrozenCellActionHeadV1::execute` 的测试只证明从真实发布字节解释并数值执行，不能记为 Agentd 的独立 selection、activation 或真实任务采用。

## 2. 为什么不能直接复用现有严格发布器

| 现有入口 | 已核实的类型和语义 | 本切片处理 |
| --- | --- | --- |
| `CompletedCellHeadPublicationV1::read_completed` | 输入为 `CellHeadSourceSetTrainingJournalV1`、`CellUpdateRequestV1`、`CellHeadMemoryReplayEntryV1`；私有 construction 检查实际 Memory training use | A4b journal 不是这个来源类型。本切片保留原实现，新增版本化 temporal 来源适配 |
| `PublishedCellHeadArtifactV1::load_shadow` | 私有 published 对象包含上面的完成对象，加载和每次执行仍要求原 Memory source 当前 | 本切片不手造该私有对象；返回自己的发布事实，不冒充现有 Agentd consumer |
| `FrozenCellActionHeadV1::from_activation_identity_bytes` | 实际身份 encoder ABI，source width 5..256、输入非负 Q24、head/encoder generation 一致、有序 action IDs | 首切取 A1 payload 可支持的交集 5..64。2 维历史样本明确拒绝，不补零、不重定标、不改原 digest |
| `cell_head_artifact_lineage::Lineage::bind` | 原 parent 是 native JSON，其字节 digest 与 action binding 对齐 | temporal parent 仍是 HEPTACH1；分别验证原父字节和其 native 解释，保留完整双格式 lineage |
| `CellHeadColdStartPolicyV1::load/score` | 需要上述 private published/source 链、独立 selector、activation lease、policy/scorer/calibration 配置 | 未接通，继续作为下一切片，不通过裸数值回读销项 |

依据：研究基线 `feee57e21565ac71db95f61cb86b10a2c55580fc` 下 `codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs`、`cell_head_artifact_shadow.rs`、`cell_learning_cold_start.rs`、`cell_learning_cold_score.rs`；`codex-rs/hepta-neuron/src/cell_action_head.rs` 与 `cell_activation_identity.rs`。

## 3. 训练前的 action 合同

原 temporal 材料直接记录 codec/head/encoder/参数坐标，不直接记录有序动作名称。本切片要求原 parent manifest 已在训练前绑定这些含义：

1. `bytes_digest`/`encoded_size_bytes` 对应真实 HEPTACH1 父工件；schema 仍为原 HEPTACH1 profile。
2. 严格解码原 head，再转成 native parent JSON，以真实 `from_activation_identity_bytes` 构造父 action binding。
3. 原 parent manifest 的 `compatibility_digest` 必须等于这个完整 binding digest；`normalization_digest` 必须等于原 `source_profile_digest`。Binding 已包含 native 父字节摘要、source profile、宽度、有序 action IDs、encoder ABI、cell 和 generation。
4. 候选只更新 payload digest，沿用同一 source profile、宽度和动作次序；其 generation 来自真实 completion。

因此不能在 publication 时重排 action IDs、替换 source profile 或把一个旧 opaque encoder 改称身份 encoder。受控测试先通过真实 Artifact owner 发布新的 5 维父工件和合同，再建立实际 bundle、冻结材料并执行训练。原 2 维源工件始终保持原样。

## 4. 当前性、授权和非原子语义

`prepare_action_publication` 自行读取原 journal，并调用 A5a 的真实 handoff；不接收可以任意构造的 public handoff 作为来源证明。Prepared 的字段私有，保存原 admission/completion、action binding 和完整前驱闭包。

`publish` 接收实际 journal、当前 bundle owner、原 parent 的 `RevalidatingCandidate`、实际 source authorization owner、Artifact owner、预先签好的精确 `LearningArtifactPublishRequestV1` 以及宿主实际时钟。它只调用 source authorization 的 `read_source_use`；不再次进入 model update consumer。宿主 source 权限必须已覆盖这些实际来源读取和处理，Artifact writer 及 head 请求由其既有独立 issuer 签发。本适配器不扩大任何已有权限。

操作次序为：精确 manifest/payload 核对 → 原 journal/current source/完整祖先检查 → 刷新宿主时刻 → 原 Artifact owner 发布 → 源后检与工件后检。两类后检分别保存，不短路丢失另一观察。

同一 Artifact owner 发布 child 会合法推进 CURRENT。历史材料里的 `registry_receipt` 不修改；当前观察必须首先与原 receipt 的 storage binding 相同、record 数量不少于原数量，且当前实际 registry 在原 `records - 1` 位置的 chain digest 等于原 head digest。原 receipt 不得为空。这样拒绝改换存储、等长或更长的分叉历史，即使宿主换成一份刚加载的 parent cache 也不能重置训练来源的历史。通过这项原始前缀检查后，再核对不变的 bundle、manifest、payload、semantic head、scope 和 encoder 等字段，并另外返回新的 registry 观察。不能把整个 fresh source receipt 与旧 receipt 直接判等，也不能把旧材料重新编码成“当前训练”。

这些检查和持久发布是顺序步骤，**没有跨来源/Artifact owner 的原子事务保证**。`TemporalActionPublicationAttemptV1` 分别保存 `publication_attempted`、writer result、exact historical ACK、source postcheck、artifact postcheck。后检失败不能删除或回退已发生的发布；是否可用于下一任务必须由后续独立准入决定。写调用出错但出现 ACK 的情况也由独立字段如实保留，不能将错误解释成“什么都没有发生”。

## 5. 前驱与数据继承

前驱闭包最多 32 个 canonical manifest，去重并拒绝孤立节点、缺边、不递减代际和非 genesis 的无前驱节点。实际 parent 由原材料中的 `source_manifest_digest` 找到。所有祖先必须在真实 CURRENT 中有相同投影且 eligible，并通过当前 withdrawal registry 的 manifest 检查。

候选 manifest 继承全部祖先的 dataset 和 lineage，另加入真实 temporal 训练 dataset、原材料/完成/use、双 payload、双 semantic head、评价输入绑定以及训练 scope 相关摘要。它声明 `DatasetDerived`；摘要一致并不认证来源对外部数据的完整披露。现有库继续负责 writer lease、signed current head、withdrawal admission、durable payload/registry/witness 和 ACK 语义。

## 6. 测试候选和验收

| 测试 | 实际需要观察的事实 |
| --- | --- |
| 5 维前绑定源到持久发布及冷读 | 原 parent 在训练前已真实发布；真实 A4b Completed；A5b 真实 owner ACK；关闭重开 Artifact owner；载入实际 registry snapshot/native 文件；原 action binding 和实际 logits 一致；训练 journal/witness 字节不变；没有新增 credit |
| 后检失败保留 ACK | 在实际 writer 成功后由测试 source owner 撤销来源；source 后检失败、artifact 后检成功；ACK 可历史读回；再次调用因前检失败不再进入 writer，但仍返回原 ACK |
| 解释不能事后更换 | 重排有序 action IDs 或替换 native 父 payload pin，在发布前被拒绝 |
| 原 registry 历史不能重新绑定 | 对实际 CURRENT 验证原 receipt；不同 storage binding、不同历史 head、未来 record 数量及空历史都拒绝；原 durable material 与 receipt 不变。成功发布测试同时验证同链合法追加仍通过来源后检 |
| 旧 2 维历史不伪装兼容 | 真实 2 维 Completed 进入 prepare 后明确拒绝，不 padding 或改编码 |

测试签名使用仓库原 source-admission 隔离测试 realm 中公开的 deterministic fixture identity，调用现有签名库和 owner 验证路径。它们不是部署身份、真实用户授权或科学独立评价证据。测试为 candidate 的真实 producer 签发对应的受控 writer lease，不把原 parent producer 自动改称新的 trainer。

成功发布和“发布成功、来源后检失败”两例均在关闭 owner 后保留其实际文件树 `published-artifact-owner/`，分别写入 `PUBLICATION_RESULT.json` 和 `POSTCHECK_RESULT.json`。前者保存实际冷读 action logits；后者保存实际来源拒绝类型与原 ACK 摘要，防止 fixture 清理将后检失败的已发布事实丢失。这些结果应与本轮真实测试输出一起封存。

## 7. 实际映射与复现入口

Canonical 源码位于 `research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/`。最终 `lib.rs` 使用以下显式导出；测试时的原始 `lib.rs` 另存于 `INPUT_OVERLAY_V1.json.gz`，不得用最终格式化版本静默替换测试快照：

```rust
mod publication;
pub use publication::PreparedTemporalActionHeadPublicationV1;
pub use publication::TEMPORAL_ACTION_PUBLICATION_PROFILE_V1;
pub use publication::TemporalActionPublicationAttemptV1;
pub use publication::TemporalActionPublicationErrorV1;
pub use publication::TemporalActionPublicationPinsV1;
pub use publication::TemporalActionPublicationSourceV1;
```

实际 V1/V2 均使用原 selected-workspace 的 `just test`，选择 temporal crate，并另开进程运行两项既有 cold 测试；两轮使用各自新 fixture 根目录。V1 为 21 + 2，V2 为 22 + 2。V2 增加原 registry 前缀回归及失败发布事实归档，因此其结果不能由 V1 代替。

`A5B_PUBLICATION_EVIDENCE.tar.xz` 保存每轮完整命令、工具版本、exit code、JUnit、源码 manifest 和原 retained 文件；`execution_v2/` 是便于审阅的摘录，完整 tar 为逐项核对来源。Artifact owner 的关闭/重开/实际数值执行发生在普通测试的同一进程中；两项独立进程 cold 测试读取的是原 temporal journal/handoff，不能改称新增的 publication 独立进程冷启。

`../handoff_validation/REPLAY.py --profile a5b-v2 --dest <新目录>` 默认只恢复并验证 as-tested 字节，不运行 Rust。V1 可显式选择 `a5b-v1`；只有显式 `--run` 才调用原 `just test`。复现器不自动联网，也不执行 finalizer。测试后 fix/fmt 已另行存档，`tests_rerun_after_fix_fmt=false`，不能将格式化通过记作新的测试或科学样本。

依赖已足够：当前 temporal crate 依赖 head-candidate、source-admission、learning-artifacts、neuron、types、serde/serde_json；测试已有 ed25519-dalek、pretty_assertions。本切片未新增 Cargo 依赖。

## 8. 仍未关闭的具体下一段

独立质量评价可复用 `hepta-intelligence-eval` 的 `SignedEvaluationEvidenceV1`、`decide_with_signed_evidence_v2` 或 `ProductEvaluationRunnerV1`，但需要真实冻结 plan、独立任务、保持/成本证据与已有 verifier；不能把 A5a 的两个描述性行填成资格结果。`ArtifactLifecycleJournalV2` 的 actor evidence 依赖外部宿主认证，不能只改 `actor_id` 就宣称独立。

选择复用 `ArtifactSelectionVerifierV1::verify`、`record_verified_selection`、`load_selected_candidate`；独立 selector 必须实际验证当前 owner 和选定精确 manifest，selection 本身不提供 activation。激活仍需 `cell_head_cold_start_binding_v1` 的实际 lease、固定 policy profile 和真实调用来源。

要复用现有 Agentd cold-start/score，须将 private strict-Memory 完成来源抽出有真实消费者的 completed-source 接口，保留原路径语义，再加入 temporal adapter；不得直接构造 `PublishedCellHeadArtifactV1` 私有字段或伪造 Memory/ridge 来源。当前无新增 Agentd 普通入口、selection、activation、任务效用或 RSI 通过声明。
