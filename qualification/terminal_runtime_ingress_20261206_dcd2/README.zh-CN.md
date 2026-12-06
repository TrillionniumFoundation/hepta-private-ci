# 普通启动与真实轨迹接线审计

## 结论与固定边界

审计源为 `hepta-private-ci@4bc24cc98e5ed93657a8f53b2df42b56ceee9d32`，tree `6ba406d3c6b4bd88043a26d98b7833b7b82f79a5`。这是 PR #8053 的 Cell edge 状态保真修复及其证据之后的精确源；本目录不修改 Rust。静态收集覆盖该提交下全部 **6,583 个 codex-rs Rust 文件**，包括测试。它证明此树中的接线情况，不证明其他部署或未提交代码不存在。

该树已有真实 App Server driver、持久推理 journal、独立 FinalUse authorizer、可选真实 turn observation、共享 terminal learning owner 和带 Observer 恢复的可选 learning adapter。但**普通 daemon/worker 启动尚未把它们组合为用户轨迹→在线训练链**。阻断点是实际代码缺口，不能通过单加一个启动开关闭合。

1. Agentd 普通配置默认没有共享 terminal owner 或 product intuition host；main 不装配两者。
2. 七阶段 canonical invocation provider 只有 trait、字段和 setter，没有此树中的实现或 setter caller。
3. 学习队列是进程内 Rust mpsc；普通 worker 是另一个可执行程序，现有 Agentd wire 没有传送该队列请求的协议。
4. 普通 worker 只调用 run/run_intelligence；不会自动创建 observation owner 或 durable learning adapter。

## 可复核静态结果

`STATIC_INVENTORY.json` 保存精确 commit/tree、22 个关键源文件的 Git blob/SHA-256 和所有命中行。生成命令（输出文件须不存在）：

```sh
python3 qualification/terminal_runtime_ingress_20261206_dcd2/collect_static_inventory.py \\
  --commit 4bc24cc98e5ed93657a8f53b2df42b56ceee9d32 \\
  --output /absolute/new/STATIC_INVENTORY.json
```

| 组合点 | 精确字符串调用数量 | 逐条审阅结果 |
|---|---:|---|
| SharedTerminalRuntimeBootstrapV1::new | 3 | 全部在测试/测试支持文件 |
| .with_shared_terminal_runtime | 3 | 全部在测试/测试支持文件 |
| AgentdIntuitionPolicyHostV1::new_product | 6 | 全部在测试/测试支持文件 |
| .with_intelligence_invocation_provider | 0 | setter 无调用 |
| AgentdIntelligenceInvocationProviderV1 引用 | 6 | trait、配置/状态字段、setter/getter、导出；无实现 |
| NativeDurableTerminalLearningV1::new | 7 | 全部在 integration tests |
| .run_intelligence_with_durable_learning | 4 | 全部在 integration tests |
| .with_observation_owner | 2 | 单元/集成测试路径 |
| .submit_parameter_plasticity_v1 | 2 | lifetime tests |
| .submit_topology_plasticity_v1 | 2 | lifetime tests |

计数只是固定字符串 inventory；其语义分类来自下述完整函数审阅，不能把搜索结果当运行时形式证明。

## daemon 启动中具体缺什么

[config.rs](../../codex-rs/hepta-agentd/src/config.rs) 的 `AgentdConfig::load` 将 shared_terminal_bootstrap、intuition_policy_host、intelligence_invocation_provider 设为 None。
[main.rs](../../codex-rs/hepta-agentd/src/main.rs) 接受 intelligence authority 的文件/签名人/公钥三参数，并只构造 `AgentdIntelligenceProductRunnerV1`；另有真实的 plasticity descriptor+digest loader。它不构造共享 terminal bootstrap、product host 或 invocation provider。

[runtime.rs](../../codex-rs/hepta-agentd/src/runtime.rs) 确实 take 配置中的 terminal owner 并在 Some 时 spawn_required("shared-terminal-owner")；缺的是普通入口的合法构造输入与调用链，不是后台执行循环不存在。

