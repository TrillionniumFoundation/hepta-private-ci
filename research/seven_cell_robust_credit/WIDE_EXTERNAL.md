# 在新来源上验证不截断输入

[预案](WIDE_PLAN.md) · [开封前的拟合和选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/315749149c4486cd5e8c010dd17ec1066de01a0d/research/seven_cell_robust_credit/wide_external_lock.json) · [C 评分](wide_external_runs.json) · [独立重算](wide_crosscheck.json)

按[先前推导](WIDE.md)复用原生 Q24 核。六个新来源的 B 均无饱和，因此扩区后重新选择与原决策完全相同，不能从本批判断 B 端换槽是否有益。C 只在 USMoney 有 36 个越出原区间的输入。所有输入都落在已证明的扩区范围内。一步与四步各有 255 和 237 个可评分位置，时间窗口有重叠。

| 来源 | B 选定的直接对照 | 对照损失 | 扩区程序 0 起点一 | 扩区程序 0 起点二 |
|---|---|---:|---:|---:|
| BondYield | 岭回归 | 0.090717 | 0.049131 | 0.049131 |
| PepperPrice | 沿用当前值 | 0.008212 | 0.008052 | 0.008189 |
| UKInflation | 岭回归 | 0.032195 | 0.003957 | 0.004133 |
| UKNonDurables | 岭回归 | 0.006037 | 0.013913 | 0.015340 |
| USMacroG | 沿用当前值 | 0.004699 | 0.004699 | 0.006330 |
| USMoney | 线性外推 | 0.115964 | 0.032252 | 0.032323 |
| 来源等权 | | 0.042971 | 0.018667 | 0.019241 |

按[规定](wide_external.py)用 A 的极差计量。目标为原始十进制值的仿射变换，输入用 Q24。采用分数精确解无惩罚截距、四斜率加 1/64 对角正则项的正规方程，再与浮点解核对。六个来源的所有 B 决定在读入 C 目标之前提交。训练阶段将全文件用于摘要与分行计数，未将 C 字段解析成目标。A、B 调用原生耦合步 213,072 次，C 全史重放调用 20,520 次。独立脚本不导入学习程序，改用有理数、另一种状态差分写法和滚动滞后数组复算。72 项 B 检查与 102 项 C 检查均一致。该独立复核使用已提交的选择和读出，未重新搜索所有候选。

## 哪个主张得到支持

1. 固定槽扩大范围达到预设条件。USMoney 的窄输入损失为 4.292126 和 4.295401。其他五源完全不变。两个起点等权平均变化为 −0.709979 和 −0.710513。实际只有一次触发，证据集中。
2. 对 B 选出的四路直接对照，两个起点均 4/6 严格胜出，来源平均损失分别降低 0.024304 和 0.023730。任意去掉一个来源仍为负。若将每个差的符号任意翻转，64 种情况中有 6、7 种至少这么好。六个经济序列并非独立随机样本，符号试验仅为敏感性检查。
3. 单独比较沿用当前观测，两个起点都只有 3/6 严格胜出。去掉 USMoney 后，均值优势仅 0.001020 和 0.000345。允许用 C 事后选择每源最佳直接对照时，程序 0 都仅胜一源。后者不可执行。
4. 原程序 0 的完整信用梯度相对固定搜索程序 3 各多损失 0.000113 和 0.000802。固定搜索为 0.018554 和 0.018439。保留两个强基线。数值范围修复本身不能证明学习规则优越或跨代增益。

## 复核

按[十六模块复算](JOINT.md)准备环境。六张新表和对应文档的固定身份见[输入清单](wide_inputs.json)。以下使用同一 Rdatasets 版本和新输出路径。

```sh
set -eu
for n in BondYield PepperPrice UKInflation UKNonDurables USMacroG USMoney
do
  git -C "$work/Rdatasets" checkout 1dcc2bf5f955cc1224a3e1307256e1fe86b68dae -- "csv/AER/$n.csv"
done
data="$work/Rdatasets/csv/AER"
state="$work/joint/package/coupled_q24.so"
pick="$work/joint/package/lineage_pick.so"
python3 -B "$lab/wide_external.py" fit "$data" "$state" "$pick" "$work/external.lock"
cmp "$work/external.lock" "$lab/wide_external_lock.json"
python3 -B "$lab/wide_external.py" test "$data" "$state" "$work/external.lock" "$work/external.test"
cmp "$work/external.test" "$lab/wide_external_runs.json"
python3 -B "$lab/wide_crosscheck.py" "$data" > "$work/recheck"
cmp "$work/recheck" "$lab/wide_crosscheck.json"
```
