# Memory 历史 lease witness：同事务相邻复用候选

## 结论与状态

可作一个单 hunk 的正常读链优化：在 load_attempt_chain 同一调用中，只有相邻的 Active → Superseded 两行属于完全相同 physical attempt、引用完全相同历史 lease witness 时，复用前一个已完成验证的 Active 状态。不是按 lease_id 建全局缓存，也不跨调用、事务、写入、冷重开或 CAS 复用。

本包提供实际最小源码差分及精确 pre/postimage，尚未应用或执行。生产变更只有 logical_turn_registry.rs 的一个位置，+17/−1 行；原历史 verifier、完整 lease chain validator、全部 registry 行检查、当前 head/CAS 和调用入口逐字不变。没有 schema/migration、权限、capacity、timeout 或测试断言变更。候选不等于原 60 秒门禁已关闭。

固定父源码来自提交 1acf68aa9fef32a5ef275920cb805ee3314452ff：

| 文件 | Git blob | 字节数 |
| --- | --- | ---: |
| logical_turn_registry.rs | f84f3beaab57d95e1e88463c30aecb6848826718 | 75361 |
| local_lease_outbox.rs | b8cc260f0b50ef8a0f119da2d6af6b992d01e570 | 208591 |
| logical_turn_capacity_tests.rs | 90b542d12a3ff552ad03005aa2a84ad81e89e940 | 16247 |
| logical_turn_registry_tests.rs | 5239e62b8a6e5d6d598787d09b9359b277c66e31 | 27289 |
| cognitive_store.rs | c37247fd02ca80a048bc735d1e92709f26b5c836 | 72763 |

所有上表字节均已从固定 Git 正常取得并核完整身份。本轮只读与该正常调用链相关的精确段，未把旧大文件整份计作新增审计覆盖。

## 1. 真实瓶颈的已有证据与边界

ROOT 提供的原同一测试阶段计时如下；本准备者未再次运行或独立接收原计时日志：

| 累计阶段 | Try 1 秒 | Try 2 秒 |
| --- | ---: | ---: |
| opened | 0.796 | 0.649 |
| seeded | 5.805 | 6.906 |
| first full inspection | 17.438 | 20.812 |
| capacity refusal | 29.516 | 34.342 |
| physical terminal | 29.549 | 34.470 |
| closed | 29.565 | 34.670 |
| cold open | 55.794 | 原 60 秒时仍未完成 |

两次均在原 60 秒 watchdog 下超时；第一次 final inspection 未完成。计时支持继续检查完整读链与冷验证，不能只归因于 fixture 插入，也没有据此证明 O(N²)。

源码上每个 registry row 的 verify_historical_lease_witness 先调用 load_lease_chain 验完整 lease history，再做一次 exact lease_sequence SELECT。合法历史中的 Superseded 行是紧邻旧 Active 行的精确转移副本，因此会在同一只读 transaction 中再次读取、验证相同 lease history 和同一 immutable witness。

本候选消除的就是这一重复。cold open 还会独立调用 verify_local_lease_outbox，逐 lease 验其他持久链；这部分仍完整保留，不能从 registry 的验证结果跨事务跳过它。

## 2. 原调用链和同一 snapshot

reserve_or_replay_logical_turn 使用 BEGIN IMMEDIATE，随后读取完整 registry，再执行原资格、证据、容量和 CAS 逻辑。inspect_logical_turn 使用显式只读事务，load_attempt_chain 后仍重新读取当前 lease head，活动 head 还须通过 verify_attempt_lease_witness。

CognitiveStore::open 仍调用 verify_store → verify_logical_turn_registry；后者使用它自己的事务逐身份调用 load_attempt_chain。之后 verify_local_lease_outbox 另起事务验证完整 lease/event/outbox/operation 链，不与本优化共享结果。

load_attempt_chain 内在遍历 rows 期间没有任何 SQL 写入、回调或事务交接。它持有同一个 &mut Transaction。原 witness verifier 和 load_lease_chain 都只读取与验证。因而本候选的复用范围限于这一明确的 SQLite 事务 snapshot，不依赖跨连接、跨时刻或进程仍然存在的推断。

## 3. 精确复用条件

候选只在下列条件全部满足时省略重复 verifier 调用：

1. attempts.last() 已存在，且其 transition 为 Active。
2. 当前行 transition 为 Superseded。
3. 两行 owner_agent_id、logical_turn_id、attempt_no、attempt_id 相同。
4. 原 same_physical_attempt 比较为真。

same_physical_attempt 逐项保留逻辑绑定、lease_id、lease_sequence、lease_head_sha256、journal_id、trajectory_id、occurrence_key、generation、authority_epoch、owner_epoch、fencing_token、expiry 的相等要求。它比 verifier 实际使用的 immutable witness 参数还严格。

