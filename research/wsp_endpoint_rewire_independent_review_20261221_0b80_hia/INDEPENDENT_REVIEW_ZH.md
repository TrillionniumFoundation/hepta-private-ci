# 终点语义重接：独立数学与源码审阅

日期：2026-12-21。审阅者：本轮 HIA/runtime 独立审阅分支。

**结论：A 的收益恒等式、完整二元支付的一阶随机占优结论，以及精确归一化后的后验 L1 界，在正文声明条件下成立。A/B 的概率索引、固定终点和合法动作语义与原源码一致。** 本审阅补充 STOP 剩余子分布、正成本下均值与尾部风险的分离，以及浮点质量未精确归一化时的事件误差公式。未修改冻结候选、概率域或运算次序。

本审阅新增候选前向、父 Actor、DP、拟合、梯度步骤、新世界和原生 HIA 调用均为 **0**。这是数学与源码静审，不代替另行完成的 177 世界运行；241 个历史世界在新数值环境中的重放也是另一事件。

## 1. 审阅来源

所审正文：[NDU_Endpoint_Rewire_Proof_and_Error_Bounds_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/38815f206a1dc83e02c6d30a9dbb322208ba2c9e/research/wsp_action_support_ceiling_20261221_0b80/NDU_Endpoint_Rewire_Proof_and_Error_Bounds_ZH.md)，Git blob b3246708cc523512b8ed6603312f7d2cf59ee18a。

原合同：[SEMANTIC_ENDPOINT_REWIRE_PROTOCOL_20261221_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a21d788647629ca86f26c58f1435048d9d69b4e7/research/wsp_action_support_ceiling_20261221_0b80/SEMANTIC_ENDPOINT_REWIRE_PROTOCOL_20261221_ZH.md)，Git blob 8852ef8ba02a676e90d4fa4e64de647adcfbc8d1。

还完整读取了 ROG 上冻结的 candidates.py、study.py、数学合同和 FREEZE_RECEIPT.json，以及原 joint_deploy.py、joint_task.py；读取并核对原 value_core.py 与 E6 模型元数据。完整文件身份见同目录 REVIEW_IDENTITIES.json。冻结协议为 75,948 字节，SHA256 49d0b2e009d142420d3d3b22d4ddf5cd05945fd566c813a16bfdfbe9fdf74737。

E6 的实际元数据是 joint-policy-v1、family=renewal、n_grid=31、public_dimensions=43、head_dimensions=[85,48,4]。下文关于解析 bank 的核查针对这个 renewal 分支。

## 2. bank 索引、终点与观测时刻

原 represent 的三个绝对目标时刻为 min(tick+1,6)、min(tick+2,6)、6，每个时刻的阈值为 −0.5、0、0.5。所以 bank[7] 是第三个时刻、第二个阈值，即声明模型的 P(X_6>0 | 已完成观测)。

| 表示 | bank[7] 位置 |
| --- | --- |
| bank9 | 下标 7 |
| pub43 + mass33 + bank9 | X85[83] |
| Q6 + 2 个诊断 + mass33 + bank9 | F64 word 48 |
| 同一 50 字 little-endian 输出 | byte offset 384 |

candidates.py 的 offset 384 正确。READ 的观测属于完成边界 observation_tick；从当前 tick 向 6 预测只使用公开的 duration、drive 和固定表，不加入尚未发生的观测。提前提交时，目标仍是 deadline 6 的符号，不是当前符号。

原 legal 对每个非终止状态同时允许 SUBMIT_0/1。tick 6 时 continuation 不合法，但 STOP 仍合法。A 保留父 STOP；B 依原掩码重新比较全部 Q。解析读出仍只是固定模型的结果，不自动等于两套评估 law 的真实条件概率。

## 3. A 的同轨迹结论必须包含不提交路径

设父策略为 π。A 仅在 π(h)∈{4,5} 时重选提交标签；两提交动作均合法、立即终止，且费用不依赖标签。其余动作完全相同。

在同一环境随机性下，对提交前前缀逐步归纳：动作相同，转移与观测核相同，因此下一前缀也相同。故提交历史、提交时刻、此前任务费用及父模型调用次数的分布相同。新增分支的实际执行成本不因此为零。

令 ν(h) 为完整提交历史的到达概率，q_π(h)、q_A(h) 为条件正确率，则

\[
J(A)-J(\pi)=\int 2\{q_A(h)-q_\pi(h)\}\,\nu(dh).
\]

