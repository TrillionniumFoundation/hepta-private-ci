# P1：已接受 Completed 后，取消可跳过共享 Session 预算记账

## 固定范围与当前适用性

canonical turn.rs：cc1997a810846dd6c7607685f437e53210dc7576，132668 bytes，全文1–3354。
研究快照 ac529509038f974c558436384f17e9c2ec80e237；main 快照 fa4b030e0c4b46272140bdfe12559604f1ac183c。两快照的 turn.rs、session/mod.rs、tasks/mod.rs、tasks/regular.rs、session/rollout_budget.rs、rollout_budget.rs、turn_timing.rs 均已原字读取并逐件核与本包 source 相同。不是移动 main 的永久结论。

这是源码可达交错与修复设计，0运行、0复现事故声明。

## 具体数据和调用顺序

1. RegularTask::run（regular.rs76–147）实际调用 run_turn，再到 run_sampling_request、try_run_sampling_request；tasks/mod.rs2531–2614 将该 task body 放入 Tokio JoinHandle。
2. turn.rs3102–3139 接受 ResponseEvent::Completed 后，将 token_usage 保在局部值中；先等待 parser flush，再等待 RawResponseCompleted 的 send_event，之后才调用 Session::record_token_usage_info。
3. session/mod.rs2171–2215、2435–2474 明确 send_event 先 append rollout，再 deliver；4167–4193 的 append future 可 Pending。record_token_usage_info 的5093–5106自身还在扣账前等待 Session.state。
4. Session::record_rollout_budget_usage（session/rollout_budget.rs25–36）调用同 root-thread tree 的 RolloutBudget::record_usage。rollout_budget.rs45–65 用 std::Mutex 同步校验非负有限显式 units，或使用原 output/noncached-input 权重，再累加 weighted_tokens_used 并判断原阈值。
5. tasks/mod.rs3690–3719、4259–4338：真实 abort driver 先准备恢复撤销，再 cancel token，等待最多原100ms，之后 abort JoinHandle；因此不是只能合作退出。RegularTask 没有覆写默认 no-op abort hook（SessionTask trait1396–1412）。
6. first provider output 门和恢复撤销并不排除这个窗口。取已经接受过 Created 的普通 turn，authority 已 Unready；session/mod.rs4601–4641 对合法关闭 HeptaTurnRecovery 的配置立即返回，或对干净 Unready authority不再等待 rollout 写入。原100ms后可真正 drop仍在 Completed 分支的 future。

## 反例调度

配置已有共享 RolloutBudget，已接受一个正常 provider Created，再接受带合法正 usage 的 Completed。让 RawResponseCompleted 持久化 future Pending 超过既有 grace（或让后面的 Session.state 锁暂不可得）。此时外层 executor 已看到 Completed，但同步扣账尚未执行。真实 interrupt/replace abort 路径对该 task handle 执行 abort，丢弃 Completed 分支局部 usage。常规 abort 后缀只做 rollout barrier、interrupted marker、profile 与 terminal event，没有重放该局部 usage 的 record_usage 调用。

因此该已接受的 usage 可以不进入同 Session 树的共享预算。结论不依赖恶意 provider、不需要修改费用/阈值，不把网络返回未知或未准入的 stale output 也算成已消费账单。这里没有证明完整所有权跨崩溃会计，也不主张修复远端 provider 计费。

## 最小可执行源码方案（尚未改源）

在通过现有 first-output admission 后的 Completed 分支入口同步调用原 record_rollout_budget_usage，保存其真实 CodexResult；必须在 parser flush、RawResponseCompleted send、Session.state 或 extension contributor 的任何 await 之前。随后保持原 parser/event/state/contributor 顺序与原错误传播位置，异步 token-info 更新消费保存的预算结果，不二次扣账。不要直接把整个 record_token_usage_info 提到 UI 事件前而不说明 contributor 顺序变化。

可把现有 token-info/extension 部分提为内部共享方法，由普通 record_token_usage_info 和此 Completed 路径共同调用；普通入口也先同步扣账再等待 state。保留 None usage、非法 units Fatal、已超预算 SessionBudgetExceeded 及取消优先级，不添加任意 cap、费用、权限或新 retry。该方法至少两真实 caller，避免仅为测试造孤立旁路。

## 有辨别力的限定回归方案（源码待准备；UNRUN）

- 真实 sampling provider stream 给 Created/Completed，使用实际 Session 的 RawResponseCompleted 持久化或事件链阻塞点：先证明 Completed已到该分支且 future Pending，再 drop采样 owner，断言同一共享 RolloutBudget已扣且没有重复；旧源码应仍为未扣。
- 另用真实 Session.state 锁握手，对 record_token_usage_info 的 Pending future取消，区分只把调用提前但仍把扣账留在 state.await 后的不足修复。
- 非取消正常返回验证一次性记账、None usage不改账、显式非法 units原 Fatal对象/类型、budget exhaustion仍保持原金额与错误，不把这些源码定义标为实际测试通过。

正常 gates仍须绑定最终修复源和完整锁/依赖，先 just test --locked -p codex-core，再既有 full just test --locked，成功后 scoped just fix与just fmt；本包不执行。
