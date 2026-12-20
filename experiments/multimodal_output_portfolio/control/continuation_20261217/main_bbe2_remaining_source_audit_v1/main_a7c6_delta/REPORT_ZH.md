# bbe2→a7c6 全树差分与 Feature / Sequence 实际接线增量审阅

## 1. 结论

新 main 确实增加了一个可执行的 sequence-head consumer：`SequenceReaderProviderV1` 在已有授权 worker 的执行边界内调用 `evaluate_sequence_heads_v3`，得到 Q24 数值 score，生成完整 feature receipt，并配合两个 durable journal 做结果读取。它不只是 export 或空 trait。

但这次增量**没有产生默认的物理 encoder tensor→shared feature→Cell/Agentd 全链**。provider 接收已经存在的 ImmutableFeatureSequenceV3，不调用 Encoder；新 async host 明确不激活 Agentd、不实现现有同步 Cell port、不选择 source/模型、不建立 reservation/assignment，也不结算费用。全量 tree diff 没有 Agentd 改动；已读的普通 Agentd/Cell consumer 仍与 bbe2 同字。不能因新增真实数值 consumer 就把尚未安装的 caller 和 source owner 当作已部署。

它也没有补出本轮完整多模态 law。一次输出是 `drive_q24=[score]`、`prediction_q24=[0]`、一个真实进程 RSS sample 和该 kernel 的 latency；没有四模态 raw decoder payload、每个合法动作及 chance 分支、各输出质量、完整费用或 32 条条件 floor。这里的 prediction 零是声明的 score-only 输出格式，不能解释成实测未来质量、费用或风险为零。

本包只做源码/元数据/原字审阅。没有编译、运行 tests、模型、AST、solver、H/HIA/CI 或更新 ref。commit 自述的 172/172 测试与文档的 qualification 描述尚未作为正常 CI 原件核验，不计执行证据。

## 2. 固定身份与全量差分

| 项 | 固定值 |
|---|---|
| repository | TrillionniumFoundation/hepta-private-ci |
| 原 commit | `bbe2f802c42748a3fbc53ad04937058f0dc459d9` |
| 原 tree | `620a80deab45f92a0787461bcfd299b4ef337e26` |
| 新 commit | `a7c6c37848ffaddba8f4addd808c4a97945b3975` |
| 新 tree | `fcf92c91d8d27e13aba7c1133f7d129dd71f424c` |

正常 Git commit/root-tree GET 显示只有顶层 codex-rs 的 tree SHA 改变。正常递归读取该新子树返回 11,614 entries，`truncated=false`；其他顶层项以相同 mode/type/tree SHA 继承已核 bbe2 完整清单。组合后逐层重构全部 **1,672 个 tree hash**，含 root，全部相等，不依赖 compare 的 300-file 显示范围。

完整新树共 **14,299 entries / 12,628 files / 1,671 directories / 0 gitlinks**。精确 path 差分是 39 项：7 个目录节点、32 个文件。文件为 **24 新增、8 修改、0 删除**，都位于 infer-core、infer-worker-host、neuron 三个 crate。新增为 9 implementation、13 test/support、2 docs；修改还含 1 个 BUILD.bazel。ALL_PATH_DELTA.json 保存全部旧/新 mode、type、SHA、size。

旧 208 个全文文件中 202 同字、6 改动；加第 5 批后旧 230 中 224 同字、仍是同 6 个改动。未变正文没有重复全文阅读。八个修改文件共 34 个完整文本变化块，全部严格正反重构旧/新全文；其中六个是已读正文的语义增量，另两个未曾计入完整覆盖的 lib/build 已补全文。

2,054 项纯数据身份检查覆盖新全树、旧覆盖 tuple、32 原件及全部八文件双向变化。另 82 项检查核最终阅读账、14 新全文原件和覆盖统计。它们不是源码执行。

## 3. 六个既有全文文件的增量

以下六件以“已审完整旧正文＋全部新差分及上下文”继承静态语义，不冒称重新逐行全文读了所有未变行。修改完整前后像和 34 块差分包含在本包。

