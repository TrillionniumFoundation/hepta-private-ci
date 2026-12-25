# 两项 ObjectiveInput TIMEOUT 的独立阶段诊断提案

## 状态与来源

仅生成诊断 patch，未应用到当前 Git 工作树，未编译、运行或调用远端。原 `33136ec68171a7a074135ac307884652deda8ee6` 的现场与完整 gate 结果保持原样；其两个 TIMEOUT 不能因以后插桩版本通过而改写为 PASS。

提案以本地 `48964c3c2ae8bf56b2996ece042beb378bd0935d` 为整体基线。涉及的三个既有测试文件均另与 `git show 33136ec68171a7a074135ac307884652deda8ee6:<path>` 逐字节核对相同。精确前后 bytes/SHA-256 见 `SOURCE_MANIFEST.json`，静态检查见 `STATIC_CHECKS.json`。

固定目标为：

1. `authbus_dispatch::tests::objective_input_tests::objective_input_capture_bounds_before_clone_and_preserves_durable_replay`。
2. `authbus_dispatch::tests::objective_input_tests::replay::objective_input_replay_keeps_real_provenance_and_current_explicit_permission`。

已知原门观察为 60.817 秒和 60.009 秒 TIMEOUT；这些只提供终止时长，没有阶段根因。静态审阅依据为仓库 `research/ndu_completion_20261219/main_integration_20261220/native_gate_20261220/TIMEOUT_OBJECTIVE_INPUT_STATIC_REVIEW_ZH.md` 以及 `FINAL_331_GATE_OBSERVED_FAILURES.json`。

## 补丁范围与启用方式

`objective_input_phase_timing.patch` 修改三个测试文件并增加一个 79 行的测试私有辅助模块，共 195 行新增、4 行删除。没有生产源、Cargo/锁文件、数据库配置、Tokio 属性或 runner 配置的改动。

只有上述两 case 显式构造启用的 `PhaseTiming`。普通 `Fixture::with_profile` 始终传入 Disabled；其他 case 不输出阶段日志，不读取诊断环境变量。原 fixture 构造体移入 `with_profile_timing`，原入口改为直接返回这个 future 的薄转发函数，没有新 `.await` 或新的异步等待操作。所有原调用点仍按原先顺序 await。

这只是便于分别标记内部初始化的测试构造入口，不改变 fixture 的数量、数据或对象生命周期。bounds 仍是主 fixture 加 Generation、Agent、Bytes 三套；replay 仍是 Grant、Memory 两轮。主 fixture 与子 fixture 的词法作用域、原池 close/drop、所有 RPC、cancel 和 task join 顺序保持原样。

## 标记覆盖

| 范围 | 阶段 |
| --- | --- |
| 每个 fixture | `fixture.total`、Fleet/目录初始化、首次 evidence open、frontier 与普通 drop、checkpoint/AgentdState、cognitive open、readiness/trust、TextIngress open |
| bounds 主段 | attach、first/second ObjectiveStart、second run_status、原请求 replay、cancel、server task join |
| bounds 三个 fault | 明确 fixture 标签、attach、ObjectiveStart、Bytes 的 run_status、cancel、join、迭代末局部释放 |
| replay 两轮 | attach、ObjectiveStart、cognitive 首开、拒绝错误保存、真实保存、无 grant 拒绝、Recall grant/拒绝、Replay grant、复制身份拒绝、显式 close、reopen、接收方 store open、权限与读取检查、撤回、撤回后拒绝、run_status、cancel、join、迭代末局部释放 |

`fixture.text_ingress.open` 包含其内部第二次 evidence open；没有为本轮第一层诊断改动 evidence 或 cognitive 生产库。若真实日志将耗时定位到某一 open，再由 root 根据证据决定更细的后续检查。

每条 stderr 行只含固定前缀、PID、case、fixture、phase、begin/end、单调 `total_us` 和 `phase_us`；end 额外记录 `unwinding`。不输出路径、请求正文、签名、授权字段或数据库内容。正常完整路径静态展开为 bounds 112 条、replay 114 条，共 226 条标记；这不是已经测得的实际日志量。

## 计时与异常语义

用标准库 `Instant`，每个 case 共享单调起点；每个 phase 另有起点。计时表示经过的时间，包含原 I/O、await 后未被调度的时间和部分诊断开销，不能解释成 CPU 耗时。

Phase guard 仅在原操作外记录开始/结束。panic 展开时 Drop 也会输出 end，并将 `unwinding=true`；不捕获、重抛、吞掉或替换原 panic。stderr 写入错误被忽略，不把记录失败改成测试断言。不会通过 `sleep`、`yield_now`、新线程、新任务、异步 timer 或新 timeout 改变原调度要求。

每轮 guard 在原 fixture 之前建立，所以其结束标记位于原局部变量释放之后；没有为计时新增 fixture/store 的提前 drop。case 的 `test_body` end 仍在 Tokio 测试 runtime 返回和 runtime 自身销毁之前。如果已看到 case end 而进程仍超时，不能把该尾段归入前面的 fixture/RPC；runtime 或测试进程收尾需要另一层观察。

## 观察效应和结论限制

新增的 `Instant` 读取、格式化和 stderr 锁/写入会增加开销；慢日志收集端可能阻塞写入，并改变调度交错或将原本接近 60 秒的用例推过边界。trace 值也改变测试 future 的布局。这些效应不能预先声称为零。没有降低 Full durability、增加 timeout、减少 fixture、跳过断言或改签名有效期来抵消它们。

begin/end 的时间戳在对应行写入前取得，因此 phase 时长包含 begin 行写入，end 行写入可能表现为后续阶段前的间隙。必须结合嵌套阶段与总时长解读；最后一个没有 end 的 begin 只能缩小观察窗口，不能独立证明某个原函数死锁。SIGKILL/watchdog 不保证执行 Drop；日志丢失也不是某个函数已完成的证据。

所有后续运行必须标记为 **instrumented source**，记录独立源码身份、精确 patch、工具链、runner 配置和完整 stderr。插桩 PASS 只说明这个插桩版本在该次环境里完成，不能成为原未插桩 331 的 PASS，也不能自动证明全部 TIMEOUT 根因已闭合。

## 已做的本地静态核对

`git apply --check` 对提案通过，但未实际 apply。三个既有文件的 `.await` 次数分别保持 40/22/37；原 92 个 assertion/panic 宏表达式的提取字节保持一致；Tokio test 属性一致。新辅助模块只使用标准库。当前工作树三个源文件仍与前像 SHA 一致。

这些是字符串、身份和人工源码审阅，不是 Rust 编译、测试或性能测量。root/repo 审阅提案后再决定是否在独立固定源码上执行；此文件不授权或启动任何运行。
