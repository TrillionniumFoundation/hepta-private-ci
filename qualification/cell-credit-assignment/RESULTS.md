# 候选信用分配：冻结合成实验的本地结果

## 结论与证据身份

本次预注册比较只在 `context_reversal` 环境获得正向证据：12/12 个条件的 36 条件家族 Hoeffding 下界为正。`aligned` 没有增益，`hidden` 没有正向信号。结果支持这套合成分布中的**上下文风险关系表达能力**；同假设的 monolithic control 与 shared scorer 在全部 294,912 个物理动作比较中一致。

冻结源码提交为 [`95e88e40dcbc375885025ee0b2d429dcc5e333ca`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/95e88e40dcbc375885025ee0b2d429dcc5e333ca/qualification/cell-credit-assignment)。原始 `PROTOCOL_MANIFEST.json` SHA-256 为 `f29d52bd5493022963ec4fe19c3ed3dcb1ee86013bc471961624ca890e355977`；其中四份源码的字节摘要已与该 Git 对象及当前文件交叉核对。
本地运行依据这些冻结文件完成一次固定协议执行；本次整理只读取、核对、归档已有输出，没有新样本、重新拟合、选种子或改协议。Git 推送先后及独立 provider 身份须由其原始记录证明，文件哈希本身不证明时间先后。

- 36 个条件：3 个生成环境 × 12 个固定种子；每个条件 512 条训练记录及 8,192 个确认行。
- 共 **18,432 个实际被 logger 选择的训练标签**、**294,912 个确认行**；同一确认行被六个冻结策略共享，不能扩计成六倍独立样本。
- 每条训练记录只有被选择物理候选的 failure。确认阶段模拟两个候选的潜在结果，供已冻结策略直接评估；这些确认标签没有进入拟合。
- 原 `SUMMARY.json` 记录 Python **3.12.16**、NumPy **2.3.5**，整体 wall **6.028586135 秒**、CPU **5.973273379 秒**。这是该本地进程的计时，未测量完整 agent 成本、云端账单或 GPU 能耗。

## 六个固定 arm 的结果

下表为各环境 98,304 个确认行的合并成功率（%）；跨种子合并数值只作描述，正式推断仍逐条件进行。

| 环境 | parent | raw positional | symmetrized positional | shared linear | shared context | monolithic context |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| aligned | 66.891479 | 66.620890 | 66.891479 | 66.891479 | 66.891479 | 66.891479 |
| context_reversal | 52.591960 | 52.111816 | 51.792399 | 52.591960 | 63.572184 | 63.572184 |
| hidden | 50.165812 | 49.954224 | 50.116984 | 50.124105 | 50.095622 | 50.095622 |

在 reversal 中，shared context 为 **62,494/98,304**，symmetrized positional 为 **50,914/98,304**，描述性差值为 **+11.77978515625 个百分点**。aligned 二者均为 **65,757/98,304**；hidden 分别为 **49,246/98,304** 和 **49,267/98,304**，差值 **−0.0213623046875 个百分点**。

shared context 与 monolithic context 使用相同六维特征、相同 prior-centered ridge 目标及 λ=1，分别由正规方程与独立构造的增广最小二乘求解。最大系数差为 **6.994405055138486×10⁻¹⁵**，全部确认行上的物理动作差异为 **0**。该控制支持两条实现对同一假设的数值一致性。

raw positional 的物理动作换序违例数分别为 **10,713 / 57,507 / 79,649**（aligned / reversal / hidden，每项分母均为 98,304）；其他五个 arm 均为 **0**。消除显示位置依赖不等于获得缺失的信息或正确的上下文排序。

## 唯一正式比较与家族误差界

每个预注册条件只正式比较 `shared_context success − symmetrized_positional success`。同一确认行的配对差 \(D_i\in[-1,1]\)，策略冻结在确认行生成之前。独立行假设下，对 36 个条件作单侧 Hoeffding 与 union bound：

\[
\epsilon=\sqrt{\frac{2\log(36/0.05)}{8192}}
=0.040078204836695885,\qquad L=\bar D-\epsilon.
\]

半径是 **4.00782048367 个百分点**。union bound 不要求 36 个条件之间独立，但需要条件内行假设和预先冻结。下界针对生成器分布下这些已冻结策略的条件差异。

