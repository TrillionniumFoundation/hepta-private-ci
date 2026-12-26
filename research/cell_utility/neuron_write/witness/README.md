# 17 个库在固定触发条件下必定失败

同一条保护输入可以有多种输出改法。[小数投影](../ceil/results.json)的损失仍高，不足以证明所有其它编辑器都会失败。因此对每个触发点构造可行对偶乘子，以原始 binary32 分数精确还原所需的上下界。只要求新分布让已选择的词领先至少 1 分，即使模型可以任意改变其他 50,303 个词的分数也受[下界](PROOF.md)约束。

- [重建程序](check.py)遍历全部 25,920 次已见请求，复核完整查询摘要。260 个触发近邻分布在 179 个原始八条批次。对每个批次重新跑完整原模型，复核逐库触发、首选变化、KL 和。[第一次](time.json)和[复测](time_repeat.json)的非计时结果相同。首个脚本版本因重复初始化 Torch 失败，第二次尝试的结果文件调用参数有误；两次均未生成结论。[修改](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b813bb2a58329c9acd0061adeceee8674c63dfdf)只复用一次加载，并用完整路径读取对照。
- 以每库 320 个保护输入计，限额是 1.6。17 个库的有理下界严格超过它。最低超限者是第 44 库，从零编号，下界 1.6958620187。最高是第 53 库，2.6333132178。它们恰好覆盖投影失败的全部库。[累计下界](results.json)为 63.1422911316，实测投影总量 63.1711379976。总体平均低于 .005 与上述逐库失败可以同时成立。
- 固定其余触发和目标词时，即使允许放宽处的损失归零，也至少要放宽 25 个触发。这个数是按发生次数计算，并不表示 25 条独立连接，也没有证据表明线上能够只识别这些输入。原始分数、间隔或授权范围改变后须重新计算。

本轮不重复测量[激活之前的目录流量](../directory/README.md)，没有新用户与消费。使用同一目录样本和模型，OUT 为新目录。

~~~bash
"$PYPTH" -B -m neuron_write.witness.check "$FACT" "$PYTHIA_MODELDIR" . "$OUT"
cmp "$OUT/results.json" neuron_write/witness/results.json
python -B -m unittest discover -s neuron_write/witness -t .
~~~
