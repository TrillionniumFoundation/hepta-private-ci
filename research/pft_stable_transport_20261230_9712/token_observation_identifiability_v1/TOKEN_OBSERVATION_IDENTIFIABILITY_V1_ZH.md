# 输入、最终 token 输出与参数场可识别性

本稿给出三个自包含命题。它讨论连续权重参考模型、离散存储和随机解码的不同观测合同，没有新增模型、求解器或实验执行。

## 1. 正间隔下，有限 greedy 输出在权重邻域内不变

**命题。** 设 U⊂R^P 为开集，P≥1，theta_0∈U。固定有限个 prompt、每个 prompt 的有限目标 token 序列（含约定 EOS）、确定的 body/cache 初态、tokenizer 和全部解码/停止规则。对每个目标前缀，各词表实际 greedy 比较分数 z_{i,t,j}(theta)（包含适用的 score processor）均为有限实数，并在 theta_0 附近连续。若每步目标 y 都满足全词表严格正间隔

m_{i,t,j}=z_{i,t,y}(theta_0)-z_{i,t,j}(theta_0)>0，j≠y，

另假设停止只依赖相同的已生成 token/EOS/步数与固定长度，或者所有相关前缀的其他停止判定在 theta_0 的某个共同邻域内恒定；在 theta_0，各 proper prefix 不提前停止且长度限制允许完整序列。则存在包含于 U 的 epsilon 开球，其内所有参数都产生相同的全部目标 token 序列。

**证明。** prompt、步数和词表有限，所以比较项有限。各连续 logit 差的正值均在一个开邻域内保持正；再与 U 及停止判定恒定邻域相交，仍含 theta_0 的一个开球。第一步的正间隔给唯一 argmax。若此前真实生成等于目标前缀，下一步输入和状态就是定义对应 logit 函数的条件，故归纳得到所有 token，最后按固定 EOS 规则停止。证毕。

因此这些有限 token 观测不能局部唯一识别连续权重：同一观测的参数集包含开球。此论证不依赖特定架构的置换或缩放对称性；即使固定这些对称性，只要剩余域为正维开集，结论仍成立。

**显式充分半径。** 若在已知半径 r_0 内，各 logit 有相对同一参数范数的已建立 Lipschitz 常数 L_j，则任取

0<epsilon<min{r_0, min_{L_y+L_j>0} m_{i,t,j}/(L_y+L_j)}

即可；还须把球限制在上述停止判定恒定邻域内。L_y+L_j=0 的比较不限制半径，内层索引集为空时其最小值取+∞。当前没有计算某个实际 LLM 的这些常数或半径。

这个命题要求严格正间隔，不涵盖所有 tie 点；观测完整实值 logit、hidden 或连续轨迹时，信息合同也不同。若参数变化影响程序路径、随机状态、量化、外部工具或停止条件，必须另核连续性及状态前提。

F32/BF16 参数域是离散集合。连续球含无穷实参数，不自动意味着球内有两个不同的可存储参数；须另外证明一个合法不同位模式落在球内。这种非唯一性也不妨碍选择满足目标的有效编辑。

## 2. 随机输出的正概率不等于参数真值

**命题。** 有限词表、tau>0 的标准 softmax、有限 logit，并且没有 top-k/top-p 截断或其他零概率屏蔽时，若固定目标的每个前缀在所有被比较参数点均允许继续，且最后按声明的 EOS 合法终止，则该目标序列在每个这样的参数点都有严格正概率。

**证明。** 每步 exp(z_y/tau)/sum_j exp(z_j/tau)>0，有限个正条件概率的乘积仍正。概率链式法则不要求各步独立。证毕。

有限次“该序列发生过”的观测，不能仅从可能性上排除其他全部有限 logit 参数。不同参数可以有不同似然；命题不声称分布相同，也不否定在可识别模型族和统计假设下用大量样本估计。截断采样的支持集需要另论。

## 3. FBSDE 正向唯一性不能替代未知系数反演

**显式反例。** 取 T>0、已知 a,b 和非零连续函数 h，满足 integral_0^T h=0。对任意实数 c 定义

theta_c(t)=(b-a)/T+c h(t)。

令

dX_t=theta_c(t)dt，X_0=a；
dY_t=Z_t dW_t，Y_T=g(X_T)，

其中 g(b) 有限。则 X_t=a+integral_0^t theta_c、Y_t=g(b)、Z_t=0 满足方程，并对所有 c 都有 X_T=b。

**证明。** 积分直接给 X_T=a+(b-a)+c integral h=b。常数 Y 与 Z=0 满足后向终端；在平方可积解类中，任何后向解都是常数终值 g(b) 的条件期望，Ito 等距再给 Z=0 几乎处处。给定确定 drift 后前向积分解也唯一。h 非零，所以不同 c 对应不同参数场。证毕。

这个退化扩散下的前后向系统足以否定“写成 FBSDE 并给两个端点，就一般唯一恢复未知 parameter field”的无条件命题。它不否定在额外可识别的系数族中建立逆问题定理。例如若要求 theta 是未知常数，就唯一得到 (b-a)/T；唯一性来自受限参数族和观测的组合。若完整光滑轨迹已知且 drift 就是 theta(t)，可由导数恢复沿时间的 drift；一般 theta(t,x) 在轨迹之外的值仍不受这一条轨迹约束。

**最小改动代表。** 给定 theta_ref∈L2[0,T]，在 integral theta=b-a 下最小化 half integral |theta-theta_ref|²，唯一解为

theta_star(t)=theta_ref(t)+(b-a-integral theta_ref)/T。

令 u=theta-theta_ref，c0=(b-a-integral theta_ref)/T，则 integral(u-c0)=0，故 integral u²=T*c0²+integral(u-c0)²；仅 u=c0 几乎处处时最小。这是指定 reference 与 metric 下的选择。同一端点不能证明未知历史参数恰好就是这个代表。

## 4. 对当前 Hepta 路线的含义

prompt 与答案给出行为约束。构造可执行编辑还需要父模型、可编辑支持、实际 feature、全部目标前缀、竞争分数、保护约束、目标度量和执行语义。

已发布的固定 body/untied head 结果将这些对象绑定为 DeltaW X=B。共享 Gram 的兼容性与最小范数公式解决这个指定构造问题；不能改称历史全权重恢复。以目标 token 的正间隔不等式为目标，通常比复制某个候选全部 logit 位移更直接；但两者的集合关系须在相同前缀、保护与预算下证明。

PFT 的优化器记忆、采样律、动力学与终端成本若已指定，可以定义受控边值问题。prompt 不是自动包含初始权重与优化器记忆的完整初态；答案 token 也不是自动给定的后向 costate 边界。每个研究实例须明确哪些对象已知、待设计或仅被观察。

已有衔接：

- [共享静态实现与最小 head 编辑证明](https://github.com/TrillionniumFoundation/hepta-papers/commit/2492b603c3731dd0de75b9986ae7cf504d490770)。
- [新增76列共同保护的 Schur 源](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7dd45d79122ae19cdd0793598ee369973e0c912a)。本稿不预写实际 rank、能量或成功终态。
- [目标 token 线性边界推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4620d0cf578a9778329fadec4ba44eaeae719370)。Root 已全文读其数学稿和独立审阅；没有因该阅读新增模型实验。