| 路径 | bbe2 blob | a7c6 blob |
|---|---|---|
| `codex-rs/hepta-infer-core/src/neuron_feature.rs` | `cb8fb7f2e75d134b6fc55272daadf850f779a147` | `f3725c47ea2e9fc0847a119698699f6f654f4857` |
| `codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs` | `1a59a211111a8cc62743ee505384f942116c5fcc` | `1c640f31418d65092ec2132d37c3e27e98032259` |
| `codex-rs/hepta-infer-worker-host/src/lib.rs` | `fcc7792a30203bf81758667513f74167345631d9` | `b7b8ec852f1c98b870187de0e4c09a6301fd68fb` |
| `codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs` | `ff31386c185bd3d7001d00680dbc79ad796f527b` | `6b90f174070b53816e1a98a77970d9df65e46b2c` |
| `codex-rs/hepta-neuron/src/lib.rs` | `d598abf4962a4f2d9c4d998d4219cb1c5151c6e5` | `4863574793fca8c0d0fae7d333af082a0583e9dd` |
| `codex-rs/hepta-neuron/src/metrics.rs` | `b8a7cb59d4cb0f1e773f55b9e176ceef3f06f847` | `5e39980894a45f84ecc03a858859c2d5dffef5d3` |

- infer-core neuron_feature 新增 `neuron_feature_runtime_tuple_digest_v1`，通过已有 request/runtime 校验器取得运行时身份，供 plan 构造使用；原 receipt 构造/验证复用它，避免靠构造假设的执行 receipt 获取 runtime digest。它只核绑定，不是模型已执行的事实。
- worker 的 final_use_authorizer 抽出无默认 operation、也不 claim 的 Unix exchange；旧 turn_start 协议仍构造自己的请求并在旧路径消费 token，新 Feature V2 协议单独使用 transport。
- neuron_microbatch 保留 LegacyV1 domain/destination；FeatureV2 用独立 plan/scope/payload/destination。原执行 digest 字节序列抽到共用 helper，未改变其域、数组顺序或整数序列化。
- metrics 保存 completion 的真实 execution_digest 和是否跟随匹配 dispatch intent。新的 recorded_execution 是只读历史查询：poisoned 返回错误、未决 intent 返回 None；after_dispatch_intent 是 WAL 结构事实，不是独立授权证明。旧直接 completion 仍可记录，但新 V2 recovery 另要求确有 intent。
- 两个 lib 增量只显式导出新类型/模块；export 本身不表示已由默认 owner 构造。

## 4. 新全文范围与调用链

新增 **14 个此前未计全文的路径，2,757 行、108,268 字节**：11 implementation（含 unchanged 的 sequence_feature_v3 必要依赖）、1 BUILD、2 docs。6 个修改的旧全文文件另外做完整增量审阅；不重复增加不同路径数。

