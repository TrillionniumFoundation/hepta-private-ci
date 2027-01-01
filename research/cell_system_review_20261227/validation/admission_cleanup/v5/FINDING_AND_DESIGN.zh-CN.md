# 新建 run 的 context 准入失败：发现与 v5 候选

本次发现是一个具体的准入一致性缺口：`start_run` 成功后，第二次时钟、预算或 context 检查及 `attach_context` 可以返回错误，而已经插入的 `Admitted` 记录仍留在原 coordinator。已完成独立 v5 候选实现和静态补丁核验；**尚未运行 Rust 编译、测试、Clippy、fmt 或 mutation**。

本文 `[B*]`、`[V*]`、`[T*]` 引用对应同目录 `SOURCE_EVIDENCE_V5.json` 中的精确源码路径、SHA256 和符号行号。B 为冻结 v4-lock 基线，V/T 为冻结 v5 源码。

## 原实现的具体状态与实际影响

`AgentRunCoordinator::start_run` 立即插入 revision 1、phase `Admitted` 的记录；同一个完整 snapshot 已存在时，它会直接返回该记录的幂等回执，既有记录可能处于任意生命周期阶段。[B1]

canonical state 路径在 `start_run` 后再次读墙钟、检查 Prepared 预算及 context deadline，然后执行 `attach_context`。这些步骤原先直接退出，没有关闭刚创建的记录。外层 `finish_canonical_admission` 保存完整已提交策略回执，但仅转换结果和校验成功绑定，不修改 coordinator。[B2][B6] 公开 `prepare_and_admit` 路径也有同样的 start 后失败窗口。[B7]

`Admitted` 本身不能直接 `mark_dispatched`：现有实现要求 `ContextAttached`，并检查墙钟 deadline。墙钟已过期时，attach 和首次 dispatch 被拒绝。因此不能把此缺口描述成已经产生了外部执行或新增授权。[B3][B5] 实际一致性问题是失败后的新记录在清理前占用 active capacity；若失败尚未满足 coordinator 墙钟过期条件，未关闭记录仍保有后续合法 attach 的生命周期入口。coordinator 记录只含墙钟 deadline，不能代替 Prepared 的单调时钟预算。[B1][B2][B3]

运行 monitor 调用 `expire_deadlines`，配置轮询间隔为 50 毫秒，真实间隔仍受工作耗时和调度影响。它处理墙钟过期，不处理该准入尝试的错误，也不会在该错误返回点自动完成清理。[B4] 原 `RunStatus` 读取本身不执行过期转移。[B5]

## 使用原机制的最小修复

v5 在原 coordinator 下增加一个小型私有模块，提供两处实际生产调用共用的 `complete_context_admission`。没有增加 WAL、运行所有者、执行器或授权路径。[V1][V2][V3]

成功结果直接返回原 receipt。失败时保留原错误；仅在 start 回执为非幂等、revision 1、phase `Admitted`，且原 coordinator 读回的**完整回执**仍与本次 start 相同时，调用原 `cancel_run`。`run()` 读回的 `idempotent` 为 false，与新插入回执一致；幂等 start 回执在此前已经分支返回，不混淆两者。[B1][V1]

清理使用 start 成功时已经取得的 owner 墙钟值。派发前取消不依赖新的时钟读取，后续读钟失败不会阻止关闭本次新记录。原 `cancel_run` 将记录转为 `Cancelled`，保留 tombstone，释放 active capacity；不调用 `remove_closed_run`，不制造物理执行的终态观察。[B3][V1] 现有 coordinator 的 start、attach、cancel、expire 等正文逐字节不变，静态对比已验证。[V1]

两处调用在 start 成功后把相关 fallible 操作纳入结果块，并在同一个独占 runs guard／coordinator borrow 下清理。正常清理后返回原错误，不把失败转成成功，也不修改既有幂等 run。[V2][V3]

清理自身如果失败，两层原因都保留。state 返回包含原错误和 cleanup 原因的 Protocol 错误，仍由原 `finish_canonical_admission` 包含完整策略回执。公开 runner 新增 `AdmissionCleanupFailed { source, cleanup }`，source 是原错误的 typed Box，并作为标准 Error source 可追溯。[V2][V3][V4] 这是新增公开 Rust 枚举分支；仓库可见调用方未发现需要扩充的穷尽匹配，外部穷尽匹配该枚举的使用者仍需适配。

