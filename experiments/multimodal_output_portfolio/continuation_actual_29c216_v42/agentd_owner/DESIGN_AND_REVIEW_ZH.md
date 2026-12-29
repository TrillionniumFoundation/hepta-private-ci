# Agentd 真实 neuron owner 生命周期：独立最小补丁

## 结论与来源

这是可供根线程应用、编译和行为验证的 source-only 补丁。它把现有 Agentd canonical runner 的 neural stage 接到一个长期持有的真实 `AgentdNeuronOwner<W, P>`，沿既有 `NeuronRuntime` 的 prepare/commit/reconcile 机制推进真实 journal 与独立 witness。本轮没有执行 Rust、模型、native、候选或 H 作业；编译、格式化、Clippy、七个行为测试与实际产品配置均待根线程验证。

固定基线为 main `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`，tree `fd057bde6e18e0f4f7029708367744ac927b849a`。`base/` 保存十个被改文件的完整原字，`corrected/` 保存全部修改后的完整文件和三个新模块，`MINIMAL.patch` 是对应文本差分，另按 runtime API、产品生命周期、生产 serving、行为测试四个不重叠部分拆为 01/02/03/04 便于审阅。完整来源见 `BASE_SOURCE_PINS.json` 与 `READ_SCOPE.json`，不是从历史摘要复写源码。

旧 main 的实际缺口在 `intelligence_product.rs::collect_neural_signal`：端口直接消费调用方提供的 `SparseConfig/SparseTick/previous`，调用纯 `sparse_tick` 后只发布 checkpoint digest。虽然同一 crate 已导出 `AgentdNeuronOwner`，这个长期 owner 没有进入该调用链。原 owner 测试只检查类型名称。补丁不把这一事实夸成主仓不存在任何推理或训练功能。

## 现有机制为何足够

`hepta-neuron/src/runtime_prepared.rs` 已有 owner-incarnation-bound 的不可克隆准备 token：`prepare_model` 先核真实 journal 前序、sequence、clock、scope/objective、容量和独立 witness，再走模型 receipt 验证与纯 journal preview。准备本身不追加 frame，也不 CAS witness。

`commit_prepared` 再核 live owner incarnation/config、原 input、当前 journal 前序和 witness，调用原 `SparseJournal::commit` 写入并同步 frame，然后 CAS witness。CAS 失败时原 runtime 保存 pending，返回 `WitnessAfterCommit { anchor, error }`。`reconcile_pending_tick` 只接受同一 pending 的精确 input/anchor，不再调用模型或追加 journal。

这三个算法、`preflight`、`model_request`、原 `apply_tick` 和全部 Q24 数值逻辑保持原字。补丁只将 opaque token 和受限的 inference-control preparation/commit/reconcile 接口公开给 host；没有公开任意 `NeuronModelPort` preparation，也没有放开 token 字段、clone、decode 或 checkpoint 导入。

## 可执行连接

1. 宿主先按已有 `NeuronRuntime::bootstrap[_bound]` / `recover[_bound]` 等入口建立或恢复 owner，保留其真实文件、配置、scope、独立 witness 和实际 `NeuronInferenceControlPort`。
2. 新 `AgentdIntelligenceNeuronOwnerV1::new(owner, input_provider)` 持有这个 owner。它只接受宿主代码提供的 feature-input provider，不能由请求 JSON 安装 runtime、模型或 witness。
3. provider 接收 canonical port input、冻结 snapshot 的 body generation，以及此 owner 的真实 journal anchor。它返回完整 `NeuronTickInputV1`；新连接核 run ID、objective、NDU predecessor、body generation、previous digest，原 runtime 再核实际 feature words/digest、sequence/clock、scope 与模型 receipt。
4. 宿主在封入 `Arc<Runner>` 前调用 `.with_neuron_owner(handle)`，再走已有 `AgentdConfig::with_intelligence_product_runner` / invocation-provider / ObjectiveStart 路由。重复安装 owner 返回明确错误。
5. 现有 worker 池和 permit 生命周期不变。后台只进行 owner preparation。未配置 owner 时，保留现有纯 sparse-input 行为；配置后发生任何错误都不会回退到旧 supplied drive/prediction/previous。
6. 准备成功的真实 checkpoint identity 成为 neural receipt，并写入当前 intuition request 的 `state_digest`。候选 utility/confidence 等仍来自原宿主输入，补丁不声称这些值已由新 neuron 状态重新训练或推导。
7. 只有 canonical 组合返回 Ready、主路径重新通过原 currentness fence、总期限仍有效时，才在主路径同步消费 token 并提交。提交返回后继续核 neural-stage 的 preparation + publication 累计时间、总期限，以及原 runtime abstain 标志；随后再读真实 authority 文件，通过第二次 currentness fence 和期限检查才允许 Ready。
8. 原 `state.rs` 曾在 owner 执行前克隆 intuition request。补丁在生产 policy 认证前把这份副本的 state digest 绑定到实际已提交 checkpoint，与 canonical 端口真正使用的输入一致；其余原 policy 证据、签名与资格门均继续核验。旧证据若不适用新状态，必须真实拒绝，不会自动重签或改证据。
9. 所有后续 Fleet/currentness、policy、run/context 失败均保留 neuron 输出。若 policy 已提交，也保留嵌套的原 policy receipt；pending-witness 的 typed error/input 经过 Agentd 服务转换仍可取回。
10. Ready 新增只读 `neuron_output()`，提供已经完成 journal + witness 的完整实际 runtime 输出。原 canonical envelope 的 neural digest 必须与 token 对应；提交结果没有伪造为另一份旧 sparse receipt。

