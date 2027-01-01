# 保留 paginated Git 显式清空：区分快照刷新与字面修改

当旧 rollout 快照在一次显式 Git 清空后到达时，原 COALESCE 可把 NULL 恢复成旧值。本修复增加专用 snapshot-refresh 入口，在 SQL 冲突点保留已分页行的完整 Git tuple，包括 NULL。

普通 upsert 的 COALESCE 行为保持，支持合法的组合 model/title/path 与 Git 修改。此前全局保留所有 paginated Git 列的建议已撤回；本方案仅改变有明确旧快照意图的调用者。

reconcile、read-repair、backfill、archive/path refresh 以及没有 Git patch 的元数据更新改接专用入口；Legacy 首次 promotion、新行插入、显式 setter、错误传播、FK project 重试和 SQLite metadata ownership gate 均保留。

候选固定于 `152da20d6fb217a66146f1759e36392717012927`；完整 V2 包为 `2282c69cb39bc3109c15f0b15e153613733833be`，1643888 字节，SHA256 `d10177d452957bf35f53e67d85118173485fb2b7ab9dc9a7cd38fbb203fae447`。已核当前完整更新函数及此前 metadata gate 逐字保留。

新增四项回归定义覆盖：两种 stale mode 的显式清空；部分清空与新值；Legacy promotion 和普通 literal fill；真实 LocalThreadStore 的组合 model+Git patch。它们使用真实 API 的确定顺序，没有 sleep/yield。

本提交为源码修复，实际 Rust 门尚未运行。后继按原规则执行 codex-state、codex-rollout、codex-thread-store 的正常测试，再执行 scoped fix 与 fmt；本周期 fmt 后不重跑测试。既有 231 项通过只属于早前 SQLite 锁版本，不能继承到此修复。
