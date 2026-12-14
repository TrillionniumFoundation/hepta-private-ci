# Typed feature 持久 readback：main b49 的独立接线审阅

固定 subject：[`b49ecb2b7b88c95a855572b815bc514ac8413ca2`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b49ecb2b7b88c95a855572b815bc514ac8413ca2)。只读审阅；没有运行测试、模型或 HIA，没有修改生产文件或改变授权。实际读取的工作树为其 split 修复子提交 `a8a8bb48dc720a55f4417d852a89b0d94545e88e`，下列十二个源文件均逐字节与 b49 Git blob 比较一致。本文件是生产纵切面设计输入，不宣称该切面已经落地。

## 1. 可复用的真实 owner 与尚缺材料

**已有单一持久 owner 是 `hepta-infer-core::durable_control::DurableInferenceControl`。** 它的文件锁、append/flush/fsync、replay、容量与 uncertain-write fencing 可以复用。当前 typed feature 路径尚未把完整 `NeuronFeatureReceiptV1` 写入该 owner，因此不能仅靠现有 terminal digest 在重启后恢复 drive/prediction 和原费用。

| 层 | 实际已有内容 | 不能据此声称 |
|---|---|---|
| `DurableInferenceControl` generic records | 完整 generic request、reservation、assignment、版本、终态 observation digest、token/usage；journal 的 Settle 另含 output digest | 已保存 typed vectors、完整 runtime tuple、typed receipt 或 Cell host queue 计量 |
| 同 owner 的 `native_control` | App Server 原请求、dispatch、turn 与完整 `NativeRunOutput`；unknown 保留 slot，后续可原位 reconcile | text/provider terminal 可直接当作 typed feature 成功 |
| 同 owner 的 `native_capture_journal` | 同一锁/文件下的 bounded request/response 字节、身份、reserved response headroom、冷 readback | Observer 字节已经认证；可把 feature 塞成 native capture 绕过其真实 native-record 约束 |
| `InferenceWorker<D>` | 内存 model handles、active request 表、poisoned 状态；真实 driver 结果验证与 typed 投影 | 已有跨重启去重、持久 receipt 或独立 grant issuer |
| Cell owner | 先持久 admission，保存原完整 feature request；恢复只读同一请求 | 缺控制侧结果时可以重新派发、缺费用时可以补零 |

`InferenceLedger`、`FeatureCacheV1`、`SharedWorkerPoolV1` 是内存状态机/缓存/队列，不是可替换该权威持久 owner 的 request store。`native_capture_journal` 提供可借鉴的同 owner 扩展形式，仍应保留 feature 自身的类型、语义和身份，不能误用现有 native/Observer 协议。

## 2. 真正调用者与仍只是组合接口的位置

实际生产 executable `hepta-infer-worker` 建立 `UnixFinalUseAuthorizer`，打开 `DurableInferenceControl`，调用 `AppServerModelDriver::run` 或 `run_intelligence`。`native_run_control.rs` 在 provider 接触前保存 reservation/dispatch，在返回前持久真实 observation；重开可能已派发的请求只查询原执行，不重新跑模型。它使用的是 native App Server 路径，**不是 `InferenceWorker::run_neuron_features_receipt`**。

反过来，`hepta-infer-control` executable 明确打印“没有已配置真实 reservation/worker authorities 的 owning host”并以 64 退出。不能把这个入口改成按用户传入字符串自造 grant 的新生产 owner。

全 `codex-rs` 调用搜索及所选函数深读发现：

- `run_neuron_features_receipt` 有真实实现，但所见调用在测试；普通 `InferenceWorker::new` 命中也在测试模块。它不能单凭 public 方法算作默认生产接线。
- `AgentdNeuronOwner::tick` 和 intelligence 的 `run_neuron_tick_v1` 是真实 library composition caller，最终调用 `tick_with_inference_control`；其 port 仍由泛型调用者提供。Agentd 源注释也明确构造该 owner 不会自动激活 daemon startup。
- `NeuronInferenceControlPort` 的非测试具体实现 `ReceiptPort` 只负责把已取得回执送入同一验证路径，不派发、不鉴权；`InferenceControlModelPort` 是消费 typed receipt 的适配器。
- `CellInferenceReadbackPortV1` 的具体实现所见全部在 tests/test_support；`infer_cell`、`infer_cell_with_clock`、`recover_cell_inference` 本身是 public library 入口，所见没有非测试具体生产调用者。

