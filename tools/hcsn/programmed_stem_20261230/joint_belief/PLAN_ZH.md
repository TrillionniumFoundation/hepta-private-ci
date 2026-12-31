# 在固定 354 条约束下给 HCSN 和 EWMA 增加信念列

## 问题与事前约定

读过主线 [24 维不可达结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/30077adfcd810b489d35fe3112b30c103978d5f1/tools/hcsn/task_margin_edit_20261230_r3/REACHABILITY_RESULTS_ZH.md)、[条件诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/63013c416ce53a464de2d071e6891b1d03b87e1d/tools/hcsn/task_margin_edit_20261230_r3/CONDITIONING_RESULTS_ZH.md) 和 [信念列提案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/63013c416ce53a464de2d071e6891b1d03b87e1d/tools/hcsn/task_margin_edit_20261230_r3/BELIEF_STATE_PROPOSAL_ZH.md)。旧对偶见证不能直接移用，新列本身也不满足旧约束。现在检验增加列后是否真的存在预算内字段。本项只做已见训练诊断。结论不扩展到未观测的历史、先验统计门或全部任务。

- 使用 [固定 R2 包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip)，SHA256 7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9。只读 results/TRAIN_EPISODES.jsonl.gz 及 results/FIELDS.npz 中两个原始 prior。先前确认归档及训练行格式。384 行，192 对。新增一列为已存 unknown_bayes 终端分数。递推它需要额外 12 假设的状态。本项没有重新执行核心或训练生成器。
- 沿用两个原先修复集，四个种子 12010000、12010004、12010007、12010010 的八行要求真实标签。90 个原正确静态行与 256 个动态行保护原预测符号。未选静态旧错无约束。修复边际 0.0001，保护边际为 0.0001 和旧分数绝对值 5% 中较大者。直接使用旧记录锁定行号、符号、边际及前 24 个尺度。按旧代码复算并核对。信念权重初值为 0，尺度取本列训练均方根，平方根内下限 1e−12。有效权重为两个 F32 类行之差。变化预算是各坐标尺度乘有效权重变化量绝对值之和不大于 4。
- 主实验只做两次最小变化线性规划，各表示一个。每次 50 变量，要求 1.1 倍边际，绝对值上图表示 L1，无求解器内预算截断。CPU HiGHS 双单纯形，预处理、上下可行性容差 1e−9、最多一万次迭代、10 秒，steepest-devex。保留求解失败与全部过预算候选，不搜索目标、裕量或惩罚。结果写入居中的 2×25 小端 F32 字段，再由独立读方验证。另原样检查各 prior 和只读信念一列的实际效果。
- 对偶乘子截负为零，按所有 25 列最坏的尺度比与 1 取大者统一缩小。用有理数证明对原始边际的下界。若下界大于 4，判这组存储输入下实数线性字段预算不足。若实物 F32 的预算不超过 4 且每行精确点积扣除保守二进制 64 位读出误差后仍满足原边际，判构造可行。其余未决。先决条件是源、旧约束和维数一致。更换部署任务或放松逐行保护均须另列。

本轮不做独立泛化检验。后续新设计需单独冻结表征、额外状态、样本、预算、分割与代价。所有已见 TRAIN、开发和旧测试成绩不得重新标为新留出。