| 新全文路径 | 行数 | blob |
|---|---:|---|
| `codex-rs/hepta-infer-core/src/lib.rs` | 282 | `2d5036446a6bc926436d626d63365e03908310dd` |
| `codex-rs/hepta-infer-core/src/sequence_feature_v3.rs` | 624 | `685d53563195dcee0db482c67fbc1c15c4ffc6b2` |
| `codex-rs/hepta-infer-worker-host/BUILD.bazel` | 18 | `3c1d637fa85df0845611299f0ee9f5a88908c04d` |
| `codex-rs/hepta-infer-worker-host/NEURON_FEATURE_GRANT_V2.md` | 115 | `3b6bcd75fd79cb00cf39b8e34699ab44a8cf9a7f` |
| `codex-rs/hepta-infer-worker-host/SEQUENCE_READER_HOST_V2.md` | 95 | `509d1a6b9856514d6aaf1d1b3d0bb75792e9395d` |
| `codex-rs/hepta-infer-worker-host/src/final_use_feature_grant_v2.rs` | 191 | `d3ccd7ac0948c3fdac464ba7a817f3df2df5a55f` |
| `codex-rs/hepta-infer-worker-host/src/neuron_feature_acquisition_fence_v2.rs` | 112 | `c5f8eabcba1582ccf3ce4c7f7fe77bc136409a3f` |
| `codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs` | 275 | `5c9d45924ffa8696f64413b750213ce3d37c0068` |
| `codex-rs/hepta-infer-worker-host/src/neuron_feature_grant_proposal_v2.rs` | 138 | `7ce8e717b48fa95354f099b8e318abf1fc8e5611` |
| `codex-rs/hepta-infer-worker-host/src/neuron_feature_plan_v2.rs` | 97 | `e1c5431eb1f8a18ea827578d2463bb05fea0e089` |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_artifact_v1.rs` | 174 | `e43151b177892914b9c1c00534ba3678431ac7ba` |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs` | 164 | `0f94c219f9a24d3d2008ed045879b0137807019b` |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs` | 304 | `9cefcf15c0cf4ed951e02dc5561139cbdd4379b7` |
| `codex-rs/hepta-infer-worker-host/src/sequence_reader_runtime_v1.rs` | 168 | `cd59c029b49bb5b0e27ceda8bd9ca86d881b762e` |

### 4.1 输入仍是已存在的 sequence，最大 512 个数值词

`ImmutableFeatureSequenceV3::build` 接收 caller 提供的 Q24 row-major tensor、mask、coordinates、expiry 和完整 identity。它校验 rows≤256、width≤512、shape 一致、有效/填充 mask、值域、空间/时间规则和 logical payload；不运行 Encoder。其 cache 的 resident_payload_bytes 是逻辑 payload 计数，不是 RSS、显存或实测 forward 次数。此依赖在 bbe2 与 a7c6 完全相同，原来未全文，本次补齐 624 行（含内联测试，未运行）。

`SequenceReaderProviderV1::bind` 再加更窄的旧 V1 feature wire 约束：**整个 tensor 的 values_q24.len()≤512**，不是每行≤512。超出即拒绝，不自动截断、pool 或改变上游 tensor。该 provider 不能直接承接任意长度/宽度的实际 encoder hidden tensor；若真实输出超界，需要一个独立、明确且由真实 producer 执行的 projection/quantization profile，不能在这里静默降维来过门。

provider 同时固定实际 head artifact、sequence、已选运行时和 attention pair 上限。source binding 覆盖 sequence identity、content、expiry、work cap、artifact 和 model manifest；grant DTO 只携这些值和 flattened features，不从 digest 反建原 mask、coordinates 或输入 history。真正 source owner/issuer 仍须独立核这些原事实。

### 4.2 实际数值生产发生在原 worker effect 边界内

LoadedSequenceHeadV1 对 host 打开的 regular file 从零读取≤64 KiB、核独立选定 SHA、解析相同字节，形成 immutable SequenceCellHeadV3。该内容绑定不提供 source admission 或执行授权。

SequenceReaderRuntimeV1 在 Linux 读取实际 /proc/self/exe（明确上界）并和受保护 host selection 比对；还绑定四个实际编译源 include_bytes 及软件 target profile。该 identity 不是远程硬件 attestation、cgroup 限额或某个具体 CPU 证明。BUILD.bazel 的新 compile_data 与实际 include_bytes 对应；未编译验证。

provider.freeze_plan 把原 principal、generation、authority epoch、source/preprocessor/encoder/model/weights、scope/NDU、worker、reservation、deadline 绑定到新 NeuronFeaturePlanV2。source tokenizer/normalizer 与 selected model runtime tokenizer/preprocessor 分角色保存，不因名称相似而假定是同一个阶段。

provider.run_authorized 将该计划交到已有 worker。FeatureBridge 先记录 control intent；在 fsync 后、真实 computation 前按当前系统 clock 重验 grant/plan deadline；调用唯一 selected backend；要求 runtime 完全相等和 Succeeded，保存 observation，再让原 worker 完成 terminal metric。新 recovery 必须同时匹配 control 的完整 receipt 和原 worker WAL 的 execution digest、对应 intent，以及当前请求/worker/scope/generation绑定，不重新查询模型或结算 reservation。

真正的 head 数值调用是 `SequenceReaderBackend::execute_feature → evaluate_sequence_heads_v3`，参数是保持原样的 sequence、head、当前 freshness/identity/content 和 work bound。其返回 score 与 head digest 进入 feature receipt；一份实际 RSS sample 来自 /proc/self/status。transient_allocation_bytes 仅四个 per-row scratch Vec 的逻辑内容，不含 allocator、全进程 transient 或 peak RSS；queue_age=0 仅表示同步 provider 没有内部队列，不能推广到 issuer/host 的等待。

### 4.3 acquisition 与 async host 也是实质实现，但仍为 opt-in

`NeuronFeatureGrantRequestV2` 的独立 schema/operation 会重建完整 plan 和 binding。一次正常 exchange 返回的是 UnclaimedNeuronFeatureGrantV2；新 client 不签发、不消费 nonce、不做 turn_start fallback。它核响应/epoch/deadline/结构，更新同一已有 revocation state；最终签名、时效、revocation、单次使用仍由原 worker claim/fence 执行。本批只核正常功能接线，没有运行安全攻击或旧版绕过演示。

`SequenceReaderHostV2::run_existing` 使用原 request 对应的 host-owned file。先恢复完全匹配的双 WAL 结果；已有 attempt、单边 intent/result、worker attempted 或未满足 Assigned 时进入 ReconcileOnly/错误。新调用才会 preflight、写满并 fsync 40-byte acquisition fence，再 await 一次 issuer；收到后从 held provider 重建同 digest 的计划并进入原 worker。取消、denied、未知 transport 或未决结果不会清掉此记录；需要原 owner 的后续 reconcile。锁/文件映射与目录 durability 仍由真实 host 持有，不是反 rollback 证明。

这些 source 均明确不创造 source currentness、Cell/Circuit lease、reservation/assignment、默认 NDU scope、生产 issuer 或 budget settlement。异步 acquisition 的等待不在 model receipt 的 kernel latency 内；传入资源 sample 取在 await 之前，也不是整个调用的 CPU/peak memory。

## 5. 是否形成默认 encoder→Cell consumer

答案分两层：

1. **已有真实 head consumer。** 新 provider 会调用旧、已全文审的 Q24 Sequence Reader kernel，源文件不是仅 wrapper/export。正常 host 可在独立 admission 完成后显式使用它；这里没有实际执行证据。
2. **默认端到端 producer/consumer 仍未形成。** 全 32 文件增量不改 Agentd startup、runtime_tasks 或 Cell runtime。新 host 自述并实现 async run_existing，但现有 `AgentdNeuronOwner<W,P>::tick` 仍要求同步 `NeuronInferenceControlPort`，`infer_cell_with_clock` 同步调用 execute_feature_view，并在原 owner 保存 host queue 时间。该两文件当前 SHA 与 old94 完全相同。不能直接把一个 async helper 塞入同步 Cell port，也不能通过漏记等待或阻塞桥假装 clock/lease 语义没有变化。

新增 32 文件的精确 symbol scan 中，构造 provider/调用 run_existing 的新增外部 callsite 位于 tests/support；生产实现之间有上述实际 dispatch 关系。该扫描不代替这些测试文件的全文审查，也不把“此增量未安装默认 caller”扩大成“全项目任何部署都不存在”。

已有 Agentd caller 的确切原件：neuron_runtime.rs `58b196367826f87b9a0c65f7d24fd229b8d47413`；Cell inference `6a3eca4f35dfe570c514836b5faf94dbc6fb665a`。旧 model_worker_sequence_v3 正文继承第 2 批且与新 tree 相同，仍使用 checked Q24 数值 kernel，不是本轮 Python F32/generator/actor 全树。

## 6. 最小后续实现建议：落在真实 owner 的生产与消费点

不建议再新增一个 data-only wrapper 后宣布闭合。当前真正缺的最小两段是：

**第一段：真实 encoder 完成时产生可消费 tensor 原件。** 实际 encoder/backend owner 必须从本次 forward 取得 rows/width、原值及明确 Q24 转换、mask、coordinates、完整 source input/preprocessing/adapter/runtime 绑定、expiry/owner epoch 和观测 cost。用这些真实字段调用既有 ImmutableFeatureSequenceV3::build，再直接传给已存在的 provider.bind/freeze_plan。不能由请求中的 digest 或一条 terminal text 虚构 hidden tensor；对于整 tensor 超 512，必须先由已声明 producer profile 真实执行投影，并独立记录其误差/identity。现有四个新 reader 文件不提供物理 encoder 后端，所以没有一个只增 DTO 即能完成这一段的诚实补丁。

**第二段：在既有普通 request owner 中消费已准入的 provider。** 保留实际 source/current Cell/Circuit admission、reservation/assignment、原 metrics/control journal 和 attempt file，按明确异步生命周期调用现有 run_existing；将其完整 receipt 送回真实 Agentd/Cell pending/readback/commit 流程。同步 tick/execute_feature_view 的型别边界要求 owner 级显式设计，不能在 provider 内暗建 runtime 或改成默认部署。最小可审改动应包含一个真实 owner 调用点和其原始完成/恢复路径，而非只新增公开构造函数。

与此同步，issuer wait、host queue、kernel latency、CPU/RSS 的测量范围分别记录。已结算费用与下一次 prospective quote 分开；未知费用保持未知。已有 infer_cell_with_clock 的 host queue 记录不可被 model receipt 内的 0 覆盖，也不能把 recovery 时间补作原执行费用。

未来有意义的功能验证范围应是：一个由真实 source owner 产生并准入的 bounded sequence，经过真实普通 assignment 与独立 issuer、一次 kernel、两 WAL 和原 attempt file；将同一 receipt 在当前 Cell/Agentd consumer 上完成一次或原路恢复，核实际 clock/费用字段与执行次数。仅 local issuer/tensor fixture 可先验证函数契约，但必须标 qualification，不能替代部署/encoder provenance。此次没有准备或执行这些测试。

即便上述两段闭合，也只增加一个实际 score/observation producer。完整四模态 law 还需要真实 decoder raw output、合法菜单、全部 chance 核、逐结果质量/费用和原 floor；本 provider 没有这些字段，不能将一个 score 改名 quality vector 或一般 recursive g。既有 canonical utility/collection 次序与 owner/DENY_ALL 保持；当前没有修改源码或提出重复旧 coordinate 修复。

## 7. 覆盖口径与未验边界

在 a7c6 上，224 个正文按相同 blob 继承，6 个按完整旧正文＋全部新差分继承，14 个新路径全文读完，共 **244 个当前已审路径**。其中不把 6 个增量称为又读一遍全部未变行，也不把 13 个新 tests/support 的原件 fetch 或 symbol scan 计作全文。

新 tree 的剩余文件统计：implementation **4,081**、test/support **2,050**、workflows **61**、examples **57**；49 个 Hepta crates 剩 implementation **695**、test/support **598**、examples **24**。这是 path 分类，不是自研功能已通过的比例。vendor/generated、数据/归档副本仍分开排除。

Neuron implementation 仍为 50/50 已审（lib/metrics 新差分已闭），但因为新增 metrics_recovery_tests，当前未全文的独立 test/support 是 **52**，examples 仍 **4**。不能继续用 bbe2 的 51 标当前 a7c6，也不能用 commit message 把这 52 文件写作执行通过。

本次连续审阅期间，三次工具调用在实际派发前因新消息中止（第 5 批源码保存、a7c6 正文展示、最终 metadata reader 载体修订各一次）；后续从已保存完整原字继续，未产生仓库代码执行。最终身份 reader 可直接读取本包 FULL_TREE_A7C6.json；为核可再现输入接口，纯数据 reader 再读一遍后仍为相同 2,054 项，未增加独立检查数。新 main 后续若再变化，按新固定 tree 追加，不覆盖本包历史身份。
