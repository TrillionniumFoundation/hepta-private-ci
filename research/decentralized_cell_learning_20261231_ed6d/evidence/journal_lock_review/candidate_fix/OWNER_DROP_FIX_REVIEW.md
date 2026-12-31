# Checkpoint authority 锁生命周期修复候选

## 结果与范围

本轮已经捕获原非确定失败的实际错误，并建立两条确定性负控。最终候选在 ROG / Rust 1.95.0 上通过针对性回归、两次原并行 crate 命令及严格 Clippy。第三次原 crate 命令保留给 chain_audit 在整合后的正式 source commit 上运行。

候选基于 source commit `b0e4002dcdc7274b67ccb2c98a410d47d1390f75`，目前为独立工作树内的未提交改动。它不是未修改 b0e4002d 的通过收据，也不是整合后的正式提交的通过收据。正式提交的验证需另行绑定。

仅三个源路径发生变化：

- `trillionnium/crates/trnm-checkpoint-store/src/lib.rs`
- `trillionnium/crates/trnm-checkpoint-store/Cargo.toml`
- 新增 `trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs`

完整源码在 `changed/`；可应用的完整差异是 `candidate-complete.patch`；`CANDIDATE_SOURCES.json` 记录确切字节和 SHA256。所有原始失败、负控和最终通过日志均在 ROG 持久目录，未依赖云端 /tmp，也没有推送远端。

## 实际缺口

原并行 library 诊断的第一次运行即 45 通过、1 失败，原 journal 截断断言得到：

```text
Io {
    stage: "lock authority namespace",
    source: Os { code: 11, kind: WouldBlock, message: "Resource temporarily unavailable" }
}
```

该错误发生在读取/校验截断日志之前；没有观察到截断日志被接受。原始收据在上层 `library-01.log`、`RUN_RECEIPT.json`，不被后续结果覆盖。

新增的确定性 alias 回归保留 `authority._lock.try_clone()`，随后销毁逻辑 authority。原实现确定失败：仍存活的同 open-file-description 句柄延长了 flock，第二次 open 返回相同的锁竞争错误。此回归不依赖调度或真实 fork。

## 所有权契约核对

原公开说明是 one process-owned authority。锁 File 私有；检查了本 crate 的公开方法、扩展 impl、typed adoption facade 以及实际 workspace 使用点，未发现 File/FD 导出、Clone、into_inner 或 fork 所有权移交接口。内部已有的 try_clone 用于 journal 读取，不是锁的公开所有权转移。

因此，描述符的存活时间不应自动成为逻辑 authority 的所有权期限。但无条件在 Drop 中 unlock 会引入另一种错误：fork 后子进程析构继承的 Rust authority 时，可能解锁仍存活父进程所持的同一个 open-file description。

最终候选在取得锁之后记录一个私有、仅内存的 acquisition PID。Drop 仅当当前进程 PID 等于 acquisition PID 时显式调用 `fs2::FileExt::unlock`，之后由 File 正常析构。继承到其他 PID 的值只关闭自己的描述符。该字段不是存储格式或协议字段。公开 Rustdoc 说明这一 process-owned 契约，并明确没有提供 post-fork serving 或 ownership-transfer API。

## 三个生命周期性质

**同进程的逻辑所有权结束。** 原 owner 活着时，第二次 open 必须在 `lock authority namespace` 得到 WouldBlock。保留同 OFD 的 alias 后销毁 owner，新的 owner 可以打开。关闭旧 alias 之后，新的 owner 仍能排斥第三次 open；销毁新 owner 后才再次可用。

**继承者销毁不释放原 owner。** 新增 harness-free 的独立测试程序在单线程 main 中创建真实 authority 后 fork。子进程销毁继承 authority，并使用公开 open 尝试争用同一 namespace，必须仍被活着的父 owner 拒绝。子进程用 _exit 结束，避免析构继承的 TempDir；父进程在五秒上界内回收子进程，验证自身 authority 仍有效，然后销毁并重新打开 namespace。

