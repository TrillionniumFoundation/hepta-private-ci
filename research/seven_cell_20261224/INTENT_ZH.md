# 最近一条请求能选出部分多调用，完整历史反而退化

[事前约定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/915cc230aafdb32e0e0ca51bb1e83e32585883f0)将完整用户历史 H 定为主方法。S 只用上一轮结构，L 另用最近的用户请求。**H 未过两域条件。预先列出的 L 对照在这份已暴露面板上满足上游三项数值条件。** L 的 4 次完整命中仅来自两个不同的模拟任务。没有独立外部证据，不能将主方法换成 L 后重新宣告成功。

| 方法 | 航空宏命中 | 航空完整 / 误提 | 零售宏命中 | 零售完整 / 误提 |
|---|---:|---:|---:|---:|
| 原 Hepta 整元组 | 60.80% | 0 / 0 | 69.15% | 0 / 0 |
| S 结构 | 61.05% | 0 / 0 | 70.20% | 0 / 0 |
| L 最近请求 | **61.13%** | **1 / 0** | **70.27%** | **3 / 0** |
| H 全部请求 | 60.99% | 0 / 1 | 70.24% | 2 / 0 |

分母和[先前 224 项](MULTICALL_ZH.md)一致。航空 59 个多调用目标，零售 165 个。误提指原本不是多调用而提出多调用。还需统计原本就是多调用、却给错方法或数量的情况。L 在航空提出四次、零售提出六次，覆盖 7 个任务，十次都确有多调用且是试次内首次多调用。方法名十次都对，但六次重复次数错误，故完整命中率只有 4/224，精确到序列的提议正确率为 4/10。L 没有一次提议出现在可用列表之后。不能从中推断[上一轮列表展开](MULTICALL_ZH.md)已经奏效。

## 任务排除如何改变判断

每个训练任务对同一抽象方法最多贡献一个相似度。取两个不同任务的最高值 $a,b$，与最佳单调用或回复相似度 $c$ 比较。第 41 个 [HIA 核](roles/task_pair.hepta)核验两项来源编号不同、排序和 Q20 范围并输出平移后的 $a+b-2c$。在同一任务的所有试次同时排除后，取所有非多调用训练前缀上的最大唯一候选强度和零的较大值作为许可线。[锁定的六个阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2069e5ee81613fc754d0ea5324528d50d0ecbb09)中，航空 S、L、H 依次为 158,876、92,566、0，零售为 233,017、205,156、61,422。若在校准时允许自身任务参与，六项全部为零。

L 取消校准会在航空命中 3 次、误提 5 次，在零售命中 15 次、误提 11 次。H 即使事后选择能保持零误提的单一阈值，航空也不能命中，零售最多 4 次。与此同时，允许对完全相同的 H 输入选任意确定函数，航空的首次和后续多调用事后上限分别为 37、19，零售为 105、50。加入历史能让一些请求变得可区分，但直接以所有词的集合计算交并比，没有可靠利用这种差异。

## 证据和重算

[训练锁](intent_lock.json) · [全体诊断](intent_scores.json) · [判据](intent_review.json) · [错误归因](intent_mismatch.json) · [独立集合运算](intent_oracle.json)。全训练侧比较 120,690,159 对，测试侧 75,683,226 对，配对 HIA 核分别调用 516,252 与 164,328 次。训练 H 表示占用航空 341,901 和零售 1,325,596 个非零特征条目。比较计算量高于上一轮，不能将局部命中当作总成本优势。

直接集合运算和 Python 整数排序独立复核 [920 个合成样本](intent_tiny.json)，再对两个域、三种表示的训练及测试序列各等距抽取 32 项，共 384 项，核对单任务、双任务与校准时不排除本任务的决策。训练与测试仍在一台主机，未对全部原始文本执行人工复核。每个任务在检索器中占一份相似度，不能由此假设任务之间统计独立。

复用[公开输入](MULTICALL_ZH.md)。`L` 须同时包含 `task_pair.so` 与 `batch_expand.so`。构建时分别调用 `build_more.py task_pair`、`build_more.py batch`，再把两份产物复制到这个新目录。矩阵计算使用 NumPy 和 SciPy。最后两条无需原档案。

```sh
python3 -B intent_fit.py "$T" "$L" | cmp - intent_lock.json
python3 -B intent_score.py "$T" "$L" | cmp - intent_scores.json
python3 -B intent_oracle.py "$L" "$T" | cmp - intent_oracle.json
python3 -B intent_mismatch.py "$T" "$L" | cmp - intent_mismatch.json
python3 -B intent_oracle.py "$L" | cmp - intent_tiny.json
python3 -B intent_review.py | cmp - intent_review.json
```
