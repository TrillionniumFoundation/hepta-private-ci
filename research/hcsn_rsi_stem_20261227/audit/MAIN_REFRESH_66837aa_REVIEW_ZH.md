# 08:40 主线增量复核

2026-12-27，America/New_York。固定主线为 `66837aac10f5fd6a76637a49de41470673195461`，比较对象为已审阅的 `74e9f8c20024ea907fdd5f74792b8e77c561ac8b`。

## 需求身份与增量范围

35 份核心需求来源的 Git blob 全部相同。因此七类 family、十一种 role、shared encoder、cell head、NDU、ledger、split owner 和 Memory V6 的此前需求审阅仍对应这些精确源码。没有以主线继续提交为由重新选择训练 checkpoint 或改变输入／标签契约。

这两个主线快照间有 8 个变化路径，全部属于 `research/cell_system_review_20261227/`。本次取得并阅读其中 6 个 UTF-8 文件，保存原始字节、SHA-256 和 Git blob；两个 `evidence.tar.gz` 二进制归档没有取回或独立运行。以下编译结论来自已发布的两个结构化摘要和恢复记录，不能解释为本轮再次执行了 Rust gate。

## 对基座干细胞接入的影响

1. `README.md` 仅新增两行恢复状态入口。原 T4–T7 实验和成本没有重算；累计 35,226 次 native 调用仍是另一条 cell-system 研究线的记录。
2. 新的 canonical objective／prompt 候选两次在标准 `just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small` 命令编译阶段失败。第一次为两个未声明的 `pretty_assertions` 导入，第二次为删除了测试仍需使用的 `AuthorityPosture` 导入。两次均 exit 101、实际执行测试用例数为 0，依赖声明和锁文件未改。
3. 最新恢复记录计划恢复 `AuthorityPosture` 并保留另外两条导入删除后重新验证。所读快照尚无这一新候选的通过记录。因此 authenticated objective/provider 的生产集成继续标为未闭合，不能把当前 Python HCSN 权重或 shared bundle 写成已经被 Agentd 接纳。
4. 部分未发布 T7 停止分析和 provider-budget-v2 原始临时文件缺失，记录仅保留会话观察与旧摘要。它们不进入本轮可复核能力或成本收益结论；重建应采用新身份、新验证，并保留已发表的不利结果。
5. `BLOCKERS.json` 明确保留 real canonical provider、普通请求学习、七家族 kernel 绑定、完整 HIA 训练、独立任务质量、有效 neural circuit、最优 stem／population、真实递归改进等系统出口。这与本轮以独立研究制品继续三档编辑、逐角色验证的边界一致。

## 证据

- [35 份需求 blob 核对](MAIN_REFRESH_66837aa_BLOB_CHECK.json)
- [8 个变动路径](MAIN_REFRESH_66837aa_CHANGED_PATHS.json)
- [6 个原始文本文件清单](main_66837aa_followup/SOURCE_MANIFEST.json)
- [恢复与候选状态](main_66837aa_followup/research/cell_system_review_20261227/RECOVERY_20261227.md)
- [首轮编译摘要](main_66837aa_followup/research/cell_system_review_20261227/validation/canonical_objective/first_gate/RESULT.json)
- [第二轮编译摘要](main_66837aa_followup/research/cell_system_review_20261227/validation/canonical_objective/second_gate/RESULT.json)

上述复核是固定时点的主线增量审阅，不声称主线在其后停止变化，也不把未下载归档列为本轮已验证材料。