将错误多数方向改为真实多数方向时，单点改善为 4|p(h)−1/2|。严格根收益还需要正概率到达非平局纠正点。

ν 的总质量可能不足 1，因为父策略可能先 STOP。令 μ_0 为所有不提交路径的共同回报子分布：

\[
\mathcal L(R_\pi)=\mu_0+\int\mathcal L(R_\pi\mid h)\nu(dh),\qquad
\mathcal L(R_A)=\mu_0+\int\mathcal L(R_A\mid h)\nu(dh).
\]

必须保留这个共同剩余子分布。只把提交路径重新归一化，不能代替完整根分布；加回相同 μ_0 后，下面的一阶随机占优结论成立。

## 4. 完整二元支付的 FOSD 与 CVaR

固定完整历史 h，已付费用为 C(h)。两种标签的实际支付端点相同：

\[
r_+(h)=1-C(h),\qquad r_-(h)=-1-C(h).
\]

若每个相关完整历史均有 q_A(h)≥q_π(h)，A 只增加较高端点的概率。因此对所有阈值 x，F_{A|h}(x)≤F_{π|h}(x)。以相同 ν 混合并加回 μ_0，可得根回报一阶随机占优。

于是对所有期望存在的非递减效用 u，E[u(R_A)]≥E[u(R_π)]。令损失 L=−R，其分位数满足 Q_{L_A}(s)≤Q_{L_π}(s)，所以 0≤α<1 时

\[
\operatorname{CVaR}_{\alpha}(L_A)
=\frac1{1-\alpha}\int_\alpha^1Q_{L_A}(s)\,ds
\le\operatorname{CVaR}_{\alpha}(L_\pi).
\]

必须使用真实 ±1 二元支付。把 posterior-mean terminal reward 当作确定性支付原子，形成的是另一种分布，不能用于声称真实支付 CVaR 已验证。

“完整历史”要保留影响条件正确率与费用的相关信息。只有压缩状态上的均值改进，而费用相关信息已被丢失时，不能直接套用逐历史风险结论。该结论也不包含新增计算成本、复杂递归风险算子或真实交易支付。B 改变继续与终止规则，不能继承 A 的保证。

## 5. 正成本：均值严格提高，尾部风险仍可变坏

原文的 0<c<2 反例正确。进一步取 **0<c<1**：p=0.75，父提交 0，新策略提交 1，新策略额外支付成本 c。则

\[
E[R_\pi]=-0.5,\quad E[R_A]=0.5-c,\quad
E[R_A]-E[R_\pi]=1-c>0.
\]

取非递减效用 u(r)=1{r>1−c/2}。父越过阈值的概率为 0.25；新策略最高净回报为 1−c，仍低于阈值，概率为 0。因此即使均值严格改善，FOSD 也不成立。

父最大损失 1 的概率是 0.75；新最大损失 1+c 的概率是 0.25。因此对 **0.75≤α<1**，

\[
\operatorname{CVaR}_{\alpha}(L_\pi)=1,\qquad
\operatorname{CVaR}_{\alpha}(L_A)=1+c.
\]

这是完整分布的直接推导，不是新增数值实验。

若已有 |p_hat−p|≤ε，m=|p_hat−1/2|−ε>0 可以认证新方向。根下界 Σ_h ν(h)4m(h) 必须覆盖全部实际改变历史，不能遗漏未获证书或下界为负的改变点。每次父模型决策都执行额外门时，线性成本是 c_g E[N]；仅提交时执行的实现需要另一个计费权重。

## 6. 精确归一化后的后验 L1 界

令 μ、μ_hat 为精确归一化的非负向量，P、P_hat 为行随机矩阵，

\[
e=\|\mu-\widehat\mu\|_1,\qquad
\eta=\max_i\sum_j|P_{ij}-\widehat P_{ij}|.
\]

η 是最大行 L1 差，而非最大单元素差。随机矩阵的 L1 收缩和凸组合给出

\[
\|\mu P-\widehat\mu\widehat P\|_1\le e+\eta.
\]

likelihood 向量 ℓ、ℓ_hat 逐项在 [0,1]，ν=||ℓ−ℓ_hat||∞。令 u=(μP)⊙ℓ、v=(μ_hat P_hat)⊙ℓ_hat，则 δ=||u−v||1≤e+η+ν。

若 Z=Σu≥ζ>0 且 Z_hat=Σv>0，由

\[
\frac uZ-\frac v{\widehat Z}
=\frac{u-v}{Z}+v\left(\frac1Z-\frac1{\widehat Z}\right)
\]

