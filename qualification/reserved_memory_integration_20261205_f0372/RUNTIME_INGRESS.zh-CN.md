# V3 reserved Memory 训练：实际运行时入口审计

## 结论与固定范围

**PR #8051 已实现并验证 Ledger 原始来源、Memory Replay 与严格 Cell head 更新的组合接口；在本次固定源码树中，尚未找到使实际 daemon／worker 自动进入该接口的生产调用链。** 缺口可以定位到真实权限签发、轨迹数值化、V3 capture 协议和 owner 组合接口。它们不能由现有 fixture 的签名或数值样本代替，也不能从 native API 测试通过推断已经部署。

- 发布提交：[`ae5057683466170a20099085be0983738162b60a`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ae5057683466170a20099085be0983738162b60a)。
- 完整 tree：`fac17325d3dd34376e1d5166484f5b93ec8ec13f`。
- 检查目录：`/workspace/scratch/f0372dfc6ee1/hepta-training`；本地 HEAD 为 `d5dd1961da8fbc2230766578a0ca7ada379f7066`。实际执行 `git rev-parse` 核验两提交具有上述相同完整 tree，工作区无修改。
- 本报告覆盖该固定 tree 的 Rust 实现、入口及全 `codex-rs` 调用检索。“未找到”限定于这个范围；不等于证明外部私有服务、未合并分支或未固定远端草稿没有实现。
- 本轮为只读接线审计，没有修改 Rust、重新运行最终测试或创建实现工作树。完整 native 结果仍由原集成报告与 evidence 文件承载。

## 已存在的真实边界

`hepta-agentd/src/state.rs::start_canonical_intelligence` 在真实 RunStart／canonical invocation 边界调用 `capture_canonical_input`，然后调用 runner 和 `authenticate_canonical_intuition`。但 capture 的结果是持久化原始结构化输入；函数返回 `()`，没有 append InputReservation。该模块自身明确限定：历史 Decision 可能早已存在，expected Decision ID 只是 join key，后来采集输入不能证明最初决策前已预约。[输入 capture 源码][capture]

`PreparedAgentdIntuitionDecisionV3` 的 **V3 是 policy proof 版本**；它的 `production` 字段仍为 `Option<ProductionDecisionV2>`。当前 serving commit 不等于 Ledger 的 `ReservedDecisionV3`。`AgentdIntelligenceInvocationProviderV1` 是受信 host 提供原始 owner inputs 和签名的接口；本次全 Rust 树未找到该 trait 的具体实现或 `with_intelligence_invocation_provider` 的调用者。[policy sink 源码][sink] [invocation 接口][invocation]

worker 已有读取原始 `DurableInferenceControl` terminal record、校验实际 request／dispatch／output 身份、再请求独立 Observer 的适配器。其持久化版本保存 capture intent 与签名后才 commit，并用原始 HistoricalOutcome 查询恢复，不要求重跑模型。然而 `run_intelligence_with_learning`／`run_intelligence_with_durable_learning` 及 learning 配置的实际调用者，在固定树中均为集成测试。[worker capture][worker] [worker durable capture][durable]

## 精确剩余接口与证据

