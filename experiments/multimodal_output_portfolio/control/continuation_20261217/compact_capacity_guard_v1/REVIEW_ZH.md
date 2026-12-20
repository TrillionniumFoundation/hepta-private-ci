# Compact 双写入点的前瞻性容量保护

## 结果与边界

本候选基于固定9b849ab60cb26677831b3fcac409317093e9585e，落实compact_capacity_compatibility_v1中的“不再增加新欠账”部分。它在普通mutate和原子rehydration两个真实SQL入口共同检查实际新增行及所有未完成operation的预留。原4096 reader上限、数据格式、schema、0017、公共API、权限/CAS/lease/expiry及UNKNOWN语义保持原合同。

它不解决旧reader-valid journal已经缺乏全部完成空间的问题。满额且仍未完成的旧操作继续如实显示原状态；本候选不会删除历史、扩cap或把未知记录伪造为终态。完整legacy completion suffix仍是独立开放工作。

仅做静态编辑和文本metadata核对，未执行Rust、SQLite、AST、项目、H或科学。最终just fmt及原crate测试待ROOT。

## 改动

新增内部模块compact_capacity.rs（79行），由两个实际writer共用CompactAppendBudget。该类型只在crate内可见，捕获已由原loader完整验证的journal；没有新的外部API或test-only生产helper。

三个既有文件只作小型接线：lib注册私有模块；local_compact_executor在原mutation前捕获、之后且SQL insert前验证；local_atomic_witness在原record_rehydration前捕获、之后且SQL insert前验证。MAX_JOURNAL_EVENTS只从私有改为crate可见供共享helper引用，值仍4_096。原检查的相对顺序与事务边界保留。

为避免把正常容量不足当作数据库损坏，容量拒绝采用既有LocalCompactExecutorError::Invalid并给出明确capacity信息；未增加公共错误枚举。完整验证后不应发生的Intent缺少状态仍归Corrupt，checked_add溢出明确拒绝。

整个patch五条路径，共+543/-1行；新测试独立文件456行，三个测试函数。原超过800行的executor仅增加3行净接线，不在大模块中另造状态机。

## 状态预算与证明

令N为当前事件数，按每个唯一Intent对应的真实最新状态，取Pending=3、Indeterminate=2、Committed但未Rehydrated=1、Rejected或已Rehydrated=0。完整loader保证Intent唯一；helper以每个Intent索引实际state/rehydration，不另造一份状态缓存。

令P=N+sum R。capture保留ceiling=max(4096,P_before)，原mutation成功后要求：
N_after<=4096，且P_after<=ceiling。

从无欠账状态P_before<=4096出发，这正好保持P_after<=4096。普通完成路径不增加P，因而有预留空间。新Intent使P增加4；重复未知观察使P增加1，所以必须消耗真正未预留的余量。

对旧P_before>4096，仅允许不增加P的原合法完成，而且仍要求实际行数<=4096。没有新增事件的精确Replay自然通过。这里的ceiling不增加物理行数cap；它只允许原欠账在不恶化的前提下继续有限进展。到达实际cap后，若还有未完成记录，继续拒绝新行，旧状态保留。

原状态转换先运行，因此该budget不能使原本非法的commit、reconcile、fence或checkpoint变为合法；它只在原准入成功后增加必要容量条件。两处SQL writer都在同一既有事务内执行完整读取、检查与写入，没有第二事务或读缓存绕过。

## 三个普通功能回归

第一项从4088条已完成历史开始，真实公共API接受两项Pending，拒绝会占用它们预留的新Intent；首次未知可写，额外未知被拒绝；两项依次完成，普通rehydrate和原子witness分别使用其预留，最后一行恰为4096。满额时原Intent与原子witness仍精确Replay，正常关闭重开后完整snapshot一致。

第二项保留4096条旧合法历史，其中两项Committed尚无rehydration witness。普通和原子writer均应拒绝第4097条，而不改旧state/history；原Committed的精确Replay保持可用。这个测试明确展示容量保护不会假称旧欠账已消失。

第三项从4094条旧合法历史、两个Pending出发。新Intent与增加债务的额外StillIndeterminate拒绝；首次未知和调用者明确给定的原合法Rejected转移允许。另一项仍Pending，最终全量重开必须保留它，而不是自动替它终止。

夹具使用原CompactPersistenceJournal与原insert_event codec在一个临时库内构造原上限内的reader-valid历史，并通过完整原reader先验。没有越界库、网络、外部effect、全局环境变量、故障注入或原实现利用复现。历史构造不声称逐次调用了成千上万个公共事务。

## 整合与回退

前像/后像见SOURCE_IDENTITIES.json。若目标分支同路径已有其它修复，ROOT应合并精确hunk并记录组合后像，不能用本固定前像的整文件替换覆盖它们。先前lease/registry包、Batch15修复及F16-01迁移都不在此patch内。

不改磁盘格式，故现有正常数据可沿原loader读取；新成功写入仍受旧reader限制。回退代码不要求改写数据，但会恢复原容量缺口。后续suffix协议一旦启用则有不同升级/回退边界，本包不代替其审查。

从codex-rs使用原门：just fmt；just test -p codex-hepta-memory。需保存真实formatter/test结果与格式化后source身份。当前metadata正反差分相等不能代替Rust类型、SQLx、运行或CI成功。
