# 修复版真实候选的两个有限数据域精确复核

## 原实验状态保持不变

显式 `ordered-rank-one-repair-v2` producer 完成了三个冷进程、6 次 observe、8 个 forward examples、3 次实际 propose 和 1 次合并方程求解；严格对称性、状态快照、合并和两个拒绝控制均到达并完成。**完整分区等价门仍失败**：候选参数的最大 scaled difference 为 `3.45384712269183e-10`，超过事前固定的 `1e-10`。本目录没有更改这个阈值，也没有把后续数学结果改称原门通过。

真实 baseline 与 partition 的 feature 位模式不同；最大绝对差为 `2.861898451512676e-11`，Gram 最大绝对差为 `3.0855614070735005e-11`。因此复核分别建立两份明确的有限数据目标，不能把它们合称同一套精确 feature rows。原流模型在数学结构上按样本独立处理，但本次批宽不同的实际数值路径没有得到相同位模式；这里没有用额外重跑追查每一个底层数值差的来源。

## 方法在实际结果之前已完成推导

复核器 `../exact_ridge_review.py` 沿用此前冻结的中心化残差恒等式与上界：单位权重的平方损失总和，ridge 的原 binary64 值，bias 不受惩罚。它将真实保存的 feature、target 和参数位模式解释成精确二进有理数，重建正规方程并求其精确最优值。

`FLOAT64_CASES.json` 是完整 batch reference；`FLOAT64_PARTITION_CASES.json` 是两份真实 partition rows 的完整并集。两份原件直接复制并核验 SHA，没有通过移动小数位、重新量化或删除 row 来改善结果。两个 reference 均包含相同的四个真实候选，每个 reference 只复核一次。

| 候选 | 完整 batch 目标的精确 excess，十进制近似 | partition 并集目标的精确 excess，十进制近似 |
| --- | ---: | ---: |
| 完整 batch 的实际 propose | 2.483134837947509×10^-30 | 1.282796712885843×10^-21 |
| episode-0 的实际 local propose | 0.04722161129274680 | 0.04722161129294772 |
| episode-1 的实际 local propose | 0.06146586015236006 | 0.06146586015208917 |
| 合并 raw moments 后的一次 solve | 1.282800888344279×10^-21 | 7.267309694485249×10^-29 |

两个目标的最优值分别约为 `0.05895779094123334` 和 `0.058957790941495274`。表中的 excess 直接来自精确有理数差，不是把两项打印成相同 binary64 数字之后相减。八组候选复核均满足精确残差恒等式，并满足此前证明的保守上界。

这些结果解释了原参数等价门失败与有限数据上的平方目标差很小可以同时成立。两个 local propose 各自只拟合本地两行，放到完整四行目标上不是全数据最优；这不是它们本地训练失败。小的全数据平方目标差也不是新用户收益、生成能力或任务成功率。

## 完整原件与成本

`EXACT_REVIEW_PROTOCOL.json` 固定两个输入及未修改复核器的 SHA、所有四个候选和每域一次的规则。`EXACT_BASELINE_RESULT.json`、`EXACT_PARTITION_RESULT.json` 保存精确最优参数、精确 objective/excess、中心化恒等式、上界和正规方程残差。`EXACT_REVIEW_EXEC.json` 保存两次实际进程返回，均 exit 0。

本次数学复核共做 10 次维数不超过 8 的精确有理数线性求解，新增浮点训练求解器、模型 forward、teacher 调用和任务 episode 均为 0。各域的第一项解给出有限目标的最优参数，其余四项解核验四个候选的中心化残差恒等式；这些算术工作没有计作新增训练样本。

原真实 producer 运行连同此前失败，累计为 11 次 observe、14 个 forward examples、5 次 propose 加 1 次合并求解；不同原 unit rows 仍只有四个。这些 propose / merged 数量只计算 ridge 读出求解。原 BatchedFlow 的每步还调用 matrix exponential 和 continuation-value 线性求解，快照校验包含 Cholesky；完整原 wall / cost 日志覆盖这些工作，不能把没有 BP 写成整个学习系统没有其他数值求解。新 source 的真实 Rust consumer 和生产采用属于后继接口，不能由本目录的有理数复核替代。