| 缺口 | 已实现的接口／具体位置 | 当前缺失的生产连接 |
|---|---|---|
| **R1：首次输入预约和真实 Generator** | `hepta-learning-ledger/src/input_reservation_writer.rs::append_input_reservation_v1`、`reserved_decision_writer.rs::append_reserved_decision_v3`；真实 capture 位于 `hepta-agentd/src/predecision_input.rs` | 检出的 append 调用仅为测试。现有 canonical capture 没有把其原始锚点交给预约 writer，也没有由实际 Generator 对预约域及 V3 Decision 域签名的运行时组合。旧 policy V3 名称不能满足此接口。 |
| **R2：V3 terminal Observer 与恢复协议** | `hepta-agentd/src/native_terminal_capture_protocol.rs::NativeTerminalDecisionV1` 携带 `ProductionDecisionV2`；`SignedNativeTerminalOutcomeV1` 携带旧 `AuthenticatedOutcomeV1`。`native_terminal_capture.rs` 使用 `outcome_signing_payload_v2`；worker Observer wire 为 schema 1。 | 旧 wire 没有 V3 原始预约祖先，不能复用为 tag 12 的签名域。需要实际 Observer 服务接受明确 V3 capture 请求、签名精确祖先和 outcome，并让原始 durable journal／HistoricalOutcome 恢复理解该身份。目前新 `append_reserved_outcome_v3` 仅由测试调用。 |
| **R3：实际 Evaluator 冻结 reserved dataset** | `hepta-learning-ledger/src/reserved_dataset.rs::freeze_reserved_dataset_v1` 已重新推导 owner 历史、验证原始 Evaluator evidence，生成并重验证保留原始签名的冻结 receipt；receipt 自身的持久化由调用方另行承接。 | 未找到 daemon／worker 调用者。运行时必须提供该 owner 的实际 plan 和有权 Evaluator 的原始签名；旧 `SharedTerminalRuntimeRequestV1::Freeze` 仍调用旧 `freeze_dataset`。 |
| **R4：Memory owner 的精确 Replay grant** | `hepta-memory/src/shared_experience.rs::grant_shared_experience` 已要求真实 `CognitiveAccess`、Memory revision、consumer、purpose、有效期及 policy CAS。`CellHeadMemoryReplayTargetV1::purpose` 描述专用 scope。 | grant 调用者均为测试。没有找到生产调用者为实际 consumer／workspace、精确 Memory revision 和本次 target scope 签发该 Replay policy；已有 Recall 或别的 Replay scope 不能隐式替代。[Memory owner API][memory] |
| **R5：严格 ModelUpdate issuer 与受保护 frontier** | `hepta-contracts/src/authority_lease.rs::open_state_dir_with_trust`、`put_lease`；`CellHeadSourceSetModelUpdateLeaseV1` 用真实 verifier 重新检查精确 preview 绑定和 lease revision。 | 检出的 registry 创建、`AuthorityFrontierStore<AuthorityLeaseFrontier>` 实现及本操作的 lease 构造／签发均在测试中。没有找到本操作的生产 owner bootstrap、独立持久化 frontier 实现及发行入口。现有 `FleetAuthorityPort` 验证的是 `fleet.allocate`；CLI plasticity descriptor 走另一种 owner policy，不能代替 strict SourceSet ModelUpdate。[lease 适配器][lease] [通用 registry][registry] |
| **R6：真实轨迹到 typed rows 的生成器** | `hepta-neuron/src/cell_head_source_rows.rs::source_rows_view` 从已构造的私有 learner 导出真实行；full-row commitment 绑定实际输入、目标和保留数据。`objective_input_replay.rs` 保存、重读历史 objective input。 | 未找到 raw trajectory／action／Outcome 按明确版本化规则生成该 learner 输入和监督目标的生产适配器。当前 fixture 使用五维 identity encoder、人工样本及 `[Q, 0]` targets；绑定全部行不等于证明标签由真实 Outcome 导出。[typed rows][rows] [fixture][fixture] |
| **R7：daemon 入口与 owner 锁组合** | 新 `with_cell_head_reserved_memory_replay_v1` 进入原始 Memory consumer，持有真实 `&LedgerWriter` 并执行完整关系／当前权限复查。 | 该 API 实际调用者只有 `tests/reserved_decision_memory_replay.rs`。现有 runtime 的 `Train`／`TrainBound` 使用旧 terminal Cell 路径；其 bootstrap 配置调用也只见测试。现有同步 Ledger sink 与新 async Memory wrapper 之间还缺明确 owner 生命周期／锁顺序适配，见下节。[reserved helper][reserved] [runtime][runtime] |

R5 的精确操作域是 `cell.head.fit.budgeted-strict-source-set.action-only.v1`，目的地为 `hepta.neuron.cell-head-source-set-training`。`CellHeadSourceSetModelUpdateLeaseV1::new` 接收的是只读 verifier、lease ID 和 revision，**它不是 issuer**。现有集成测试正确地先在真实 Memory 回调内得到原始 journal preview，释放 Memory 锁后由 fixture owner 签发，再重新进入检查并执行 `admit(...).run()`；这个两阶段模板已经存在，实际生产 issuer 尚未接通。lease 也不是全局一次性计数器：同一 attempt 必须回到原始带 witness 的 journal，不能每次新建 journal 充当去重。[reserved 集成测试][integration]

R6 的数值化和编码前须已有源数据处理权限；后续 Memory Replay 入场验证不会追溯授予此前的读取、编码或特征提取权限。这个要求来自原有 source consumer 合同，不能通过先构造 learner、再申请 Replay 来补齐。[原始 source consumer][consumer]

## 锁与生命周期不是添加一个 enum 分支即可解决

