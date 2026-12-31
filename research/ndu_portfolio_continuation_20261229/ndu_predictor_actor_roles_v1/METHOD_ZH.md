# NDU 概率训练与组合控制：预测律和行动分布的接口

## 1. 需要解决的具体问题

全局 NDU 可以定义输出组合的控制目标，但用于该控制的环境预测律不能因为同样来自神经网络，就自动被解释为 NDU 最优输出分布。这个区别直接影响 encoder→HCSN/cell→多模态输出的训练方式：学习未来条件分布、按偏好选择输出、融合表示和分配计算预算是不同的接口。

当前固定仓库版本 31cc565db8e3afc0b1ce06525bc3ebc7bbc79505 的 HCSN HX/theta 字节集成已经报告：直接回归平滑硬标签的中心化 log 概率，再接 softmax，一般不恢复真实条件概率。其证明和实际 CE/MSE 对照见 research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md，Git blob 9ee069c8ee8a1bf1fe65a72fe8d8b594c03c6486。

本文件补充一个不同的障碍：即便使用原本严格适当的 log score，直接把它放进带正风险惩罚的 NDU 目标，最优报告概率一般仍不是环境真实条件概率。下面给出完整二分类证明。它不是否定风险敏感控制，而是确定哪些张量可以作为预测律使用。

## 2. 固定单上下文模型

固定一个已知历史 h。真实下一类别 Y 满足

\[
P(Y=1\mid h)=\pi,\qquad 0<\pi<1.
\]

一个概率头报告 q，分数为

\[
X_q=
\begin{cases}
\log q,&Y=1,\\
\log(1-q),&Y=0.
\end{cases}
\]

限定 q∈[epsilon,1-epsilon]，0<epsilon<1/2；它是输出合同的一部分，不用观察测试标签来改变。取 M>=-log(epsilon)，则 X_q∈[-M,0]。固定 Delta=1、beta>=0、rho>lambda>=0，并要求 beta M<=1、原闭盒和费用前提成立。

NDU 当前 backup 为

\[
U(q)=\Phi^{-1}\{F_\beta(q)-c\},
\quad
\Phi(u)=(1+\rho)u+\lambda\log\cosh u,
\]
\[
F_\beta(q)
=\mathbb E X_q-\beta\big(\sqrt{1+\operatorname{Var}X_q}-1\big).
\]

费用 c 与 q 无关。这是原 moment NDU 在 Delta=1 下的同一个风险项，因为 v/(sqrt(1+v)+1)=sqrt(1+v)-1。Phi^{-1} 严格递增，因此 q 的最大化等价于最大化 F_beta。固定的前置确定性 NDU 槽位和共同费用也不会改变这个 argmax。

记

\[
a=\pi(1-\pi),\qquad \ell(q)=\log\frac q{1-q}.
\]

于是

\[
\mathbb E X_q=\pi\log q+(1-\pi)\log(1-q),
\qquad \operatorname{Var}X_q=a\ell(q)^2.
\]

这些方差来自同一个真实类别 Y，不能把两个类别分数当成独立输出噪声。

## 3. 完整的一阶条件与唯一解

直接求导：

\[
F_\beta'(q)=
\frac{\pi-q-\beta a\ell(q)/\sqrt{1+a\ell(q)^2}}{q(1-q)}.
\]

令分子为 N(q)。其导数为

\[
N'(q)=-1-
\frac{\beta a}{q(1-q)\{1+a\ell(q)^2\}^{3/2}}<0.
\]

此外

\[
\lim_{q\downarrow0}N(q)=\pi+\beta\sqrt a>0,\qquad
\lim_{q\uparrow1}N(q)=\pi-1-\beta\sqrt a<0.
\]

因此在 (0,1) 内恰有一个驻点 q_beta，且 F_beta 在它之前递增、之后递减；这是唯一全局最大点。在合同区间内的最优点是将该点截到区间，而不是通过任意局部训练初始化选定一个等价答案。

beta=0 时 q_0=pi。如果 beta>0 且 pi>1/2，则

\[
N(1/2)=\pi-1/2>0,\qquad
N(\pi)=-\frac{\beta a\log(\pi/(1-\pi))}
{\sqrt{1+a\log^2(\pi/(1-\pi))}}<0.
\]

所以

\[
1/2<q_\beta<\pi.
\]

pi<1/2 时由对称性得 pi<q_beta<1/2；pi=1/2 时最优点仍为 1/2。只要真实 pi 位于合同区间内，上述偏移点也在区间内。

**结论：正风险惩罚将非均匀真实概率的最优报告向 1/2 移动。** 对最优 U 的外层精确求根、提高数值精度、增加模型宽度或改用 HIA，都不会消除这个目标诱导的偏移。

### 一个不依赖数值实验的反例

取 pi=3/4、epsilon=1/8、M=3、beta=1/10。由 log 8<3 可知分数盒合法，beta M=3/10<1。选任意满足原费用闭盒条件的 rho>lambda>=0，并令 c=0。则

