# 2026年连续知识编辑：正式来源与HCSN适用性

核查日期2026-12-27。下表根据PMLR／ACL Anthology正式页面核对，不改变已冻结的模型、训练和候选选择。右列为本项目分析。

| 正式论文 | 核实的机制 | 本轮的适用边界 |
|---|---|---|
| Wang等，The Labyrinth and the Thread，ICML2026 | 一次性与连续编辑的等价、累计约束及冲突编辑 | 固定表示的统计积累值得借鉴；主体变化后需要重新核验等价 |
| Ma等，More Edits, More Stable，ICML2026 | 运行统计归一化、ridge；StableEdit的warm-up与full whitening | 当前RMS／列块ridge不等于已经实现StableEdit |
| Lyu等，EvoEdit，Findings ACL2026 | 顺序零空间对齐，保持原有与此前编辑的表示输出 | 保留集合必须随合法纠错／撤销变化；训练回放门不等同其数学不变性 |
| Jung、Son、Lim，Generalizable Lifelong Model Editing via Preference Optimization，EMNLP2026 | GLIME组合知识编辑、行为偏好、回放与梯度约束 | 编辑目标成功与行为泛化分开；该方法含梯度，不是无BP从头训练foundation的证据 |

这些工作主要针对已有LLM知识更新。其结论不替代本轮三档的表征学习、跨角色迁移、保留和全成本评价。本轮固定TRAIN回放、完整前向接受、角色单位与不可变generation为Hepta合同的具体实现，不冒称完整复现上述编辑器。

正式来源：

- [OTE–SE，PMLR306:132184–132214](https://proceedings.mlr.press/v306/wang26ki.html)。
- [StableEdit，PMLR306:84195–84250](https://proceedings.mlr.press/v306/ma26f.html)。
- [EvoEdit，Findings ACL:1520–1540](https://aclanthology.org/2026.findings-acl.75/)。
- [GLIME，EMNLP:3899–3920](https://aclanthology.org/2026.emnlp-main.170/)。本次直接open失败，随后官方域搜索及proceedings入口取得同一摘要与书目信息，不称重新读过完整PDF。

另见[局部学习、循环模型和快记忆完整核查](NEW_LITERATURE_SUPPLEMENT_ZH.md)，其DMoL、CLAPP++、Preconditioned DeltaNet、Moonwalk和DeltaNet-PC均分别保留训练路径、规模、来源和限制。
