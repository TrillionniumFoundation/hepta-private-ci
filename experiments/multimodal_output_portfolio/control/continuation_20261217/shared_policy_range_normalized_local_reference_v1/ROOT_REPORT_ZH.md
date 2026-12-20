# 原质量门不变的 range-normalized 共享策略：实际结果

## 结论

本次独立 CPython 3.12.16 本地参考训练正常 exit 0，五原件 963,031 B 已完整读取并逐字 Git 回读。两目标各 96 次 Adam 更新及八项梯度检查完成，但两个目标各自全部 97 个保存迭代都未达到原质量可行门；按冻结规则保留 final96 诊断候选，未采用。

归一化 mean 候选的 reference F32/Hamilton 原质量约束通过 21/32，implicit 候选通过 24/32。旧 raw 两候选均为 29/32。这些通过数和连续目标值共同说明，尺度调整未闭合约束可行性。不能从失败推断连续共享策略类不存在可行点，也不能以接近 incumbent 的目标值作为接受标准。

实际记录：[ROOT_NORMAL.json](ROOT_NORMAL.json)、[RESULT.json](actual_local_normalized/RESULT.json)、[CANDIDATES.json](actual_local_normalized/CANDIDATES.json)、[完整轨迹](actual_local_normalized/TRACE.json)。源码和入口在同目录固定。

## 固定方法与比较

原32个 κ、原677d生成器、原95899底线来源、8个训练输入、完整73叶支持、115个共享参数及初值均不变。对每个请求×模态，精确计算 s=max Q−min Q；正s时先在 Fraction 内形成 a_i=(Q_i−κ)/s，再转一次float。新 L=(1/8)Σ_c[U_c+Σ_m λ_cm E_μ(a_i)]，普通质量以物理 law 聚合；递归效用的梯度及原 q=1/16+11 softmax(1.5tanh)/16 不变。

正s的精确可行集不变。归一化 dual 更新 clip(λ−4Cn,0,128) 在原单位对应 cap128/s、residual step4/s²；这是新的预条件器和乘子限制，不能称原 cap128 的等价轨迹。恒定质量行先精确核原κ，满足后作为与参数无关的项处理。选择依然使用原 raw 门（非完整支持保证行 margin≥1e−10），整数评价之后不重选。

| 实际参考 law | mean | recursive mean−Var/4 | implicit cubic |
|---|---:|---:|---:|
| 原可行 D16 incumbent | 0.7223275422202278 | 0.7213766511425809 | 0.5935079128068687 |
| normalized mean 的 final96/Hamilton，未合格 | 0.7223270788746845 | 0.7213761809228079 | 0.5935075471312572 |
| normalized implicit 的 final96/Hamilton，未合格 | 0.7223273122995124 | 0.7213764214025237 | 0.5935077344917651 |

表中为固定八个训练输入的平均参考效用；不是自然测试集性能、实际 Torch 结果或总体最优界。完整原有理质量 margin 和负行保留在 CANDIDATES 与 ROOT_NORMAL 中。两个最终候选分别有11条和8条负质量行；没有把这些行删除或提高容忍度。

## 实际计量和接线边界

正常终态 chunk8a8d37/exit0；CPU6.041952521秒，从真实 Linux birth 计 wall6.191532547秒。完成227 cohort、16,488次参考节点policy、1,888次根递归评价、192次Adam、6,144次dual行更新、16次中心差分函数评价、144次候选整数分配。八项方向导数的最大绝对差为5.039633640957497e−12，固定阈值5e−8，全部通过。检查项79,494包含格式、身份和算术谓词，不是独立数据样本。

实际 CPU45/46秒、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单CPU亲和及nice15均记录；应用工作限仍32CPU/45wall，入口另在228次cohort前拒绝。未宣称独立cgroup或父进程总资源保证。输入、源、入口及合同工作后全文身份不变。

保存的 dual 最大值 mean=24.35077944264921、implicit=21.096165362119137，均未触及128；两条轨迹均未触及参数梯度裁剪。故本次失败不能解释为这两个 cap 已打满。TRACE没有保存每次32个Cn或完整mass，独立保存件审计不能将 raw C/s 逐字冒作原centered-float Cn；后续核验将明确这项记录边界。

## 后续具体问题

首先区分原κ的精确可行性、κ+1e−10选择门的可行性，以及115参数共享类的表达能力。每节点概率可行或一个 occupation 外包可行，都不等于一个共同参数向量能实现全部节点。完成必要外包和原incumbent可行见证后，再设计保留质量约束的控制层或新的训练更新。

Colab 上另一个已正常分配和绑定的任务 d49efbb8-9350-4a08-a9d5-4756bb240227 当前为 RECONCILIATION_REQUIRED/FileNotFoundError；submit_attempts=1，是否执行停止尚未证实。此本地结果是事前冻结的同Python方法对照，不替代云任务记录，不重放未知云执行。实际Torch节点、完整checkpoint、外部质量验证及部署均未通过本阶段宣告。
