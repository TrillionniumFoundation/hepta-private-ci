# c35 integration candidate005 / integration002 六接缝独立静审

审阅范围：固定主线 c35d156a427628d229815809c625285c86841741 上的 Agentd candidate005 六个请求路径。integration_candidate002 删除重复 ready 的独立增量由作者说明六接缝不变；本审阅不把该删除、完整64源或PR CI算作已运行。0 AST、0 Rust编译、0 native、0测试、0源修改。

## 结论

未发现这六接缝必须先修的类型、permit 生命周期、时限重置、来源混用或实际评分请求回传阻断。可继续原独立项目资格；这是静态结论，不继承旧772/566或其他PR结果。

## 实际阅读与证据

全文阅读 invocation_budget、memory_inputs、native_memory_history_provider；runner 阅读实际准备/worker/末验/结果回传主路径，state 阅读准备和提交边界约739–885行；memory_cell_run_tests 阅读末尾两个新增控制。另读 intelligence_product 的实际 collect_neural_signal / decide_intuition（并不将此辅助读取说成整个该文件全审）及固定主线 runner 对应旧路径。六件身份如下：

- codex-rs/hepta-agentd/src/intelligence_product_runner.rs: 28940 B; SHA256 fa5f9c605652ea96be0fb3b84e02fd128a2808f8715b1b0ba32fc600f8553dd1; Git 322f4516275304b5f4a9418c98465b481203d3b8
- codex-rs/hepta-agentd/src/intelligence_invocation_budget.rs: 8627 B; SHA256 7119c1ede3e1e2fca7e6bac73597ba13c86b4bd5a27195b260541bd1eed74235; Git 80896d6651a38456cdf42d91181ad4b1375aaaf6
- codex-rs/hepta-agentd/src/intelligence_memory_inputs.rs: 8142 B; SHA256 c8fe1bc871a5250d1e37d0fde6233d122a6f730d1f978d9207454184be9b6d10; Git dd841b40499d52dd1c65985412cd9ce9fc0e6364
- codex-rs/hepta-agentd/src/state.rs: 43650 B; SHA256 a0f96143e4659d3d5352995a94a8b50dde604df2cc62ae80ca91e40da2337e93; Git ea946ded68ab34ece3f679b230c4b1bac405a9bb
- codex-rs/hepta-infer-worker-host/src/native_memory_history_provider.rs: 9912 B; SHA256 8eadbb43bd6627217c97d80f41893563101aeace36c7a6558a10d3b471a28a95; Git 7c89c50fbd5758b4a7ae9491770de4859086ea9f
- codex-rs/hepta-agentd/src/memory_cell_run_tests.rs: 17569 B; SHA256 07b2af50a553a68270fddb12788875e8e20b5ba30027835517a3da13596946c7; Git 83bbf1525f0d806f45ab7be4c2c19b83753c5496

## 逐项检查

1. invocation_budget 的 reserve 在 provider 开始前取得一个 OwnedSemaphorePermit，并由原 signed record 的 deadline 和 authentication.expires_at_ms 上界确定单调 deadline。constrain 使用最初 started / started_micros，取 min，不重启请求时钟。新增 selected Cell 加载阶段移动同一 budget；其 spawn_blocking 入口再次核 deadline，并在返回 ready 前校验 invocation 和 require_invocation。超时/取消不能提前释放仍在运行的 blocking closure 所持 permit。保留原 await_owner_work 的现实边界：abort 不能强行停止已运行 blocking owner；这不等于操作系统中止保证。

2. prepare_published_for_run_start 接收同一 budget 和 selected Cells。非 Legacy 输入带 selected Cells 在消费者前拒绝；现有 CurrentMemory / CurrentMemoryContext 输入仍经自己的真实 Memory owner。collect_neural_signal 也在任何消费前检查 memory_cells 与 current_memory 冲突。没有以所选 Cell 静默替换现有 CurrentMemory 的路径。

3. runner 的 Ready 末验实际继续 validate_current_snapshot，并按原选中 profile 对 current Memory、Prompt、NDU observations 各自 revalidate；这个 blocking 末验继续持有同一 permit。末验后造 dispatch/body/run snapshot 与 context attachment，再做 deadline 检查。没有删除原 CURRENT 或 Prompt/NDU 最后复核。

4. decide_intuition 仍调用原 decide_calibrated_v2(request.clone())；成功获得实际 port receipt 后才保存同一 request。runner 通过 AgentdCanonicalOwnerResultV1 把它回传，state 在 authenticate_canonical_intuition 使用它，而不是提前克隆的旧 request。state 继续用 finish_canonical_admission 处理 post-policy 前缀；后继 submit_canonical_memory_turn 的错误进入 retain_post_policy_failure，不把已提交 policy receipt 当未发生。

5. native history provider 的 Mutex 仅包短状态检查/ready publication。delegate、真实 history owner、resources.prepare/select 与 AgentdMemoryCellRunV1::open 不持有该 Mutex。attempted 先置位，失败后的重入要求 reconciliation，不自动悄悄重新选择。已 ready 重试必须匹配原 successor、snapshot 和原合法 candidate-set digest；仅 Legacy 被选中允许；memory_cells_for_run_start 再核原记录身份。外部资源 trait 不是新的生产 selection 权限，也没有在本片凭空产生资源配置。

6. 末两个新增测试在源码上分别覆盖：同时配置两种来源的 port 先拒绝、Cell encoder 未调用且 current observation 未生成，移除显式冲突后原 CurrentMemory 可继续；以及非 Legacy invocation 带 selected Cell 在准备前拒绝并释放原 permit。它们尚未由本审阅运行，也不覆盖真实AuthBus/Fleet或所有错误恢复。

## 必须保留的范围

- 神经 collect 返回的仍是 original receipt/evidence，不能据此宣称 logits 已被变换为经校准的 intuition utility。实际评分请求回传解决“同一请求贯穿”问题，不自动解决 Memory→utility 的单位、校准与OOD证明。
- 选中 Cell 的文件/selection/encoder/owner材料和权限必须来自实际配置；private token/宿主准备接口存在不等于部署已提供材料。
- 单permit是有界并发资源所有权，不保证超时能强制终止任意同步外部 owner。现有首次 provider blocking closure 保持原行为，不在此给出比主线更强的取消保证。
- 该审阅未修改源码，未运行编译、测试或资格，也未将 queued CI 记作通过。