因此增加一个无人构造/消费的 wrapper 不能关闭生产纵切面。需要同时给出实际 host 装配位置、原请求许可来源、可工作的 driver、同 owner 持久 readback 及真实消费者；否则应准确保留为源级组件能力。

## 3. Cell 侧已建立的不变量

`CellInferenceReadbackPortV1::read_feature(&mut self, &NeuronFeatureRequestV1)` 返回 `Result<Option<NeuronFeatureReceiptV1>, NeuronModelError>`。其契约是只读原 inference.control 请求，不能 submit、reserve 或 execute。None/Failed/Cancelled/Indeterminate 不释放 Cell pending，也不证明零计算。

`recover_cell_inference` 顺序核对：当前时间不早于 admission、operation/semantic digest 一致、当前 snapshot 等于已保存 predecessor、原 raw input 重新编码所得完整 `model_request` 与已保存值一致、deadline 相同、原 host queue 计量存在，最后才调用 readback。恢复不会给新输入另造请求。回执再经 `InferenceControlModelPort` 验证全部 typed request 身份、状态，再由 `validate_model_output` 核对预期完整 runtime profile；超时恢复可保留实际费用而在后续决定/提交中弃权。

`NeuronFeatureRequestV1` digest 包含 request ID、generation、model ID、encoder/head/weights/input digest、完整 Q24 feature 数组及 output width。owned/view 形式必须字节同义。receipt 还绑定完整 runtime tuple、向量、memory/transient/queue/latency、status；输入和成功输出均有 width≤512 与 ±8Q 的边界。失败/取消/未知状态必须无输出向量。

**这里是内容和语义验证，不是 worker 身份认证。** receipt 的 authority 被固定为 DENY_ALL；verify 拒绝授予权限的 receipt。真实运行时与 model/weights 的身份仍须接回原可信 host/worker 与 Cell profile，不能把任何人可计算的 digest 当成签名或执行许可。

## 4. 原费用恢复还有一个不可抹掉的崩溃窗口

`infer_cell_with_clock` 的顺序是：

1. 取 admission clock，持久保存 admission，令 `host_queue_age_micros=None`。
2. 取 dispatch clock，计算真实 admission 等待时长，检查 queue/deadline，立即调用 control；这次采样与调用之间不插入 durable write。
3. control 返回（成功或错误）后，才把原 host queue age 写回 Cell owner。
4. 验证 receipt 并把 host queue age 加到控制侧 queue cost。

如果在第 2 步之后、第 3 步持久成功之前崩溃，即使控制侧将来已有完整 typed receipt，Cell 仍没有原 host queue measurement。当前 `recover_cell_inference` 在接触 readback 前返回 `UnmeasuredQueueCost`。这是现有保守协议，不是读到成功回执就可忽略的计费字段。新存储切面应保留这种 pending/unknown，或另设计能保留真实采样来源的协议；不能用 0、恢复时钟差或后端 queue 时间替代。

兼容 `infer_cell` 把 host queue 记为 Some(0)，其文档明确只报告 control port queue、不测 durable admission wait。不能选择这个旧入口并对外宣称已经获得全路径 host queue 费用。

## 5. Worker 与授权边界

`run_neuron_features_borrowed` 在 driver 前核对当前 grant、模型、tokens、deadline、canonical payload 与 lease payload、memory headroom；worker generation 来自固定 worker/grant。投影 typed receipt 使用该 worker generation，因此接线必须在计算前核对它与原 typed request generation 一致，不能在收到结果后改 generation 使 digest 对上。

Worker 的 `ResourceGrant` / `WorkerRequest` 是宿主提供的数据结构。`validate_grant`/`validate_request` 检查域、期效、revoked、限额和绑定，没有自行向可信 authority 取证；这些结构本身不赋予新 host 发 grant 的权力。原 reservation/assignment/lease 与实际 worker 绑定必须来自已有 owner，而不是接线代码拼出“看起来合法”的字段。

driver 的 opaque `DriverFailure`、`IndeterminateLifecycle` 和未观测 terminal 会 poison worker；未来物理工作被拒绝，active-map 清理不等于执行已停止。driver 所报 encoder/head 不一致、输出/内存不合格也会拒绝并按对应路径 fence。`run_neuron_features_receipt` 只在完整 worker 验证后投影回执；非成功状态携带部分向量会被拒绝。失败没有完整可信计量时，不能补一个零费用失败回执来使账本完成。

