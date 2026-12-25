# 已保存真实图的三硬预算上界

本目录在冻结时没有新 LP、DP、策略概率重放或模型调用。它复用原 known-law occupation 定理与六例精确资格，把稀疏来源适配到原 learned_exact 的 396 节点、437 条条件边和 1453 个合法动作变量。原 69,450 个线性系统不再运行。

## 数学对象与旧证据边界

每个占用变量对应一次合法决策，包括终止调用。继续列的流系数为当前状态 1 与各后继概率的负值；终止列只含当前状态 1。净奖励已在终点扣累计 fees，研究成本 c=1/100 另按每次调用扣一次。CVaR95 的 γ=1/4 对应 hinge 乘数 5。原 276 个 η 是全部保存终点损失原子，不增加阈值。

固定 η 的 LP 最大化 `(mean−5*hinge−.01*calls)−η/4`。约束为 mean≥原 E6 mean，calls≤原 E6 calls，hinge≤(C−η)/20。η>C 必不可行。已保存旧 Uη 是同一 Fη 的无约束上界；其来源仍是原 exact DAG 执行，而不是本轮重新证明所有 Bellman 值。

下界事先固定原 safe.policy。它在根立即 submit，精确旧 PMF 必须逐分数等于本图根终点分布，且三预算全部通过。无根据本轮 LP 结果挑选下界。数值 primal 不被消费、不被归一化成控制器，不能把 upper refinement 称为可采用权重编辑。

任意 free y 与非负 u，令 r=c−Aᵀy−Dᵀu，ε=max(0,max r)。图的势 w=7−tick 满足每列 Aᵀw≥1 且 νᵀw=7，因此可行占用总量≤7。上界为 νᵀy+bᵀu−η/4+7ε，等价于把 free dual 修为 y+εw。新核逐列计算原有理数残差，不依赖浮点可行性容差。

## 有限提议与完整菜单

先保存全 276 行的旧上界或 η>C 排除，再处理 `Uη>固定 safe J` 的剩余阈值。每个 η 至多调用一次固定 HiGHS-ds。SciPy 的 `maxiter`、`time_limit` 和 marginal 语义采用官方接口，实际版本与返回迭代数记录；未返回时迭代数未知。参考：[SciPy linprog highs-ds 官方文档](https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs-ds.html)。数值后端只是建议来源，任何版本返回的有限字都必须经过同一 Fraction 核验。

原 399 个 F64 marginal 字先写入 DUALS.private.bin 并 fsync，之后取 y=−equality，u=max(0,−inequality)。只有原 1453 列全部通过、位长守卫未触发，才取 min(旧 Uη，新 corrected upper)。无 dual、数值失败或精确位长拒绝都保留旧 Uη。无论最终 gap 是否关闭，都报告所有未完成阈值，不能丢弃不利行。

`completed` 表示完整菜单已按约定处理，且每行有排除或有效上界。它不表示所有 LP 都数值求解成功，也不表示存在新的可接受策略。发生全局中断时，完整旧菜单仍是后备证据，`completed=false`，进行中调用与残差检查保留未知区间。

## 资格与成本

新增资格只验证表示：一个三节点有理图，三个 η 与四个固定 dual，12 次新 sparse 与原 unchanged dense 公式逐分数相等；另四个输入拒绝。图含终止、非平凡分叉、零概率、混合符号和 tick 势。它不调用 solver，也不重跑旧资格。

source CPU soft/hard=540/550 秒，alarm=570 秒，外层 wall=600 秒，单核、2 GiB、文件≤4 MiB、nofile64。worker CPU 到515秒后不再启动 η，以留出保存窗口。外层监督可以覆盖上传/准备，但不能改变此科学预算。没有依赖安装、自动重试、额外算法菜单或梯度训练。

每 η 原始 float 提议时间、exact 核验时间分别记；全 child 资源账另外保留 Python/导入/解包/IO。约束扫描与实际跳过数学零项的乘加计数分列。中断最后一个调用的未知区间不抹成零。

## 输出与执行边界

16 固定 JSON 分片，各18行、最大3.25 MiB；每行≤180,000字节。η 自身≤128bits，其余 Fraction≤65,536bits，用十六进制分子分母避免十进制转换上限。DUALS≤1 MiB，RESULT/SUMMARY各≤256 KiB，qualification≤64 KiB。20 个科学工件总上界56,164,352字节；加两个各4 MiB的最大 attestation 仍小于64 MiB。每片均小于 CPU600 的4 MiB单文件上限。

所有16分片必须收齐，空尾片也保留。完成必须同时满足进程0退出、RESULT=SUMMARY、completed=true、276行完整、各文件 SHA 一致。原子更名后的目录 fsync 失败可以留下未确认文件；这时不得依据内存计数或单个 success flag 接受。发生硬杀而没有最后回执时，按已保存 intent 记 unknown，不能重提同科学身份。

结果仅约束原单个旧图的 known-law 上界。未知 law 必须保持共同策略和完整概率合同；固定 η 的子问题 LP 强对偶不等于整个 CVaR 问题凸。177-world、未见样本、真实部署价格、非线性递归 NDU 与生产采用都不在此结论内。
