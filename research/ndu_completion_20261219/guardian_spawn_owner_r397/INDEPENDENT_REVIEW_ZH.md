# Guardian spawn 到登记窗口：独立窄审

状态：SOURCE_ONLY，0 Rust 编译/测试、0 AST/import、0 H、0 模型调用、0 ref 修改。未修改候选。

## 结论

**未发现这两处 owner 修复或两条新 fixture 的确定源码阻断。** 两个新增 DropGuard 都在首次 spawn await 前持有同一 child CancellationToken；trunk 在写入 `state.trunk` 后解除，ephemeral 在 active-list 登记完成且 `EphemeralReviewCleanup` 构造完成后解除。新测试分别固定“真实注册锁 Pending”及“注册和 cleanup 已安装”的状态，能区分漏取消与过早取消。

该结论不是 Rust 已编译或实际取消已通过。两条新测试都走 ephemeral 分支；trunk 是本次独立源码论证范围，没有新增对应实际 fixture 成绩。

## 1. 原件与阅读范围

完整来源包：`149298f8388ca61baacb1a30a6497affa057ccad`，1,746,559 字节，SHA-256 `a10d46882ad284c212660329c865e9ddb0bf1b5462c75411acfae62a0fa59b72`，37 成员。固定候选基线 `73759182c3c7f61199e79619321c66c254fa1c21`；包中另保留对 `ca02a655b5572c25fc1760cdded649d672a68d48` 的只读适用性回执，本 peer 没有重新查询当前 ref。

| 原件 | 字节 | SHA-256 |
| --- | ---: | --- |
| before review_session.rs | 97673 | `c28767349231e51d6acb30343a96061ffea1a49813b7221fc62ffd1453a99073` |
| after review_session.rs | 98580 | `6f121ed192b1688aa209ce8f3eb43b7e6938d7304bdd88d3dbd759da19db1bbc` |
| 新 review_session_spawn_owner_tests.rs | 4428 | `e4b8658fab03cdb48a6d3cf542e0136e2912beaa40eb6b063c29d76dc793efb1` |
| COMPLETE.patch | 7795 | `1496ce64cfdfd6bf8b57e40ceef003b0491cd983e4edaa5170bb3fa581ca50ec` |

本轮全文读完整差分、新 123 行 fixture、`codex_delegate.rs` 和锁定 tokio-util 0.7.20 的 DropGuard 实现；逐段全文读 manager/state/cleanup、两个变更 caller、spawn helper、deadline helper、原 test params、Session::spawn 到 submission-loop 的实现，以及父 session fixture 的完整构造。未把对这些指定块的阅读夸大为对 98 KB / 214 KB / 504 KB 三个支持文件全部业务逻辑的复审。完整原文件均随源包保留。

## 2. 两个真实取消窗口

原 `run_before_review_deadline_with_cancel` 仅在它自身返回 Err 时显式 cancel。若外层 future 在其 await 中被直接 drop，该 helper 的后续语句不会执行。因此它不能代替外层 DropGuard。

### Trunk

新的 guard 位于 `child_token()` 之后、调用 spawn/deadline wrapper 之前。正常返回后，代码先同步执行 `state.trunk = Some(...)`，再 disarm；两句之间没有 await。此时 manager 已持有会被 shutdown/invalidation 消费的对象。若 spawn 返回错误、deadline 分支返回或外层 future 在此前 await 被取消，guard 没有解除，会同步请求 child token 取消。原缓存 trunk 的管理、权限、计费、review outcome 和旧 eager initialize guard 不变。

### Ephemeral

同样先持 guard，然后完成真实 spawn。即使 spawn 已返回，`register_active_ephemeral` 仍会等待 manager 的 Tokio mutex；原来此时既没有 active-list 登记，也没有 cleanup owner。这正是新 guard 覆盖的窗口。

注册成功后原函数 push Arc，返回；caller 同步构造 `EphemeralReviewCleanup`，然后 disarm spawn guard。在这些同步语句间没有可被普通 async future cancellation 切入的 await。下一个 await 前，active list 和 cleanup 已共同持有关闭责任。退出正常 review 时原 `take_active_ephemeral`、cleanup disarm 和 background shutdown 路径未改。