及 |Z−Z_hat|≤δ，

\[
\left\|\frac uZ-\frac v{\widehat Z}\right\|_1
\le\frac{\delta+|Z-\widehat Z|}{Z}
\le\min\!\left(2,\frac{2(e+\eta+\nu)}{\zeta}\right).
\]

原文的常数 2、分母及分解均正确。若 e+η+ν<ζ，可直接推出 Z_hat>0；否则必须独立检查它。undefined normalization 不能作为“误差最多 2”处理，也不能偷偷 clip。

如果 likelihood 是可能大于 1 的密度，需换成例如 δ≤M(e+η)+ν，其中 M≥||ℓ||∞。无新增观测的后续传播每步增加其最大行 L1 误差。两个精确归一化分布之间的事件概率差才可界为 L1 差的一半。曝光样本的最大误差不构成未来统一 ε 或 ζ 证书。

## 7. 非精确归一化浮点质量的事件误差

原文第 6 节提醒了归一化数值误差。这里给出实际使用时需要的具体公式。

令 p 为精确归一化概率向量，q 为有限空间中的浮点质量向量，各坐标解释为精确二进制值。设

\[
D=\|p-q\|_1,\qquad \rho=\left|1-\sum_iq_i\right|.
\]

对于任意事件 E，

\[
\left|\sum_{i\in E}(p_i-q_i)\right|\le\frac{D+\rho}{2}.
\]

证明：差向量的正部、负部总质量分别为 a、b，则 D=a+b、ρ=|a−b|；任意事件差位于 [−b,a]，最大绝对值为 max(a,b)=(D+ρ)/2。选择全部正差或全部负差坐标可达到这个界。

**仅当 ρ=0 时才能直接恢复 D/2。** 反例 p=(1,0)、q=(1−ε,0)，0<ε<1：L1 差为 ε，第一坐标事件的差也为 ε，并非 ε/2。

若实际事件读出还进行浮点求和，该求和相对精确坐标和的误差证书是 ε_sum，则

\[
|p(E)-\operatorname{fl}(\sum_{i\in E}q_i)|
\le(D+\rho)/2+\epsilon_{\rm sum}.
\]

若已知精确模型后验误差 E_model 和实现向量误差 ε_vec，可取 D≤E_model+ε_vec，再单独界定 ρ、ε_sum。若直接持有最终事件标量数值误差 ε_event，则使用 E_model/2+ε_event 更直接。

这里 D、ρ、Σq 必须是数学精确量或经认证的区间界，未界定误差的浮点 sum 不是严格证书。负质量及域外概率继续依原合同失败。这个补充没有给 A/B 增加 renormalize、clip 或任何新操作。

## 8. 冻结程序的静态结论

candidates.py 要求完整 400 字节父输出、六个有限 Q、原 first-legal argmax 身份一致，以及有限且位于 [0,1] 的 p。A 在父提交时检查双方合法；B 显式执行一次乘 2 和两个分开的减法，验证 Q0..3 字节不变。argmax 只在严格大于时更新，保留第一合法动作的平局规则。源码未发现具体索引或语义 blocker。

study.py 在评估 law 循环之前构造候选；apply 只接收父输出、父动作和掩码，没有 oracle、R3 或真值参数。其后分别计算父策略、A、B 的两 law DP，检查 A 全状态 calls/continuation、根前向 occupancy/费用与终点收益加权恒等式。B 完整独立求值。

原 value_core.py 将保存 F64 字解释为 Fraction，并以精确行总质量归一化 continuation 边，这是既有冻结评估合同。terminal reward 保留原均值奖励字。study.py 没有调用旧 core 中把均值奖励当支付原子的 CVaR 例程，因此不能、也没有用那个例程冒充真实支付风险资格。

continuation 表示继续决策次数，不是实际墙钟秒数。共享构造循环的总 CPU 不是 A/B 各自的部署价格；break_even_per_call 仅是假设额外每调用价格下的阈值。回执中的代表性 gradual-underflow probe 也不能被扩写成全部 IEEE 异常模式资格。

## 9. 审阅边界

核心证明成立，本审阅把三个数学边界写得更明确。它允许按冻结合同解释实际运行结果，不构成提前采用 A/B。任何域外概率、输入身份失败、数值失败或负收益都应保留。

原 LP 的 Fresh64 拒绝结果不变，已完成的原生 HIA 通过不等于模型采用。没有通过本审阅更改候选、后选样本、重跑旧原生事件，或把 241 个历史世界重放冒充新独立样本。
