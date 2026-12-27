# 四仓默认分支快照补记：限流前缓存核读

本补记只使用 GitHub 403 限流前已读回的默认分支和 compare 对象；生成笔记期间没有新增 API 请求。原审计的固定 SHA 仍有效，本表单独记录后续默认分支进展。它不等于逐个历史分支的重新语义审计。

| 仓库 | 原审计/比较基线 | 新读回默认头 | compare 结果 |
|---|---|---|---|
| Hepta | 8d2c2a8cbc6f92454ccab160e86574404c23b9a6 | e38e998b0a7c3cccc546a2867706134036081ccd | ahead 2；返回 2 个提交、4 个变更文件 |
| hepta-runtime | 9c0ebc58cbd79907a56b9d5c2d1d84141f707a11 | 85d2d7347d953fddc0fa287110a31780a69fc857 | ahead 1；返回 1 个提交、8 个变更文件 |
| HeptaTorch | 36fc95abe55e782e5b2845e5ed154aef2951712e | a49454dea1f231f85eb5b720b2f8c7a9cd4d3f11 | ahead 122；返回全部 122 条提交元数据、300 个变更文件条目 |
| Trillionnium-Chain | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 默认头未变 |

三个 compare 的 merge_base 均等于表中基线。HeptaTorch 的文件数组只取得 300 条，不能把提交元数据完备误记为全部变更源码逐行核验。

## Hepta 与 runtime

Hepta 的四个变更文件均为文档：CURRENT、architecture audit、formal README、selected MAIN_PROFILE。新增架构审计明确区分真实的有限自举、数学模型、实际 checker、目标对象和设备执行。它还纠正了旧日志解析器遗漏两个行首 UTF-8 BOM 帧的问题：文档报告恢复 379 帧及 96 个原件的哈希。这里没有新增编译器/验证器执行语义；那次 BOM 原件恢复与本轮 HIA 分页作业目录缺失是不同问题。

runtime 修改 README、六个 worker 示例的 catalog pin，并新增匹配默认 catalog 的测试。默认 12 工具和显式 c703 11 工具仍属不同 profile；ARM64 object delivery 与目标设备执行仍分开。该差异没有改动在线认证、路由或作业存储实现，不能当成本轮 SSH/unknown-outcome 阻碍已经修复。

来源：[Hepta compare](https://github.com/TrillionniumFoundation/Hepta/compare/8d2c2a8cbc6f92454ccab160e86574404c23b9a6...e38e998b0a7c3cccc546a2867706134036081ccd)，[runtime compare](https://github.com/TrillionniumFoundation/hepta-runtime/compare/9c0ebc58cbd79907a56b9d5c2d1d84141f707a11...85d2d7347d953fddc0fa287110a31780a69fc857)。

## HeptaTorch：122 个提交与学习研发有直接关系

这批变更不能归为无关文档。已读回的新建 build guide 描述将训练源与 F32/Owner 源组合成 3397 函数候选，保留训练函数、共同父本的逐字逆映射，并记录两次 cold build 的 94 个产物一致。文档还记录显式 Owner28 的 28 对案例、56 native sessions 和原失败观察器选择；这些是指定候选及指定群体的资格。

提交元数据进一步报告以下进展（本补记未重新解压这些提交引用的全部运行原件，故保留“提交报告”层级）：

- 934aab1c763eaaaade8258ddfa2e3c673804122f：组合完整 training/Owner3397 源及 paired cold evidence。
- f04447c29ac1c2c0a38cdbd1b7ebb939c5811750：FMA nonleaf16 严格数值通过及完整原报告。
- 814e3a5ec13ab3acd3f720d7f8bb8f30108c7b9c：指定 3397 的 original64、cold products 与无损 double replay。
- 4d5351e9ead94ad1bd03af4edb3e2153e54e8089：FMA retained96 replay 成功及另一 double 候选的 source/native launch。
- d7fab02a55e3c5fcb910736a4d2991b54c7d8dd5 与 a49454dea1f231f85eb5b720b2f8c7a9cd4d3f11：修正低秩 int64 参数路由，保存完整源逆映射，并报告完整 unsigned 路由证明与六个行为回归拒绝。

原 3395 README 明确保留四个 tanh-backward 舍入失败；后继 FMA16/96、3397 original64、Owner28 属于各自的源码、图像和群体。不能混成“原失败已在所有默认运行路径关闭”。新增 3397 指南仍注明 default selection/global counters 不变，training96、retained96、original35 为分开的门；后续提交主题也包含 full35/source attempt 与未解决 argument gate 的保留。

这些工作能改善训练算子、梯度舍入、参数路由和生命周期正确性，对建立原生训练基础有实际价值。缓存材料没有建立全模型权重反演、未知参考动力学的 FBSDE 求解、同质量端到端训练加速或实际去中心化训练扩展性。本轮 Pythia 自然任务仍独立受原 fit selection/最终测试未取回约束，不能用 HeptaTorch 的另一组数值/生命周期结果代替。

来源：[HeptaTorch compare](https://github.com/TrillionniumFoundation/HeptaTorch/compare/36fc95abe55e782e5b2845e5ed154aef2951712e...a49454dea1f231f85eb5b720b2f8c7a9cd4d3f11)，[新头的 combined3397 指南](https://github.com/TrillionniumFoundation/HeptaTorch/blob/a49454dea1f231f85eb5b720b2f8c7a9cd4d3f11/docs/building-combined3397-r148.md)，[新头的 joint3395 指南](https://github.com/TrillionniumFoundation/HeptaTorch/blob/a49454dea1f231f85eb5b720b2f8c7a9cd4d3f11/docs/building-joint3395.md)。

## 本地证据

完整缓存比较对象保存在同目录 cached_cross_repo_comparisons.json；它保留输入基线、新头、提交与实际返回文件列表。该 JSON 的完整性哈希由 accompanying LOCAL_EVIDENCE_INDEX.json 记录。只读恢复状态另存 ORIGINAL_READ_AFTER_OBSERVABLE_QUALIFICATION.json：原 ROG status 请求明确报告原 SSH deadline 到期，两个原 HIA 分页仍返回原 job_id 的 unknown。没有重投训练或 HIA evaluation。