这个程序由 Cargo 作为独立测试 executable 启动，不在并行 libtest 进程中执行 fork，也不依赖新第三方库。非 Unix 平台只输出明确的 NOT_RUN；本次记录的是实际 Linux 执行，不能据此声称非 Unix 资格。alias 测试不适用于 fs2 使用 fcntl 模拟 flock 的 Solaris 路径，因此它明确排除 Solaris。

**PID guard 有必要。** 额外的短暂负控仅移除 PID 判断，保留显式 unlock。真实 fork 测试确定失败：子进程析构后竟可打开父进程仍应独占的 namespace，诊断输出的 error=None 明确表示 open 返回 Ok。负控结束后已恢复最终 guarded 源码；该临时版本只保存为反例，不是发布候选。

## 已运行的检查

| 精确对象 | 实际结果 | 原始日志 |
|---|---|---|
| 原 b0 source + 仅失败诊断，完整并行 library | 45 通过、1 失败；捕获 Io/WouldBlock | 上层 library-01.log |
| 原生产实现 + 新 alias 回归 | 0 通过、1 失败；确定性生命周期反例 | targeted-before.log |
| 移除 PID guard 的临时反例 + 独立 fork 控制 | 退出 101，子进程错误释放父锁 | fork-unguarded-negative.log |
| 最终 guarded 候选，alias 回归 | 1/1 通过 | targeted-alias-after.log |
| 最终 guarded 候选，独立 fork 控制 | PASS，退出 0 | targeted-fork-after.log |
| 最终 guarded 候选，原完整并行 crate，第 1 次 | 89 个 Rust harness tests 通过 + 1 个独立 fork 控制 PASS | crate-after-01.log |
| 最终 guarded 候选，原完整并行 crate，第 2 次 | 89 个 Rust harness tests 通过 + 1 个独立 fork 控制 PASS | crate-after-02.log |
| Clippy --all-targets --all-features -- -D warnings | 通过 | strict-clippy.log |
| 原 preflight、cargo fmt --check、git diff --check | 通过 | 对应日志 |

独立 fork 程序使用 harness=false，所以它没有 Rust libtest 的 passed 计数；表中没有把它伪装成第 90 个 Rust harness test。它是每次完整 crate 命令另行执行并成功退出的一个实际控制。

原完整命令均为 `cargo test --locked -p trnm-checkpoint-store`。没有设置 RUST_TEST_THREADS 或 --test-threads；没有锁重试、等待后放宽断言、忽略失败测试或扩大可接受错误类别。

两次完整命令的 wall time 分别为 0.576839820 秒、0.198191141 秒，仅说明此次缓存和宿主条件下的实际执行，不是性能优势结论。所有命令及 log hash 位于 `GUARDED_VERIFICATION.json`。

## 仍需严格区分的边界

已证明的是 Linux 上构造完成的 authority 的逻辑锁生命周期性质，以及 PID 判断对真实 fork 子进程析构的保护。本轮没有捕获原非确定失败当时的具体锁持有者 PID/FD 或 fork/exec 时序；不能把新的确定性 fork 控制冒称为原始调度过程的直接证据。

Drop 的解锁是尽力调用，错误不能从 Rust Drop 返回；File 随后仍正常关闭。没有在本轮注入 unlock 系统调用错误，也没有把这一控制扩展成异常进程退出或所有文件锁类型的统一保证。构造完成前的裸 File 错误清理、其他锁类型以及 post-fork serving 不在这个候选的证明范围内。

新增的 fork 控制包含测试专用的 libc fork/wait/exit 调用，安全前提是独立、没有创建线程的 executable。生产 library 的 forbid(unsafe_code) 保留；测试把进程控制与生产 API 分离，并保留超时和实际错误。严格 Clippy 已覆盖该测试目标。

## 整合交接

本轮只运行两次最终 whole-crate 命令，将 root 批准的第三次保留给 chain_audit 在实际 source commit 上执行。chain_audit 还需按原 C28 规则更新源清单、donor hashes、source/metadata 的父子绑定与原守卫验证；本报告不代替那些精确提交的收据。

原 C28 失败、后来的单独通过与 88/88 重跑记录，以及本轮两条预期失败负控都应保留。最终结论应分别表述为“已修复并验证的逻辑 owner 生命周期缺口”与“尚未直接追踪的原始进程时序”，不将两者混同。
