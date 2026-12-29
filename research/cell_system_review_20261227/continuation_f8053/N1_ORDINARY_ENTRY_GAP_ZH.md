# N1 实际普通入口缺口与独立验证切片

日期：2026-12-27。固定主线 `52232ed6968dfb1ab94af122ea11f635ae7b2725`。本文件对应 `same-run-next-use-v3.patch`，与 Credit 候选完全分开。

## 1. 已锁定真实调用入口

当前 `bin/hepta-infer-worker.rs` 创建 `AppServerModelDriver`、真实 `UnixFinalUseAuthorizer`、`DurableInferenceControl`，然后调用 `run_intelligence` 或 `run`。二者进入 `native_run_control.rs::run_bound`，构造 `NativeRequest`，通过 `reserve_native` 使用 `NativeReservationState`，最终执行 App Server 的文本 turn/start。

这个入口已经持有 agent identity、generation、model 名、Agentd socket、timeout、原 prompt、request ID、本地 maximum_in_flight。可选 `NativeIntelligenceRunBinding` 只有 run_id、expected_revision、context_digest、envelope_digest。它没有一个已经建立的 CellPopulationRun，也没有选择好的 feature reader/source。

在只读工作树检索中，`AgentdNeuronOwner::new` 和 `CellPopulationRunV1::open` 没有默认普通生产调用者；`dispatch_prepared_cell` 的非测试引用只在自己的桥实现内部。这与文件头“构造 owner 并不激活 daemon”“source/Cell/Circuit/reservation/assignment 仍是外部真实依赖”一致。已有组件可执行，但没有证据表明默认 CLI 已配置这些依赖。

固定源：[实际 CLI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs)、[真正 native reservation 调用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/native_run_control.rs)、[已有异步 feature host](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/sequence_reader_host_v2.rs)。

## 2. 不能从当前入口凭空填出的精确输入

| 已有 constructor/调用点 | 必须由实际 owner 提供的输入 | 当前 CLI 所缺 |
|---|---|---|
| `CellPopulationRunV1::open(file, witness, specs, max_records)` | 原独占 journal 文件、独立 witness、完整有序 `CellJournalPartitionV1` 表、记录容量 | Cell ID、agent/principal/run 的完整 scope、原 definition、source frontier、writer epoch；原路径/原表/原时钟 epoch 的恢复索引 |
| `FileAnchorWitnessStore::open(file, scope, generation, max_records)` | 与原 journal 独立保留且已经绑定的 scope/generation 见证 | 当前 native journal 不能代替该 witness；不能从待恢复 journal 推导最小已确认历史 |
| `SequenceReaderProviderV1::bind(artifact, sequence, selected_runtime, config)` | 已选 `LoadedSequenceHeadV1`、真实准入的 `Arc<ImmutableFeatureSequenceV3>`、本地 executable/runtime profile、固定 model ID 和 attention cap | 原 artifact digest/文件；source principal、purpose、scope、generation、authority epoch、encoder/tokenizer/preprocessor/normalizer/quantization、source frontier、坐标/mask/expiry；不能把 prompt 文本直接视为已准入 Q24 特征 |
| `CellSequenceReaderV1::bind(provider, readout, source_frontier)` | 明确 scalar-axis readout profile、与真实 source 完全匹配的 frontier | 现有 model 名不是这个 readout 的运行时或参数身份 |
| `UnixFinalUseAuthorizer::into_sequence_reader_host(worker_id, generation, scope_digest, metrics)` | 原 worker identity、scope、真实 metrics WAL；同 authorizer/verifier | CLI 的文本 turn 绑定不是 feature scope；不能另造 writer 或替换 issuer |
| `dispatch_prepared_cell(...context, control, attempt_file, prepared...)` | `SequenceReaderPlanContextV1` 的 request/worker/reservation/deadline/scope/NDU；同控制 owner 内已经是 `Assigned` 的 feature request；原 attempt 文件；完整 prepared token | native `reserve_native` 的记录类型不是 feature `InferenceRequest` / `Reservation` / `Assignment`；quota 与 Cell/Circuit lease 不能从 maximum_in_flight 推导 |
| 原 inference-control + FinalUse | 对实际模型、source、作用域和这次 plan 的当前权限；独立发行服务返回的有效 grant | 测试 signer 不能安装到真实普通入口，native turn grant 不能重新标记为 feature grant |

