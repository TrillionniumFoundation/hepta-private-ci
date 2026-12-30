# ProPara 测试分区的独立评分与归因

## 判定

**预提交的联合门未通过。** 第 2 项局部提议、第 3 项新主候选及无损保持、第 4 项跨主体附加值均失败。第 5 项身份、一致性和评分控制通过。仅看第 3 项的在线净增，causal_live 对 guarded、short、causal 都严格提高，但对 short 改对 6 格又破坏 4 格，未满足逐格无损。所有成绩固定按测试集的预定筛选和分母报告，没有据此选择替代主臂。

[预提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b57b09b89caf91262af85965eca045bf2c82ea4d) 与 [预测封存](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0fbb7bcd796819fa72fb13a384d1da38caa705be) 中的程序、方案、运行收据、预测清单按 Git blob 和 SHA256 核验。桌面运行收据和清单的原始字节与冻结版本一致。42 个臂、66 个候选/基准对、7 个三元组的身份与顺序一致。预定依赖 32 项，运行收据列明的 29 项均符合，另核对上游的主程序、HIA 源和构建源。程序记录了 1,483 个句后槽对应的前缀核验，评分端未重新执行推理程序。不能依此推断所有语句或所有版本的因果性质。

主评分从作者 JSON 独立重建输入和标签。第二评分从 TSV 重新解析并以集合核对 714 个计数及分母、标签和事件表、1,122 个配对计数及逐段双尾符号检验。两路相符。随后主归因核对 119 个非空组及所有 7 个三元组，再核对前文地点与跨槽组。两种格式来自同一标注，不能以此验证标注本身的正确性。host 与 policy、muted 和 online 分别与 short、directguard 与 guarded、directlive 与 live 的文件摘要均相同。

## 正确件数

50 段、339 句、214 个给定参与者槽。句后 1,483 格，含初态共 1,697 格。轨迹需从初态到末态全部正确。变化格比较位置状态，变化事件比较转移类别。

| 版本 | 句后 /1483 | 终态 /214 | 整轨 /214 | 具体位置 /508 | 变化格 /352 | 变化事件 /352 |
|---|---:|---:|---:|---:|---:|---:|
| live | 786 | 109 | 8 | 63 | 106 | 134 |
| initial | 713 | 85 | 7 | 66 | 80 | 118 |
| causal_live | 788 | 110 | 7 | 54 | 107 | 132 |
| guarded | 744 | 103 | 7 | 65 | 100 | 128 |
| bare | 726 | 96 | 6 | 72 | 98 | 125 |
| policy | 762 | 111 | 10 | 70 | 114 | 134 |
| seed | 760 | 101 | 7 | 28 | 78 | 109 |
| selfedit | 589 | 53 | 19 | 96 | 92 | 112 |
| short / online | 786 | 111 | 8 | 48 | 109 | 131 |
| causal | 623 | 53 | 10 | 87 | 89 | 118 |
| absent | 767 | 100 | 0 | 0 | 101 | 0 |
| isolated | 790 | 111 | 9 | 61 | 106 | 133 |
| window | 767 | 103 | 6 | 32 | 83 | 129 |
| owner | 772 | 104 | 7 | 31 | 84 | 129 |
| local | 772 | 105 | 7 | 28 | 84 | 125 |

全部 42 臂与 17 个评分指标见 propara_test_primary.json。live 的句后正确率为 53.00%，段均 53.37%，整段全对 0/50。只写不存在也能答对 767 格。strict post 中的改对一律按同一格从基准错误变为候选正确计算。

| 候选 / 基准 | 改对 | 改坏 | 段升 / 降 | 双尾 p |
|---|---:|---:|---:|---:|
| policy / seed | 58 | 56 | 19 / 12 | 0.951730 |
| policy / short | 22 | 46 | 5 / 10 | 0.101196 |
| guarded / online | 17 | 59 | 5 / 24 | 0.000876 |
| guarded / bare | 25 | 7 | 7 / 4 | 0.132813 |
| live / initial | 99 | 26 | 29 / 8 | 0.000067 |
| live / policy | 76 | 52 | 17 / 16 | 0.316067 |
| live / seed | 83 | 57 | 25 / 15 | 0.179848 |
| live / short | 47 | 47 | 14 / 15 | 1.000000 |
| live / isolated | 2 | 6 | 2 / 4 | 0.500000 |
| causal_live / guarded | 57 | 13 | 23 / 3 | 0.000087 |
| causal_live / short | 6 | 4 | 3 / 1 | 0.875000 |
| window / owner | 1 | 6 | 1 / 5 | 0.187500 |

