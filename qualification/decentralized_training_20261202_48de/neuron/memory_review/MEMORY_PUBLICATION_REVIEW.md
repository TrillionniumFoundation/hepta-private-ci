# Memory publication：独立只读复核

本次固定源码为 `48ba858c06f575646b3b3cf7badc188b5285d8d3`，相对基线 `54aaf85096caa656cb6db274cbc07bcc8e2051f4`。审阅 13 个变化文件，并追踪既有 `FinalUseAuthority` 的实际生命周期；没有修改 Memory／Agentd 文件，没有运行新增原生测试。十个关键文件的 Git blob 与 SHA-256 保存在同目录 JSON，原生构建与执行结果由根任务另行持有。

## 确认的具体行为

- `CognitiveStore::open_recovery` 的外层 `Arc<CognitiveStoreOpenGuard>` 被候选 async block 借用；成功时只 clone 给返回 store。`result.await` 返回错误后，`reconcile_failed_recovery_candidate` 仍在外层 guard 的作用域内，未提前释放唯一独占文件锁。
- `FinalUseAuthority::enter_verified_effect` 在同一个 state mutex 内校验 token、建立 active counter，再释放 mutex。callback 内调用 `verifier.verify`／`revocation_head` 不会因重复取该 mutex 而死锁；同 owner 的 `update_revocations` 看到 active counter 后返回 `DispatchInProgress`。
- effect callback 包含最终 verifier、lease 校验、实际 pointer rename 和目录 fsync。正常返回、callback 返回错误或 unwind 都释放 active guard；claim nonce 没有退款路径。
- temporary pointer 在进入 effect 前完成写入与 fsync；`create_new`／`O_NOFOLLOW` 保留。拒绝授权会清理未发布临时 pointer，随后在独占 store guard 下核对实际活动指针，再决定是否删除候选。
- 新测试的 gate 位于真实 rename 之前和真实 reconciliation 之前；rename 后故障进入真实错误处理路径。竞争者通过单独打开文件、实际 `try_lock` 检查排斥，覆盖了早释放 guard 的回归。

本次未发现这些新增变化中的可复现实现缺陷。该判断仅是上述固定版本的独立源码复核，不替代根任务的编译与实际测试收据。

## 必须保留的范围

`AgentdProductionWriterHost::open` 和 `open_with_recovery` 仍走明确标注的 verifier-only 兼容入口。新 `open_with_recovery_guarded` 在 Host 内调用 Memory 的 guarded 方法；这个固定树中 Host guarded 入口的外部调用者只观察到 integration tests，不能表述成默认启动路径已经升级。

effect fence 只约束经同一个 `FinalUseAuthority` owner 提交的撤销。任意独立 verifier 的可变状态并没有被这个 active counter 锁住。时钟也不会冻结：授权可以在已进入同步 effect 后到期，不能事后取消已经进入的 rename。

六个 Memory 测试分别覆盖 verifier-only 的反例、guarded rename fence、撤销／错绑定拒绝、nonce 不复用、rename 后 fsync 故障保留候选和 claim、错误 reconciliation 保留独占 owner。它们没有穷尽 async cancellation、进程崩溃、外部文件系统篡改或硬件持久化窗口；这里没有扩大这些测试的证明范围。
