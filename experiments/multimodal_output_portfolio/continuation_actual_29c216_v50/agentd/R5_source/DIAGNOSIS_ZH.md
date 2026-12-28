# Agentd R5：实际失败与最小源修订

本稿为已封源码候选；真正的 R5 运行仍未开始。没有调用 H、Cargo、Rust 编译器、测试、模型或数值候选。原 R4 源、正常请求、失败原件和已经通过的门均不修改。

## 已有事实

R4 正常任务 `1a2be68a4bc-49c7-cac8` 完整退出 1，不是正常服务超时。`03_owner_behavior` 12/12 通过；随后 `04_agentd` 退出 100。已取得的最后 65,536 字节给出 994.938 秒、334 项运行、326 通过、3 失败、5 超时、6 跳过。完整 stderr 的已知大小为 960,606 字节、SHA256 `8b924d6cdd131baf4db015d0a75ce97cb32b91f360190bcaa5244ca6362a9265`；现已从根的实际只读运输取得全部原字，核同整件 SHA，并读取完整测试阶段、全部 334 个终态记录与 8 条失败/超时原块。编译警告全字保留，不把原尾段单独冒称全件。

三条 native terminal capture 测试均在 `DriverHost::start` 选择真实 Codex executable 时失败。原 helper 先接受 `HEPTA_COGNITIVE_TEST_CODEX_EXE`，其次走 Bazel runfiles，最后走 `cargo_bin("codex")`。实际后一路报告 `target/debug/codex` 不存在。该 helper 明确要求真实 source-built binary，修订不提供 stub，也不修改 helper 或跳过后续真实 AppServer/Observer 路径。

五条超时中的两个 objective-input 测试分别包含四个、两个独立 durable fixture。第一个包含容量满后的原请求重放，以及 wrong generation / wrong agent / byte capacity 三个单独 fixture；第二个对 Grant 和 Memory 两种撤回分别建立完整 fixture。所有原前置、签名、权限、持久化、重开、拒绝、run-status 和清理断言均有实际含义。

三条 fleet 场景为五 Agent rolling、六 Agent lifecycle 和 supervisord restart。前两项原源码中的静态 Tokio Semaphore 只在同一进程有效。nextest 每项独立进程；原 stderr 确实同时报告两项运行，并显示不同尝试推进到了不同阶段。因此不能用这把静态 semaphore 声称它们已被串行调度。日志没有证明一个确定的生产生命周期死锁，也没有证明所有超时仅由 I/O 或 CPU 争用造成。

## 最小候选

1. 在原完整 source closure 核实包含真实 CLI 及其必要输入以后，先执行 `cargo build --locked -p codex-cli --bin codex`。这只是拟议的 root gate，本轮没有执行。原 `codex-cli/Cargo.toml` 确认目标名称，`cli/src/main.rs` 仍包括原 `main_impl.rs`，不能只凭 Cargo.toml 就宣称源码闭包已齐。将实际构建产物全字核验并显式绑定给原 helper，随后才运行完整 Agentd gate。
2. 将两个 objective-input 测试中的六个独立场景分别调度。两个原测试名保留，新增四个测试名；原循环体只去除一级缩进并移入私有 async helper，每个原 enum variant 恰由一个入口调用。容量 fixture、Grant fixture 与其它场景不再共享一个测试进程的生命周期；每个场景的内部操作和断言保持。
3. 增加一个 `max-threads = 1` 的 nextest group，只匹配三个完整 fleet 测试名。它不选择或过滤测试，不修改原 60 秒终止、一次重试或生产等待上界。
4. 原 fmt/prepared 和 owner-only 通过事实保留，不单独重跑。拟议 R5 顺序为真实 Codex build prerequisite、完整 Agentd、fix neuron、fix Agentd。完整 Agentd 自身仍包含 owner 的 12 项；不以保留的单独 owner 通过排除这些项目。

拆分改变的是测试调度单位：原来六个独立场景共用两个 60 秒测试窗口，候选让六个场景各有一个 60 秒窗口。因此不能声称两个原复合函数的合计可用时间不变。每个场景内部没有增加等待或重试，完整 Agentd gate 仍受原 7,200 秒上界，外层预算仍不扩大。是否解决已观察超时须由下一次完整实际 gate 判断。

## 静态保真核验

`STATIC_DRAFT_CHECK.json` 和 `STATIC_SCENARIO_AND_GROUP_CHECK.json` 记录源码身份、六个场景的映射及两个原循环体的文本保真关系。没有删除原测试函数、添加 ignore/cfg 或改动签名验证代码。

TOML 已由标准库解析。移除唯一新增 group 和唯一新增 override 后，解析结果与旧配置完全相同。`profile.local` 继续继承 `default`。新 override 仅含 `filter`、`test-group`，无 timeout、retry、default-filter 或 command-line exclusion。

精确筛选为：

```text
package(=codex-hepta-agentd) & (test(=five_real_agentd_processes_roll_one_agent_without_stopping_peers) | test(=six_agent_fleet_lifecycle_keeps_peers_fair_and_isolated) | test(=five_real_agents_survive_daemon_restart_and_isolate_one_agent_release_changes))
```

三个名称分别与原两个 integration test 源及真实 stderr 对齐。nextest 官方文档说明 `=string` 是精确匹配，group 可提供跨 process-per-test 的并发限制，选中 profile 按继承链逐字段选择 override。本轮只做 TOML 和该明确表达式的元数据校核，没有运行 nextest 的配置解析器，实际工具解析仍由 root 的新 gate 验证。

参考原始文档：

- https://nexte.st/docs/configuration/test-groups/
- https://nexte.st/docs/filtersets/reference/
- https://nexte.st/docs/configuration/per-test-overrides/

## 本次闭合的实际输入与剩余实际执行

完整 R4 RESULT、post-gate source closure、原 research closure、两个精确 supervisor 与完整 stderr 均已从实际运输原件核同。10,480 个当前源描述与 10,476 个原 research 描述逐项对齐；本次三个 preimage 精确匹配当前实际源，不以同名 Git 文件替代这条关系。CLI 的 82 个声明源及 49 个直接 path 依赖 manifest 均在原闭包内。运行时还须再次逐字核当前真实文件。候选预计把原 334 个运行项增加为 338 个、原六个跳过项不改；这是源级计数，实际 nextest inventory/结果仍未产生。

本修订针对已观察到的缺失构建前置和独立 fixture/进程调度结构。它不预言 R5 会在当前机器负载下通过，也不将后续出现的失败解释为可自动重试。
