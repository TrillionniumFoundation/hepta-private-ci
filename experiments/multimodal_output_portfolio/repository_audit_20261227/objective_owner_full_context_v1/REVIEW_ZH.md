# Objective/Prompt：补齐 owner 与准备预算上下文

## 结论

两处关键行为现在可以由完整固定源码决定：

1. **同步 `provider.build` 不在 runner 的 request 总预算起算范围内。**
   runner 的四个 worker permit 与 owner 返回后的超时检查是实际存在的，但
   它们不能被解释为 provider、全部准备 I/O 或整个 CPU 工作的硬截止。这个
   覆盖缺口在固定基底已经存在，不是本候选新增的语义回归。[P01–P07、B01]
2. **新 run 的 `start_run` 先插入 `Admitted/revision=1`；后续时钟或 context
   错误不会自动撤销它。** Policy finalizer 保留真实 policy receipt，但没有
   coordinator 引用，也不调用取消或删除。[O01–O05]
3. runtime 的正常 monitor 会定期调用 deadline 扫描，轮末 sleep 为 50 ms。
   到期扫描将未派发的 run 转成 `Cancelled`，不会删除 retained 记录。
   不能把该异步扫描当作本次错误返回的同步回滚，或保证 50 ms 内完成。[O06–O09]

交付一个只改独立 `state.rs` 副本的最小补偿差分：同一锁内，仅对本次
`idempotent=false` 的新插入，在第二时钟/context 失败时使用真实已有的
`cancel_run` 和 `remove_closed_run`。原实时钟、deadline、snapshot/fence/
revision/phase 和 policy receipt 门保持。**差分尚未 Rust 编译、测试或执行。**

## 1. 可复核来源和完整性边界

| 层 | 固定来源 | 本次取得与核对 |
| --- | --- | --- |
| candidate | patch `3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c` | 原候选 tar 的 17 文件全 bytes/SHA/Git blob 核对 |
| base | `9f1ae4287ce04762858634d5551618aa94c6cfb4` | 无 fuzz 反向 patch，10 个既有 base 文件全部等于保存的原身份；7 个新增成员从 reverse 副本移除 |
| 原发布正文 | main `60366fd8c451991e185c54c8b2bdc4eb9c125439` 的已核本地正文 | 仅使用 root 提供的候选 archive/索引；没有声称 main 已合入候选 |
| owner 依赖 | 同一固定 base 的 6 个文件 | 每文件 bytes/SHA/Git blob 再核；内容审读范围见 READ_SCOPE.json |

本机最初的 Git show 和历史 blob 读取确实失败，原错误保留在
`LOCAL_GIT_READS.json`、`HISTORICAL_DEPENDENCY_OBJECT_READS.json`。
后续由 root 提供确切本地原件闭合，未再请求 GitHub API、网络 Git 或 H。

`SOURCE_RECONSTRUCTION.json`、`DEPENDENCY_ADMISSION.complete.json` 保存
完整来源链。所有 source excerpt 的位置与原 SHA 在两份 complete facts 文件中。
旧报告、原 35 失败、旧 fixture patch 和生产源码均未改写。

## 2. 准备预算的实际含义

调用顺序是：当前信任/record 检查 → 同步 provider → exact objective/input 与
invocation 校验 → 候选 ID 收集/比较 → runner 读取总预算并取 `started_ms` →
signed-evaluation authority/current-owner 读取 → 计算剩余墙钟 → 真实 worker
与 `tokio::time::timeout` → 返回后 currentness/time 检查 → policy authentication
→ run/context admission。[P01–P09]

provider 确实收到 `RunStartRecordV1`，其中有 durable deadline；不能说它看不到
任何 deadline 信息。但 trait/调用者没有覆盖整段 provider 的 owned preparation
window、cancel token 或强制 CPU 边界。某个具体 provider 可以自行限时，本次不
据一个 trait 的缺省行为推断所有实现都失控。

authority 读取在 timeout future 建立之前，其已耗墙钟会减少后面的等待时间；
这仍不能中断一个尚未返回的同步读取。各 owner 阶段 `within_budget` 也在函数
返回后比较 `Instant`，属于迟到结果拒绝，而非抢占终止。[P04、P07]

四个 permit 的实现值得保留：permit 移入真实 blocking closure，request 超时
后不会提前释放并允许无限堆积后台计算。但 provider 在该 semaphore 取得之前，
所以“四个 owner worker”不能被推广成“四个 provider/所有准备请求”。[P05–P06]

一个源码推导的时序例子已保存：provider 用 120 ms、runner 后续用 5 ms，request
预算 10 ms、durable deadline 足够远。在其余认证条件成立的假设下，runner 的
起算方式可接受后 5 ms，整段却是 125 ms。这不是执行结果，也不是原 35 失败中
某个测试的归因。[STATIC_CONTROL_FLOW_EXAMPLES.complete.json]

最小预算修订应在 provider 前取得同一个单调 preparation window，并让 provider、
校验、authority I/O 和 owner 消耗同一窗口；request 预算返回后只收紧，不重启
计时、不改请求字节。若 provider 前要知道额度，必须来自已准入 host policy，
不能假装尚未返回的 request budget 已知。同步函数无协作取消时，迟到拒绝与有限
并发仍不等于硬 CPU/墙钟停止。详细设计在 `BUDGET_REPAIR_DESIGN.md`，本次没有
把它伪装成已经实现的补丁。

## 3. Owner 状态与清理

