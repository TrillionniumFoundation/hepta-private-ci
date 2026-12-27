# 单头修复能否相加

继[04:39 UTC 两仓全分支分页](UPDATE190.md)之后，Hepta 主干又有两个提交。对 [731ae66 至 fa24ba1](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/731ae66ebe30e5b4591a149c1204d91d143eb571...fa24ba17912cf340026b16662e2a3682af198858)的 79 个路径建立摘要表，取回并按 blob 核对 11 份文档与 6 份定量记录。同期 Chain 主干仍为 660e56d。此处只更新主干，分支时间点不变。

## 直接解、反传和受保护动作

[49 参数匹配试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/belief49_comparison/BELIEF49_MATCHED_QUADRATIC_AUDIT_ZH.md)在同一训练资料及二次目标上比较直接解与 1,024 步 Adam。下表重算了三个损失分项之和。球内两法都遵守半径限制，仍各破坏 17 个保护动作。

| 方案 | 最终损失 | 目标纠正 / 7 | 保护失败 / 1,379 | 半径内 |
|---|---:|---:|---:|---|
| 无约束直接解 | 0.00114420 | 7 | 13 | 否 |
| 无约束 Adam | 0.00131661 | 7 | 13 | 否 |
| 球内直接解 | 0.00144385 | 7 | 17 | 是 |
| 球内 Adam | 0.00152367 | 6 | 17 | 是 |

[全 MLP 比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/full_mlp_baseline/FULL_MLP_BASELINE.zh.md)允许 4,324 个权重变化，目标也有变化。全改对 7 个目标动作的代价为 21 个保护失败。原 128 个训练世界中平均收益、尾部风险、调用数和 J 全部恶化，ΔJ 为 −0.00483717。这里独立核对的是记录中的预算、指标方向和效用关系。

## 组合的交互项

[Q46 与 B17 合并](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fa24ba17912cf340026b16662e2a3682af198858/research/wsp_continuation_20261226_29b5/composition_counterexample/README.md)只改不重叠的参数行。总改动为 63 个存储值，扰动范数 0.98386。两个平方范数相加等于组合的平方范数，但完整策略在联合可达集合上改变了 34 个动作，其中 33 个在组合后仍可达。除预期的 8 个外，增加了 26 个变化。23 个世界存在联合分布交互，8 个世界至少一项指标退步。

| 相对父策略，正数为好 | Q46 | B17 | 直接合并 | 合并减去两项单独变化之和 |
|---|---:|---:|---:|---:|
| 均值 | +0.00002656 | +0.00017067 | −0.00059302 | −0.00079025 |
| 风险下降 | 0 | +0.00001425 | +0.00263815 | +0.00262390 |
| 调用下降 | +0.00062500 | 0 | +0.01285420 | +0.01222920 |
| J | +0.00003281 | +0.00017423 | +0.00019506 | −0.00001198 |

均值的负交互绝对值超过两个单独增益之和。即使合并的 J 更高，若要求均值也不能下降，就必须拒绝。每个头分别通过的批准不能继承给复合策略。

[固定输入](main195.json) · [复算](review_main195.py) · [输出](review_main195.json) · [互斥路由预案](MENU_MIX_PLAN.md)。按固定提交把 11 个 Markdown 和 records 中 6 个 JSON 保留仓内路径放入 ROOT，运行 `python3 -B review_main195.py "$ROOT"`。复核读取上游已计算的数值。未再跑私有模型、完整环境分布、未见世界或新设备部署。
