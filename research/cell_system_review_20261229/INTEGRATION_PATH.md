# 真实 Cell 学习闭环的源码接线断点

本文记录固定 main `b46b15eb8009597e4dda0f06fd6603537869bed5` 与 robust `f564ad396e3142fa306b6a40305c6c24b33f539d`、RSI `4c70ce172c273b4acd582653c9253a76ae28609f` 的只读追踪结果。它给出下一次集成的实际依赖，不将接口设计、测试夹具或 bootstrap 等同于生产 provider。

## 1. Provider 需要真实业务材料

main 的 `AgentdIntelligenceInvocationProviderV1::build(identity, record)` 在 canonical runner 前调用。它必须构造 objective 原始输入、NDU contributions/profile、Sparse tick/previous checkpoint、prompt portfolio 请求、候选校准、context compilation 输入以及独立签名评价材料。对当前 `codex-rs` Rust 调用点的搜索未找到具体生产 provider；main CLI 安装的是 runner。

`RunStartRecordV1` 含编译后的 objective bytes，但不包含原始 `ObjectiveSourceEnvelopeV1` 和上述 owner 的完整实时材料。认证字段中的 `signed_body_digest` 也不是原始签名 body。原材料曾在 `ObjectiveRuntimeHost::submit` 中存在，不能事后仅凭摘要重建。

固定来源：[provider trait](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-agentd/src/intelligence_ingress.rs)、[invocation 输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-agentd/src/intelligence_product.rs)、[RunStart](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-learning-ledger/src/run_start.rs)、[objective 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-agentd/src/objective_runtime.rs)。

## 2. 实际执行已有 owner；所缺是材料与执行交接

`hepta-infer-worker-host::AppServerModelDriver::run_intelligence` 已有 durable reservation、App Server `turn/start`、FinalUse 授权、Agentd `run_mark_dispatched`、精确终态关联及 reconcile-only 恢复。应复用现有链。

main 的 canonical 路径在 `ContextAttached` 后，由 `objective_runtime.rs` 记录 admission receipt digest 并返回 disposition；native driver 另收 `prompt: String` 和 `NativeIntelligenceRunBinding`。本轮没有找到普通 ObjectiveStart 将实际选中 candidate、对应请求／context 字节和原始签名 Decision 完整交给该 driver 的连接。填满一个 invocation 结构体无法解决这一交接。

固定来源：[native run control](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-infer-worker-host/src/native_run_control.rs)、[App Server 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-infer-worker-host/src/native_app_server.rs)。`hepta-operations::DurableDispatcher` 负责 operation fencing 和状态转换，grant resolution 与实际 effect adapter 仍由宿主提供：[dispatcher](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-operations/src/dispatcher.rs)。

## 3. 独立 Outcome 不能由物理完成状态代替

`run_intelligence_with_durable_learning` 已存在，要求同一个真实 learning runtime/source policy、原始 `ProductionDecisionV2`、签名 evidence、predecessor，以及授权的独立 Observer endpoint。仓库也已有受保护 Unix Observer 客户端与冷恢复。

本轮尚未验证具体部署端点、当前授权及独立评价材料可用。物理 `Completed`、模型输出或 token usage 均不能直接补成独立 Outcome。相关 owner 的真实材料来源必须先确定，随后才有可信的端到端组合。

固定来源：[durable learning](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs)、[Observer transport](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs)。

## 4. 后续整合应复用研究分支已有的接口

|固定版本|已有工作|仍需完成的组合|
|---|---|---|
|main 加本轮12份候选源码|原 provider trait；新工作完整 readiness；历史 credit 精确读回。|真实 provider、执行交接、独立 Outcome 和完整后继消费。|
|robust|`AgentdCanonicalObjectiveMaterialV1`、`AgentdCommittedRunV1`、`with_published_committed_intelligence_v1`，以及实际选后、context 编译后才调用的 `AgentdSelectedEvaluationPortV1::material_for_use`。|这些材料／RunPorts 接口与 typed Cell 的共同源码整合及实际宿主供应。|
|RSI|原子 bootstrap 核验 provider Arc、trust、owner、sink 的组合，失败保留原配置。|bootstrap 不实现 provider、不调用它，也不自行启动 runtime。|

固定来源：[canonical material](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/objective_canonical_input.rs)、[committed run](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_run_binding.rs)、[selected evaluation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_evaluation.rs)、[bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/codex-rs/hepta-agentd/src/intelligence_bootstrap.rs)。

集成至少涉及 Agentd 的 `objective_runtime`、`intelligence_ingress/evaluation/product/product_runner`，admission 的 `state`、`intuition_policy_serving/admission`，以及宿主 `config/lib` 和真实入口。真实组合应放在 worker host 或上层宿主：worker host 已正常依赖 Agentd，不能反向添加普通依赖制造循环。这是已识别的职责落点，不是已经证明完整的最小 N 文件 backport。

## 5. 最小生产验收

普通 authenticated ObjectiveStart 必须产生真实签名 Decision；实际选中的内容必须成为 App Server 的请求；独立 Observer 对该次执行形成绑定 Outcome；重复请求与进程重启不得重复执行。随后还需证明 Credit、候选评价、采用／保持、下一次消费及冷恢复，才能关闭完整 INT-02。

本轮472项目标 crate 测试通过只覆盖已冻结的 ledger/readiness 修复，未执行上述新部署组合。接口接线范围和独立材料来源未确定时，不新增仅靠固定值或 mock 填充的所谓生产 provider。
