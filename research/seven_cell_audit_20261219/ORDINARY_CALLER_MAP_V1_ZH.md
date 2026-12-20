# Ordinary feature caller：固定源码事实与下一切片

用户日期：2026-12-19。源码基线：[main e833fb60650dc4c79dd7c9b68e11ccc27fa62494](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e833fb60650dc4c79dd7c9b68e11ccc27fa62494)。这是 D 发布后读取的接口映射，不是全仓逐行审计或部署证明。

## 结论

D 已提供完整 FeaturePlanV2 的独立发行方请求客户端，返回尚未消费的 grant；C 提供固定实际参数、实际进程映像与不可变 sequence 的数值 provider；B 将实际执行与两个持久事实账本绑定。普通 Agentd 启动尚未把这些接口与真实 source/artifact admission、Cell/Circuit currentness 和 reservation owner 组合起来。

AuthBus/Fleet 的 run admission、可反序列化的 Circuit lease 引用和普通 reserve/assign 账本记录，分别具有自己的职责；将它们放在一起不会自动产生缺少的来源准入或 feature 执行权限。

## 精确映射

以下路径均相对 codex-rs/；函数锚点对应上述固定提交。

| 已有接口 | 实际能力 | 下一层仍需提供的事实 |
|---|---|---|
| hepta-agentd/src/runtime.rs::run；config.rs::AgentdConfig | 实际配置并启动 objective、plasticity、shared-terminal 等 owner | 配置/启动列表没有 feature/neuron bootstrap；需要显式 owner composition |
| hepta-agentd/src/state.rs::start_current_run_start_record / require_current_run_start | 当前 AuthBus 信任与 Fleet generation/fence 的重复复核，之后发布 run admission | 不选定 feature 参数、source sequence、Cell/Circuit lease 或 feature reservation |
| hepta-agentd/src/shared_terminal_runtime.rs::SharedTerminalRuntimeBootstrapV1 | 一个真实的 bounded async owner/handle 注入模式，绑定 Agentd generation 与既有 learning sink | 可复用启动模式，不能把现 terminal 模型或 Replay 权限解释为 Sequence Reader 权限 |
| hepta-agentd/src/shared_terminal_cell.rs::AgentdSharedReplayHostV1::load / predict | 当前 Memory Replay 权限、artifact registry、参数字节与 lineage 的真实核验 | 现类型为 TabularOperator；尚无把这些准入转换为完整 FeatureSequenceV3 与 Cell/Circuit 当前性的 adapter |
| hepta-fleet/src/authority_port.rs::FleetAuthorityPort::issue_with_witness | 原 AuthorityLeaseVerifier 验证与最终 effect boundary 内的 LeaseLedger::issue | 需要可信部署提供 verifier/lease/host observation；不是任意 grant 字段自动授予 allocation |
| hepta-fleet/src/lease_ledger.rs::LeaseLedger | 有界 host/allocation 状态与容量、generation、expiry 检查 | 本体是内存 BTreeMap；所查普通 daemon 中没有该 port 的生产组合入口 |
| hepta-automation/src/circuit_v2.rs::start_circuit_run_v2 / claim_next_circuit_activation_v2 | 真实 durable circuit 状态、TaskFlow fence 与 activation claim | CircuitFleetLeaseRefV1 是摘要/有效期引用；还需实际 Fleet/currentness owner 产生并持续复核它 |
| hepta-infer-core/src/durable_control.rs::submit / reserve / assign | 普通请求的持久、带 revision 的生命周期 | Reservation/Assignment 结构本身不是资源发行证明，实际预算/worker allocation 必须来自其 owner |
| hepta-infer-worker-host/src/bin/hepta-infer-worker.rs；native_run_control.rs::run_bound | 当前真实可执行入口走 native-app-server 与 reserve_native | NativeRequest 与普通 Assigned 记录是分开的；不能重命名当作同一 admission |
| hepta-neuron/src/cell_population.rs::CellPopulationRunV1 | 全 cohort 版本冻结、原 owner pending/commit/readback | 仍要求实际 source/definition 选择；同步 NeuronInferenceControlPort 尚无普通 Agentd worker implementation |
| hepta-infer-worker-host/src/sequence_reader_provider_v1.rs::freeze_plan / run_authorized | 从已持有的实际参数/sequence/runtime 重建完整计划，原 B 与 worker 负责唯一 claim | scope/NDU/reservation 与原 sequence 准入来自 host；freeze 是绑定，不是发行 |
| hepta-infer-worker-host/src/final_use_feature_grant_v2.rs::acquire_neuron_feature_v2 | 一次有界 Unix 请求，严格 V2 解析/绑定，更新共享 revocation，不 claim | 独立 issuer 的实际支持、授权策略、配置与部署仍必须真实存在 |
| hepta-infer-worker-host/src/neuron_feature_control_v2.rs::recover_neuron_feature_v2 | 同时核对 control 完整数值事实及 worker execution digest，缺失/不明不重算 | 两 WAL 不是原子事务；明确 reconciliation；成功或失败都不替普通 owner 结算 token reservation |

