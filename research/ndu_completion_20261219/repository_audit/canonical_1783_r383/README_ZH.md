# 固定基线全仓审计：1783 / 3898

按 migration tail6 → metadata5 顺序新增 11 项全文阅读，剩余 2115。Root 接合连续范围、EOF、逐文件身份、剩余清单，并从固定 `0c6dc29d8443f39c8ee8e9b6ef61d8aed447ea9a` 完整取回 260141 字节当前源码。支持性片段与重复项不新增信用。

本批发现 paginated Git 显式清空可被迟到 rollout 元数据快照恢复的源码交错。原审计包中“所有 generic upsert 全局保留 Git”的建议已撤回：合法的组合 Git + model/title/path 修改也会走该入口，不能被吞掉。完整原文作为历史证据保留，修正解释以 ROOT_ACCEPTANCE_AND_CORRECTION.json 为准。

后继候选改为显式 snapshot-refresh 意图，仅在 reconcile/read-repair/backfill 等旧快照刷新路径保留已分页行的整个 Git tuple，普通 literal 更新保持原语义，并加入组合 patch 回归。该候选仍需接合当前 SQLite 锁修复和正常 Rust 门；本批未发布生产修复，也未执行测试。

迁移回滚、压缩与元数据源码不等于 encoder、模型质量或费用资格。目录条目、媒体路径与历史 token_count 不作为实际媒体消费或交易式预算凭据。本次没有模型、风险、H 或 provider 执行。