\[
F_\beta'(3/4)
=-\frac{\beta\log3}
{\sqrt{1+(3/16)(\log3)^2}}<0.
\]

真实概率 3/4 甚至不是驻点。稍微减小 q 即提高 NDU 目标。这是一个固定解析反例，没有进行新的 candidate、root、训练或数据读取。

## 4. 这与“全局 NDU 训练”如何相容

Merton 类组合控制将环境回报律与按偏好选择的持仓区分开。本项目也需要保留这一区分：

| 对象 | 含义 | 合理的训练或验证义务 |
| --- | --- | --- |
| 预测律 P_theta | 给定完整允许历史后的环境/输出质量分布 | 固定 proper score、来源/版本绑定、条件校准误差 |
| actor 的分布 pi_phi | 在当前状态与预算下选择动作或生成路径的分布 | 固定全局 NDU 与真实费用约束 |
| critic V_psi | 同一冻结目标下的 continuation NDU | Bellman/BSDE 一致性、独立终值锚定及误差界 |
| 输出融合权重 | 同一次输出内的表示或解码混合 | 明确可执行含义、相关性和交付质量 |
| 资源配置权重 | 时间、MAC、内存、调用次数等预算份额 | 真实 owner 余额、动作可行性和计费 |

actor 可以有意选择保守的输出分布。这个选择本身并不错误；错误是把该 actor 分布同时标记为已经校准的真实环境预测概率，然后再用它构造 NDU 的“真实”条件核或置信范围。

全局 NDU 可以继续控制 representation、generation 和 compute choices，但预测头的校准资格必须独立保留。若共享 encoder 同时接受 actor 和预测损失，actor 更新会改变预测特征；不能只冻结预测头的最后一层就假定整个预测律未变。模型 generation、encoder、preprocessing、状态和条件银行应共同换代，并重新验证预测误差或使用有根据的漂移界。

可选的具体接口是：PERC/MEM 提供来源绑定状态；PRED 输出估计联合核及误差范围；CTRL 在该固定核下求值和选择；VERIFY 核对动作、预算、版本和结果；ACT 提交真实动作；LEARN 只能通过一次带新版本的候选更新改变上述对象。完整系统仍可由全局 NDU 评价候选版本的端到端收益。

这个接口不要求所有模块用彼此无关的训练。它要求优化器、评估器和执行器不要把不同数学对象混成一个张量语义。

## 5. 多模态推理中的直接含义

encoder 将 text/audio/image/video 变为 forward 初值后，状态仍需包含控制所需的记忆、可观测历史、已生成内容和剩余资源。它是否预测充分，要用该版本的允许历史和联合输出核证明或估计，不能由一个训练损失下降推出。

未来四模态的共同不确定性必须保留在 PRED 的联合核。若 image/video 来自同一 capture，应使用成对支撑；若 text/audio 共享语义，应明确共同隐变量、时钟和可见信息。把各模态独立估计概率相乘，会另行引入联合核误差；本文件的反例没有替代这一项误差分析。

现有 Copy15→Copy5 实现保持原成对条件银行，全部新值明确写 true conditional model error 为 null。本反例说明为什么不能通过“把银行头也用 NDU 训一下”就把 null 改成零。风险敏感表现和概率校准是需要分别测量的指标。

## 6. 下一次资格的固定问题

本证明不需要新的拟合实验才能成立。为验证接口实现，后续有限资格应检查：

1. PRED 与 actor 的类型、模型版本和字段不会互换；旧 actor logits 不能通过更名变成已校准预测律。
2. 在固定 pi=3/4 的二分类例子上，proper-score 最优点和 NDU 最优点被分别表示。解析导数符号可用独立区间算术验证，不以同一求解器自证。
3. 新模型/encoder 版本必须使旧条件银行或旧校准范围失效，除非已有明确覆盖该变化的漂移界。
4. 端到端对照保留同一原始数据、同一输出目标和全部成本，并分别报告 NLL/proper score、校准、实际任务质量和完整 NDU。

这些是下一版本的实现义务，不是本文件已经执行的测试。当前新增活动仅为纸面推导和当前源码/研究记录的只读审阅。

## 7. 来源与适用范围

- 当前 HCSN 集成的源与实验解释：research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md，Git blob 9ee069c8ee8a1bf1fe65a72fe8d8b594c03c6486。
- 当前两状态干细胞的输入、共享状态和数值头合同：research/hcsn_foundation_20261227/ARCHITECTURE.md，Git blob 40e49d663b5a80d398a42af2e0c891849b4b8cfb。
- 固定偏好与 critic 目标锚定已有推导：Git blob 12df9347dbc4853418e5256bb5ce792602506148。
- 当前 source review ref：31cc565db8e3afc0b1ce06525bc3ebc7bbc79505。

此处二分类定理针对固定上下文、固定真实 pi 和与 q 无关费用。它不是自然语言质量实验，也不证明所有风险敏感目标均不适当；其明确对象是原 moment NDU 对 log score 的组合。
