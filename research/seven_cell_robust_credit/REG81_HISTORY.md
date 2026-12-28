# 多模态题号版本和不完整结果下的范围

[预先约定](REG80_PLAN.md) · [未通过的主检验](REG80_RESULTS.md) · [历史核对](reg81_history.py) · [题号](reg81_history.json) · [精确匹配](reg81_join.py) · [逐文件报告](reg81_join.json) · [重算输入](reg81_subset.json) · [输出](reg81_score.json) · [独立复核](reg81_review.json) · [缺失计算](reg81_ranges.py) · [区间](reg81_ranges.json)

本页是读到结果后的补充分析，保留原判定。**新旧题库差异解释了清单不匹配。按旧版完整题号解释成绩、再限制到当前 480 题后，有限表仍落后于直接 Laplace。**

## 为什么原清单对不上

[SWE-bench 旧测试集](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multimodal/tree/ad2914771cfff8af0ce730f04df6b74991ae4631)与[Princeton NLP 测试集](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Multimodal/tree/aa2db68940196b6b59ae3f577faa0c25157bdd50)的 510 个题号完全相同。当前测试集是这两份表的真子集，少了 30 项。当前 100 个开发题号与 510 题都无交集。官方版本历史包含[移出两项 OpenLayers 题的提交](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multimodal/commits/main)。两个来源对齐不能证明历史提交实际使用的题面和测试环境完全一致。

12 个带成功清单的文件均无重复成功题号，所有成功题号都在 510 题内。被当前版本排除的成功题号共涉及 10 个不同 ID。只按 ID 相等匹配，明确排除旧版独有 ID，沿用当前 480 题上的预定候选与题序。没有合并题号、填补成功或猜测缺失项。

## 12 个可匹配目录的敏感性

|方案|全排列平均 Brier|后面三段新任务 Brier|第一段任务从起点到末代的损失变化|
|---|---:|---:|---:|
|固定有限表|0.257075|0.244351|0|
|原有放回表|0.257190|未比较|未比较|
|重置的父值参评 Laplace|0.259981|0.251234|0|
|直接 Laplace，无历史|0.252463|未比较|未比较|
|跨段继承，父值参评|未比较|0.231627|−0.028315|
|跨段直接估计|未比较|0.213599|−0.025359|

逐一删除一个目录，跨段继承仍优于重置 0.018018 至 0.021760，仍落后同历史直接估计 0.016727 至 0.019009。与多语言不同，旧任务有改善。固定有限表保持父值的比例约 7.39%，错过更好候选约占所有比较的 4.91%。补充的 12 份文件都大于 68 字节，对象互异。两台 Linux 的原生评分相同，另由 Linux 和 macOS 独立复算每一段的候选、损失与所有位型权重。

## 核心结论是否依赖缺失项

仅考察不看题号的全排列平均。给定题库大小和成功总数即可精确计算。对每份记录分别枚举可行成功数，在**相同总数下先作两个方案的损失差，再取最小和最大**。最后在目录间等权平均。这里的区间描述可行取值，不是置信区间。

- 多语言一份记录中只有 296 个精确题号，另有截断的 mrdoob__three。四个未匹配题号给出 203 到 207 个成功的范围。另一份有 264 个精确题号，范围为 201 到 237。其余 12 份用实际成功数。
- 对多模态 10 份只有总数的文件，**条件是假定每份总数来自同一旧版 510 题**。若旧成功数为 K，当前题库的成功数落在 $[\max(0,K-30),\min(480,K)]$。不能从一个总数恢复逐题标签或四段历史。若原题库不同，下面涉及总数的该域区间不适用。

|有限表损失减对照损失|多语言 14 个目录|多模态 22 个目录，条件区间|
|---|---:|---:|
|直接 Laplace|[0.004338, 0.004496]|[0.001406, 0.002279]|
|原有放回表|[−0.000180, −0.000165]|[0.000014, 0.000063]|
|自由有限估计|约 0.002407|约 0.002397|

按 20 个不同多模态对象等权后，相对直接 Laplace 仍落后 0.001685 至 0.002454。仅比较 12 份逐题清单时，有限表略优于原有放回表。计入 10 份总数后，在上述条件下方向反转。这也说明只保留带逐题记录的提交可能引入偏差。

~~~bash
set -eo pipefail
python3 -B reg81_history.py source80 | cmp - reg81_history.json
python3 -B reg81_join.py results80 | cmp - reg81_join.json
python3 -B reg80_score.py native reg81_subset.json | cmp - reg81_score.json
python3 -B reg80_review.py reg81_score.json reg81_subset.json reg80_calendar.json reg80_frame.json | cmp - reg81_review.json
python3 -B reg81_ranges.py | cmp - reg81_ranges.json
~~~
