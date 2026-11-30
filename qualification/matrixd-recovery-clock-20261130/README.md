# Matrixd 恢复测试时钟审计

## 结论与资格

已复现一个在 PR #7523 之前就存在的测试时钟错误：`recover_pending` 会把一次恢复中的真实 storage/gate 等待时间加到调用方给定的时间上，原崩溃恢复测试却继续使用相隔 10 ms 的固定逻辑时间。前次等待超过 10 ms 时，下一次恢复查询使用的时间早于刚刚持久化的下次到期时间，因此返回空报告。

这项重现编译并执行了两个逐字相同的原始恢复模块、原 SQLite migration 和 main 的 SQLx SQLite 驱动。受控 admission gate 等待推进 20 ms 后，原 `Admitted` 断言实际失败；统一时钟和到期边界两个控制实际通过。外部 Core bridge、无关 projection 路径及 store 的最小建表由 fixture 提供。因此这是恢复调度路径的实证，**不是完整 Matrixd crate 或原 macOS ARM 作业的资格结果**。

原 ARM 日志没有打印 `admitted_recovery` 的完整内容。已发现并复现的时钟错误足以产生相同断言失败，但现有日志不能唯一确认当次就是这个原因；例如预算耗尽也可能返回空的 outcomes。不能将候选标记为“原 CI 已修复”。

## 精确来源

| 对象 | 固定身份 |
| --- | --- |
| 审计 parent | `67303c23bf170fc0d9193865455efd0d262e9e1b` |
| Parent tree | `4ff49ca802489ed5e1a2f0046d46e9a5a8b3f47a` |
| #7523 head | `141acda92e300fc0daac12e00334a17b057e02ae` |
| 实际 CI checkout | `85d8950a058614afc2c7236ddabf22d78eb4b760` |
| 原 Actions run / job | `46348725711` / `141617220074` |
| runtime.rs blob，前后相同 | `1c52894e751ce08d12ca6010c95252ee6c3424b9` |
| runtime/tests.rs blob，前后相同 | `f7675459d53717cdff4ab2964431cb28399d2f5c` |
| runtime/recovery.rs blob，前后相同 | `a1e9da3f2d97aaf5167f14f2c6d820072f1e9c49` |
| matrix-store/recovery.rs blob，前后相同 | `9c095278bad1a108a7a3a5e7480a0321b0bb8837` |
| migration 0013 blob | `364e3e45a3a4c241d2a295fe2d4602f5df6cd7bb` |
| main vendored sqlx-sqlite src tree | `e46814e7c88de2cc614f0f537934d1ad80402a7b` |

`evidence/source-equality.json` 保存对两个提交读取的源码文本逐字比较，而不只是依赖 PR 文件列表。原失败段和 checkout/run/job 身份单独保存。#7523 唯一生产源文件改动是 `hepta-learning-artifacts/src/lifecycle_journal.rs`；本测试的 FakeRuntimeBridge、持久化恢复和 SQL 调度路径没有调用该 journal。重现没有链接或执行新增的 producer 绑定逻辑，证明这个失败机制不需要该变更。

## 机制

1. 原测试恢复已入队事件，调用 `recover_pending(10, 30)`。
2. runtime 在 due query 和 admission gate 完成后计算 `at_ms = 30 + started.elapsed().as_millis()`。
3. 成功恢复写回 `Ready`，`next_attempt_at_ms = at_ms`。
4. 原测试把 Core fixture 标记为已 admitted，然后调用 `recover_pending(10, 40)`。
5. 原 due SQL 的约束是 `next_attempt_at_ms <= now_ms`。若步骤 2 的等待至少 11 ms，此次查询不会选中该事件。没有调用新的 Core admission，也不会返回 `Admitted`。

这也解释了为什么不应把 40 简单改为更大的常数：那个常数仍然假定 storage/gate 耗时有一个未声明的上限。

## 实际重现

复现使用 Rust 1.96.0、Tokio 1.53.3、SQLx 0.9.0、parent Cargo.lock 的精确依赖版本及 main 的 vendored SQLite driver。该 driver 的 manifest、每个顶层文件及完整 src tree 与 main 的 Git 对象逐项比对一致。缺少的 3 个 registry archive 从官方 static.crates.io 下载，核对原 Cargo.lock SHA-256。独立构建使用 1 job、debug=0、incremental=0、offline 和独立 target；没有使用旧 Matrixd binary。

为控制条件，fixture 在原 due SQL 已返回、admission gate 仍占用时，推进 Tokio 时钟 20 ms，然后释放 gate。生产 `pass_budget=250 ms`、SQL、Ready 写回、30 秒 running lease 和重试计算均保持原源码。关闭并重新打开真实 SQLite 数据库后才进入受控恢复。

| 执行 | 观测 | 结果 |
| --- | --- | --- |
| 原固定时间与原 Admitted 谓词 | `next_attempt_at_ms=50`，下一次 now=40，`outcomes=[]`，deferred=0，quarantined=0，budget_exhausted=false，Core admissions=1 | 实际断言失败，exit 100；1 failed，2 个其他测试由过滤表达式排除 |
| 同一个 Tokio 单调时钟 + 原逻辑偏移 | 同样推进 20 ms 后成功得到 Admitted；Core admissions 仍为 1 | PASS |
| 实际 due−1 / due 控制 | 到期前报告为空、attempts 不变、Core admissions 不变；到期时得到 Admitted | PASS |

后两个控制合计 2 passed、1 个原失败控制由过滤表达式排除，retries=0。过滤的数量和用途均在日志中，不能把它记为完整 crate 0-skip 测试。完整命令、环境、失败的依赖准备尝试和最终日志保留在 evidence 中。harness 为了逐字保留未执行的 production projection 函数，存在 dead-code warnings；没有声称该提取 harness 通过 strict Clippy。

## 最小候选改动

候选仅两个测试文件，基于 parent 67303c：

- 原 `crash_restart_and_duplicate_event_admit_core_exactly_once` 建立一个 Tokio `Instant` anchor。15 处时间入参使用原逻辑偏移加同一 anchor 的 elapsed，让后续调用保持单调。原 34 个 assert/assert_eq 宏的语义全部保留；格式化前，移除时钟闭包并还原这些时间表达式后，函数文本与原函数完全相同。
- 新增独立 `recovery_clock_tests.rs`：持久化 due=50，49 时报告必须为默认空报告且 Core admission/thread resolution 都为 0；50 时恰好入队一次。

没有生产源码、timeout、TTL、lease、retry、预算或断言谓词的放宽。原 30 ms outbox lease 和 250 ms recovery pass budget 没有改动。没有添加 skip 或 allow。

测试机制复现结束后，候选在独立格式投影执行了 main 原 `just fmt` 和 `just fmt --check`，均 exit 0；之后没有再运行测试。该步骤只验证两个候选文件的格式，未将其描述为完整仓 `just fmt-check --all` 或编译资格。`evidence/publish-manifest.json` 保存 parent/tree、每个候选源路径、Git blob 和 SHA-256。

## 尚需真实资格

应在包含这两个候选文件的原 Matrixd crate 中运行原 `just test -p codex-hepta-matrixd` 和相应原生 CI，并确认没有改动 timeout、retry、结果断言或 skip。当前工作没有重跑原 ARM job，也没有把同 head 的其他平台成功记录覆盖到这项失败上。若原生运行仍失败，必须记录完整 recovery report，区分未来 due、budget_exhausted、deferred 或 quarantined；不应在缺少这些字段时继续猜测。
