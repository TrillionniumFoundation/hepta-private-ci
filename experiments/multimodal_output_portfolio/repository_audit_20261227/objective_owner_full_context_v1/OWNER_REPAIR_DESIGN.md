# 新 run 的 context 准入失败：限定补偿提案

## 状态与范围

这是从固定候选 `3bbfb27ed261…` 生成的独立 source-only 提案。原候选、
生产源码、固定基底和所有 Git refs 均未修改。只做源码字节比对与 patch
逆向回读；**没有 Rust 编译、测试或候选执行**。

完整差分在 `MINIMAL_NEW_RUN_CLEANUP.patch`，新文件在
`proposed_minimal/codex-rs/hepta-agentd/src/state.rs`。它只修 canonical
`start_run` 成功之后，第二次时钟或 `attach_context` 返回错误的分支。
现有 API 的依据见 `OWNER_CONTEXT_FACTS.json` 的 O01–O09。

## 为什么可以只补调用者

固定 `lane_b_runtime.rs` 已有真正的 `cancel_run` 与 `remove_closed_run`。
它们都核 run ID、expected revision 和 phase；不需要增加一个假定存在的
rollback API，也不需要暴露 coordinator 的私有 map。

`start_run` 对同 snapshot 的既有记录返回 `idempotent=true`，只有实际新插入
返回 `idempotent=false`。新记录起始为 `Admitted/revision=1`。调用者的同一
`runs` mutex 一直持有，期间没有 await，也没有向别的 owner 暴露新 receipt。

对该新记录，`attach_context` 的所有身份、revision、deadline 和 phase 拒绝
均在修改前。它唯一的修改后 Result 错误是 revision 的 checked_add 溢出；
新记录的 `1 + 1` 不会溢出。这给本提案一个足够窄、可以逐字核对的前提：
**当新记录的 context 操作返回 Err 时，它仍是该调用刚插入的 revision 1。**
这不覆盖 panic、进程崩溃、内存耗尽或未来对 coordinator 实现的变更。

## 差分行为

1. 保留原第二次真实时钟、deadline 拒绝、完整 attachment 构造及全部身份门。
   只将这段代码的返回捕获为 `context_result`。
2. `Ok` 继续原成功路径。`Err` 且 `admitted.idempotent=true` 时，原 prior
   run 完全不碰，仍返回原错误。
3. `Err` 且 `admitted.idempotent=false` 时，在同一 mutex 下调用原
   `cancel_run(cleanup_now_ms, id, admitted.revision, reason)`。
   正常时钟返回后使用这次实际读数；时钟本身报错时，只用先前已真实读取的
   `now_ms` 进行取消。该旧读数从不用于重新准入或放行 dispatch。
4. 取消成功后，用真实返回的 `cancelled.revision` 调用原
   `remove_closed_run`。正常 live 取消和到期取消都形成真实 `Cancelled`
   receipt，随后删除的是本次锁内尚未暴露的新插入。
5. 正常补偿成功仍返回原 `AgentdError`，保留其 Invalid/Protocol 等分类。
   若取消或删除意外失败，返回包含 primary error、cleanup error 和当时已有
   start/cancel receipt 的 Protocol 诊断。不得静默吞掉 cleanup 错误。
6. 外层 `finish_canonical_admission` 及其真实 policy receipt 封装完全原字。
   不回退 objective publication、policy commit、费用、WAL 或已经发生的工作。

## 这个版本的可观察性限制

补偿成功时，真实 start/cancel/remove receipt 通过 `tracing::warn!` 提供诊断，
但日志是否订阅、落盘或被运输不由本片保证。源码明确写出：**这不是新的 durable
cleanup-receipt 合同**。原 primary error 和原 policy receipt 返回仍保持。

若产品需要把成功补偿的三个 receipt 纳入强制的 typed 返回和持久审计，应另审
`AgentdError`/控制协议的正式扩展，不应把本片的日志假称完整持久证据。这是明确
的后续接口要求，不是可以在未读 error ABI 时凭空增加的已有 API。

取消后不删除的替代方案虽然也可用现有 API，但会保留 `Cancelled` tombstone，
继续占用 1,024 retained 槽，并改变同 ID retry 的语义。本片选择“仅新插入的
补偿后回收”；最终是否采用该语义仍需 root 主审和真正的 Rust 验证。

## 没有被这一个差分修复的路径

| 路径 | 本提案行为 | 需要的下一步 |
| --- | --- | --- |
| start 之前的错误 | 原样，无新 run | 保持现有门 |
| 第二时钟/context 错误，且本次新插入 | 同锁取消并回收，再返回错误 | 编译及状态验收 |
| 同 ID exact prior run 的错误 | 不取消、不删除 prior state | 单独审幂等语义 |
| context 已成功，之后 policy binding/序列化失败 | 本片未改，可能留下 ContextAttached | 若要求最终准入事务化，另把 final bind 纳入同一 commit/补偿设计 |
| 通用 `prepare_and_admit` 两步路径 | 未改 | 若需统一语义，另版接入 |
| provider 或 authority 准备预算 | 未改 | 按 BUDGET_REPAIR_DESIGN 的单窗口设计 |
| 进程崩溃、panic 或分配失败 | 不提供恢复保证 | 不能宣称全进程事务性 |

`finish_canonical_admission` 的后置 bind 是源码中实际存在的 fallible 边；
本审没有证明有效 production 输入必然触发该错误，也没有把它计入原 35 个测试失败。

## 将来的必要验收（本次未执行）

这些是功能状态验收，不是把本差分逐行再抄成测试：

1. 新 run 在 start/attach 间跨 deadline：最新时钟仍拒绝；调用结束后该 ID
   不存在，active/retained 均无净增；实际 policy receipt 不丢失。
2. 第二次时钟返回 Err：不再读取假时钟，不 attach，不派发；只取消并回收新记录。
3. attachment 身份不匹配：原 MixedSnapshot 错误保留，旧身份门未减弱。
4. prior exact run，包括 ContextAttached/Dispatched：本次失败不取消或删除它。
5. 活动或 retained 容量边界：start 失败不尝试 cleanup，避免误删其他 ID。
6. 通过受控失败注入令 cleanup 拒绝：primary 与 cleanup 诊断都有，绝不输出成功。
7. 同一真实 policy commit 后失败：最终 AdmissionFailedAfterPolicy 保留其原 receipt。
8. 正常成功和 late final bind 失败分别验证；后者不得被误报为本片已事务化。

在这些真实验收前，该差分只能标记为“源码提案”，不能回填 C8 的 35 失败或称 main CI 通过。