这与 [native64 原资格](hia_branch_followup/native_execution_review.md) 的 late-trap 一致：11 个 output words 已写仍必须整 batch 拒绝。持久成功应取完整 terminal/contract 验证后的 typed receipt，不能取原始 buffer、可解码前缀或最后一个写入字节。

## 6. 对控制侧持久化切面的具体约束

`DurableInferenceControl` 已有 `try_lock` 单 writer，重放前加锁；invalid transition 在写盘前拒绝；clone/apply 后 append+flush+sync 成功才替换 live map。partial write/fsync error 使该 owner poisoned，直到明确检查并 reopen。重开遇到不完整行拒绝，不静默丢尾。现有容量为 16,384 records、64 MiB journal、8 MiB 单行，capture 对未来 response 预留空间。

generic `RequestRecord` 无完整 typed bytes；而且其 `RequestState::Indeterminate` 被视为终态，不能随后用不同 observation settle 为 Completed。native 命名空间的 Indeterminate 则保留 reservation，允许同原运行的后续 observation。新 feature 行为必须明确选定语义，不可在两个命名空间之间借名字假定相同恢复能力。

最小实现若使用原 owner，应能证明：

- 首次物理调用前，同一 owner 已持久绑定完整 typed request 与真实 reservation/assignment/worker generation；重复 exact request 只能读回，变参冲突必须先于调用拒绝。
- 完整 typed receipt 经过原 request 和 runtime 验证后，在返回消费者前持久；精确重放不追加、不再调用；冲突 receipt 不覆盖。
- 接触 driver 但尚未保存回执的崩溃只保留“可能执行”，不能重开后再派发。worker 的内存 poison 不能替代这条持久事实。
- 结果空间在调用前预留，readback 受同一 poisoned-owner/容量/字节校验约束；不能用旁路 sidecar 绕开原 owner 锁和提交边界。
- 不改变既有权限、issuer 或默认启用范围；指定的真实消费者能读回该已绑定结果。缺消费者或真实许可来源时，这个子项仍开放。

## 7. 原始源身份及本轮范围

下表全部为 b49 文件；相同源码副本 SHA-256 已与工作树检查。此处精简列 Git blob，便于直接从固定 commit 复核。阅读范围为接口/调用链与上述关键分支，不宣称十二文件每行均作形式证明。

| 路径（`codex-rs/` 下） | Git blob |
|---|---|
| `hepta-neuron/src/cell_inference.rs` | `6a3eca4f35dfe570c514836b5faf94dbc6fb665a` |
| `hepta-neuron/src/inference_control.rs` | `4a18bed8ebb8299de2e23001f89924a14a6ecf03` |
| `hepta-infer-core/src/neuron_feature.rs` | `03fab127ea8daedd4f5b1d332a47c2e78aa5f8b6` |
| `hepta-infer-core/src/durable_control.rs` | `ded28965e4c2420fb7847560858a609df7e8d9dc` |
| `hepta-infer-core/src/native_control.rs` | `de71aa4a4b75b46cff0f95a9adfd69dd6704bab6` |
| `hepta-infer-core/src/native_capture_journal.rs` | `92a50ff703961ec3f454c9351d5bc96109d63929` |
| `hepta-infer-worker-host/src/model_worker.rs` | `b4112130bad55a3b2c2e1f5b0f411f96bb40c6c7` |
| `hepta-infer-worker-host/src/native_run_control.rs` | `3fa347b310b5f00655d8ae0f0d83679763de0732` |
| `hepta-infer-worker-host/src/bin/hepta-infer-worker.rs` | `e1722f4f219ef60c0672159508239531c106be58` |
| `hepta-agentd/src/neuron_runtime.rs` | `58b196367826f87b9a0c65f7d24fd229b8d47413` |
| `hepta-intelligence/src/neuron_runtime.rs` | `d8ec317e73cf73b8e971654d977ca436053a018f` |
| `hepta-infer-core/src/bin/hepta-infer-control.rs` | `668369cbb5484be2c54ce2c5e376e7f1a879640d` |

现有测试源已读到 missing/unsuccessful receipt 保持 pending、late recovery 保留 usage 并弃权、host queue 缺失阻止恢复等场景。本轮没有运行它们，也没有将其存在写成新绿结果。生产修改尚未分配文件；本次未创建未消费 wrapper 或虚构授权。