[shared_terminal_runtime.rs](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs) 的构造需要精确 AgentId/generation、原 `AgentdSharedReplayHostV1`、原 `Arc<IntuitionPolicyLearningSink>`、`LearningArtifactOwnerService` 和 1..64 队列容量。配置阶段检查 workspace/generation；学习 host 必须共享 **同一个 Arc sink / 唯一 LedgerWriter**。相同 trust 字节的另一个 writer 不被当作等价 owner。运行阶段逐请求检查真实 Fleet generation、Running、App Server/critical stores/revocation/required ports/admission/fence，前后状态变化保存可恢复 receipt，不将不确定状态降为无工作。

[intelligence_ingress.rs](../../codex-rs/hepta-agentd/src/intelligence_ingress.rs) 明确要求 provider 从已持久化、已认证的 RunStart 与当前 owner 状态构造请求。
[intelligence_product.rs](../../codex-rs/hepta-agentd/src/intelligence_product.rs) 的 `AgentdIntelligenceOwnerInputsV1` 需要 objective envelope/profile/context，utility contributions/profile/scalarization/policy，neural config/tick/checkpoint，prompt、intuition、context、evaluation 请求及可选 signed evaluation。product intuition 还要求 profile/scoring/assignment、三份原始 qualification evidence、expected ledger head 和可选 Decision evidence。

这些不是任意用户 JSON 可以安全替代的参数。当前 trait 没有具体实现，不能从 prompt 或上一轮成功文字推导出真实 policy、currentness、签名和 ledger 前驱。
[state.rs](../../codex-rs/hepta-agentd/src/state.rs) 要求 runner 与 provider 同时存在；局部装配会报 `agentd.intuition.service.canonical_composition_required`。product serving host 缺失还受独立 profile gate 约束；不应把 development compatibility 当 product 配置。

## 现有可调用的真实模型入口

普通入口是 [hepta-infer-worker.rs](../../codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs) 与 [native_cli.rs](../../codex-rs/hepta-infer-worker-host/src/native_cli.rs)：

```sh
hepta-infer-worker --profile native-app-server \\
  --agentd-socket /absolute/existing/control.sock \\
  --agent-id EXISTING_AGENT_ID --generation CURRENT_GENERATION --model MODEL \\
  --journal /absolute/worker/journal --request-id UNIQUE_REQUEST_ID \\
  --maximum-in-flight N \\
  --final-use-authority-config /absolute/protected/authority.json < prompt.txt
```

这是接口形状示例，不是已提供这些部署资源或已执行用户任务的声明。它需要既有正确 Fleet/Agentd 生命周期、可用的模型 provider 和独立 issuer。可选 intelligence 绑定要求 run-id/revision/context-digest/envelope-digest 四项齐全；与 context-query 互斥，直到 owner 提供组合 FinalUse port。默认 timeout 120,000ms。普通 stdin 限制为 32KiB+1 的拒绝检测读取。

[AppServerModelDriver](../../codex-rs/hepta-infer-worker-host/src/native_app_server.rs) 真实连接 Agentd/App Server，按独立 FinalUse grant 发送精确 turn/start，journal 管理请求、dispatch、settlement 与恢复；恢复已有 request 不等于再跑一次 teacher。普通 CLI 实际启用 `UnixFinalUseAuthorizer`，但不会启用 learning adapter 或 turn observation owner。

[final_use_authorizer.rs](../../codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs) 的保护配置需要 issuer_socket、issuer_uid、signer_id、公开 verifying_key、authority_state_dir、authority_epoch、revocation_revision、撤销 ID 集与 1..30,000ms timeout；可选 Linux executable/cgroup/boot-id pins。独立 issuer 决定是否签发；worker 不持有签名私钥。这个 grant 授权精确模型调用，并不同时授予数据 Replay、ModelUpdate 或学习收益结算。

## 两种 capture 的真实能力及限制

[native_turn_capture.rs](../../codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs) 的 `NativeObservedTurnV1` 只有实际 live run 可以私有构造，保留：发送前冻结的 TurnStartParams（含 context）、真实连接上的 typed TurnCompleted、以及完成持久 settlement 的 NativeRunOutput（含累积输出文字）。它重新检查 payload/owner/generation/thread/turn/correlation；取消、失败、恢复日志不能伪造一次新的成功样本。

