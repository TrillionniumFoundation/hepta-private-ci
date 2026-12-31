# RAII namespace lock 最终候选

当前候选把锁移入私有 NamespaceLockGuardV2：try_lock 成功后下一条语句就封装 File 与 acquisition PID，再执行 journal open、权限检查、metadata/path identity、prefix write/fsync。成功时 guard 移入 authority，任意正常 Err 早退时局部 guard 析构。guard 只有在当前 PID 等于 acquisition PID 时显式 unlock；没有逐条错误分支补 unlock、改变错误类别、引入重试或生产 test hook。公开 API、存储格式和协议字段没有改变。

## 为什么替代前一候选

前一阶段 candidate_fix/ 只在完整 authority 的 Drop 中解锁。它通过了 alias/fork 控制和两次完整 crate，但不覆盖 Self 构造前的裸 File 窗口。本目录使用不同源 hash，不能继承那两次 whole-crate 的通过身份。原失败、旧候选和负控均保留。

真实可达的构造前拒绝是：0700 父目录下已有 0644 journal；namespace lock 可成功取得，journal 可打开，但随后 validate_private_file_v2 返回 InvalidConfig("checkpoint journal")。新测试先实际核对这个公开 open 拒绝，再在独立作用域中持有同一个私有 guard、真实 journal File 和同一验证函数，以 ? 返回该错误；作用域外保留同 OFD alias。把 journal 修正为 0600 后，alias 仍活着时必须可以重新 open。这是确定性的 Err 清理控制，没有在公开构造函数里注入并发 hook。

移除 guard Drop 的明确标记 mutant 在这个控制上确定失败：退出 101，Io/lock authority namespace/WouldBlock。最终 guard 恢复后，新早退控制、原 authority alias 控制和独立真实 fork 控制都实际通过。

## 进程所有权边界

guard 保留 acquisition PID，继承到其他 PID 的值只关闭自己的描述符。原 harness=false 的独立单线程 fork 程序在本版本上再次通过：子进程 drop 继承 authority 后仍被活父 owner 排斥；父 owner 自身继续有效，销毁后可重开。前一阶段移除 PID 判断的真实 fork 负控也保留，证明无条件 unlock 会错误释放父锁。

fork/wait/exit 仅在独立测试 executable，生产 library 的 forbid(unsafe_code) 保留。观察子进程有五秒 deadline 及超时终止回收；非 Unix 明确 NOT_RUN。本次为 Linux / Rust 1.95.0 实测，alias 单元控制排除 fs2 使用 fcntl 模拟 flock 的 Solaris。

## 证据解释

完整源码在 changed/；candidate-complete.patch 相对本地开发基准 b0e4002dcdc7274b67ccb2c98a410d47d1390f75；delta-from-constructed-owner.patch 相对前一候选。正式提交的父子关系以 chain_audit 收据为准。

与 chain_audit 协调后，最终完整 crate 直接在其正式 source commit 运行；本地只做受影响定向控制、严格 Clippy/fmt/preflight，不重复 whole-crate。该正式 source 结果须另行绑定，下面不预填通过。

原并行 journal 失败实际捕获的是锁获取时 WouldBlock，45 通过、1 失败，随后立即停止。本轮没有直接追踪原失败的具体持锁 PID/FD 或 fork/exec 时序；新的确定性 fork 控制不是原时序的直接证据。正常 Rust 析构路径已经由 RAII 统一；本轮没有逐个注入所有 I/O 故障、unlock 系统调用错误或证明 abort/kill/post-fork serving。Drop 中 unlock 为尽力调用，File 随后正常关闭。

## 本版本原始收据

| 检查 | 退出码 | Rust tests通过/失败 | 独立fork PASS | 日志SHA256 |
|---|---:|---:|---:|---|
| preflight-final-raii | 0 | 0/0 | 0 | 47903f453f49acc73b28a2160ce85c82205182323e465ab33252bf829bc3f24b |
| targeted-early-error-after | 0 | 1/0 | 0 | 55eeefd93bfd686d98db6d6cafb90bb2303ae36f65e88f1b6dd6edb1dfbba6be |
| targeted-alias-after | 0 | 1/0 | 0 | cef269e613caee1037ae0b3b4e4469c18aa36951b5219c5feb8a60a7cf39cd4a |
| targeted-fork-after | 0 | 0/0 | 1 | c39692d3343d0f220894f2590efc1bb0b1ab5ae730a69c2cab6d75840fff988a |
| strict-clippy | 0 | 0/0 | 0 | 8c43ffb06f7418c65bb2de1cc57254e3a8c0dcf2695166cb02511c0ba85f0be4 |
| final-format | 0 | 0/0 | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| final-diff-check | 0 | 0/0 | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |

早退负控：early-error-without-drop-negative.log，SHA256 83d36696788c969928fc701d5977d65ffe839d57957e62f5ed18b7445fd1b400。

## 源文件身份

- trillionnium/crates/trnm-checkpoint-store/src/lib.rs — 5d0d062a789d2638f348830d0216bc2258a1c043933cf39ea718251bfb9e07ae
- trillionnium/crates/trnm-checkpoint-store/Cargo.toml — d36a46ef9277535326cd26145d09450552bdf4ce6c106430d5de3a8f5fe1ed24
- trillionnium/crates/trnm-checkpoint-store/tests/fork_drop_owner.rs — c8c53a1cca9d405561af87b71204f7504fedc3cd57280774ec02bf4833c6ee93

完整patch SHA256：eb95f5cd0ad823145de57e32674f69ceb47ecdf907889340dc6cc562dda8e6e2

正式 source whole-crate：委派 chain_audit；不在本收据预称通过。