不满足任何一项时继续调用原 verify_historical_lease_witness，不采用猜测的状态。没有新增可写缓存、HashMap、全局字段、公开 API 或持久记录。

## 4. 为什么返回 Active 是已证状态

对原循环作归纳即可：

- 每个被推入 attempts 的 Active 行，已经完成自己的 request/shape、序号、binding、prev digest、row digest、完整 lease chain、exact historical witness 和状态检查。
- 只有 Superseded 行能走新复用分支，所以前一个 Active 行不可能自己来自这条复用捷径；它一定真的调用过原 verifier。
- 原 Active 检查要求返回的 historical_lease_state 恰为 Active，否则已返回错误，不会入 vector。
- 当前行引用相同 owner、lease_id、lease_sequence、完整 witness 字段；在无中途写入的同一事务 snapshot，原 verifier 再次读取同一数据会得到相同已验证 Active 状态。
- 省略重复查询后，当前行仍经过原 Active 状态门（对 Superseded 不适用）、原 transition-copy/fresh-winner 检查、digest 更新和入 vector。最终 head 必须 Active 的门仍执行。

这不是把当前 lease head 当作 Active。合法 superseded attempt 的历史 Active witness 之后可以已有 Released/RolledBack terminal row；前一次 load_lease_chain 已验证该完整历史，而 exact historical row 仍为 Active。后续 current-head/CAS 检查保持原查询，不能因历史复用获得 takeover 权限。

## 5. 保留的检查和边界

以下代码没有改动：

- 每行 contiguous registry_sequence、attempt_no、request validation、binding、previous hash、own digest；
- transition/supersession shape、Active 后必须 exact Superseded copy、后继 fresh winner、末尾 Active；
- load_lease_chain 的 owner、完整行上限与 sentinel、顺序、epoch/binding、generation/fence、state transition、digest 链；
- verify_historical_lease_witness 的全部 exact-row 字段匹配；
- verify_attempt_lease_witness 的当前 exact active head 判断；
- 每次 inspect/reserve/cold open 的原 transaction 建立与重新加载；
- capacity refusal、原 16384 registry / 4096 lease reader cap、terminal reserve、原 60 秒 watchdog；
- 所有原回归及真实失败日志。

新调用、新 Active、新 physical attempt、不同历史 sequence/digest、不同 owner/epoch/expiry 都不能沿用这个局部结果。未知状态不能改成 Released 或 rollback；本候选没有 UNKNOWN 终止判断，也不授予任何外部生产权限。

同一 fixture 只读历史的物理 tuple 相同，因此此优化对正常有效数据的返回值等价。这里不研究故障注入、数据库破坏、攻击载荷或网络/进程失效重现。

## 6. 静态工作量变化，不是已测速度

合法 A 个 physical attempts 的完整 registry 有 R=2A−1 行。原这一函数的主要 SQL 数为 1 个 registry SELECT 加每行 2 个 witness 查询，即 4A−1；候选保留每个 Active 的两项查询，只省掉 A−1 个相邻 Superseded 副本，即 2A+1。

对 A=8192、R=16383：

- 原：32767 个该闭包内的 SELECT；
- 候选：16385 个；
- 每次完整 load_attempt_chain 减少 16382 个重复 SELECT。

这些是从实际源调用关系得到的静态计数，未包含外层身份、证据、head/CAS、其他持久链等原查询，也不是测得的 wall/CPU 改善。原测试若四次该完整读链都完成，对应少 65528 个重复 SELECT；历史超时运行未完成四次，不能冒充已经观察到这项节省。

内存没有新增无界表；复用现有 attempts.last()，额外状态是临时引用和布尔判定。字符串/结构相等比较有成本，最终 60 秒能否通过仍须在原环境原 gate 实测。

## 7. 回归与集成

未新增仅镜像 predicate 的测试，也未修改已能覆盖这条正常生命周期的现有测试。REGRESSION_PLAN.md 列出精确现有名字与其作用：单行 fallback、跨事务 fresh head、superseded historical witness 冷重开、以及 8192-attempt 原满容量公共操作。必须保留其全部 public inspection、容量拒绝、物理终止和 cold reopen，不能通过删最后一次 inspection 或扩大 watchdog 取得通过。

ROOT 应先对目标 production preimage 核 f84f3bea…；即使分支 head 因计时测试或其他独立工作变化，也应按这个精确文件前像合并单 hunk，不整仓覆盖。当前单 hunk +17/−1，后像 c8e16dc44654698d86565d2f06360716c7502a26。static patch 双向重放通过，完整 prefix/suffix 相等。

原模块超过 800 行，本候选只触及现有 reader 的一个验证调用点。为这 17 行另造公开/test-only cache API 或拆大模块会扩大变更面，故保留局部实现；未新增大模块或依赖。原 just fmt/fix/test/CI gate 仍由 ROOT 唯一执行。本准备者未运行 Rust、SQLite、H 或任何项目测试。
