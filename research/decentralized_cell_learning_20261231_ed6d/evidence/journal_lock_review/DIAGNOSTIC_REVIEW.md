# Journal 失败的有界诊断：已捕获真实错误，未实施修复

## 结论

2026-12-31 05:19:33–05:19:35 America/New_York（10:19:33–10:19:35 UTC），在独立 ROG 工作树上，第一次完整的并行 library 测试运行即复现原失败：45 通过、1 失败。真实结果是：

```text
JOURNAL_DIAGNOSTIC phase=truncated_record unexpected_error=Some(Io { stage: "lock authority namespace", source: Os { code: 11, kind: WouldBlock, message: "Resource temporarily unavailable" } }); None means Ok
```

这证明该次失败发生在 authority namespace 的非阻塞锁获取处，尚未进入截断日志的记录长度校验。它不证明截断日志被接受，也未单独证明是哪一个进程持有该锁。本轮没有实施生产修复，没有更改原错误类别判断，也没有推送。

## 源码与命令

基准 source commit：`b0e4002dcdc7274b67ccb2c98a410d47d1390f75`，直接父节点 `789696240ca79e80c703f76a939fa8a83385c29a`。

工作树：`/home/qian-qi/work/chain-journal-diagnostic-ed6d`。本地分支：`fix/chain-journal-diagnostic-ed6d`。它独立于 C28 metadata 工作树。

执行的是基准源码加 `diagnostic.patch` 的未提交诊断版本，不应将该次结果记作完全未修改的 b0e4002d 执行结果。补丁只改 `journal_truncation_and_byte_edit_fail_closed` 的两处断言：先保存原 open 结果，保持原 `Err(InvalidLog(_))` 判断，在断言失败时输出阶段及真实错误。正常通过路径不打印额外内容。生产函数、其他测试和并行设置没有改变。

```text
RUSTUP_TOOLCHAIN=1.95.0
CARGO_TARGET_DIR=/home/qian-qi/work/chain-journal-diagnostic-ed6d-target
/home/qian-qi/.cargo/bin/cargo test --locked -p trnm-checkpoint-store --lib
```

工作目录为该独立树的 `trillionnium`。没有设置 `RUST_TEST_THREADS`，没有 `--test-threads` 或单测过滤选项；原 library 内的其他测试及其子进程创建仍在运行。

首次运行退出码 101，用时 2.275884977 秒（包括该次 Cargo 调用开销；不是单个测试耗时）。Rust 测试 harness 报告 46 个 library tests 的运行耗时为 0.01 秒。全部原始输出保存在 `library-01.log`，不能用后一数值代替前者。

## 预算与停止

预先记录上限为 10 次 library 命令。每次最多一个主 library 测试进程及一个原有 child probe，因此总测试进程上界为 20。停止规则为：首次非零退出、超时或诊断输出立即停止；没有复现才用完预算。

实际仅启动 1 次 library 命令；测试进程上界 2，取得上述实际错误后程序退出循环。没有随后重跑、单测过滤运行或无界压力测试。`RUN_RECEIPT.json` 是逐次原始收据；`run_bounded_diagnostic.py` 是实际执行脚本。

## 与原 C28 观察的关系

此前未修改 C28 source 的首次 crate 运行同样在该断言失败（45 通过、1 失败），但没有打印真实 Err。随后单独测试通过，再次完整 crate 命令 88/88 通过。那些既有记录不能被本轮结果替换；通过的重跑也不是修复证据。原日志可在 `prior_observation/` 查看，文件字节按原样复制。

原 8ec checkpoint 长度修复的 Rust/Cargo 记录也为 1.95.0，不是 1.96；没有已证实的工具链版本差异可解释这次现象。本次新增外部 count 检查位于 `reopen_with_external_checkpoint`，失败测试走 `open → StructuralOnly`，没有执行新增 count 检查。

## 能支持的机制与不能宣称的结论

静态源码提供一个具体候选机制：

1. authority 的锁由 `_lock: File` 持有，没有显式 Drop/unlock。
2. 所用 fs2 0.4.3 实现以 `LOCK_EX | LOCK_NB` 获取锁。
3. 同一个 library 测试二进制中的 `socket_owner_v1::tests::saturated_copied_lease_refuses_without_unlink_and_allows_dead_recovery` 调用 `Command::new(current_exe).spawn()`。
4. 若该创建路径临时继承持锁的 open-file description，父线程关闭自己的 File 后，在子进程 exec 关闭继承描述符之前，父测试重新取锁可能得到 WouldBlock。`O_CLOEXEC` 不消除 pre-exec 窗口。

本轮的实测错误与该候选机制一致，但没有记录锁持有者 PID/FD 或实际 fork/exec 时序，因此仍不能把具体继承机制标为已完整定位。独立 TempDir 排除了正常的显式共享测试路径，不能自行排除继承的描述符。

## 最小后续建议（未执行）

立即可保留的是这份失败诊断本身，它改善可观测性，不改变通过条件。

如果后续任务选择消除这两个测试之间的进程创建干扰，最小的测试层候选是：使用仅测试可见的共享互斥量，同时保护 journal 测试的创建/关闭/重开临界区和该 library 内实际 Command::spawn 到返回的临界区。其目的仅是防止这两个区间重叠；保留原并行测试上下文的其他部分和原 InvalidLog 断言。该候选仍需独立验证，当前未编写或执行。

不建议直接加入睡眠、任意重试或接受 Io/WouldBlock 的备用断言。这些改动不能说明锁生命周期为何越过了预期边界。也不在本轮自动为生产类型添加 Drop/unlock：那会改变真实锁释放语义，需要单独核对所有 ownership/dup/fork 使用场景并建立针对性回归。

## 完整性与准备步骤

`ENVIRONMENT.json` 保存宿主、内核、CPU 数、限定环境变量、源文件和 patch SHA256；toolchain 日志保存具体版本。原 preflight 在工作树文件尚未从 --no-checkout 填充时有一次退出 127（脚本尚不存在），已保留原日志。填充新工作树后、任何诊断编辑前，原 preflight 通过；编辑后原 preflight、git diff --check、该 crate 的 cargo fmt --check 均通过。这次准备失败不是测试结果，也没有被覆盖。

`original-lib.rs`、`diagnostic-lib.rs`、`diagnostic.patch` 和最终 git status 完整保存实际差异。所有新证据位于独立 evidence 目录；原 C28 工作树与 metadata 没有修改。最终结果状态是：**实际错误已捕获；具体锁持有者未追踪；修复未实施。**
