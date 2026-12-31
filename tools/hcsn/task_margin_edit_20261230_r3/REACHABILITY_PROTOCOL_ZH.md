# 两个固定训练可达性探针：事前协议

## 身份与限制

本协议必须先与 reachability.py 一起发布，再运行恰两个 HiGHS LP：HCSN 一次，EWMA 一次。它们是上一轮训练诊断的有界后续，不是新留出面板。旧正式面板及八个开发失败均保持不变。

旧输入是固定提交 cd00163976b05174ff207b935dad3917942df479 的 Colab 实际结果包，已归档在 df3f58100c20be2fb38b35b4ebab4eda7898fa8b：

- 路径 tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip。
- SHA256 7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9。
- 只解码 results/TRAIN_EPISODES.jsonl.gz 与 results/FIELDS.npz；共 384 条训练历史、192 个独立镜像对。
- 旧测试结果已经被研究者看到，属于本方案的设计背景；不再称为未见测试。
- 不执行任何新的神经核心，不访问新种子，不拟合或筛选旧留出结果。

先前源码及开发结果固定于 cfd765bee95f5beff7a4985ab5b9d11f890d0e39。本协议不修改 guard.py、lp.py、development.py、test_margin.py 或先前八个结果。所用 24 维表示、F32 双行读出、训练 RMS 和旧 prior 均不变。优化器是 SciPy linprog 的 HiGHS dual simplex；零 BP、零梯度下降仍然包含优化计算。

## 选对规则与任务门槛

每种表示独立使用自身旧 prior 的实际 F64 双行分数和规则 score > 0 判正、其余判负。

静态训练共有 128 行，即 64 对。先把静态 seed 升序排序，只考虑含旧错误的完整镜像对，依次取前面的对，直到所选旧错误数达到 ceil(128/20)=7。不尝试另一组对，不以求解结果改顺序。每个入选 seed 的两行一起入选。

镜像两行不算两个独立样本。选择目标是以 128 行的准确率计达到至少 +5 个百分点；对称情况下取四个错误镜像对，修复八行，便是 +6.25 个百分点。实际种子、错误数、行 ID、约束和预定收益都在求解前输出并保存到结果。没有新的抽样置信区间或总体推断。

对约束行按下列唯一规则取目标符号及所需正边际：

| 行类别 | 目标符号 | 所需边际 mu |
| --- | --- | --- |
| 所选静态镜像对的所有行 | 真实训练标签 y | 0.0001 |
| 其他原本正确静态行 | 旧预测符号 | max(0.05 abs(old score), 0.0001) |
| 全部 256 条指定动态保护行 | 旧预测符号 | max(0.05 abs(old score), 0.0001) |
| 其他原本错误静态行 | 无约束 | 无 |

所选待纠错行不会再受到其错误旧符号的保护。其他未选错误行没有原本正确的标签可丢失，因此若所有命名约束满足，静态准确率至少增加所选错误数/128。保护动态旧预测意味着这些已记录动态行的分类正确数保持，不表示未见历史或闭环行为保持。

## 唯一 LP 与成本

令 H 为已保存的原始 24 维特征，S_j=sqrt(max(mean(H_j^2), 1e-12))，X=H/S。存储 prior 的有效单行权重为 w0=W0[1]-W0[0]，beta0=S*w0。对每个约束行，以目标符号乘 X 得到 A_x。

每种表示求一次：

    minimize sum_j z_j
    subject to A_x beta >= 1.1 mu
               z >= beta-beta0
               z >= beta0-beta
               z >= 0

共 48 个变量。1.1 是已固定的存储余量，不作调整。这里不把预算 4 放进 LP；报告最小浮点目标值与实际 F32 存储后的变化，再同预算 4 比较。这可以区分某次软损失目标没有选到修复、给定约束的预算不足，以及求解器没有可靠完成。该 LP 的目标值对应 1.1 mu；后面的严格下界只要求较弱的 mu，二者不得冒称同一个精确最优值。

