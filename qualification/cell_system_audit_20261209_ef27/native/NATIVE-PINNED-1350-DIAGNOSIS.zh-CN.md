# 原 native pinned 作业：编译阶段未取得测试结果，外层日志不完整

原作业：`1a25abb8699-e37d-22d89`，Rog checkout `/home/qian-qi/work/hepta-cell-split-ef27-20261209`。本轮只读取这个作业的状态、原日志、原请求、原结果文件及限定进程范围；没有启动 Rust、构建、测试、模型或 owner，没有发送 kill 或修改远端源文件。

## 可证实状态

- 原 job 的终态是 `effect_unknown`，`exit_code=125`，Python leader 的 `child_exit_code=1`，`child_reaped=true`，`timed_out=false`。supervisor 记录 leader 退出后 stderr drain 超时，随后向原 child group 提交 SIGKILL 9；`output_complete=false`、`output_durable=false`。这是运行与输出不完整状态，不能写成四项断言失败，也不能写成测试通过。
- 外层 stderr 的 `seen=3113`、`stored=35`。读取到 EOF 的全部持久内容只有 `Traceback (most recent call last):\n`。其余 3,078 B 没有在该 `stderr.log` 中保留下来；本审查没有虚构完整 traceback 或异常类型。原目录中 `stderr.log` 也只有 35 B。
- `native-pinned-test.stderr` 已按同一 immutable version 分两块完整取回，逐块及全文件 SHA 核验通过：81,519 B、1,707 行，SHA-256 `a81d5a2012e6ee5075422938ac57f86654ed5d10c50a13e1b6e9be1313799b0a`。末尾是编译 `codex-hepta-authbus-p1-3-qualification`、`codex-hepta-operator-acceptance`、`codex-hepta-compact-engine`。完整文件没有 `Finished ... profile`、测试启动 banner、PASS/FAIL/Summary 或断言结果。`native-pinned-test.stdout` 是 0 B。
- 因而**最后有直接证据支持的阶段仍是构建/编译，四项测试没有取得可归因的执行或断言结果**。不以缺少结果推定具体断言的成功或失败。
- `native-pinned-result.json` 只是早期 checkpoint：build exit 0、wall 477.2613696879707 s、reaped-child CPU 905.5740490000001 s，`test={}`。不能因为文件名含 result 就当成最终测试结果。
- `native-pinned-intent.json` 与原 `request.json` 一致：49 个 Hepta packages，4 项 exact test filter，`--locked --retries 0 --test-threads 2`，正常入口 `/home/qian-qi/.cargo/bin/just test`。source 为 main `7b19b2269f57776d464d0f5364dd601a2765ba2b` 加已记录 V2 身份/overflow 及十个 fixture/build 文件；不含新 directory-durability 候选。

## 超时解释的精确强度

原 inline launcher 的测试调用是 `subprocess.run(..., timeout=1350)`，没有 `except` 或 `finally` 保存异常结果。开始时间为 `2026-12-09T12:24:11.981720+00:00`，相应 1,350 s 截止约为 `12:46:41.981720 UTC`；原 supervisor 终态记录时间为 `12:46:48.213 UTC`，最后编译 stderr mtime 为 `12:46:34.472295 UTC`。

这组源码与时间证据**强烈支持内层 subprocess 超时中断编译**。但是 traceback 尾部丢失，不能把 `TimeoutExpired` 当成已经完整读取到的异常文本。外层 `timed_out=false` 只表示 runtime 的 2,400 s 总时限没有触发，不排除内部 1,350 s 超时。

实际原环境：`CARGO_BUILD_JOBS=2`；PATH 前缀为原 tools 目录及 cargo；`TMPDIR=/home/qian-qi/t-ef27-split`；`HEPTA_TEST_SOCKET_TMPDIR=/home/qian-qi/t-ef27-sockets`；`CARGO_BIN_EXE_codex` 指向 target 外的固定 CLI。原 runtime 限额为 CPUQuota 200%、MemoryMax 8 GiB、nice 5。上述限额不是本次编译时间的完整因果分解，也没有据此推断主机硬件故障。

CLI 原件绑定为 `/home/qian-qi/work/hepta-pinned-native-cli-ef27-20261209/codex-350f09fdb6bc7499`，1,454,278,912 B，SHA-256 `350f09fdb6bc74995e558751ea09debc198d98f32d79352055a7a82c8431bc02`。本轮读取的是此前真实 build/pin 回执与原 launcher 源码，没有再次构建 CLI。

## 原作业是否还有进程

只读诊断 job `1a25adefc85-e37d-22fec` 于 `2026-12-09T12:54:54.618543 UTC` 观察 `/proc`：原 leader PID 2,158,588 不存在；按原 PGID/SID 与后代关系、以及确切原 checkout cwd 选择的进程为 0。此诊断 job 仅运行 stdlib 读取，不启动测试或信号动作。

随后针对原 exact systemd unit 的 service-status 在 system/user 两个 scope 都返回 not-found/inactive、MainPID 0。not-found 响应中的默认 `Result=success` **不代表原测试成功**。这些是观察时没有找到相关活跃进程的证据，不是对任意主动脱离 group、切换 cwd 后隐藏的进程的绝对不存在证明；本轮未发现需要清理的存活进程，也没有任意 kill。

## 最小安全继续方案（交由 root 调度，本轮未执行）

1. 封存本轮原 `effect_unknown` 回执、日志与 checkpoint，保留真实“未取得测试结果”状态。续跑使用新的明确尝试身份和新文件名，不冒充原 job 自动重试成功。
2. 保持当前 checkout、完整 49 包集合、features、原 PATH/TMPDIR/socket 环境、`CARGO_BUILD_JOBS=2` 和 `CARGO_BIN_EXE_codex` 外部固定文件。先检查所需源码身份与固定 CLI；不再 `cargo build -p codex-cli`、不 `cargo clean`、不删 target、不切包集合或 feature。继续使用同一个正式 `just test` 入口，让 Cargo 复用已经产出的对象。
3. 给构建与所选测试合计更充分且明确的时间预算；外层 runtime 时限应大于内部时限及结果封存窗口。wrapper 捕获超时/异常并保存类型、阶段、日志身份，不能仅打印长 traceback；只允许处置自己这次创建且身份确定的进程组，不做跨 job 全局 kill。
4. 保存本次 intent、实际 exit、完整 stdout/stderr、开始/结束与可测 CPU 成本。只有出现本次 selected 四项的真实执行记录才能判断断言结果。
5. 原 launcher 对 `target/nextest/local/junit.xml` 只检查 `exists()`；在异常路径或构建尚未结束时，这不足以排除旧 JUnit。续跑应先保存前态文件身份，并要求新报告具有本次时间/内容以及四项 selected tests 的绑定。旧 9 项报告不能算作此次 4 项结果；超时后仍为旧文件时明确不计。

## 原件位置

`native-pinned-diagnostic-collected/` 保存原 job 的完整已存 stdout/stderr 工具回执、原 runtime request/child/start/exit/witness 文件、原 intent 与早期 result、完整 native test stderr、两块读取回执，以及只读进程快照和 unit 状态。`MANIFEST.json` 对本地封存原件逐个给出 SHA-256 和字节数。这是只读诊断，不增加任何测试通过数。
