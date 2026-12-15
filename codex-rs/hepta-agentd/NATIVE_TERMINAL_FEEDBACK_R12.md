# R12：同代延迟终态反馈与真实双动作验证

基线：`7f467abbd6d64bf4c939010d2f0863499f3fd09c`。该主线已经删除研究分支上的
`terminal_host.rs`、`terminal_host_tests.rs`、`shared_terminal_replay.rs` 和 V4 回放路径。
本改动仅扩展仍存在的 `SharedTerminalRuntimeBootstrapV1` / `NativeTerminalCapture`，
继续使用原来的同步 learning writer、Memory 来源权限及 `TrainBound`，没有恢复旧 V4。

## 修复的实际边界

旧路径在 Prepare 时固定 ledger 前驱；其他已授权调用追加事件后，该前驱会过期。
旧 Commit 还要求原运行留在运行表，因此宿主释放已结束运行的槽位后，首次用途反馈无法提交。

`SharedTerminalRuntimeHandleV1::refresh_native_terminal` 进入原有有界 actor 队列。
它接收先前由同一个 owner 验证实际终态得到的 opaque preparation 及签名反馈：

1. 校验 runtime owner、原始 Decision 的精确历史及 ledger binding。
2. 用原 predecessor、完整 Outcome 和原签名查询精确历史。已存在则只返回历史回执；
   记录已经存在但内容或 predecessor 不一致时失败，不重新解释或重写该记录。
3. 未存在时读取当前 Memory 来源，重新校验同一 live Fleet generation、原 Decision 仍 active、
   来源 owner/policy/revision/support/consumer/workspace/scope 不变以及 Observer 的两份签名。
4. 在 writer 锁内再次查历史，以覆盖 Memory I/O 期间另一已授权调用完成提交的情况。
   仍未存在才返回仅替换 predecessor 的新 preparation。
5. 调用方须先保存新 preparation 对应的精确 append intent，再调用既有 Commit。
   Commit 再次核验来源、代际、原 Decision 和签名，仍由原 writer 做 CAS 及 Generator/Observer
   独立性校验。Refresh 不写 ledger、不训练、不发布、不赋予动作权限。

Refresh 返回的新 preparation 允许使用先前冻结的终态，不再依赖已经释放的运行槽位。
旧的未 Refresh preparation 仍要求活跃运行表中的原终态。存在并发追加时新 predecessor
也可能再次过期；调用方再次进行显式 Refresh，而非在未知提交状态下自动重放动作。

## 归属与权限

Prepare 保存完整原始 `NativeTerminalDecisionV1`、实际 terminal revision、运行 generation、
fence、run authority epoch、context/envelope/output digest，以及精确来源权限绑定。
`decision_event_digest` 绑定 ledger 中原 selected action、policy digest、完整候选集、propensity
与 Generator 签名；迟到回执继续使用同一 episode 和 outcome-support digest。

当前 `ProductionDecisionV2` 没有独立的数值 `policy_generation` 字段。已有 `policy_digest` 与
Generator 签名中的 `authority_epoch` 被原样保留，二者不能混称为数值策略代次。本改动不会用
当前模型身份替换旧 Decision；增加显式策略代次需要单独设计原始签名协议及迁移。

执行期限与反馈许可期限分开：`state_control.rs` 的 start/attach/dispatch 将当前时钟交给运行
coordinator 执行 deadline 检查；原 capture 路径只绑定原 run deadline，没有把它用作反馈 TTL。
对已确认的终态追加晚到用途证据不重新打开执行。本改动不创造新的 deadline 许可或拒绝规则。

| 情况 | 行为 |
|---|---|
| 同 owner、同 generation，运行已结束且已 Prepare，随后释放槽位 | 可经 Refresh 后补交，仍需全部当前权限核验 |
| 从未 Prepare，运行已释放 | 不能从调用方重建可信终态；原 Prepare 仍拒绝 |
| 其他事件推进 ledger head | 未提交的完全相同反馈可生成新 CAS intent |
| 原 intent 已提交但回复丢失 | 只返回精确历史回执，不重复计数 |
| 原 intent 的 predecessor、Outcome 或签名不匹配已有记录 | 拒绝，不改 learning records |
| 来源撤销/修订或 Observer 签名过期 | 拒绝 fresh append；精确历史仍是可查询的旧事实 |
| 原 run deadline 已到，终态在此前已确认并 Prepare | 不重新执行；反馈仍按当前 Observer 签名期限、Replay grant、active Decision 和同代约束判断 |
| Fleet 离开原 Running generation、进程重启或换 runtime owner | 拒绝 fresh 补交；opaque handle 不能跨 owner 使用 |
| 当前 generation 中重新使用同名 run ID | 旧 preparation 仍只绑定原终态和原 Decision，不能改归新运行 |
| 未收到用途标签 | 不生成正/负标签；现有 Censored Outcome 路径继续保留未知值 |

Memory 和 ledger 不是全局事务。仍保留原有 append 前后来源检查；如果追加已 durable 后来源或
代际发生变化，返回 `AdmissionChanged` 并携带 `LedgerAcknowledged`，不隐瞒已发生的追加。
后续 Train/Publish/Load/当前使用继续经过原 owner 的独立权限检查。
精确 HistoricalAppend 证明已有 Outcome 及其原签名，不为调用方新提供的 relation 签名发放当前权限。

## 测试证据范围

新增 `native_terminal_feedback_tests.rs` 覆盖释放后直接 Commit 拒绝、同代 Refresh、另一个调用
推进 CAS、重复回执、原 predecessor 错配、source revoke/revision、改写 label 但关系签名未变、
签名过期、不同 owner，以及真实 Fleet 的 Draining → Stopped → Starting → Running 代际切换。
拒绝分支比较整个 ledger record 列表，确认没有学习污染。

增强原有 `native_original_sink_to_bound_training_publication_load_and_current_use`：

- 两个明确允许的本地只读操作实际读取临时文件：`read-first-line` 和 `read-all-lines`。
- 保留 ledger 要求的 `abstain` 第三候选，实际不执行读取并返回空输出；三动作均提供训练样本。
- 实际文件操作发生在 `RunMarkDispatched` 与 `RunObserveTerminal` 之间；output digest 来自真实字节。
- Observer 在动作结束后，根据输出是否包含目标答案评分；原来直接给 read/abstain 指定 1/0 的夹具已替换。
- 三个运行先释放，反馈逆序抵达，经 Refresh/Commit 进入同一真实 durable learning writer。
- 同一有限状态下的数据经原 `TrainBound`、签名 publication、Load、Predict，使两读取动作返回 1/0；
  测试调用方再按预测选择允许的读取操作并执行。预测权能保持 `DENY_ALL`。
- 保留原有不同 owner 不能使用模型、source revoke 使模型失效、丢失 publication reply 可找回旧事实测试。

这是本地受控、独立测试凭据的有限动作闭环，不是外部用户任务或模型服务运行证据。
没有建立跨进程待反馈队列、跨代自动训练、策略自动推广、随机化整段 episode 效果证明或通用 RSI。
动作集合和评分规则由测试预先声明，完整输出好于首行只在这个明确任务中成立。

## 复验

从 `codex-rs` 运行：

```sh
just test -p codex-hepta-agentd native_feedback
just test -p codex-hepta-agentd native_original_sink_to_bound_training_publication_load_and_current_use
just test -p codex-hepta-agentd native_capture
just fmt
```

实现和定向验证应作为一个独立阶段审查；真实双动作测试增强与该阶段共享 lifecycle helper。
不要把尚未执行的命令写成已通过结果。最终执行日志由 R12 主协调者保存。
