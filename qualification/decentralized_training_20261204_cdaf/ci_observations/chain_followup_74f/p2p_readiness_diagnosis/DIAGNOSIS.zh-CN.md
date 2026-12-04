# P2P rendezvous：原 200 ms 窗口失败的只读诊断

**当前可确认的是一次真实 reply-header 超时；原日志不足以判定服务端卡在 accept、验签、SQLite 持久化还是最后 write。** 已有初始化屏障完成的证据与这次后续请求失败不矛盾。这里没有重跑 native test、改变 timeout、跳过 gate、删检查或把未知归为调度噪声。

## 精确来源

原 artifact：`15823923432`，358,052 bytes，SHA-256 `74d5d2d21d3b77fbcbde6bf5f19786f78498b00d76099297a74e3698ac3af516`。父代理已验证原 artifact 的 172 个 path-map 成员；本次独立校验整个 archive SHA，并读取已保留的原完整日志与 source identity。

该 prospective merge 的实际测试 commit 为 `c7ecfaaf402bb0624596d71c8fc6a5f08feef0ee`，tree 为 `1c6524c9233a1990a9c1b2caaa8c2c46c67f668a`；已从本地 Git 独立确认 candidate `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94` 的 tree 相同。七份相关完整源码按该 candidate 精确导出，Git blob/SHA/路径见 `source/MANIFEST.json`。

`p2p-complete.log` 原 UTF-8 文件为 109,840 bytes，SHA-256 `78960b09abe2d3355f45c09e46751dee70e1a3f4d2e473ba2e3f4a8cb09a9ef0`。套件实际结果为 942 passed、1 failed、0 ignored，135.97 s；唯一失败是 `cell::discovery::tests::rendezvous_fixture_waits_for_initialization_before_starting_request_budget`。

完整 job 日志明确设置 `RUST_TEST_THREADS: 1`，实际命令也带 `--test-threads=1`。不能把这次失败归因于同一 libtest 并行运行其它测试。它不排除未知的主机竞争，也不证明存在这种竞争。

## 能从原结果推导什么

原唯一诊断行记录：

| 项目 | 原观察 |
|---|---:|
| exchange ordinal | 1 |
| request kind | 2，即 announce |
| last stage | reply_header |
| elapsed | 204,369,870 ns |
| 收到的响应字节 | 0 |
| I/O error | WouldBlock，OS error 11 |
| 原 client request allowance | 200,000,000 ns |

`exchange` 只有在 `connect_timeout` 与完整 query write 都返回成功后才把阶段改为 `reply_header`。因此失败点已经越过这两步，但原日志没有它们各自耗时，不能假设 204.37 ms 全部消耗在 header read 中。