tokio-util 原件中的 `DropGuard::disarm` 先从 Option 取走 token，再返回该 token；guard 的 Drop 只在 Option 仍含 token 时 cancel。因此 `drop(spawn_cancel_guard.disarm())` 不会再次请求取消。该写法也与原 initialize 路径一致。

## 3. 两个 fixture 的辨别力

测试直接持有 `manager.run_ephemeral_review(...)` 的真实 pinned future，使用真实 test params、`spawn_guardian_review_session`、`run_codex_thread_interactive` 和 `Session::spawn`。Gate 在 review turn 提交之前，未用 synthetic reviewer 替代。

per-manager gate 使用 `std::sync::Mutex<Option<Gate>>`，锁只用于同步取出一次 gate；在 await oneshot 之前已经释放。没有全局跨测试 gate，也没有 std mutex 跨 await。

**BeforeRegister：** gate 交回真实 reviewer Arc 后，测试获取真实 `manager.state` 锁，发送 resume，并直接 poll 原 future。从已解除 gate 到注册锁之间没有其他 await，所以这个 Pending 对应真实注册受阻。随后仍在锁持有期间同步 drop future，要求 child token 已取消且父 token 未取消。旧未持 guard 的代码会留下外部 Arc 保持的 reviewer token 未取消，这个断言能辨别旧问题。这里没有用一次 yield 推定调度状态。

**AfterRegister：** gate 位于 active-list push、cleanup 构造、spawn guard disarm 之后。测试持 manager 锁验证唯一 Arc，drop future 后立即要求 child token 尚未同步取消。这能区分忘记 disarm 的实现；现有 cleanup 需要先取得同一锁，因此在 current-thread runtime 且此处没有 await 时，不能抢先执行其异步 shutdown。释放锁之后，再等待真实 termination，并核 token 已取消、父 token仍未取消、active list 清空。

测试中的 `resume_tx` 仅在 BeforeRegister 分支消耗，后面不再使用；跨分支所有权未见冲突。`Future::poll` trait 已导入，`Waker::noop()` 的引用用于直接 Context 构造；固定 Rust 1.96 工具链支持该接口。新增 `Mutex<Option<Gate>>` 可由原 manager derive(Default) 得到 None，不要求 Gate 自身 Default。共享 helper 改为 `pub(super)` 允许兄弟测试模块通过父模块访问，未扩展生产 API。

## 4. SessionLoopTermination 的实际来源与限定

父 fixture 只是构造测试 parent Session；随后 delegate 确实调用真实 `Session::spawn`。该函数为真实 `submission_loop` 创建 Tokio JoinHandle，再通过 `session_loop_termination_from_handle` 生成 shared future。delegate 返回的 caller IO 克隆此 future，并非使用 `completed_session_loop_termination()` 的 ready stub。新测试最终等待的就是这个实际 child-loop handle。

但该既有 helper 明确忽略 `handle.await` 的 Result，因此 termination ready 只证明 handle 已终态，不单独证明正常无 panic 退出。新 fixture 同时验证取消 token 和 active list，仍有真实辨别力；不能把这个 scope 扩写为“child 全部内部组件均无错误、完成全部资源 join”。

DropGuard 发出的是合作取消请求，不是同步 join、硬实时终止或跨 runtime-shutdown 的完成保证。delegate 内部初始化每个 await 的完整清理、其他 detached task 与所有网络/tool owner 不在本修复的证明范围。原 `EphemeralReviewCleanup::drop` 中的异步 spawn/锁/shutdown 行为未改，仍依赖可用 Tokio runtime。

## 5. 保留的运行门

原截止时刻和 timeout 值未变；测试使用原 test params 的 30 秒 deadline，未另加宽松等待。未调整 sandbox、permissions、预算或 reviewer 选择语义。两条新回归及原相关 suite 的编译与正常运行仍须由 root 的既定 Rust 门执行；本 peer 没有赋予实际 PASS 或新增审计信用。

完整源码包、本文、精确 source-pin/差分检查和指定阅读块索引随交付保存。候选原字保持不变。