`IntuitionPolicyLearningSink::with_writer` 位于 `hepta-agentd/src/intuition_policy.rs`，明确只允许同步 `FnOnce(&mut LedgerWriter)`，返回值不能借用 writer，避免 guard 逃入 async I/O。现有 `SharedTerminalRuntimeRequestV1::Train`／`TrainBound` 先 `await read_source`，再进入该同步 writer 回调。[policy sink][sink] [runtime][runtime]

新接口的 `CellHeadReservedMemoryGroupV1` 持有原始 `&LedgerWriter`；`with_cell_head_reserved_memory_replay_v1` 是 async，在进入原始 Memory owner 回调后验证 reserved 关系，并在多个真实消费边界重新检查。因此不能直接从现有 `with_writer` 返回这段借用 writer 的 future。后续接线需明确 Memory 与原始 Ledger 的获取顺序、owner 串行化、取消／恢复语义及同一 journal 的路由，不能通过克隆 snapshot 当作当前 owner 绕开。这是已定位的组合接口缺口；本报告没有声称当前已有死锁。[reserved helper][reserved]

同样，现有同步历史回放、密码学验证和数值 fit 的预算是检查点式约束；它们运行期间可能持有原始 Memory 锁。把接口接入真实并发服务后，还需测量其排队与长历史成本。每次检查内的原始 owner 去重和廉价 authority 时间后检没有将历史投影变成全局常数时间，也没有提供抢占式 CPU deadline。

## 可重复的源码检查

在固定 tree 根目录执行下列只读命令。结果需要区分定义、`#[cfg(test)]` 模块、测试 support 与产品调用；只统计符号出现次数会把 API 定义误算成上线入口。

```bash
git rev-parse HEAD HEAD^{tree} ae5057683466170a20099085be0983738162b60a^{tree}
git status --short

rg -n 'append_input_reservation_v1\(|append_reserved_decision_v3\(|append_reserved_outcome_v3\(|freeze_reserved_dataset_v1\(' codex-rs --glob '*.rs'

rg -n 'with_cell_head_reserved_memory_replay_v1\(|SharedTerminalRuntimeBootstrapV1::new|with_shared_terminal_runtime\(' codex-rs --glob '*.rs'

rg -n 'run_intelligence_with_durable_learning\(|run_intelligence_with_learning\(|NativeDurableTerminalLearningV1::new|NativeTerminalLearningV1::new' codex-rs --glob '*.rs'

rg -n 'AgentdIntelligenceInvocationProviderV1|with_intelligence_invocation_provider' codex-rs --glob '*.rs'

rg -n 'AuthorityLeaseRegistry::|impl AuthorityFrontierStore<AuthorityLeaseFrontier>|CellHeadSourceSetModelUpdateLeaseV1::new|cell_head_source_set_model_update_binding_v1\(' codex-rs --glob '*.rs'

rg -n 'grant_shared_experience\(' codex-rs --glob '*.rs'

rg -n 'new_for_action_only_source_retention\(|CellHeadActionOnlyStatisticsV1::from_samples\(|save_for_replay\(|admit_replay\(' codex-rs --glob '*.rs'
```

## 证据边界

本报告不撤销原 native 集成已经证明的真实持久化组件组合、祖先／当前权限拒绝和数值 fit 结果；它区分这些 API 证据与真实在线用户、物理 worker、Observer 服务及生产 issuer 已全部接通的证据。当前仍不能由此证明有效外部教师轨迹、真实有用性、PoUW 经济奖励、自动权重 unlearning、跨用户泛化、可训练拓扑或 foundation model 已完成。candidate 继续保持原来的 `DENY_ALL`，产物发布／采用仍是另一个消费边界。

远端 stageG 草稿未纳入本次固定 tree 的可复核源码证据，因此不对其完成状态作判断。其后如形成固定证据，必须另列源身份与差异；不能追认成 PR #8051 已测试 tree 的组成部分。

[capture]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/predecision_input.rs
[sink]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/intuition_policy.rs
[invocation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/intelligence_ingress.rs
[worker]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs
[durable]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs
[memory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-memory/src/shared_experience.rs
[lease]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/cell_head_source_set_model_update_lease.rs
[registry]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-contracts/src/authority_lease.rs
[rows]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-neuron/src/cell_head_source_rows.rs
[fixture]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/tests/support/cell_head_source_set_model_update.rs
[reserved]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/cell_head_reserved_memory_source.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs
[integration]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/tests/reserved_decision_memory_replay.rs
[consumer]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ae5057683466170a20099085be0983738162b60a/codex-rs/hepta-agentd/src/cell_head_memory_source.rs