求解器设置沿用冻结 lp.py：method=highs-ds，presolve=True，maxiter=10000，time_limit=10 秒，primal_feasibility_tolerance=dual_feasibility_tolerance=1e-9，dual steepest-devex。求解后不重试，不改边际，不加候选。报告状态、迭代次数、约束违反量、耗时及实际 LP 调用计数。外部整个进程限时 60 秒；若中断则保留实际部分结果，不能称恰两个完成。

既有成本为五次小型手写测试 LP、八次旧训练开发 LP；本协议新增最多两次 LP。没有任何新神经核心调用。本协议不触发原计划 452,226 次核心调用的正式面板。

## 实际 F32 候选的条件

最优 beta 若可用，以 W[0]=float32(-beta/(2S))、W[1]=float32(beta/(2S)) 实际存储。guard.py 对存储后的两行、原始 H、目标符号和 mu 执行：

- 以精确有理数计算 sum_j S_j abs((W[1]-W[0])_j-w0_j)，要求不超过 4。
- 对每条存储特征计算精确点积，并覆盖两行 F64 点积及相减的舍入误差，证明实际计算分数的有符号下界至少为 mu。
- 核验实际 F64 分数落在该误差区间；报告符号变化和训练准确率。

这些是固定存储数据、round-to-nearest、无溢出且渐进下溢等已声明浮点前提下的条件。它们不是神经特征生成误差界、未来任务保证或语义保证。存储后的候选即使改变预算或保护行，也照样保留为失败，不替换 prior 部署。

## 可独立检查的预算下界

HiGHS 的浮点 infeasible 状态只作为求解器状态。只有以下可独立核验的不等式，才支持限定范围的“预算不足”结论。

令 A 为目标符号乘原始存储 H，c=mu-A*w0，考虑更弱的精确实数问题：

    c_star = inf_delta sum_j S_j abs(delta_j)
             subject to A delta >= c.

其可行对偶量 lambda 满足 lambda>=0 及 abs(A^T lambda)_j<=S_j，于是

    sum_j S_j abs(delta_j)
      >= delta^T A^T lambda
      >= lambda^T c.

从浮点 LP 的命名约束边际取得候选 lambda=max(-marginals,0)，不再调用求解器。把所有已存 F64/F32 数视为精确二进有理数，以 Fraction 计算

    t=max(1, max_j abs((A^T lambda)_j)/S_j),
    lambda_bar=lambda/t,
    L=lambda_bar^T(mu-A*w0).

逐项精确检查 lambda_bar>=0 和 abs(A^T lambda_bar)<=S。结果记录未归一化候选、完整约束行号/符号/mu/RMS，以及 t 和 L 的精确分数。第三方可直接重建 A 和 prior 核验，完全不必运行 LP。

若 L>4，便证明：对这些固定存储行、这组预先选定的待修复镜像对和保护约束、这个 RMS 加权 L1 预算，不存在满足要求的实数读出；因 F32 读出属于实数候选，此结论也覆盖 F32。它不排除另一组 +5pp 修复行、允许少量动态标签变化、不同表示/状态、不同预算或未见任务。若 L<=4，不能反向声称预算内可行；需要实际候选通过存储保护。

## 可复现入口

在完整仓库根目录，以已发布的本协议/source commit 替换 SOURCE_COMMIT：

    HCSN_EXECUTION_PROVIDER="named CPU host" python -B -m tools.hcsn.task_margin_edit_20261230_r3.reachability \
      --archive tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip \
      --output-directory /new/output/path \
      --source-commit SOURCE_COMMIT

依赖：Python 标准库、NumPy 2.3.5、SciPy 1.16.3，加本目录 guard.py、lp.py、reachability.py 和本协议。开发主机 Python 3.14.4；实际版本与源 SHA256 必须进入结果。源码和协议先发布再执行。新目录必须不存在；不覆盖旧结果，不把云发布/归档开销混为科学核心计算。

