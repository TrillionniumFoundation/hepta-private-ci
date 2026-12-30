# 固定 85f 语义审计 checkpoint 051

本包新增全文审阅并计入 canonical 增量 3 件第一方 Rust 源：AuthBus host、恢复和 settlement；恢复测试也已全文读取，独立列为支持证据。固定 main 为 85f378d4738b655294ff3b31647a2817ba87232c，tree eee74624a5298d89daeb1000a3ded54535275ee8。父包 050 的全部逐路径账原样继承。新增累计 452，精确不重复继承 385，合计 837 / 29670；hepta/src 已读 589 / 917，剩余 328。路径库存不是全仓语义通过。

## 实际消费链与具体风险

host 的每个 mutation 先提交 SQLite，再调用 sync_checkpoint。reconcile / advance 各自的事务是串行的，但外部文件发布夹在两个独立事务之间。公开 &self API 没有覆盖整个 mutation→发布→advance 的所有者串行机制。另一个 mutation 可在第一个已取得 successor 后提交，使已发布外部 digest 落后于数据库 frontier；后续恢复将持续拒绝。这是源码交错反例，不是运行中事故。现有 Bao 消费入口接受共享 &AuthBusAuthorityHost，并未增加该串行保障。Agentd 的签名文本 Evidence 队列是另一所有者，不能借其单 tick 证明这里安全。

host::finish 在 body 和 checkpoint 同时失败时只返回后者；应在保持 fail-closed 的同时保留双错。外部 checkpoint 的 rename 成功/目录 sync 失败后，reopen 及 current==next 分支没有重新建立同 witness 的持久化屏障。旧恢复测试覆盖 SQLite 回滚及 DispatchAttempted→Indeterminate，不覆盖这三条 host 交错/故障边界。

恢复 frontier 包括8张表并全量 fetch_all + 追加 Vec；active rows 有上限并不约束永久历史/归档体积。这里不讨论密码算法弱点，只记录已建立序列化和存储资源合同。

## 当前适用性与支持原文

仅为这三件相关生产源另读 c6638a0f5c1438fca7316b7ab20d50e26e0f0961，全文与85f相同；它不扩展全审快照。四个迁移和一份 current-implementation 文档已全文读取并随附，连同恢复测试共6项列为支持性全文原件，未加入本次 canonical 增量，不改变原 canonical 候选分母，也不把未执行测试当新资格。当前文档明确 source composition 不等于目标主机启用或生产资格。

0 H、0编译、0测试、0模型/数值、0普通ref。所有 authored tests 仅静态阅读。父包及历史失败不修改；全部原始 GET、当前适用性检查和支持原件保留。
