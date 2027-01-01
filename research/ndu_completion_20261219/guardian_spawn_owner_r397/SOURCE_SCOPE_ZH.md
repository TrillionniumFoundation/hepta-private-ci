# Guardian 未登记 reviewer 的取消所有权修复

状态：SOURCE_ONLY；本候选没有执行 Rust 编译、测试、FIX、FMT、H、模型或 provider，也没有写普通 Git ref。生产及测试源是候选定义，不是已经复现的泄漏或已通过的回归。

## 1. 固定来源与变更

原件基点为 research 分支提交 `73759182c3c7f61199e79619321c66c254fa1c21`，树 `c12acf88dd621b2f6b0c45513d8238e3944e4e7b`。生产目标完整前像为：

- `codex-rs/core/src/guardian/review_session.rs`
- Git blob `c84dc6daed06403b2a0576348bde28aaf3350b73`
- 97,673 bytes，SHA-256 `c28767349231e51d6acb30343a96061ffea1a49813b7221fc62ffd1453a99073`。

后继适用快照 `ca02a655b5572c25fc1760cdded649d672a68d48` 已再次完整读取该目标、delegate、Session fixture、根 AGENTS 和 Cargo.lock；全部与准备基点原字一致。新增测试路径在这两个固定提交均真实返回 NOT_FOUND。这里的“当前”只指这个明确固定的研究提交，不代表 latest main 全仓审计。

完整文本差分共 150 changed lines（149 added、1 removed，Python unified-diff 口径），2 个 Rust 文件。非测试生产行为仅增加 2 个已有类型的 DropGuard 和 2 次解除，再加一行解释注释。其它增量是专用 cfg(test) 回归模块、按 manager 一次性测试门，以及已有 fixture 函数的 pub(super) 可见性；原 fixture 函数体与全部旧测试断言不改。

源身份、完整前后像和 patch 均在同包。依赖、Cargo.lock、权限、费用、review deadline、schema、错误枚举和返回映射不改。

## 2. 实际调用闭包与成立范围

以下行号引用固定生产前像，不引用修改后行号。

1. `shell-escalation/src/unix/escalate_server.rs` 283–289 在真实连接 worker 内用 select 等待 `policy.determine_action` 或父/会话取消。取消分支返回时，未完成的 policy future 被丢弃。该文件 124–129 的 EscalationSession Drop 取消 session token；不是假设任意外部调用者都会如此取消。
2. `core/src/tools/runtimes/zsh_fork/unix_escalation.rs` 261–311 的 execve prompt 进入 Session approval，295–296 明确该长期进程路径的 ApprovalContext.cancellation_token 为 None。472–482 的 EscalationPolicy 实现直接调用该路径。
3. 当前完整 `tools/approvals.rs` 532–608 中，None + 非 NetworkAccess（这里为 Execve）分支直接 await Guardian review；并未像 Some token 分支那样交给独立 review worker。
4. `guardian/review.rs` 767–789 继续直接 await manager run_review。后者可因 trunk 正忙而进入 run_ephemeral_review。
5. `review_session.rs` 776–805 完成真实 delegate spawn 后，在 806–807 等待 manager state 锁登记。旧 EphemeralReviewCleanup 要到 808–809 才建立。原 deadline helper 1502–1513 只在自己返回 Err 后执行 token.cancel；外层 future 被直接 drop 不会运行这个尾部。
6. `codex_delegate.rs` 89–173 创建真实 Session/SessionIo，再启动两个 forwarder。forward_events 278–316 持有实际 child IO；取消分支经 shutdown_delegate 318–334 请求 Interrupt/Shutdown。forward_ops 351–364 仅在 caller 操作通道结束时退出，不能把它的退出直接等同 child 已关闭。

因此可达的窄交错是：新 ephemeral reviewer 已创建并带有运行中的 Session loop/forwarder；登记锁被另一合作任务占有；原 execve policy future 因连接/session 取消被丢弃；manager 尚无该 Arc，旧 cleanup 也尚未形成。该交错只由源码证明；本包没有运行该事故、测量驻留时长或断言它永远不会被父 shutdown/runtime 关闭。