推荐的宿主调用形状如下；其中 owner 与 input provider 必须由已有授权初始化路径提供，示例不生成环境或真实模型资格：

```rust
let neuron = AgentdIntelligenceNeuronOwnerV1::new(owner, input_provider);
let runner = AgentdIntelligenceProductRunnerV1::new(authority_path, verifier)?
    .with_evaluation_trust(authenticated_evaluation_trust)?
    .with_neuron_owner(neuron.clone())?;
let config = config.with_intelligence_product_runner(Arc::new(runner))?;
```

provider 必须以传入的真实 anchor 确定下一序号，不能在可放弃的准备中不可逆地消费观察、sequence 或外部状态。其 subject/feature 获取属于宿主授权边界；本补丁不引入任意路径、自动 journal 初始化、环境变量或默认模型。

## 提交、失败与恢复

|发生位置|持久状态|返回/后续|
|---|---|---|
|前置绑定或 inference-control receipt 拒绝|不追加 journal，不改变 witness|保留原 `NeuronRuntimeError`，不走旧 sparse fallback|
|neural stage 超时、后续 canonical stage 拒绝、最终 currentness 失效|丢弃 token，journal/witness 不推进|保留既有 canonical/timeout 错误|
|在等待 worker 时取消/超时，或后台晚完成|worker permit 仍随真实计算退出；结果被丢弃|后台调用链无 commit/reconcile，不创建 Ready|
|两个准备竞争同一前序|仅首个成功提交；后者前序复核失败|原 runtime checkpoint/sequence/witness 门保持|
|journal 写入/同步不确定|原 journal poison/indeterminate 规则保持|`NeuronCommit { input, source }`，不能报告 Ready；按原独立 witness 恢复流程处理|
|journal 成功、witness CAS 失败|原 runtime pending 与已写 frame 保留|返回原 input 和 `WitnessAfterCommit`；显式同 input/anchor reconcile，零新推理、零 frame|
|后续 policy/run/context 拒绝|可能已有 neuron 提交和后续 policy 提交|typed 服务错误保留 neuron 输出、原错误链及已有 policy receipt；没有假回滚|
|提交后 authority 已变化|真实 journal/witness 已推进|`NeuronCommittedCanonicalRejected` 同时保留实际输出与原 `CanonicalIntelligenceError`，拒绝 Ready|
|commit 完成后才发现超时或 abstain|真实 journal/witness 已推进，不能回滚冒充没发生|`NeuronCommittedNotReady` 保留完整实际输出和具体原因；没有 Ready envelope|

`current_anchor()` 是观察接口，可能看见尚未被 witness 确认的 journal 前序，不能把它当 publication receipt。公开 reconcile 只修复已有 pending，不执行 canonical 决策，也不发布 Ready；下一次决策须重新走当前性检查。

同步 commit 已进入后，任务取消不是对这段同步代码的抢占或回滚；如果请求在该窗口被外部丢弃，宿主必须按 journal/witness 的真实状态恢复，不能从取消结果推断没有提交。新增取消测试只证明 worker 等待阶段取消后的迟到计算无 publication。

同步 commit 中的实际文件 I/O 或 witness 后端没有被本补丁宣称具有不可超时的硬实时保证。提交前拒绝已经过期的请求，提交后超限如实返回已发生的状态。把 commit 放进可超时抛弃的 `spawn_blocking` 会使状态在请求丢弃后仍悄悄改变，本补丁因此没有采用那种接法。

Mutex 使用 `try_lock`：长期 owner 串行执行，竞争返回 Busy，不建立无界排队。准备期间宿主代码 panic 后保留 poison，拒绝静默接着用可能不确定的 owner。已有四 worker 并发上限未增加。

## 行为测试源码

