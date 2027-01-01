# 视觉权重空间修复 v3：方法审查与可复现入口

## 结论

建议吸收的是一个工程分工：先提出可检查的结构故障假设，再把允许的修改写成有边界的声明式程序，最后分别验收程序执行、参数约束与任务价值。它适合作为现有 HIA patch 管线的前端。它没有提供可直接替代 Pocket 母锚预算或 protected value planner 的新验收标准。

本包完成官方论文及小型官方来源的只读审查，没有运行作者实验。对主论文，当前已读来源中没有找到并验证作者 builder、数据划分或逐次执行记录的可取原件；因此不能报告作者结果的独立复现。这个结论仅是本次来源查找的边界，不是断言作者从未公开过任何代码。

## 阅读顺序

1. [PRIMARY_FINDINGS.md](PRIMARY_FINDINGS.md)：一次性列出主文事实及章节；所有数字均标为作者报告。
2. [TRANSFER_AND_LIMITS_ZH.md](TRANSFER_AND_LIMITS_ZH.md)：浮点、归一化、修复目标和 Pocket 可达性的独立分析。
3. [MINIMAL_REPRODUCTION_PLAN_ZH.md](MINIMAL_REPRODUCTION_PLAN_ZH.md)：三层最小复现计划与停止条件。
4. [ARTIFACT_CLOSURE.json](ARTIFACT_CLOSURE.json)：已取得与缺失的证据原件。
5. [PATCH_INTERFACE.proposed.json](PATCH_INTERFACE.proposed.json)、[COST_LEDGER.proposed.json](COST_LEDGER.proposed.json)：建议接口；不是作者实现，不是执行许可。
6. [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json)：本次结论、绑定与未执行范围。
7. [PRIMARY_SOURCE_INDEX.json](PRIMARY_SOURCE_INDEX.json)：官方网页和本任务精确源码身份。

## 与既有任务的关系

| 任务 | 需要回答的问题 | 本包的作用 |
|---|---|---|
| Dec9 current-source repair | 固定缺陷与既有候选方法下能修复多少任务误差 | 增加结构故障假设及程序级审计；没有追加 Dec9 数值 |
| SCAN 直接编辑/教师 Adam | 固定暴露、更新规则和预算下，如何增加组合能力 | 区分“恢复已有语义”与“构造新行为”；没有新 SCAN 训练 |
| HIA 固定 patch | 指定字节是否被受控应用、验证并还原 | 为 patch 增加可审核意图描述；不替代实际生命周期资格 |
| protected value planner | 编辑是否在保护、秩与母锚预算交集中，能否改变目标价值 | 保持这些门为独立必要条件 |
| Pocket scorer / ACT | 实际嵌套前向和固定 consumer 是否改进指定目标 | 拒绝从图像模型统计诊断直接跳到金融价值结论 |

这些是任务层次的比较，不是跨论文胜率排名。Dec9 的历史 panel 缺件、SCAN 的输入暴露和 Pocket 的现有资格边界均沿用原记录；本包没有改写它们。

同期 arXiv 2612.48142 的作者仓库已固定到提交 5a2a19d80aecc463f5112f717e83f273e5e1f972，当前递归树仅有 README。其状态是代码待发布，不能算已复现。

## 执行与存储范围

本次只有网页/Git 阅读、文本推导、文件字节散列和研究包保存。没有 H 调用、SDK 导入、模型下载、数据数组解码、前向、梯度、优化器、native 调用或 Git ref 修改。任何后续数值工作均须单独冻结源、输入、资源和实际执行许可。该包留在既有 Git 项目；按照 Library 的既有 Git 项目例外，不另制造重复 Library 副本。