普通 tool、MCP、network 的反证保留：Some token 的普通 tool/MCP approval 进入独立 review worker；None + NetworkAccess 有独立 Tokio worker 及自己的取消 guard。RMCP 实际 handler 的 detached task 与 transport 取消边界也不能机械套用这里的直接 future-drop 结论。原完整审计包 `5d06f2581d95073f762439c01a416ac5d581a1ad` 保存这些完整支持原件及精确阅读范围，本修复不改这些 caller。

## 3. 所有权转移

| 阶段 | 现在的取消所有者 | 解除条件 |
| --- | --- | --- |
| child token 创建后、首次 spawn await 之前 | 新局部 DropGuard | 尚不解除 |
| spawn 进行中，或已返回但 ephemeral 登记锁 Pending | 同一 DropGuard | 尚不解除 |
| trunk 写入 state.trunk | manager 中的 trunk；随后解除局部 guard | 写入已完成，没有中间 await |
| ephemeral 已登记且 EphemeralReviewCleanup 已构造 | 原 cleanup / manager | 两者已形成之后才解除 |
| 已登记 ephemeral 的正常结束、future drop 或移除 | 原已有 cleanup 和 shutdown 路径 | 本补丁不重排其锁/关闭语义 |

guard 在原 token 创建后同步建立，早于任何新 spawn await。spawn 内层错误、deadline 返回、显式取消和直接 future drop 都不会绕过该 guard 的析构。原 helper 的显式 cancel 仍在；重复请求取消不替换任何错误结果。

trunk 在原 state.trunk 写入后 disarm；ephemeral 在真实登记 await 完成、原 cleanup 构造后 disarm。注册后的 cached trunk 不会因为一次 review future drop 被新 guard 自动取消。原 eager initialize 415–465 已有相同的 drop_guard/disarm 合同，保持原字。

这里保证的是向已有 token 观察者发出取消请求。它不创建强制 join、硬实时上界、跨 runtime 关闭保证或所有内部初始化任务的完整回收证明；registered cleanup 本来就依赖 Tokio runtime 调度。测试显式等待本次真实 SessionLoopTermination，但测试当前未运行。

## 4. 两项有辨别力的真实接口回归定义

新 sibling 模块为 `review_session_spawn_owner_tests.rs`，通过 cfg(test) + 明确 path 接入。两个测试均调用真实 `run_ephemeral_review`，没有替换 spawn、register、cleanup 或 delegate forwarder。按 manager 的一次性 gate 在实际 spawn 返回之后观察真实 reviewer Arc，且在任何 review turn 提交之前暂停，因此这些定义不调用模型推理。

### R1：未登记时丢弃 future

- gate 报告实际 spawned reviewer 后，测试持有真实 manager.state 锁。
- 解除 pre-registration gate，直接 poll 同一个生产 future 一次。
- 从 gate 到 register 之间无其它 await；由于同一锁仍被持有，真实 register 必须 Pending，且 active vector 仍空。
- 在持锁的同步范围内 drop future，立即检查 child token 已取消、parent manager token 未取消。
- 释放锁后，在原 review deadline 内等待真实 SessionLoopTermination，最后检查登记列表为空。

不存在以 sleep/yield 推断交错的问题。直接 poll 不是 await；测试所持 Tokio MutexGuard 的词法范围在后续 await 前结束。若仅保留相同测试门而撤回本修复的 guard，R1 的即时 child cancellation 断言应失败；这是静态辨别力结论，不是已执行的 before 失败。

### R2：登记完成后转交 cleanup

- AfterRegister gate 位于登记、cleanup 构造和 guard disarm 之后。
- 测试完整核对唯一 active Arc 与真实 spawned Arc 相同，child token 仍未取消。
- 持真实 manager 锁丢弃同一个生产 future。此时原 cleanup 需要异步获取该锁；child token 应暂未取消，证明 guard 未越过转交点继续承担取消。
- 释放锁后，等待真实 child termination，验证现有 cleanup 已移除登记并请求取消，parent token 不受影响。

