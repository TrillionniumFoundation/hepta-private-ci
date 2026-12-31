# 联合分布误差的有限 NDU 传播界与精确参数推导

本阶段完成有限 count-law NDU 的联合分布误差推导、两份独立数学审阅，以及一次固定参数的 Fraction 精确代数执行。结果说明：即使原生求解器的数值误差已受控，真实联合转移分布的误差仍会进入完整策略损失。当前没有测得或拟合这个分布误差，也没有进行采样、神经网络调用、native 调用或训练。

## 已完成的内容

[THEORY_ZH.md](THEORY_ZH.md) 给出负值域中的单调性、逆映射收缩、联合总变差 Lipschitz 常数、有限时域传播和完整反馈策略损失界，并给出边际相同而联合风险不同的反例。[DOMAIN_INVARIANCE_ADDENDUM_V1_ZH.md](DOMAIN_INVARIANCE_ADDENDUM_V1_ZH.md) 补充非正成本 rate 的值域不变性充分条件。

两份独立审阅分别保留在 [NDU_KERNEL_ERROR_SOURCE_REVIEW_V1.json](reviews/NDU_KERNEL_ERROR_SOURCE_REVIEW_V1.json) 和 [NDU_KERNEL_DOMAIN_ADDENDUM_REVIEW_V1.json](reviews/NDU_KERNEL_DOMAIN_ADDENDUM_REVIEW_V1.json)。原理论与候选文件里的“等待审阅”“未执行”等字段属于执行前冻结记录，保持原字节；实际执行状态由本 README 和原始运行回执说明。

## 固定参数与实际精确输出

输入 [DECLARED_PROFILE.json](DECLARED_PROFILE.json) 固定五个 binary64 字：Delta=1、rho 对应 0.02、lambda 对应 0.005、beta 对应 0.1、M=4，时域 H=36，示例生成模型误差预算为精确有理数 1/100。计算先解码这些浮点字，再转换为精确 Fraction；没有把 rho、lambda、beta 替换成理想十进制有理数。

完整分子、分母和整数向外取整区间保存在 [DERIVED_PROFILE_BOUNDS.json](actual/DERIVED_PROFILE_BOUNDS.json)。下面显示原件的十二位小数包围区间。

| 量 | 下界 | 上界 |
| --- | ---: | ---: |
| 逆映射收缩常数 C | 0.985221674876 | 0.985221674877 |
| 联合分布常数 L_P | 4.800000000000 | 4.800000000001 |
| 36 步生成策略误差的统一 TV 乘数 B | 265.542569384165 | 265.542569384166 |
| 示例 0.01 预算对应的充分统一 TV 半径 | 0.000037658745 | 0.000037658746 |

这里 C=1/[1+Delta(rho-lambda)]，L_P=M+beta M²/2，B=2 L_P sum(C^k, k=1…36)。在共同合法状态动作及支持、共同不变域、统一联合 TV 误差不超过 eta、rate 与终端误差均为零的条件下，完整生成策略损失不超过 min(M, gamma+B eta)。gamma 是拟合模型中完整已选策略的数值与求解误差，必须另外保留。

表中最后一行只限制 B eta 这一项。它既不是实测 eta，也不是包含 gamma 的总损失 0.01 保证；没有从示例预算反向标定真实模型。仅当 setup 映射和费用也完全相同时，才可再应用共同 setup 的收缩。不同求解器的实际规划费用需要单独比较。

## 值域补充的范围

对全部联合概率向量，若终端值在 [-M,0]、rate 在 [-R,0] 且 R≤rho M−lambda log cosh M，则有限递推保持这个域。更强但便于有理数检查的条件为 R≤(rho−lambda)M。

补充文稿另行明确假设 R=rho，结合 M=4 和声明浮点字的精确关系 rho=4lambda，得到余量 2rho>0。原五字输入没有 R 字段，原 Fraction 脚本也没有输出这个余量。该补充是一个独立的数学论证，不能写成此次脚本计算了 R 或测得了真实 rate。

## 实际执行与原件

唯一科学执行为 ROG durable job 1a2c325f8f4-49c7-19159，权威终态 succeeded、exit 0。子进程实际 affinity 为一个 CPU，RLIMIT_AS 为 134217728 字节，科学墙钟上限 10 秒；外层 H job 请求 100% CPU 和 128 MiB 进程树内存上限。实际观察到的 cgroup 字段、子进程限额和峰值 RSS 均保存在原件，不用请求值替代观察值。

科学子进程及其启动、收尾耗时 0.033404062 秒。四个输出的精确分子分母、十二位整数区间、输入摘要和零采样/零模型/零 native/零训练标记均通过执行后的完整性检查；冻结源在执行前后逐字相同。这些检查不构成新的经验置信结论。

- [RUN_RECEIPT.json](actual/RUN_RECEIPT.json)：源身份、实际退出、耗时、资源与输出身份。
- [CHILD_RESOURCE_LIMITS.json](actual/CHILD_RESOURCE_LIMITS.json)：子进程执行前实际限额读回。
- [HEPTA_STATUS.json](actual/HEPTA_STATUS.json)：正式 durable 终态。
- [EXECUTION_WRAPPER.py](actual/EXECUTION_WRAPPER.py)：本次资源和取证包装；原科学脚本未改动。
- [PUBLICATION_MANIFEST_V1.json](PUBLICATION_MANIFEST_V1.json)：本次公开文件逐项身份与原件位置。

## 尚未识别的量

真实联合分布误差、抽样协议是否满足固定计数和条目内独立同分布、encoder 是否构成充分状态、用户质量偏好的尺度、未建模失败和物理时间，都没有被此次代数计算闭合。原文的有限支持 Hoeffding 并集界只能在其预声明支持、表和采样条件成立时使用；不能据零观察或小训练损失填造 eta。

本阶段的公式针对已定义的有限递推，不声称连续时间 BSDE 收敛、全局最优神经训练或真实多模态生成质量优势。原始文献链接及所用范围保留在理论文稿；第三方 PDF 没有复制进仓库。
