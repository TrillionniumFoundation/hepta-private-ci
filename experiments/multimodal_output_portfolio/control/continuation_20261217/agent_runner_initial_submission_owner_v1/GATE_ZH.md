# F49-01 原生门禁合同：ROOT 唯一执行

五个 source/manifest 目标及完整 preimage/postimage 见 TARGETS.json。基线为本轮逐字核过的 7e6060e2290d126527565933ba74a50836990ed0；若整合工作树另有修改，逐件比较前像，不覆盖正在运行的测试树或旧失败/未知回执。

根 AGENTS.md：faa57cc0db48123e1011f1eb47692cd3bbbcfc3a。固定全树祖先无更近 AGENTS；本轮 compare 未变规范。Rust tests 必须 just test，依赖变化从 repo root 用 just bazel-lock-update，格式化用 just fmt。以下均是具体执行合同，尚未由作者运行。

## 原命令与接收

1. 正常核三件原像、两件新路径缺席，应用 PATCH.diff，逐字等于五件 proposed 源。
2. Repository root 执行 `just bazel-lock-update`，收取实际 MODULE.bazel.lock 与正常终态，同变更提交。这里只预写 Cargo.lock 确定的两依赖名 delta；若原工具产生其他变化，独立审阅原因和实际后像。不可把静态包算已完成锁门。
3. `just fmt`；保存所有真实格式化后源码身份。
4. `just fix -p codex-agent-extension`，再 `just clippy -p codex-agent-extension`。原两 recipe 包含 --tests，须覆盖新 lib unit 与全部 integration。
5. 原完整 crate `just test -p codex-agent-extension --test-threads=2`。不能换成 cargo test，不能筛掉旧成功或新 unit。原 just 经 scripts/run-nextest.py/NEXTEST_PROFILE=local；原 slow-timeout 30s×2、retry1 不改。
6. 核真实 test discovery、原一项及新三项、完整终态与 skip/retry 明细。unit 未被发现就不能算 Err 回归已覆盖。失败保留原 stdout/stderr、退出码、所有 source postimages，再由 ROOT 按实际原因修正。

## 精确菜单

| Cargo target | 测试名 | 范围 |
| --- | --- | --- |
| lib unit | initial_submission_error_removes_the_exact_closed_child | 正常 host close 后，同一私有生产阶段真实 InternalAgentDied；异步移除精确 child、保留 parent。不是 public 全链 Err。 |
| agent_lifecycle_tests | cancellation_after_delivery_closes_and_removes_only_the_child | public start，NewThread 交付后原 on_turn_start/Notify 暂停点；取消 caller 后只观察真实关闭与移除。 |
| agent_lifecycle_tests | successful_start_keeps_the_child_available_for_the_next_turn | public 成功交接，正常 finish barrier 后同一 Arc 实际完成第二回合。 |
| agent_service（原字） | starts_resolved_agent_prompt_in_forked_thread | 原提示、fork 与 turn 行为。 |

原 BUILD/defs 自动生成的 Bazel 标签为：
- `//codex-rs/ext/agent:agent-unit-tests`
- `//codex-rs/ext/agent:agent-agent_service-test`
- `//codex-rs/ext/agent:agent-agent_lifecycle_tests-test`

这只是精确源接线，不是 Bazel 执行成功。若 ROOT 选用 Bazel 验证，仍先满足真实锁门。

## 有限资源建议

正常 Rust gate，不是科学或 HIA 请求。可沿 ROOT 已验证的 native toolchain/cache 与当前 CPU400%、memory12GiB、CARGO_BUILD_JOBS4，任务/工作树独立准入。每个新测试有两 Tokio workers，nextest 同时两测试，避免默认宿主全核并发误当四核 cgroup 预算。

建议构建/Clippy/lock 阶段总 wall30分钟，完整四例测试阶段 wall10分钟作为外层可审核预算；原每例60秒及既有retry不变。新fixture10秒观察窗口与生产五秒异步 cleanup 分开记录。触及外预算保留实际未完成/失败，不放宽旧阈值，也不把普通 metadata 核验当 Rust gate。

ROOT 最终提交实际源码、Cargo/MODULE lock与真实门禁证据；T 的 F49-02 独立整合。任何锁门或原测试未过，本包仅 source proposal prepared。
