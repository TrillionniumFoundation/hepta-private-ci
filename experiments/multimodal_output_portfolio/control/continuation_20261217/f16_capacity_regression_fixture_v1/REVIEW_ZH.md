# F16 容量门禁两项测试夹具修订（静态候选 v1）

## 结论与身份

本候选只改两个测试文件，精确父版本为 `22ec11cfaaa94a6660bd846a63fa7315ef244764`。生产写入容量、reader 上限、事务/CAS、资格/owner/lease 判断、旧 UNKNOWN 语义和 nextest 超时均未改。共新增 297 行、删除 88 行；旧大测试文件只在既有末尾 reader 测试内改一个夹具块，新容量测试文件为 421 行。

ROOT 报告原 memory 作业 `1a294a701c8-d253-508` 正常终态 exit 100：308 项中 306 pass、1 fail、1 timeout，另 8 skip；nextest 原配置对失败各自动重试一次。此候选保留该事实，未执行、未重启或重写其日志。第一项失败来自新正常写入容量与旧越界夹具构造方法冲突；第二项存在可消除的大量夹具 SQL 往返，但尚不能用静态审查确认全部超时根因，更不能保证 60 秒门禁已通过。

## 旧 reader 测试保持三条边界

`lease_history_read_accepts_limit_and_rejects_overflow` 仍用真实 `append_lease` 构造前 4096 行，并调用真实公开 reader 确认 Released head。第 4095 行 Active 仍有第 4096 行终止槽，故这段原夹具符合新约束，逐字保留。

第 4097、4098 行是专门提供给 reader 的旧格式超长历史；此前用新受限 writer 去发布它们，正常返回 CapacityExceeded 后被 expect 误当成测试失败。现在只用原 v1 domain、长度 framing、字段顺序及 predecessor 关系直接绑定 INSERT 这两行测试数据。沿用同文件现成 `frame_test_part`，没有暴露或放宽生产 helper。三项 nullable binding 列保持 NULL；状态依次 Active、Released，generation 同为 2049，fence 与上一行关系正确。

每次提交后，原公开 reader 仍必须返回相同 Corrupt 文本；最后原共享 mutation/reopen loader 仍必须拒绝超长链。没有删掉失败测试，没有把越界 writer 返回值伪装成 reader 验证。两条测试数据仅在该普通临时数据库夹具内出现；本子代理未执行数据库、项目或故障复现。

## Registry 大夹具如何减小成本

原夹具的 N=8192 个不同 physical attempts 产生 2N−1=16383 条 logical rows，以及同数量 physical lease rows。最后一条 logical row 是 Active，旧 physical attempts 均有显式 RolledBack 终止行。新夹具保持这个结构、全部身份、binding、generation、expiry=1、历史 lease witness 和两条 registry 转移规则。

先在线性内存遍历中构造同类型 `LocalLease` 与 `LogicalTurnAttempt`：

- logical digest 直接调用原 `attempt_digest`，同一 predecessor 和 genesis。
- bound lease digest 使用原 `digest_parts` framing、准确的 v2 domain 和十个字段，已对照原 `lease_digest`、`frame_part`、binding 构造器。
- Superseded 指向旧 Active lease 的精确历史 witness；显式 terminal 行随后接在该 lease 上；下一 Active 使用新 lease，logical predecessor 接 Superseded。
- timestamp 固定为构造开始时一次正常时钟观测。两种 digest 均不纳入 recorded timestamp，原 schema/reader 只要求其正常整数域，不要求这些夹具行有不同秒值。

再用一个原 `BEGIN IMMEDIATE` 事务、原 `ensure_identity` 和 32 行一批的绑定 INSERT 写入。SQL 字符串仅格式化固定括号和占位符，所有字段值用 bind；每条最多 32×22=704 参数。每一行的 12/22 个列和绑定顺序已逐项对照原 append 实现。没有删索引/trigger、禁用 FK、改变 schema 或减少历史规模。

## 复杂度判断的准确边界

已读 0005/0007/0010 三份 migration：local lease 的主键与 owner/lease/sequence 索引覆盖旧夹具查询键。每个历史 lease_id 不同，完整 lease chain 只有一至两行；本夹具也没有反复重读不断增长的 logical prefix。因此仅凭旧 `ensure_requested_lease` 与 `append_attempt` 不能认定 O(N²)。

可静态计数的是 SQL 调用数。每个新 lease 使用 load+append 两次；每个 Active registry row 使用两次 witness SELECT 加一次 INSERT；每个非首 attempt 另有 Superseded 三次、旧 lease load 一次、terminal append 一次。原为 10N−5 加 identity 的两次，即 81917 次（不含 BEGIN/COMMIT）。新为两表各 ceil(16383/32)=512 批，加 identity 两次，即 1026 次。这个数是源码计数，不是计时结果。索引维护、原完整验证与真实公共操作的成本都仍存在。

特别保留 `load_attempt_chain` 对每行历史 witness 的校验。它仍调用完整 lease loader 和 exact-row 查询，后续 inspect/reserve/reopen 都可能消耗时间。因此本候选只消除夹具往返；若原时限仍触发，ROOT 应依据新正常终态再判断剩余实际热点，不能由本报告宣布关闭。

## 目标验证完全保留

从 `#[tokio::test]` 起的 registry 测试正文 3673 字节逐字不变（Git `d68e37069b99d27df10e5ccb52c1d0c4e1d1de15`，SHA256 `267de8f48c9383422d8441c63c48ae61e6c1399ba933fb2bfc3b6a12870c92d7`）：

1. 真实公开 inspection 验证完整历史、ExpiredZeroEvidence、准确 head sequence 和空 evidence。
2. 原公开 reserve_or_replay_logical_turn 用全新、未过期身份申请 takeover，必须返回原 16384 上限的 CapacityExceeded。
3. 三表 counts、fresh lease 不存在、old lease 精确 head 均保持。
4. 原 exact host-bound reopen 与显式 expire_lease 必须仍可终止物理 lease。
5. 关闭 store 后正常 CognitiveStore::open，再完整 inspection 比较原 observation（仅更新 terminal head/disposition 与观测时间）。

`local_lease_capacity_tests.rs` 和全部生产文件均为继承字节，没有放宽断言或插入 fixture 专用生产入口。

## 验证状态与下一门禁

本子代理只做静态全文/相关上下文阅读、文本编辑、文件身份检查、diff 正反回放和 normal Git immutable create/full-fetch。没有执行 Rust、AST、import、SQL/SQLite、H 或科学，没有移动 refs。

ROOT 应在精确父版本/前像上应用两路径差分，按原 repository formatter 与原 memory scoped test/nextest 配置验证。自动重试、超时与 reader/writer 上限均沿用原 gate；本候选不提供替换命令或资源放宽。原真实失败日志继续独立保存。编译、格式、运行时限、全部功能回归仍是待验收项。