`ResponseBudget::read` 使用原绝对 deadline 的剩余时间设置 socket read timeout；没有在这条失败路径中创建新请求、重拨或者重置 deadline。Rust 官方 `TcpStream::set_read_timeout` 文档明确说明 Unix 上超时通常体现为 WouldBlock，因此这里的 EAGAIN 与超时相符，不能仅凭错误名判成“本应立即重试的非阻塞空读”。来源：[Rust 标准库文档](https://doc.rust-lang.org/stable/std/net/struct.TcpStream.html#method.set_read_timeout)。

函数没有返回成功 observation，后面的 41-byte ACK、retained identity、服务端 connection/rejection 断言没有完成。由于服务端 ACK 在 durable high-water readback 后才构造，客户端没收到 ACK 也不能推断服务端一定没有持久化该记录。原日志没有保存这次 panic 后的 directory 状态，是否已提交仍为 unknown。

## 初始化路径没有发现新的早返回旁路

fixture 先创建实际 listener 与 directory，在真实 serving thread 上执行 `before_initialize`，随后进入 `serve_cell_rendezvous_with_ready`。production serve 内完成 limits/address 验证与 `set_nonblocking(true)`，在实际 `listener.accept()` 返回后才发 readiness，成功 accept 和 WouldBlock 两条分支均如此。

这个测试用 channel 把真实初始化至少扣住一个原 200 ms allowance，要求 constructor 在此期间没有返回，再放行并等待 readiness。原 panic 出现在后面的 `announce_cell_provider(...).unwrap()`；如果先前 readiness/assert/join 失败，不会走到这个行号。因此不能从后续请求超时反推此前屏障没有等待。

readiness 证明 serving loop 曾进入 accept，不保证该线程随后始终获得 CPU，也不保证每次 durable announcement 都能在 200 ms 内完成。原 helper 注释已经明确这一点。

## 剩余候选及可区分证据

| 尚未分开的区段 | 已有 probe stage | 新 trace 能区分的范围 |
|---|---|---|
| client 建连和写入先消耗预算 | client_connect、client_query_write | 请求开始、两步结束与 client deadline 的间隔 |
| readiness 后直到实际 accept | ready_sent、last_idle_start/end、accept 起止 | 延迟发生在 accept 前还是进入请求后；单靠 wall time仍不区分睡眠与被抢占 |
| socket 头/body 与 Ed25519 验签 | server_header_read、server_body_read、server_announce_signature | 输入已到达后的哪个阶段消耗时间 |
| 原目录锁和事务 | directory_owner_lock、directory_begin_immediate、directory_clock_cas | 是否在进入或执行 SQL 区段发生长等待 |
| durable commit 与 readback | directory_write_commit、directory_readback_begin/commit | 是否已经提交，以及 ACK 前 readback 是否完成 |
| frame 构造和最终写入 | server_frame_begin/ready、server_final_write | 是否在客户端窗口内准备并尝试写出 ACK |

服务端自己的原 request timeout 是 250 ms，client 原窗口是 200 ms。合法的服务端处理可能用完 client 的窗口；这只说明两条期限不同，不证明本次恰好是那种时序。没有把 client 延长到 250 ms，也没有将 server 改成另一个值。

该 fixture 是空的新目录、单条小记录，目录没有在同一测试中被其它调用并发使用；这排除了“该测试按设计导入大量历史记录”的解释。它仍不能单凭源码排除主机调度、系统存储等待或某个原校验阶段变慢。

## 最小可审查的下一步

仓库已经有 test-only `timing_probe`，采用每线程 512 个 event、最多 4 个 finished thread 的固定容量，失败也尽量保留 buffered 输出。它已有上述服务端和客户端阶段，当前仅在另一个保留测试安装；本次失败的 readiness fixture 没有安装 recorder，所以原报告缺服务端阶段。

同目录 `PROPOSED_TEST_ONLY_TRACE.diff` 是尚未应用、尚未编译的具体提案，只修改原 tests.rs：

- 为这个原测试安装 caller/server 两个现成 recorder，不改任何 production transport/directory 实现。
- 让私有 setup callback 返回的观察 scope 活到原 serving loop 返回；其它 setup callback 仍返回 `()`。
- capture 在原操作前创建；服务端仍同步 join；输出在原操作和 join 后进行，panic 时保留原 Drop fallback。
- 保留原 200 ms client、250 ms server、10 s setup、30 s lifetime、一次 announce、41 bytes、durable ACK、retained identity 和全部拒绝计数断言。

提案 SHA-256 为 `04649d025a32388d955c8c2d8005d628731a4f971d501b8d66c3eaa23487dd65`。它是观测缺口修补提案，不是性能或 liveness 修复，也没有据此宣称该 gate 已闭合。

经代码审查后，最小 native 验证是一次相同 release profile 的原 exact selector，保留 `--test-threads=1`，另加 `--nocapture` 以保留成功或失败时的完整阶段。若该次通过，只能说明该次在原预算内完成，并给出正常阶段分布；不能用一次通过追认本次失败已解决。只有 trace 识别了可消除的实际工作或错误边界，才有依据提出实现修复及对应回归。

此设计没有重复请求来筛选成功结果、没有事后挑选 timeout、没有把 would-block 吞成成功，也没有使用新的 readiness 握手把原建连/accept 等待移出 request budget。

完整只读 receipt 在 `DIAGNOSIS_RECEIPT.json`，原完整失败日志与两个 source identity 文件均保留。