检验以段为单位，对有差异的段整体翻转符号，双尾 p 未作多重校正。多版本与同段状态存在相关性。预定门按件数和原正确损失判断。

## 失败机制

- **旧版本。** policy 对 seed 位置、事件提高但破坏 56 个正确格，且总分低于 short。selfedit 对 seed 改对 146 改坏 317，总分也低于 greedy。online 与 short 相同，无法严格提高。
- **局部编辑。** guarded 比 bare 修复 25 格、破坏 7 格，但落后 online 42 格。对于 guarded/bare/online，162 个有提议差异的格中跟随了 116 格，改对 17、改坏 59。保留 46 格，错过 7 个修复、避免 25 个破坏。末次字面提及后 462 格，guarded 对 223，online 对 272。地点改善 17 格未能抵消其他类别的损失。context 对 policy 改对 8 改坏 56。
- **整段候选。** live 相对 policy 净增 24 格，稳定格净增 32，变化格净减 8。具体地点改对 3 改坏 10，变化事件改对 8 改坏 8。相对 short，在实际不存在的格上改对 0 改坏 40，未知位置 32/7，具体位置 15/0，三类相抵。live 的 697 次错误中，346 次误判不存在，125 次误判存在，23 次把未知写为具体地点，141 次把地点写为未知，62 次写错具体地点。没有空串拒答。
- **三元归因。** live/window/policy 共 339 格的提议不同于原值。跟随 132 格，改对 52 改坏 21。保留 199 格，错过 36 避免 58。第三值 8 格，改对 0 改坏 4。提议等于原值时另有 73 格变化，改对 24 改坏 27。causal_live/causal/guarded 在 386 个提议差异格中跟随 3 格、保留 381 格、第三值 2 格，还有 95 格在提议未变时改变。对 guarded 的 57 个修复全部来自这 95 个格。不能从三元比较把复合候选解释为简单二选一，也不能据此证明发生了内部参数拒写。
- **主体传播。** window 低于 owner 5 格、shuffle 和 delayed 均 4 格、local 5 格。窗口对单体 owner 的地点正确数仅多 1，终态、整轨各少 1。live 比不接外部位置的 isolated 少 4 格，终态少 2，整轨少 1。live 对 alternate 和 relayed 均无改对或改坏，但可见输出分别有 2 和 3 个格发生改变，均为另一种错值。跨主体收益未在这一批文本上复现。
- **前文位置。** 508 个具体地点格中，live 在当句出现时 57/255，仅此前出现 6/188，仅未来出现 0/23，整段未写 0/42。前文组 policy 11、guarded 12、window 4、owner 3、selfedit 24。在前文组，139 格自身参考未变，33 格变为上一步其他槽持有的地点，16 格其余。33 格分布于 21 段，供受体别名均不重合，29 格此前不存在、3 格此前未知，仅 1 格由已有具体地点变化。live、policy、guarded、causal_live、owner 均 0/33，window 1/33，错位 shuffle 同为 1/33。window 命中来自此前不存在且前一句已写地点的子组。分组使用真值，只能事后解释。
- **重合与稀疏性。** 与训练段落归一全文重合 0/50，单句 9/339，归一主体名 105/214。无同段归一同名重复。去停用词后与训练最大 Jaccard 小于 0.2 的 39 段，live 600/1178、short 610/1178。再用预定低近似双阈值并排除训练别名重合时，live 307/570、short 310/570、causal_live 311/570。未见子组与整组相关，不能当成额外独立实验。

## 复算

需 Python 3.10 以上和已固定的 propara_grid.py、propara_score.py、propara_recheck.py、propara_attribution.py、propara_prior_cross.py。按原协议重建语料、训练投影及同一测试投影，顺序依据已开封主报告的 order_key_after_seal。使用原提交程序和相同依赖，在独立目录重建全部预测。以下命令写入全新的 new_scores。最后两个目录参数分别是预登记和预测封存所在树的 tools/hcsn/renewal_organ_20261229。

```sh
python3 propara_test_fanout.py
python3 propara_test_run.py training/train.jsonl corpus private_test evidence propara_test_release.json new_scores
python3 propara_test_accept.py propara_test_release.json pre_dir prediction_dir new_scores
```

propara_test_fanout 只使用合成数据，覆盖七组三元中第三值和提议不变的变化。正式评分依次验证所有来源、形状和文件摘要，再打开参考状态。propara_test_accept 额外以公开提交内的聚合材料核对门槛。本增量不含逐题数据、题面、参考答案或单题预测。