如果忘记 disarm，R2 在锁仍持有时的 token 断言应失败。它保留原 registered cleanup 的锁语义，不修改 sender 或完成确认协议。

两项都沿用旧 test_review_params 的 30 秒 review deadline，不延长生产 deadline，不增加测试跳过/重试/nextest override。真实 child 的非根 agent 启动在 Session::spawn 使用 Offline model refresh；测试 gate 均早于 run_review_on_session，不提供真实模型 turn。一般 core 测试基础设施、环境初始化和依赖是否完备仍由正常门确认。

## 5. 依赖、规则与当前 Session 区分

根 AGENTS 全文 322 行已读；codex-rs、core、src、guardian 各层 AGENTS 在固定基点返回 NOT_FOUND。保留小于 500 行单逻辑提交；大型既有生产文件中只加所有权转移所必需的行，新回归另放 sibling 模块，已有 inline tests 不重排。测试门 helper 只存在于测试模块，调用两次；没有新增仅调用一次的生产 helper。

Cargo.lock 原字 pin 为 `a85fff734f48c1661b2ebb6c98e167c55f8756ac`，419881 bytes / `70491b899f28f76e53dc901c1263e1a028d5e2decebae9268ce5ff0650d67a23`。锁定 tokio 1.53.3、tokio-util 0.7.20；core 已正常依赖 tokio-util/rt，不增加依赖。已从官方 tokio-rs/tokio 的 tokio-util-0.7.20 标签取得完整 guard.rs，blob `6c626e5d2e3220f955432d8c9aeed0ab943a8223`：Drop 调用 token.cancel，disarm 取出 token。原 CancellationToken.drop_guard 的该版本文档也与此吻合；两个源页面读取错误不被当成成功来源。

当前研究 Session/mod.rs 为 `60216800c3daacc6bf957bbe41a4031bed4483fd`，并非 canonical baseline 的 `5bdd0b54c0ac7c1ca98edbfaf901630df7528545`。本包保存当前完整源，并单独验证本次依赖的 spawn_internal→IO 构造和 shutdown_and_wait/next_event 块与旧审全文逐字相同。没有声称两个整个 Session 文件相等，也没有为这份支持再加 canonical 信用。

clippy.toml 明确拒绝 tokio MutexGuard/RwLockGuard 跨 await。新测试的 gate std MutexGuard 在 await 前析构，真实 state guard 只跨同步 poll/drop/assert；新生产 guard 为库 DropGuard，不是这些锁类型。

## 6. 正常门计划与状态

严格在完整隔离固定源码 checkout 中，由 Root 管理执行身份、资源与完整证据，按：

1. `just test -p codex-core`
2. `just test`
3. `just fix -p codex-core`
4. `just fmt`

前一测试门失败不继续依赖门；不以本包静态接合替代测试，不过滤原菜单、不调整 features/lock/profile/sandbox，不用 cargo test 替代。FIX/FMT 后不自行重跑测试。基点 justfile、run-nextest.py、nextest配置、core manifest、workspace manifest、toolchain1.96.0、Bazel compile_data 与 just-shell 均完整保留；脚本实际 argv/metadata/default retry 合同未改。

本包 local Python 仅执行文件字节核对、diff 和证据组装；没有编译/解释候选 Rust，也没有执行测试。一次过长 artifact-write 请求在进程创建前被拒绝，随后以小型固定文本操作修正私有 staging 的多余末尾换行；原读取 source bytes 和所有最终 pins 已重新核对。不存在把该 I/O 准备记作资格通过。

## 7. 交付和审计信用

完整 before、after、patch、固定来源、规则与必要调用/fixture原件、读范围、当前适用性和完整正常门定义同包。ordinary ref 仍由 Root 统一写入。独立 peer 审查另行保存，不提前填 PASS。

正式 canonical 已由 Root 接纳至 2019/3898、remaining1879；这次修复、上游文档、测试基础设施和 fresh 研究身份均为支持材料，新增 canonical 信用为 0。
