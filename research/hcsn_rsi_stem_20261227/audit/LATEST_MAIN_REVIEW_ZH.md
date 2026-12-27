# 最新 main 的需求与 RSI 机制增量复核

本轮再次读取 main，固定提交为 `74e9f8c20024ea907fdd5f74792b8e77c561ac8b`。相对前一次 `9f1ae4287ce04762858634d5551618aa94c6cfb4`，35份基座需求来源有34份Git blob不变；唯一改变的是 `docs/learning/NEURAL_BIOMIMICRY_SPEC.md`，追加64行七类细胞实施检查点。此前完整正文未改。逐文件身份见 [MAIN_REFRESH_74e9f8c_BLOB_CHECK.json](MAIN_REFRESH_74e9f8c_BLOB_CHECK.json)，追加正文与本轮补读的7份来源见 [SOURCE_MANIFEST.json](main_74e9f8c_followup/SOURCE_MANIFEST.json)。

## 对基座要求的影响

新正文维持PERC／MEM／PRED／CTRL／VERIFY／ACT／LEARN与十一角色的映射，并强调family、可执行kernel、参数块、运行实例和OS进程是不同对象。现有V1可执行cell仍采用固定SparseConfig，仅有角色描述不会选择另一个kernel。因此本轮HCSN研究器与完整latent接口的通过，不能计为canonical生产consumer已经切换。

共享stem对应既有DecisionCell生命周期以及参数／状态／消息合同。HCSN属于可比较的时序kernel，必须与现有semantic／temporal模板、affine／residual、GRU／SSM等在相同目标和全部成本下比较。七个family给出职责分工，不给出最优实例数量。精确记忆旁路、独立终结观察、版本化credit、旧任务保留、effect执行owner和冷恢复继续保留。

这些增量与本轮的分域前端、共享主体、typed角色头和不变代际设计相容。当前共享制品进一步消除同一主体的重复存储；跨角色质量仍由独立实验验收。

## 新增 T6／T7 记录

本节审阅仓库已有记录，没有在本轮重跑T6／T7。

| 记录 | 已报告的有效进展 | 对本轮的含义 |
|---|---|---|
| T6，冻结后有界本地执行 | 三个旧二周期回归的接受路径实现严格训练改善；24新族为0胜0负24平，保留一个assessment退化 | 固定回放接受门可以修复明确的训练循环，不能据此推出未来任务单调 |
| T7，预构造内部峰值的完整24族 | adaptive在全部24族上优于两个固定对照；相对同门固定步的平均assessment增量为7.69030959085464e−10 | 增量符号经独立区间复核，效应与适用分布必须一并保留 |
| T7实际开销 | adaptive用1,754次native调用，同门固定步400次，比例4.385；fit CPU分别11.933067与2.993008秒 | 同一候选上限不等于同一实际成本；拒绝、评价和恢复应计入NDU成本 |
| T7停止状态 | 24个终点导数区间排除零，最后一格候选仍改善但小于固定接受floor | 最小步拒绝是声明的停止条件，不能命名为精确驻点或全局最优 |

原生部分仍是实际HIA image中的Q32标量更新；forward、credit和评价在host。上述实验没有生产agentd adoption或七族分化效果，也没有改变本轮Torch／ROCm训练的执行身份。

## RSI 与一次权重编辑的验收分开

新增规范要求把父模型／后继模型和父改进器／后继改进器做固定预算的2×2交换，在未来任务族比较后续学习效率。四个组合分别是旧模型＋旧改进器、旧模型＋新改进器、新模型＋旧改进器、新模型＋新改进器；另外保留冻结、不更新、reset、固定规则和同预算搜索控制。旧任务退化、被拒候选及评价成本都需进入判断。

本轮有模型权重更新、角色分化、接口共享和真实未来数据管道，实际编辑规则仍由固定代码给定。它们为上述实验提供可识别的模型与改进器身份，但不直接等于改进器自身已经学会更高效地改进。后继LEARN角色需要真实的编辑前后独立质量和成本记录，才能开展这项交换比较。

## 固定来源

- [最新仿生规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/74e9f8c20024ea907fdd5f74792b8e77c561ac8b/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)。
- [T6完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/74e9f8c20024ea907fdd5f74792b8e77c561ac8b/research/cell_system_review_20261227/t6/RESULTS.zh-CN.md)。
- [T7构造方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/74e9f8c20024ea907fdd5f74792b8e77c561ac8b/research/cell_system_review_20261227/t7/METHOD.md)、[完整结果与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/74e9f8c20024ea907fdd5f74792b8e77c561ac8b/research/cell_system_review_20261227/t7/local/README.md)及[独立核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/74e9f8c20024ea907fdd5f74792b8e77c561ac8b/research/cell_system_review_20261227/t7/local/review/hepta-cell-222d-t7-results-review.md)。