固定源：[source/provider 绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs)、[实际 Cell readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs)、[桥在 Assigned 检查后记录 pending](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/52232ed6968dfb1ab94af122ea11f635ae7b2725/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs)。

因此这次没有把空字段填成默认 digest、没有把 native reservation 转成 Assigned feature、没有增加 production signer，也没有增加第二个生产 writer。要真正接默认 CLI，最小前置工作是把这些已有 owner 的选择结果作为 host composition 一次性安装，且保留原文件/表/clock 的 reopen 索引；字段到位后才接实际调用。

## 3. 本次真正实施的最小依赖验证

两个新增测试直接调用现有 `SequenceReaderHostV2::dispatch_prepared_cell`，使用同一个 `CellPopulationRunV1`、同一个 inference-control、同一个 worker 与真实本地文件。数值来自原 `SequenceReaderBackend`，不是 fabricated model receipt。source selection、assignment 与独立 issuer 是明确的已有测试 fixture。

### `same_run_real_reader_consumes_prior_state_and_continues_after_cold_reopen`

1. 实际准入并执行 A、B 两个不同 operation，同 scope、同 source、同模型 readout，sequence 为 1、2。
2. B 的 checkpoint_before 精确等于 A 的 checkpoint_after；两个实际模型表示完全相同，但不包含操作 ID、序号或时间的 temporal-state 与 eligibility digest 不同，直接证明前态参与了数值计算。
3. 丢弃 run、worker host 与 control 的原内存 owner，用原表和原文件冷重开；checkpoint 整体等于 B，四个原 owner 文件字节不变。
4. 冷重开后实际执行 C，sequence=3，before=B.after，数值表示仍相同、时序状态继续变化。
5. A/B/C 精确历史回读返回完整原 receipt，不读 clock，不再次联系 issuer，不写 control/metrics/Cell journal/witness；更改已用 operation 的 observation 被拒。

### `same_run_stale_preparation_cannot_dispatch_after_another_operation_commits`

先从 revision=0 得到 B 的真实 opaque preparation，随后实际执行并提交 A。B 对应的原 feature request 有自己的 Assigned fixture，但使用旧 token 时，原 Cell owner CAS 拒绝。确认 revision 仍为 1、四个 owner 文件不变、B 的 attempt 文件仍空、没有 issuer 连接、数值执行总数仍是 1。

新测试给每个真实 plan 使用独立 fixture grant ID/nonce，只在测试中用原 synthetic issuer key 签名；没有改变 FinalUse 的单次使用检查。每个 operation 有独立且稳定的 attempt 文件，不复用上一操作的 acquisition fence。

## 4. 交付与诚实范围

- `same-run-next-use-v3.patch`：一个已有测试模块注册，加一个独立 sibling 测试文件；没有修改生产源码。
- `n1_candidate/`：这两个实际源码文件。
- `N1_CANDIDATE_MANIFEST.json`：base/preimage/postimage、两个测试名与实际静态 apply 结果。
- `N1_SOURCE_INDEX.json`：额外九个精确主线文件的 Git blob 与 SHA-256。

本地静态 apply-check 已实际 exit 0。首次标准 Linux Rust 门实际编译并运行 189 项：187 项通过，新增两项失败，原因是测试时钟只有三次样本，而真实 bridge 在 admission、native dispatch、readback、decision、commit 共五阶段取样。失败日志保留在 ROG `evidence-n1-v1`。v3 仅按这五个真实阶段提供递增时刻并断言五次样本精确用完，没有更改生产逻辑或增加任意 fallback。恢复精确基线源后实际重跑：两个新增回归通过，全门 188 项通过、1 个既有真实 CLI 用例因缺少 target/dev-small/codex 失败；正在同 source/lock 下重建 CLI 后完整重跑，不跳过该项。源文件缺失事件、原字节恢复与未知原因记录在 N1_SOURCE_LOSS_REVIEW.json。

若这两个回归通过，它们关闭的是“现有 bridge 能否在真实数值与真实持久文件条件下保留并消费同 run 前态”的验证缺口。默认 CLI 的 owner composition、canonical scoring 的实际消费者、跨 RunStart MEM、参数训练/采用仍然开放。没有 abrupt process kill、断电或真实用户质量评测证据。