### 3.1 精确失败边

候选 `state.rs` 在同一 `runs` mutex 中完成如下次序：

| 时点 | 实际操作 | 可观察状态 |
| --- | --- | --- |
| start 前 | fresh clock、durable/snapshot deadline 等检查 | 尚无本次新 run |
| start 成功 | 插入 map，返回 `idempotent=false` | 新记录 `Admitted/revision=1` |
| 下一读钟错误或到期 | `?` 或 `return Err`，尚未 attach | 本错误路径没有取消/删除；释放锁时仍保留该新记录 |
| attachment 拒绝 | 校验失败先于 context mutation | 对新记录仍为 `Admitted/revision=1` |
| attachment 成功 | 写 context/compilation、phase，revision + 1 | `ContextAttached/revision=2` |
| finish policy binding | fallible 检查/序列化 | 它没有 owner cleanup 能力 |

表中的“释放锁时”是局部控制流结论；并发 monitor 之后可能改变 phase。不能声称
任意外部观察时刻必定仍是 Admitted。若没有其他记录或并发转换，新残留记录使
active 增 1、retained 增 1，但 unresolved-after-dispatch 不增；这三个计数不能
互相替代。[O01–O05、O08]

这一新鲜读钟拒绝不应删除。旧 base 用同一个旧时间调用 start 与 attach；候选
补上的第二钟可能在 start 后跨过 deadline。正确修复是处理新状态的失败收尾，
不是退回旧时间或放宽过期 guard。[B02]

### 3.2 真实自动清理

`runtime.rs` 把 `monitor_runtime` 注册为 required `generation-monitor`。
每轮先核 fence/generation，再调用 `expire_run_deadlines`，轮末 sleep 50 ms。
未 ready 时中间还会 await app-server probe；锁等待、同步工作、调度、时钟错误和
fence 都可能影响进展。因此 50 ms 是配置的轮末等待，并非严格清理上限。[O06]

`expire_deadlines` 只对 map 中的记录作状态转换：Admitted/ContextAttached 到期
变 Cancelled，reason 为 `deadline_elapsed`，revision 增 1。Cancelled 被
active 排除，但仍在 map，仍占 retained cap。只有显式 `remove_closed_run`
才删除。shutdown drain 也会调用 deadline 扫描并按 50 ms poll、5 s drain /
2 s reconcile 的约束推进；这不提供本次 error 分支的即时 owner 回滚。[O07–O09]

### 3.3 Policy 与 durable history

`finish_canonical_admission` 在有 policy receipt 时把错误包装成
`AdmissionFailedAfterPolicy { receipt, source }`；没有 policy receipt 时只是
普通 result 映射。它既不拥有 coordinator 也不执行取消/回收。[O05]

更早的 objective publication、真实 policy commit/learning 以及费用不能被
owner-local map 的删除抹去。原源码还明确 terminal tracing 是 observation，
不是 durable audit/transport acknowledgement。本片同样不把新增诊断日志
标成持久 receipt。[O10、O11]

## 4. 最小差分与未闭合接口

`MINIMAL_NEW_RUN_CLEANUP.patch` 使用原 API；每个 cleanup 都带真实 revision。
新插入可以静态证明不会遭遇 prior/run 的并发更改，因为原 mutex 未释放且没有
await。原 idempotent run 一律不动。正常补偿返回原 primary error；异常补偿
同时报告 primary/cleanup，外层继续保留真实 policy receipt。

新文件只改这一处调用分支。原 context 检查字节在包裹后逐项保留；成功和 finalizer
尾部原字相同。补丁已实际无 fuzz 反向应用到临时副本，恢复的完整 40,391 B
`state.rs` 等于固定原候选 SHA；这只是源码差分校验，不是 Rust 语义测试。

尚未声称闭合：post-attach policy bind 失败、既有 idempotent run、通用
`prepare_and_admit`、provider 全预算、崩溃恢复与强制持久 cleanup receipt。
如产品要“所有最终准入失败都没有新 owner 状态”，还需把最后的 bind 与新 run
提交/补偿纳入同一明确事务边界；不能把本片限定修复扩大成那个结论。

## 5. 与 NDU 全局目标接口的关系

这里验证的是已认证 objective publication/context 如何进入真实 owner，以及
准备资源与失败状态是否一致；它不建立新的 NDU 数值目标或 F64/Q24 转换。
未来连接全局目标仍须复用原 exact objective/profile/context、当前 trust、
generation/fence、DENY_ALL、policy receipt 和费用记录。不能为了 budget
handoff 绕过 borrowed material 的私有构造器，也不能用重造 wire objective
替代真正 publication。

本报告没有把研究候选当作 current main，也没有将此 source-only proposal 当作
35 个历史失败已经修复。完整第三轮 JUnit/逐失败全文仍不在本次已取材料中；
原失败分类与 Actions 403 保全结论继续有效。

## 6. 本次实际验证与交付状态

实际执行仅为本地源码读取、bytes/SHA/Git blob 校验、安全 tar 解包、无 fuzz
patch 反向应用、文档与 JSON 生成。没有候选 import、Rust/cargo、CI、H、模型、
native、目标读取或 Git ref 写入。

`READ_SCOPE.json` 明列全文与局部审读范围；`REVIEW.json` 和交付 manifest 可机器核验。
早期 pending 设计与不完整 facts 文件保留为审阅历史，最终以本报告、两份
complete facts、`OWNER_REPAIR_DESIGN.md` 和新差分为准。