该 observation owner 是**进程内有界内存**：1..256 records，1..16MiB 总 payload，每条不超过 2MiB；满容量拒绝 capture 不改变原模型结果。其 authority 固定 DENY_ALL。它不证明 teacher 正确、用户训练同意、全量 token/tool轨迹、隐藏推理或 provider 权重身份。导出 JSON 不会保留私有构造 provenance，也不会成为真实 Replay 授权。此树没有把这份 payload 自动变成完整训练 rows 的普通启动 consumer。

[native_terminal_durable_learning.rs](../../codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs) 是另一条已有可选组合：需要原 runtime handle、policy_id、原 NativeTerminalDecision、具体 Unix Observer 与最多30秒 capture timeout。它先运行真实 driver，Observer submit 前同步 request journal，签名返回后先落盘再交原 owner commit。冷恢复查询原 attempt/历史 receipt；不重跑 teacher、不重新签名、不重试 append。没有 learning 配置时返回 ConfigurationMissing。它处理的是已绑定的 terminal Decision/Outcome 关系，不等同上面的完整 payload observation。

[Observer transport](../../codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs) 需要绝对保护 socket、UID、已在 learning trust 中的 principal 和 timeout；client 不含私钥。真实独立 Observer 服务及原授权资源须由既有部署提供。仓内可调用示例依赖测试搭建的 issuer/observer/source/ledger，不能据此称普通产品已有这些部署资源。

## 为什么一个 CLI flag 不能闭合

[shared_terminal_runtime_protocol.rs](../../codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs) 明确是 native typed process-local protocol。
`SharedTerminalRuntimeHandleV1` 内部是私有 mpsc sender；请求还包含已打开 File、原 prepared capture 和带 Arc owner 身份的 opaque model handle。
[AgentdMethod](../../codex-rs/hepta-agent-protocol/src/lib.rs) 没有 shared-terminal capture/train/load/predict wire 方法。跨独立进程不能把这个 Rust sender 直接传过去，也不能用任意 JSON 重造 opaque owner/文件权限。

最小真实接线必须明确选一种运行方式：在同一 host composition 内启动 driver 并保留原 handle，或设计受认证、有版本/有界、具 request journal 与恢复的窄 IPC，让服务端按原 owner 解析受控引用。两者都还需要上述实际 invocation provider、原 ledger/artifact/source owners 与独立 Observer。把 source 文件路径或 model ID 暴露给任意 wire request，或启动空队列，不能解决它们。

已有 [plasticity process bootstrap](../../codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs) 是独立机制，确实在 main 中接入 descriptor+digest，恢复 artifact、anchored ledger、dataset、neuron states、signal bindings、trust/policy 与 registry。其 parameter/topology submission 的现有 caller 仍只有 lifetime tests；不能用其存在替代 terminal producer 接线证据。

## 对原目标的含义

可将本树作为有边界的底层组件继续组合，但目前不能宣称用户打开任意外部 AI agent 后就自动接入 Hepta 在线学习。已观察的模型调用、经授权可训练的样本、通过独立保留集的候选、被当前 owner adopt、以及 B/C 用户真实 FinalUse，是需要逐步保留原身份和证据的不同事实。当前 bootstrap 缺口应在运行路径上闭合；teacher 文本或终端成功签名不能直接兑换有用工作收益。

本目录的 native 检查只针对现有 capture 身份/容量拒绝、同 writer 绑定和 generation fence，不执行外部 teacher，不证明真实用户训练、候选 adopt 或 PoUW。四个所选用例全部通过，381个不在所选filter内；Nextest run为7f916796-6ca5-44f6-9499-6d80b9a3ff1b。测试本体5.657秒；包括两crate依赖重编的总时长1075.943秒。224个相关Rust文件的native测试前后SHA-256完全一致，并逐一与精确4bc提交比对一致；本次没有改Rust。完整105,707字节stderr及空stdout均按receipt重验哈希。具体命令、源哈希、退出状态和结果见 VERIFICATION.json、native/receipt.json 与原始日志。