新增 `intelligence_neuron_tests.rs` 被现有 `intelligence_product::tests` 引入，使用真实 runner、签名 freshness/evaluation fixture、真实 feature-receipt adapter 与真实文件 journal。InferenceControl 是明确标注的确定性协议 fixture，witness 是可注入一次 CAS 失败的独立内存 fixture；不是实际部署模型证明。

1. **真实 owner + previous**：连续两次完整 Ready；每次恰一次 inference，实际 checkpoint-before 接前次 after，journal 物理长度增加、witness 等于实际 anchor。故意把旧 supplied drive 改为无效词，证明配置后的通路没有消费它。
2. **receipt 或后续阶段失败**：损坏实际 feature receipt，或在其后使签名 evaluation/context 不匹配；都不推进 journal 长度/frontier/witness，并保留原失败类别。
3. **pending witness**：首次 CAS 失败返回原 input/anchor；错误 input 不允许 reconcile；精确 input 只更新 witness，推理计数与 journal 长度不增加；重复 reconcile 拒绝。
4. **取消后的迟到推理**：用 channel 保证真实 inference 已进入后取消请求，再允许后台完成；等真实 worker permit 释放后核 journal/witness 均未推进。
5. **提交期间 authority 改变**：在真实 witness CAS 成功时替换签名 revocation frontier；第二次 fence 返回原 `RevocationFrontierDrift`，实际 journal/witness 和完整输出保留，不报告 Ready。
6. **同前序竞争**：两份真实准备均无持久效果；提交第一份后，第二份因前序改变被拒绝，journal 不追加第二次。

测试使用持锁时可跨平台读取的文件长度和真实 frontier；Windows 禁止另一 handle 读取已锁 byte range，因此不声称这些新增测试逐字比较了持锁 journal。原 neuron 的字节恢复、foreign-owner token、poison/capacity 与 witness 测试保留不改。新测试没有 wall-clock sleep、用户凭据、网络或真实推理进程。

7. **下游准入拒绝**：真实 owner 已提交后，关闭的 run coordinator 返回 AdmissionClosed；错误转换继续保留完整 neuron 输出和原 Run 错误。另直接检查生产 serving 的同一保留函数不会把后续 policy/context 错误抹成未提交。

## 本轮静态检查及根线程执行范围

本轮仅进行了原件完整 Git-blob/bytes/SHA 核对、源码阅读、差分/源文本关系核验与归档完整性检查。`SOURCE_STATIC_CHECKS.json` 记录精确范围。没有把 Rust 源文本扫描称为编译/AST 成功；没有调用新增测试或旧 runtime 函数。

根线程需在可构建的准确源码 checkout 中独立应用/审阅补丁，并按仓内既有要求进行：

```text
just fmt
just test -p codex-hepta-neuron runtime::tests::prepared_tests
just test -p codex-hepta-agentd intelligence_product::tests::neuron_owner_tests
just test -p codex-hepta-agentd
```

项目的 `just fix -p ...`/Clippy 与必要 CI 由根线程按真实环境执行。本轮不安装 Rust 依赖，也不对不存在的 checkout 报测试通过。新增 .rs 位于现有源码 glob 中，无 Cargo/lock 或 include-data 变更。

## 尚未闭合的实际产品范围

- 尚无部署方选定并实测的具体 inference backend、已授权 feature provider、journal/witness 文件路径与重启恢复原件。保守默认保持原行为，不从环境猜测并激活模型。
- 一个长期 owner 仍受原 journal 的 subject/objective/config 绑定约束。其他 objective 不会自动重置或混入这个 owner；宿主应按既有 scope 组织生命周期。没有实现自动跨 objective owner 池。
- 当前性证明沿现有 canonical owner 清单和宿主安装约定。提交前后均复查，但没有把多文件 owner 状态与 journal/witness 变成跨系统原子事务。本补丁没有新增把 arbitrary backend 身份自动认证到整个生产部署的证明。
- `NeuronRuntime` 原数值状态、prepared 的 previous 关系与推理 receipt 被接入，不等于 encoder/generator 全网梯度、四模态任务头或学习收益接入。原 `task_head_native` 的 zero-state-only、双模态和 `SHADOW_ONLY` 门逐字未改。
- 既有 NDU finite evaluator/host candidate utility 语义未变；没有把实验分支的递归 NDU、四质量约束或实际联合训练伪装成 main 已生产启用。
- 研究目录中已有 provider-budget/admission-cleanup 的未生产 patch 不在本基线中，本补丁没有悄悄合入它们，也不宣称解决全主仓剩余整合工作。

交付结论是 **READY_FOR_ROOT_SOURCE_REVIEW_AND_BEHAVIOR_TESTS**。生产激活与测试结果均为 pending。