## 回归源码与证据等级

新增八个测试，精确名称见 `SOURCE_IDENTITY_V5.json`。下表描述测试设计，不是执行结果。[T1][T2]

| 回归范围 | 使用的真实实现 | 证据边界 |
| --- | --- | --- |
| 注入 TimedOut / Clock | 真实 start、cleanup、cancel、状态读取及 attach / dispatch 拒绝 | 错误为明确故障注入，只验证传播和清理，不计作真实计时或操作系统时钟故障 |
| MixedSnapshot attach 失败 | 真实 `attach_context` 对不一致 body digest 的拒绝 | 错误由原校验计算产生 |
| start 后真实墙钟到期 | SystemTime、真实 start、deadline 检查、原 cancel | 50 毫秒 deadline、2 秒单调观察上限；要求 start 时仍有效 |
| start 后原预算真实到期 | 原 `AgentdInvocationBudgetV1`、真实单调计时、真实 coordinator | fixture 的 coordinator 墙钟期限刻意更晚，用于独立检验预算边界；不是 Prepared 生产请求 |
| 八种既有 phase 的失败幂等尝试 | 全部通过原实际生命周期转换构造 | 检查完整 receipt、revision、active count 不变；主错误为传播注入 |
| cleanup 时记录已改变 | 真实 attach 成功后触发完整回执不一致 | 原错误与 Conflict 均保留，不覆盖已改变记录 |
| cleanup 时记录已不存在 | 原 cancel 和 remove 执行后触发查无记录 | 原错误与 RunNotFound 均保留，不重建记录 |
| 成功新建和成功幂等 attach | 真实 start/attach 和原回执 | 完整回执、revision、幂等语义不变 |

“tombstone 不能复活”的检查另传入较早墙钟值，验证拒绝来自已取消状态，不是恰好依赖墙钟过期。此辅助检查使用 coordinator 的显式时间参数，不调系统时钟。[T1]

## 仍未声称闭合的边界

- v5 覆盖 start 成功至 attach 返回前的已捕获 Result 错误。成功 attach 后外层绑定验证的拒绝是另一个边界，不在本次清理范围，也未据 fixture 断言它在当前生产入口可达。[V2][B6]
- cleanup 在完整回执不匹配等异常情况下明确失败并保留两层原因，不声称任意错误下都已回滚。当前新建正常路径在同一独占 borrow 下使用原 start receipt，attachment 失败前的检查不修改该记录；这些前提构成清理的适用范围。[B3][V1]
- 既有幂等 run 有自己的生命周期，本次失败不能取消它；八种 phase 均有保持原记录的回归源码。[V1][T1]
- tombstone 继续受原 retained-run 上限和显式 release 管理。本次仅释放 active capacity，不自动删除历史状态。[B1][B3][V1]
- 这不是硬实时、物理动作回滚、普通 provider 接通或 ordinary learning 闭合的证据。所有新增 Rust 回归尚未运行。[V1][T1][T2]

## 静态冻结和联合补丁核验

本地合成提交 `2299b6cbecfb5a3b78511c01e60124926b85c6db` 以前置 v4-lock `8427ba88565eae2e3f49c8627897ee9d9caa8e9f` 为基线。增量为 7 文件、443 行增加、35 行删除。该 commit 标识本地选定源码副本，不是远端生产主线。

实际 Git 静态检查全部 exit 0：diff whitespace、独立 index 正反 apply、v5/readiness 两种顺序的组合。与 readiness `876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2` 组合后，两种顺序均为 tree `8fb414083eaec89a5d4c5892c141ae06f709a20a`，且可逐补丁反向还原 v4-lock 原 tree。v4-lock 原九文件重新核对未变。完整命令和结果见 `STATIC_CHECKS_V5.json`。

下一步须先完成精确 3bb 的原标准门，再顺序验证 v4、readiness、v5。保留完整日志、JUnit、实际测试枚举和源码身份，确认八项新增回归确实运行；这里的 apply／哈希成功不能替代编译和测试结果。
