# Router 选择发布门禁修复

原始基线为 `60010c023e838ad98f7354da5013a6a4f6ee459a`，`qualification/memory-cell-v6/train_router.py` 的原 blob 为 `f3d971516a966c0edd5c3870353d83f01e52b793`。完整源码审阅发现：训练入口对全部候选直接取最大排序键，当候选均未达到 selection 集上的错误率要求时仍可能发布 selected。保存重载的一致性检查原来发生在 selected 目录复制之后。

本修复保留每次候选拟合和原排序键，将 selection 集的 OOD acceptance <= 0.05、known wrong <= 0.02 作为选择条件。先保存完整 CANDIDATES，再筛出合格候选；没有合格项时写 SELECTION_FAILED 并失败，不创建 selected 或 SELECTED。存在合格项时沿用原排序规则，在原候选目录执行保存重载的一致性检查，通过后再复制至 selected 并写 SELECTED。训练集、selection 集、encoder 身份、classifier fitting、seeds 和错误率阈值均沿用原流程。

三项集成行为检查在本轮正常通过（工具块 24fba6，exit 0）：全部不合格时保留全部候选且不发布；不合格高排名项被排除、最高排名合格项获选且恰好等于阈值允许通过；重载决策发生变化时不发布 selected。测试调用实际 train()，真实写入临时目录和 NumPy 特征缓存；encoder、classifier、数据集、Git 版本和 package 版本查询使用明确的测试替身。因此该结果验证发布控制流，没有声称重新训练真实 MiniLM、验证分类总体风险或完成端到端模型质量资格。

仓库根 AGENTS.md 已读取。按其要求尝试 just fmt，当前执行端没有 just，返回 exit 127；本地此次工作区是 qualification 文件的最小副本，也没有 codex-rs 完整格式化工作区。这一门禁明确保留为未执行成功。此次没有 Rust 修改，没有扩大到全仓 Rust 测试，也没有伪称 CI 通过。完整命令、输出和作用范围在 ROOT_VALIDATION.json。

这项修复关闭的是有限 selection 集上的候选发布问题。它不会把 selection 错误率变成总体保证，也不代替多模态 NDU 训练、真实共享头部署或独立 holdout 评价。
