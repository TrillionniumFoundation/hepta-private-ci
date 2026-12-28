# 对实际 ordered-rank-one v2 候选的独立精确输出差距复核

本目录对实际产生的四个参数候选作一次完整复核。原生产者诊断门仍为 **FAILED**：baseline 与 merged 参数的最大缩放差为 `3.45384712269183e-10`，超过事先固定的 `1e-10`。这里没有改变阈值、筛选候选或用另一项较宽的验收替换该失败。

## 原件与执行范围

两个输入 JSON 均逐字节复制原执行输出：

| 原件 | SHA-256 | 数据域 |
| --- | --- | --- |
| `FLOAT64_CASES.json` | `0d99143d951524f207a5a8afacdf78493eba19afc4066cc2e7f4c6cad1c69fa7` | 原 baseline batch 2 保存的四行 FP64 feature |
| `FLOAT64_PARTITION_CASES.json` | `07f832710ef0b64318336ed4e8aa8aa15ab54acfd99198ee18259522e4a27093` | 两个独立 cold batch 1 分片保存的四行 FP64 feature，按 baseline 原 row ID 排序 |

两套 feature 位模式不同，不能称为同一数值输入。四个参数候选的位模式在两个文件中相同，分别逐字段匹配原 `baseline/CASE.json`、两个局部 `CASE.json` 和 `MERGED.json`。两个 local 候选只拟合各自的两行；把它们放到完整四行指标下比较，不会使它们成为完整数据的最优解。

执行使用此前已冻结的 `../review_ridge_discrepancy.py`，SHA-256 为 `9711e2e351cac7f97af42c9402577a7ce606d95d3e03d16e916a554a8ee440ef`；选择规则见 `../RIDGE_DISCREPANCY_PROTOCOL_V1.json` 与 `../RIDGE_DISCREPANCY_DATASET_SCOPE_V1.json`。两份输入各执行一次，每次全部四候选、六个无序候选对、四行，共 48 次 pair-row 有理数检查。没有重跑两个已完成的手算 controls，没有新增模型、native、求解器、训练 episode 或独立任务数据。

## 结果与含义

设两候选的差为 \(D\)，完整 reference 数据的 design row 为 \(z_i=(x_i,1)\)，共同正则系数为 \(\lambda>0\)。本复核直接用保存 FP64 值对应的精确有理数计算

\[
q=\sum_i\lVert z_i^T D\rVert^2+\lambda\lVert D_{\mathrm{nonbias}}\rVert_F^2.
\]

按原推导，对于事先定义为这些 reference 行的逐坐标最小／最大值组成的 box，输出差平方不超过 \(Hq\)，其中

\[
H=\frac1N+\frac1\lambda\sum_j
\max\{(\mathrm{lo}_j-\mu_j)^2,(\mathrm{hi}_j-\mu_j)^2\}.
\]

下面仅为完整精确结果的十进制展示；权威分子、分母与每行结果保存在两个 `*_DISCREPANCY_RESULT.json` 中。所有六对均保留，未按结果筛选。`DISPLAY_SUMMARY.json` 提供两域全部六对的展示值。

| baseline 与 merged 的比较 | baseline reference | partition reference |
| --- | ---: | ---: |
| \(q\) | `1.282799697025e-21` | `1.282799697035e-21` |
| 保存四行的最大输出差平方 | `3.443231309313e-25` | `3.443231309313e-25` |
| 整个对应 feature box 的输出差平方上界 | `8.530300041931e-22` | `8.530300041954e-22` |

作为对照，在 baseline reference 上，baseline 对两个 local 候选的 \(q\) 分别约为 `0.04722161129275` 与 `0.06146586015236`；两个 local 候选彼此约为 `0.1455918092993`。全局合并与局部独立拟合的差异并没有被隐藏。

这些是保存有限 FP64 数值所定义的**实数仿射函数**差距，以及同一 feature 坐标中的显式 box 上界。它们不证明真实 BLAS 或 Q24 执行逐位一致，不证明原始 prompt 会落入 box，不度量学生闭环任务收益，也不证明跨 owner 来源鉴权或生产采用。原 producer 参数门失败保持原样。

## 新 producer 的独立源码审阅

`INPUT_MAPPING_AND_SOURCE_REVIEW.json` 保留原 protocol 的全部 11 项源身份、完整候选别名和数据行映射，以及 original → repaired 的完整 diff。独立 AST 比较确认，函数变化只有 `StreamingRidge.observe`；`validate_statistics`、`snapshot`、`restore`、`propose` 等未改变。新规则明确使用 `closed-form-readout.v2.ordered-rank-one`，不冒充旧规则或旧 consumer pin。

从零对称 Gram 出发，逐行显式 `torch.outer(row,row)` 再按同一顺序相加，使对应对称位置得到相同乘积和相加次序；没有把原严格对称检查放宽。但不同 batch 的 flow 算术以及不同分片的求和分组依然可能改变 FP64 位模式。本次真实执行恰好保存了这样的差异。其三次 repaired propose 与一次 merged solve 属于 producer 原执行；本独立复核增加的求解器调用为零。

## 可审阅文件

- `INPUT_MAPPING_AND_SOURCE_REVIEW.json`：运行前精确身份／完整映射和静态源码审阅。
- `BASELINE_DISCREPANCY_RESULT.json`、`PARTITION_DISCREPANCY_RESULT.json`：全部候选对和每行精确结果。
- `EXECUTION_RECEIPT.json`：仅两次实际 reviewer 进程的命令、退出码、stdout／stderr、耗时和结果 SHA。
- `DISPLAY_SUMMARY.json`：从上述已有结果转成的展示值，没有重跑数值复核。

本目录只闭合这两个已保存数据域上的精确算术检查。完整系统的分布式接纳、真实任务泛化、来源权限和 unique adoption 仍由各自 owner 合同决定。