## 可立即实现的独立 host 编排

采用一个 opaque host，持有 D authorizer 及通过 D 既有 factory 绑定的原 worker。这样 socket 响应更新的 revocation 状态与执行时的 verifier/nonce store 是同一组 owner，且不公开 verifier handle。

其 async 入口只消费已经存在的 ordinary Assigned 记录和 host 已选择的 provider/context：

1. 冻结完整 V2 plan，核对 request/model/input/subject/reservation/worker/generation/epoch/deadline。
2. 先检查 host acquisition fence 和既有两个执行账本。完整结果只读返回；任一 pending、已尝试或不明状态保持 reconcile-only。
3. 仅全部 fresh 时，在 host 为同一 request 持续管理的文件中记录完整 plan digest，独占锁并 fsync 成功后才首次 await issuer。
4. 调用 D 一次，重建同一 plan，再进入 C/B/原 worker 的唯一 claim、当前 revocation effect fence 和实际数值执行。
5. denied、unsupported、transport 不明、future 取消或执行/持久化错误均不删除 acquisition fence；重复调用不得再次请求 grant 或重新计算。

这个额外 fence 是调用事实，不是 authority。它覆盖“socket 已发出，但 B/worker 尚未有 intent 就取消或断连”的窗口。不能提前伪写 worker dispatch intent 或 control numerical intent。

文件 owner 负责稳定的 request→file 映射、保护目录及已持久建立的目录项。缺失/损坏文件不能由调用器自动替换，文件记录不是外部防回滚证明。现 runtime_codex_attempt.rs 仅是内存 typestate，prepare_durable/commit_owner 接受外部 receipt，不能原样充当这里的持久 fence。

该切片不 submit、不 reserve、不 assign、不签名、不重试、不结算 token，也不启动 Agentd。返回的原模型 receipt 仍不含 issuer 等待和整体 host queue 时间。

## 真正 ordinary run 生命周期的后继

可沿 SharedTerminalRuntimeBootstrap 的已有配置/启动方式增加独立 feature owner，但必须显式注入三个真实依赖：已 admit 的 artifact/sequence owner、live Cell/Circuit currentness checker、实际批准 reservation/assignment 的 owner。普通 run authentication 可复用，不能替代这三者。

CellPopulationRunV1::step 当前同步调用 NeuronInferenceControlPort，D acquisition 是 async。后继必须做真实 prepare/pending→await→原 readback/recover 的分阶段编排，并把 issuer 等待计入正确的 host 时间范围；不能用临时假 receipt、block_on 或漏计等待的错误返回来伪接通。模型调用之前仍需最后一次 currentness/deadline 复核。

## 证据范围

固定头的 15 个关键文件已独立读回并与先前 2ac 基线对应 Git blob 比对，原接口未漂移。完整 codex-rs 的 Rust 定义/调用检索随后逐项排除了 inline cfg(test) fixture；结论只覆盖已检查的仓库入口，不推断所有外部服务都不存在。

参考入口：

- [Agentd runtime](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-agentd/src/runtime.rs)
- [Agentd run admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-agentd/src/state.rs)
- [真实 terminal owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)
- [Fleet authority port](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-fleet/src/authority_port.rs)
- [Circuit owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-automation/src/circuit_v2.rs)
- [普通请求账本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-core/src/durable_control.rs)
- [C provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs)
- [D typed acquisition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/final_use_feature_grant_v2.rs)
- [B 执行及恢复边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs)