| 环境 | 正下界条件数 | 12 个条件的下界范围（百分点） |
| --- | ---: | ---: |
| aligned | 0/12 | −4.007820 至 −4.007820 |
| context_reversal | 12/12 | +6.563469 至 +12.276359 |
| hidden | 0/12 | −4.740242 至 −3.507332 |

未增加其他正式 contrast；有利种子数量、六个 arm 之间的其余比较、换序指标、regret 与计时均是描述性结果。36 个条件仍来自一个受控生成器，不代表 36 个独立现实任务来源。

## 表示差异为什么决定了 reversal 的可学习性

写两个 positional head 为

\[
h_j(l,r,c)=a_jl+b_jr+d_j(l-r)+u_j(c)+v_j,\quad j\in\{0,1\}.
\]

对称读出给左、右物理候选的分数分别为
\(S_L=[h_0(l,r,c)+h_1(r,l,c)]/2\)、\(S_R=[h_1(l,r,c)+h_0(r,l,c)]/2\)。相减恰得

\[
S_L-S_R=\tfrac12[(a_0-b_0+2d_0)-(a_1-b_1+2d_1)](l-r)=k(l-r).
\]

上下文项及截距全部消去，且 \(k\) 与 \(c\) 无关。因此这个 symmetrized positional readout 的风险排序无法随上下文反转；六维 contextual scorer 可表示每个上下文各自的风险斜率。协议预先公开了这一假设类差异，正结果应解释为这项受控表示机制的证据。
不同 arm 同时改变参数数目、样本共享和拟合路径，因此本实验没有分离它们各自的因果贡献，也没有进行参数预算或完整成本匹配。全部 arm 已将标签绑定到物理候选；没有单独的身份绑定消融，所以不能据此估计候选身份本身的因果收益。

## hidden 的无可见信息结论来自生成机制

hidden 每行的 latent flip \(U\sim\operatorname{Bernoulli}(1/2)\) 与可见风险、上下文、身份及过去训练独立，且同一行两个候选共享该 flip。任意仅使用这些可见信息的冻结策略选择 \(A\) 后：

\[
P(\mathrm{failure}_A=1\mid X,A)
=\tfrac12r_A+\tfrac12(1-r_A)=\tfrac12.
\]

因此所有这样的策略的期望成功率都是 0.5，任意两者的真实期望差为零。这个结论依据已知生成器，不能从有限样本“没显著”本身推出。这里可见条件期望 regret 对所有策略均为零；它不表示每次动作都成功，也没有使用看见 latent flip 的全知基准。

## 证据包、执行位置与结论边界

[evidence/local_run_01/MANIFEST.json](evidence/local_run_01/MANIFEST.json) 给出全部 SHA-256；[LOCAL_EXECUTION_RECEIPT.json](evidence/local_run_01/LOCAL_EXECUTION_RECEIPT.json) 是从原始本地输出核验生成的整理记录，不冒充独立云 provider receipt。
`SUMMARY.json`、`PROTOCOL_MANIFEST.json`、`ALL_MODELS_FROZEN.json` 保留原始字节。其余 144 个原文件按 36 个条件分别压缩，每包均含原 `training.jsonl`、`MODEL_FREEZE.json`、`confirmation.npz`、`RESULT.json`，保留 `环境/种子/文件名` 路径；最大包 **479,165 字节**，全部小于 1 MiB。归档及每个成员均重新计算 SHA-256，与原件和模型冻结引用核对。
原 `SUMMARY.json` SHA-256：`5e0903ca01d2f5838c5d3fc688430837213f6f04095a7c6c446264df59d794aa`。先验证 manifest，再把 36 包解压到同一个空目录并放入三份精确总表，即可恢复原 147 个文件。

本包是**本地完成证据**。归档时，原 Kaggle 作业的 HTTP/provider 状态由单独流程按原作业身份对账；本地完成不代表该云作业已完成。本包未填入云端成功或 GPU 执行声明。
该实验没有测量七类 Cell 的系统收益、完整 Hepta 产品学习、通用 RSI、身份绑定的独立因果效应或同预算成本优势；`production_adoption=false`、`independent_real_world_sources=0` 与原 summary 保持一致。
