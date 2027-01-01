# F32 全词表 Cell 的真实 owner 接线审计 V1

## 1. 结论与交付状态

本轮没有找到一条可直接实现研究版 `F32ControlOwnerV1` / `F32ExecutionLeaseV1` 的完整生产调用链。固定生产源码中确有持久 Cell journal、inference intent / 原请求恢复、独立 Final-use 授权、真实 artifact 文件与 registry 发布，以及真实 App Server 执行客户端；它们各自承担实际工作。缺口是：**没有在所审调用闭包中把这些能力接到同一个持有 generation / publication fence 的 F32 body + 原生完整 50,304 × 128 head 执行 owner**。此结论限定下面的固定版本和实际阅读范围，不是对所有仓库、所有后续提交的不存在证明。

研究版当前准确地把 owner 写成无默认实现的 GAT trait，把本地测试 owner 留作 synthetic mock。它没有把九项测试宣称为生产 owner、持久化或原生模型验收。本审计没有发现必须立即修改研究包主源的矛盾；找到的是进入真实集成之前必须补齐的接口与实现。因现有 API 不能满足整个 trait，本包**不提供名为 real owner 的空壳、内存实现或伪造 receipt 的实现**，也没有把已有 Q24 端口硬转成 F32。参考 [candidate/cell_f32_vocab_dispatch.rs:120–158](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_dispatch.rs#L120-L158)、[candidate/cell_f32_vocab_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_tests.rs) 和 [研究 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/README_V1_ZH.md)。

本包只包含本审计、新接口映射与精确来源清单。未修改生产或研究源码、未构建、未运行九项测试或旧资格、未调用 H、模型、native、云端或新的进程；未触碰历史 UNKNOWN；未创建 commit 或移动 ref。Git 写入只用于新的未引用审阅对象。

## 2. 冻结来源与阅读覆盖

| 对象 | 固定身份 | 本轮用途 |
|---|---|---|
| 生产 | `TrillionniumFoundation/hepta-private-ci@92d7285263766dce888f7d18ec46f4e5f1960fa1` | 真实 Cell、inference、worker、artifact owner 的类型与调用源 |
| 研究包 | 同仓库 `f6181e51d938506becbc9c2e0fcdabb8805c2b4e` | `research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/` |
| 根 AGENTS | blob `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`，22,519 B | 两个固定 commit 中同一原件，已全文读；本任务明确禁止执行优先于一般测试建议 |
| 研究 core | blob `6df02fa3e514ffbfce489e2b4041d586cfed84c0`，7,465 B | 字节、几何与 immutable head |
| 研究 dispatch | blob `1453375cc25be089b25ab22b225e7c14827772cc`，14,169 B | 新 owner / lease 合同及三阶段一次调用 |
| 研究测试与入口 | blobs `57aec9e0089fdcccbca68b9e082858e90def0371` / `3442b9a67f2e1c841b1a21641befb20c36751e3e` | 全文静态读；没有本轮运行 |

共取得 45 份不同 Rust 源的原 UTF-8 字节，合计 748,941 B；其中 37 份全文阅读、6 份只读清单中的明确区间、1 份仅 module/export/symbol inventory、1 份只取得字节而未作正文审阅。后两份分别是 worker `lib.rs` 与 `cell_journal_codec.rs`。**取得字节数不是全文审阅字节数。** 六份分段源及精确行号全部列入 `SOURCE_IDENTITIES_AND_COVERAGE_V1.json`；大文件剩余测试或分支不声称已审。

另核了八个未截断 crate tree 的 path/blob inventory。所查根与八个 crate inventory 未列额外 AGENTS；这不是全仓任意子树扫描。研究四份 Rust 文件已分别与原 SOURCE_FREEZE 的 bytes / SHA256 对上。原作者的 SOURCE_COVERAGE 只作为已有来源元数据，不继承为我的独立全文覆盖。[AGENTS 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/AGENTS.md)。

## 3. 研究包真实要求的输入与作用域

研究 core 的输入是有身份的 owned bytes：完整 parent head 为 F32LE、row-major、untied、无 bias，形状 50,304 × 128，25,755,648 B；编辑仅为行 0、2502、4797 的三行绝对值，共 1,536 B。它还绑定原 7,776 B field 与 12,384 B boolean gate pack，以及 model/body/tokenizer/preprocessor/router/kernel/software/source 等 13 项 digest 和 generation。非零 digest 检查只检查结构，合同要求 owner 从真实 producer/authenticated manifest 核其意义。[candidate/cell_f32_vocab.rs:13–65](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab.rs#L13-L65)、[candidate/cell_f32_vocab.rs:99–177](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab.rs#L99-L177)。

这个包的 gate 是 **12 个球共享同一 patch 的旧 boolean 合同**。输出 0 / 1 分别选父 / 同一候选；2 是非法 query 的父回退；3、4 不是可接受 head 路由。它不是 indexed12，也不是 variable-N。不得用后来 12 个不同 patch 的索引、variable-N generation 或另一 packed-body 格式去填这些字段。[candidate/cell_f32_vocab_dispatch.rs:150–158](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_dispatch.rs#L150-L158)、[candidate/cell_f32_vocab_dispatch.rs:259–280](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_dispatch.rs#L259-L280)。

构造阶段独立持有 parent 与 patched 两个 immutable Arc；不是推理中反复加 delta。两份完整 head 加本包其他 retained payload 合计 51,532,992 B，这是逻辑 retained 字节，不是进程 RSS，也不包括 encoder、runtime tensor materialization、临时工作区、journal 或运输。真实 loader 仍要计这些费用。[candidate/cell_f32_vocab.rs:86–198](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab.rs#L86-L198)。

一次调用要求：

1. 权威 owner 验证完整 request / field / current tuple，先持久保存原 request，再交出有效 lease。
2. body 从已冻结 token IDs 返回当前最后位置的 128 个 F32 raw word，512 B。
3. gate 只读取这次 hidden 与固定 gate bytes；父 / 候选选择不读取 label、答案或另一次 hidden。
4. full_head 按 pinned native kernel 对所选完整 head 执行，返回 50,304 个 F32 raw logit，201,216 B。
5. 每阶段前后核 live identity / 时钟；保留 returned 原始观察后再验证；finish 先完成真实留存、再允许 accepted_output。所有正常返回的 attempt 中 `redispatch_allowed=false`；panic、OOM 或进程丢失不能由这个同步函数保证 finish 或 raw 持久化，须由实际 owner 保留 UNKNOWN。[candidate/cell_f32_vocab_dispatch.rs:217–315](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_dispatch.rs#L217-L315)。

这条源合同本身没有装载模型、建立 worker、发布 active field 或实现原生 kernel。把 201,216 B 任意字节填进返回值，或用 synthetic receipt digest，不能把 trait 的约束变成真实满足。

## 4. 可复用的真实组件与不能跨越的类型边界

| 研究 trait / 生命周期义务 | 已有真实来源 | 已有能力 | 尚不满足的部分 |
|---|---|---|---|
| `admit`，原 request 先于副作用 | Cell journal；DurableInferenceControl；feature bridge | 文件 journal / witness、Assigned request 与 reservation、before-dispatch intent | 具体 request / observation 是旧 Neuron Q24；没有本 F32 tuple、三阶段 raw 与同一 lease 的实现 |
| payload 身份、父 head 来源 | ArtifactCasOwnerV1 与 LearningArtifactOwnerService | 真正文件写入 / 装载、registry / manifest、receipt、独立 current floor | 只能给已核 payload 与 artifact 状态，不会选择和执行 resident full head |
| generation 与 publication fence | 研究 GAT；artifact current view；Cell snapshot CAS | 真实时点视图、固定 snapshot、独占 publisher 与恢复约束 | 时点读并不等于从 body 到 finish 的 resident-model lease |
| body / full_head | ModelDriver；SharedEncoderDriver；native App Server | 通用 driver hook、Q24 特征、真实 provider turn | 未见可调用的 128 F32 raw hidden 与完整原 F32 head backend |
| `finish` 完整 raw / 原失败 | 研究 attempt 保存返回值；旧 feature journal / metrics WAL | 真正 journal 与既有 typed receipt 规则 | 旧 Q24 event 大小 / payload 规则不能保存 full-vocab raw；需要新版本的 bounded sidecar 留存 |
| late / UNKNOWN / 原请求观察 | Cell reconcile；feature original readback；worker poison | 不重派、迟到不应用、未知保留 | 不自动证明 resident F32 kernel 已终止、weights 已恢复或 generation 已锁到 finish |
| rollback / restore | CellParameterBundle successor；ModelDriver unload | 新 generation 的 immutable reference rollback；driver 生命周期错误分类 | 两者都不等于逐字段恢复一个被修改的 live F32 模型 |

表内逐项来源在以下小节列出。该表不把“代码中存在一个 owner 名称”当作可调用 F32 owner 的证据。

### 4.1 Cell journal 是真实状态 owner，但持久状态不是完整模型权重

`CellStateOwnerV1` 明确要求原请求先于 dispatch、snapshot 包含 writer epoch / source frontier / definition / revision，并保存 policy 与 checkpoint。实际 `CellOwnerJournalV1` 的关键顺序是校验与空间保留、append + sync、独立 witness CAS、最后发布内存状态；不确定写入会封住后续工作。原始 readback/reconcile 不调 encoder 或模型。[prod/cell_types.rs:287–347](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_types.rs#L287-L347)、[prod/cell_journal.rs:275–313](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_journal.rs#L275-L313)、[prod/cell_journal.rs:447–575](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_journal.rs#L447-L575)、[prod/cell_journal_readback.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_journal_readback.rs)。

这些可以作为新 owner 的 durable-state 设计依据，不能直接把现存 generic checkpoint 当作整份 F32 head。当前 `CellInferenceAdmissionV1` / `NeuronModelRequestV1` 连接的是既有 Q24 request；`CellRepresentationV1` 也是有界 Q24 channels。现有 `CellPartitionOwnerV1` 单独使用只有内存映射和 receipts，不具备文件持久性。[prod/cell_types.rs:101–194](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_types.rs#L101-L194)、[prod/runtime_types.rs:287–319](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/runtime_types.rs#L287-L319)、[prod/cell_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_owner.rs)。

迟到处理也应保留：`settle_at` 将 late 结果变成 abstain，保留实际 usage；这不是再次执行的许可。[prod/cell_types.rs:237–268](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_types.rs#L237-L268)、[prod/cell_inference.rs:163–220](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_inference.rs#L163-L220)。

### 4.2 普通 inference route 的 durable / Final-use 逻辑确实存在

`run_authorized_feature_v2` 对照普通 Assigned request、reservation、worker generation、plan 和 runtime；桥接器在 backend 前保存原 feature intent，随后重新检查真实时限。已存在的记录只读恢复。worker 在实际 backend 调用前保存 metrics dispatch intent，并持有 Final-use / revocation fence；错误按既有规则 poison / reconcile。独立 acquisition fence 使用真实文件锁，不是本研究 mock。[worker/neuron_feature_control_v2.rs:77–177](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs#L77-L177)、[worker/neuron_feature_control_v2.rs:217–275](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs#L217-L275)、[worker/neuron_microbatch.rs:424–575](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs#L424-L575)、[worker/neuron_feature_acquisition_fence_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/neuron_feature_acquisition_fence_v2.rs)。

然而该 route 的 `NeuronFeatureRequestV1` 输出宽度上限为 **512**，数值是有域限的 Q24；失败、取消、indeterminate 的旧 observation 规则还要求空输出。研究新端口要求 **50,304 个原生 F32 raw logit**，并要保留 returned-but-invalid 阶段原件。不能把 F32 bit reinterpret 成 i32 冒充 Q24，也不能把 50,304 拆成若干旧请求再宣称“一次原完整 head”。[infer/neuron_feature.rs:17–17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-core/src/neuron_feature.rs#L17-L17)、[infer/neuron_feature.rs:265–289](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-core/src/neuron_feature.rs#L265-L289)、[infer/neuron_feature.rs:337–343](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-core/src/neuron_feature.rs#L337-L343)。

现有 feature journal 的单 event cap 是 **65,536 B**；单个 raw logit 输出已是 **201,216 B**，还未加 hidden、身份、错误和编码开销。它保存的是旧 JSON Q24 arrays。直接复用原 event schema 会遇到实际尺寸与类型冲突。应新增 F32 版本事件及有界 raw sidecar / blob receipt；不能删 raw、截断为摘要或放大原 cap 后宣称兼容。[infer/neuron_feature_journal.rs:19–31](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-core/src/neuron_feature_journal.rs#L19-L31)、[infer/neuron_feature_journal_codec.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-core/src/neuron_feature_journal_codec.rs)。

`FinalUseFeatureGrantV2` 的 purpose/domain、identity 与检查是具体 profile。新 F32 request digest 不是旧 request digest；现有 grant 不能凭字段外形相近直接转换成另一 profile 的授权。这里需要真正 owner 的新 admission 连接，而非“沿用 DENY_ALL receipt”来提升权限。[worker/final_use_feature_grant_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/final_use_feature_grant_v2.rs)、[worker/neuron_feature_plan_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/neuron_feature_plan_v2.rs)。

### 4.3 已检查的 native / encoder / head 实现均有具体不兼容点

| 源 | 固定实现事实 | 对本 F32 合同的含义 |
|---|---|---|
| Cell head | Q24 action/value/uncertainty，action width ≤16 | 不是 50,304 F32 logits |
| SharedEncoder | 定义 driver 与 source/generation 绑定，产物 Q24 channels | 不提供已经实现的 Pythia / Transformer raw hidden body |
| task_head_native | 有真实 F32 I/O，但最多 262,144 参数、task count 2..256、zero-state、SHADOW_ONLY；affine 用 F64 accumulation | 形状与 arithmetic profile 均不是本完整 head |
| gated CPU ModelDriver | header 明示 precomputed Q24；生产文件注册在 `#[cfg(test)]` | 不能将研究/资格 CPU stub 当作已部署原生 F32 backend |
| sequence reader provider | 有实际来源与 worker 路由，但返回 Q24 scalar score，output width 1 | 不输出完整 hidden / vocabulary |
| native App Server | 真正授权 turn / provider client、unknown 不重派；output 为 text 与 token usage | 不暴露本地 head tensor、当前 hidden 或全词表 raw logits |

来源：[prod/cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/cell_head.rs)；[prod/shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/shared_encoder.rs)；[prod/task_head_native.rs:261–337](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-neuron/src/task_head_native.rs#L261-L337)；[worker/model_worker.rs:965–977](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/model_worker.rs#L965-L977) 与 [worker/model_worker_gated.rs:1–526](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/model_worker_gated.rs#L1-L526)；[worker/sequence_reader_provider_v1.rs:170–181](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs#L170-L181)、[worker/sequence_reader_provider_v1.rs:249–299](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs#L249-L299)；[worker/native_app_server.rs:1–140](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/native_app_server.rs#L1-L140)、[worker/native_app_server.rs:850–985](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/native_app_server.rs#L850-L985)。最后两个大文件仅审所列区间，不声称全文所有分支已闭合。

具体的 Cell→sequence bridge 也已追到 original readback：它先持久 admit 再 await，取消保留 pending，recover 只重读原 control / worker 事实。它证明了真实控制接线可以工作，但 reader 的 scalar-axis / Q24 数据面不等同 full-vocabulary F32。[worker/cell_sequence_bridge_v1.rs:95–220](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs#L95-L220)、[worker/cell_sequence_reader_v1.rs:33–58](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs#L33-L58)、[worker/cell_sequence_reader_v1.rs:294–305](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs#L294-L305)。

### 4.4 通用 ModelDriver 不能自动补上 owned-process 事实

`ModelDriver` 的 load/run/unload 是实际可实现的 driver 接口；它明确说明 `DriverFailure` / `IndeterminateLifecycle` 不证明物理终态。`InferenceWorker` 管理 loaded-model handle、内存预算、active bookkeeping 与 poison，但 handle 不是可由此审计推出的 OS process ID。run 返回或移除 request bookkeeping 不等于 wait4 / owned remote terminal，也不等于恢复模型 76 项参数。[worker/model_worker.rs:151–192](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/model_worker.rs#L151-L192)、[worker/model_worker.rs:230–459](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-infer-worker-host/src/model_worker.rs#L230-L459)。

因此不能仅把 research `body/full_head` 方法转调这些泛型回调，再填写“owned process complete”。新的具体 backend 必须说明采用同步同进程原生 kernel，还是一个拥有明确 job/process identity 的 worker；后一种必须把已观察终态和完整资源、无法取得的 unknown 成本与原 operation 连接。具体驱动的返回含义不能靠类型名称代替。

## 5. Artifact owner 可复用的部分比“全部都是 mock”更多

这里有真实、可用的 storage / publication API，不应因为最终 F32 接线缺失就否认它们。

`ArtifactCasOwnerV1::load_candidate` 接收已有 File、ArtifactRegistry、artifact ID、预期 write receipt 与 relative identity，核原 receipt、manifest、payload size / digest 后返回 **真实 Vec<u8> 与 ArtifactLoadReceiptV1**。`write_candidate` 也调用实际 create-only payload 写入。其 receipt 保持 DENY_ALL，不会自动给 model activation 权限。这里的 CAS 是 content-addressed storage；不要把它误当 active head compare-and-swap。[artifacts/production_cas.rs:118–216](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/production_cas.rs#L118-L216)。

`LearningArtifactOwnerService` 与 `LearningArtifactOwnerHost` 则有真实 owner lock、host storage、registry journal、independent current-head floor、完整发布阶段以及原 operation 的恢复。publish 是 Prepared → PayloadDurable → RegistryDurable → WitnessDurable → Acknowledged，未知步骤会进入 RecoveryRequired，不会重生成另一请求。实际 create-only 文件写入包含 file 和目录 sync。这是可以复用的持久发行层。[artifacts/owner_service.rs:103–226](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L103-L226)、[artifacts/owner_service.rs:305–590](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L305-L590)、[artifacts/owner_host.rs:376–533](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L376-L533)、[artifacts/owner_host.rs:581–850](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L581-L850)、[artifacts/owner_host.rs:985–1022](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L985-L1022)、[artifacts/owner_host.rs:1415–1436](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_host.rs#L1415-L1436)。

但 current reader 自己明确声明 **point-in-time read，不是在 inference / effects 全程持锁**。它的两次 bounded discovery 是处理并发 publication 的读取，不授权重新执行模型；前后相同 tuple 也不是实际 publication fence 的替代品。owner service 的一次 shared borrow revalidation 同样不声称 distributed effect lock。[artifacts/owner_current_reader.rs:114–132](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs#L114-L132)、[artifacts/owner_service.rs:194–225](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/owner_service.rs#L194-L225)。

`CellParameterBundleOwnerV1` 又是另一个层次：它对 immutable base/adapter/head references 做 expected-head 检查、保存 operation receipts、rollback 用新的 generation；这个具体 struct 使用 Vec / BTreeMap，没有独立文件 journal。它是有用的 composition/CAS 状态逻辑，却不能单独充当持久 owner、模型 loader 或真实执行 lease。[artifacts/cell_parameter_bundle.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs)、[artifacts/cell_parameter_bundle_owner.rs:19–95](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs#L19-L95)。

## 6. 接线不可替代的四个实际缺口

**G1 — F32 请求及完整 raw 的权威持久记录。** 当前研究 attempt 是内存值，旧 control journal 是另一种 Q24 schema / cap。需要由实际 owner 在任何 body / gate / head 副作用之前记录原 F32 request、selected field、all pins、authority/generation/lease 与 deadline；finish 要将完整 returned raw、失败、partial、实际成本和最终记录绑定。unknown 的 intent / output / finalization 都只能按原 identity 观察。没有这一步，不能把非零 digest 当 durable intent 或 receipt。

**G2 — 真正的 F32 body 与完整原 head backend。** 所审 concrete paths 不提供该数据面。最小实现应只做固定模型/profile 的真实 adapter：body 输出这一调用的 raw hidden，gate 用同一 hidden，full_head 用原完整形状与所选 immutable full head；保留原 dtype、bias、layout、arithmetic / reduction / runtime。不能用 Q24 scalar reader、F64 task head、三行 dot / splice、provider text 或缓存结果填充。若原模型图对一整个 prefix 执行 head，而新内核只对最后一行执行，须重新绑定实际 kernel / shape 语义与验收；不能自动继承旧 Torch 调用的逐位结果。

**G3 — 一个跨阶段真实 generation / publication / lifecycle lease。** 从 admit 到 finish，实际 owner 需证明 code、body、parent/head 与 field generation 不变；不仅是比较若干 caller 填的 digest。已有 registry view 可取证，不能单独封住执行中的变更。调用的真实 owner 必须为实际 worker/内核拥有该 fence，并说明同步返回或物理终态、lost handle / late return 的处理。generation 不一致须保留失败，不能切到更新的 field 继续同一 request。

**G4 — publication rollback 与 per-call 模型恢复分开。** immutable bundle 回滚应是原 journal 上新的 successor generation，不能复活旧 generation 的授权。研究 field 保留两个不可变 head，所以字段本身不需要一次调用后“撤销加法”；但实际 backend 若将三行 copy 进共享 resident tensor，仍须独占、完整父状态恢复与失败封闭。ModelDriver unload 或 bundle rollback receipt 都不是这一 restore 的证据；若 backend 直接选择不可变张量，则应给实际不变性证据，不能伪造“已恢复 76 fields”。上述要求来自研究 lease 合同与已有 owner 的不同职责，而非新资格已经通过。[candidate/cell_f32_vocab.rs:86–97](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab.rs#L86-L97)、[candidate/cell_f32_vocab_dispatch.rs:120–158](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_dispatch.rs#L120-L158)、[artifacts/cell_parameter_bundle_owner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/92d7285263766dce888f7d18ec46f4e5f1960fa1/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs)。

## 7. 最小下一实现：复用现有 owner，新增具体 F32 数据面

建议把下一改动压到一个明确的 profile 集成，不再增加一套只有 trait 和 mock 的通用框架。

| 顺序 | 新增的最小具体工作 | 复用什么 | 完成前保持什么状态 |
|---|---|---|---|
| 1 | 新 F32 admission / original-record schema，bounded full-raw sidecar 与 original-only readback | 现有 DurableInferenceControl 的 exclusive journal / commit discipline；真实 Final-use 与 Cell state owner | 不改旧 512-Q24 profile，不 dispatch |
| 2 | 从真实 artifact owner 读取四个 payload 与外部 body/kernel manifests，构造原 `F32FieldV1` | `ArtifactCasOwnerV1::load_candidate`、anchored registry view、既有 `from_payloads` | byte-valid 仍非 active / executable |
| 3 | 为实际持有模型的 worker 写一个具体 `F32ExecutionLeaseV1`；真正调用 fixed body / gate / full-head kernel | 当前 worker budget、dispatch intent、Final-use fence、unknown poison 的既有规则 | 没有该 backend 就不输出成功 lease |
| 4 | 一个真实 owner 把 1–3 串为 `admit/current/finish/read_original`，完成 publication/generation 与 raw durability 的同一操作边界 | 原 artifact publication 与 state witness，不重复建立另一伪权威 | late/UNKNOWN 只原 identity 对账 |
| 5 | 才安排一次新集成验收，保存原 raw、真实调用与完整恢复/不变证据 | 原研究 core 可原字节复用 | 未通过前无 native / production adoption 声明 |

这个顺序不要求重做历史 64-schema 资格，也不把旧九项 mock 测试计为新集成验收。真正的新增检查应只覆盖这次新增边界：effect-before-intent 被拒、相同 pending 不派发、current generation 变动封闭、实际 native body/head 输出完整留存、返回值验证失败仍保留 raw、late/UNKNOWN 不能重派、publication successor 与 parent state 恢复各自有真实证据。**本包没有运行或实现这些检查。**

代码选择也必须诚实：只实现 `ArtifactCasOwnerV1::load_candidate` 到 `F32FieldV1::from_payloads` 的胶水可以取得 byte-valid field，但仍不能实现本任务要求的 real execution owner；本轮没有为它另起一个易被误解为已集成的 Rust adapter。需要 owner 方先选定/提供 G2 的具体生产 backend 与 G1/G3 的权威 schema，随后才能编写可调用的唯一 adapter，而不是从缺失接口猜出函数签名。

## 8. 成本、失败与公开材料范围

研究阶段成本字段是 Option；None 是未知。stage CPU / wall / RSS 不涵盖完整 process、loader、transport、journal、source identity 和 artifact publication。真实集成应分别保留这些范围，不能将几次 method call 的局部费用称为全任务成本。[candidate/cell_f32_vocab_dispatch.rs:78–85](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6181e51d938506becbc9c2e0fcdabb8805c2b4e/research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/candidate/src/cell_f32_vocab_dispatch.rs#L78-L85)。

本审计没有测吞吐、速度、内存峰值、生产运行可用性或部署状态。已读类型中的上限仅是静态合同。所有新文件引用的都是指定 public 仓库内固定 source identity；没有复制账户、token、session、endpoint、私有原始回执或 private 输入。文件名与仓库名不产生访问控制，本包明确为 public 审阅对象。

已有 H staging UNKNOWN、A/B 未派发、旧云拒绝等状态不属于这条 source audit 的恢复范围，保持原样。本轮不会借“尚未接通 F32 owner”去重启历史请求。

## 9. 可复核交付

- `SOURCE_IDENTITIES_AND_COVERAGE_V1.json`：45 个 Rust 原件及补充文档的 commit/path/blob/bytes/SHA256，全文 / 区间 / inventory / 未读范围，八个 tree inventory。
- `REAL_F32_OWNER_INTEGRATION_MAP_V1.json`：各 trait 义务、现有组件、四个具体缺口、执行/authority 状态及下一步边界。
- 本文：来源对应和实现选择；不含未经调用的 API 实现。
- `PUBLIC_MANIFEST_V1.json`：只绑定本轮新交付，不覆盖原包。

结论允许推进的是上述真实集成的下一轮源码工作；它没有给原研究 trait、测试 owner、artifact current view 或 Q24 native reader 授予 F32 生产执行资格。
