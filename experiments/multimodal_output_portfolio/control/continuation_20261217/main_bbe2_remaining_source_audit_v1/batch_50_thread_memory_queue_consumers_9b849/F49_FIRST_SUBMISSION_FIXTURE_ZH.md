# F49-01：NewThread 交付后、首次提交回复前的正常受控等待

## 静态结论

已有 `TurnLifecycleContributor::on_turn_start` + entered/release `Notify` 可以覆盖所需窗口。不是 fork 前等待、idle 等待或用户提示持久化等待。下面是原固定9b849的实际调用链；没有实现/执行新Rust测试，没有增加测试专用公共API。

|原文件|Git blob|实际范围和含义|
|---|---|---|
|codex-rs/ext/agent/src/lib.rs|bcd8fbb69ec5126ead8e663e95b9f2ce66e97da8|65–91：先接收NewThread，再await start_turn_if_idle，Started后才构造AgentRun|
|codex-rs/core/src/thread_manager.rs|4991575aa14fce78eebb5eb5623e555ceac994da|2385–2428：返回前发delivery ACK；2722–2750：registry已持有精确Arc|
|codex-rs/core/src/session/mod.rs|5bdd0b54c0ac7c1ca98edbfaf901630df7528545|864–903：入队Op::TurnInput后等reply_rx；丢弃waiter不撤回已入队调用|
|codex-rs/core/src/session/handlers.rs|b17acec0478ca043bff26ec9b44ba7cc54d324ca|687–697：await turn_input::handle结束后才reply.send|
|codex-rs/core/src/session/turn_input.rs|215af4dd2a36cf07915e2451040c19527bac3c9a|702–732：StartIfIdle await start_task_with_recovery_owned；Attached后才返回Started|
|codex-rs/core/src/tasks/mod.rs|49522d88b0b2e1592768835a07fffb6acf8d65f9|2218–2237进入共同start；2243–2305建立host-owned transition；2480–2485 await lifecycle；2487起才最终attach|
|codex-rs/core/src/tasks/lifecycle.rs|a98b89b7e2160a3c8d12447f8372b91e143219db|11–30逐个await on_turn_start|
|codex-rs/core/src/session/turn_input_tests.rs|d7d9b493ac07c79d0e2c935c7a6df6c0ebada6d0|1056–1136已有BlockingStartContributor：entered通知、release等待；原2秒等待确认进入|

因此 gate 被进入时，AgentRunner 已收到NewThread，而first-submit reply尚未产生。原 recovery 测试只证明此adapter已存在；没有把其历史结果转称AgentRunner新回归通过。

## 接入现有integration fixture

保留 `codex-rs/ext/agent/tests/agent_service.rs`（9b36d4a69bd1542e3056670c84d5de5311a6d9f9）原成功场景。新场景继续使用真实ThreadManager和AgentRunner。

`codex-rs/core/tests/common/test_codex.rs`（3b5bc28daafb58cfd3dbc16953babecec01d97c7）451–454已有 `with_extensions`，733–748将同registry传入ThreadManager；ThreadManager2569–2582将该extensions传给新Session。测试私有BlockingStartContributor可通过这个现有入口安装。

1. 构建parent，不先提交parent turn；启动唯一AgentRunner子线程的start任务。
2. await entered通知，检查start任务仍未返回。这是确定的生产时序边界，不使用sleep制造窗口。
3. 通过已有ThreadManager::list_agent_subtree_thread_ids（1135–1169）取得唯一新增child，再get_thread保留精确Arc，检查forked_from指向parent。
4. 取消调用方start任务并await取消结果；此时只证明调用方已取消，不证明Session结束。
5. release gate，让host拥有的start转换继续，submission loop可处理修复owner的shutdown。随后在既有限定等待内观察child真实ShutdownComplete及精确实例已从registry移除，parent仍在。观察者不可自己调用child shutdown替修复履责，否则会掩盖缺口。
6. 正常成功场景证明已交付AgentRun不被提前清理；Err/NotSubmitted的只cleanup一次需要另外合法可控状态，不冒称本取消场景涵盖所有分支。

精确清理已有 `remove_thread_if_matches`（ThreadManager1479–1498），它比较Arc后移除，不能退化成按thread ID删除替代runtime。原admission、owner、fence、UNKNOWN边界不变。

## 依赖与门禁

`codex-rs/ext/agent/Cargo.toml`（6c3f10a43319a122e2da129e31ba34aa4f1df49a）lib.test=false，故回归要落现有integration目标；只写inline cfg(test)不足。当前dev-deps是anyhow/core_test_support/pretty_assertions/tokio；直接命名ExtensionRegistryBuilder/TurnLifecycleContributor需要显式codex-extension-api workspace dev-dependency，已有workspace包，无需新公共测试API。

依赖变化由ROOT按根AGENTS执行原just bazel-lock-update并包含MODULE.bazel.lock，再原just fmt、scoped fix/Clippy及just test -p codex-agent-extension。静态入口可达不等于已编译通过。

## 明确排除

goal/idle_continuation FirstIdleGate发生在已admission后的idle cleanup。queue_service UserPromptSubmit hook发生在routing reply之后；turn_input.rs1–6明确回复不等待hook/persistence/sampling。ThreadManager startup-before-delivery pause发生在NewThread交付前。三者均不能替代本窗口。

状态：仅固定源和有限上下文完整可见阅读，额外源码覆盖0，Rust/项目测试0、H0、science0、refs0，Git-only/local_exact=false。
