# 可训练生成时钟：跳转、等待与完整 NDU 梯度

## 问题与范围

本篇把已实现的有限离散轨迹梯度扩展到一个明确的新接口：控制器可以改变离散生成过程的跳转速率或计算时钟。连续时间链的 likelihood-ratio 方法已有成熟文献；这里的贡献范围是 Hepta 的生成、等待费用、停止与参数更新合同，不主张该统计方法首创。[1]

若一次实际生成器调用返回完整归一化的离散下一步分布，原训练的 token/actor score 仍适用。若接口改为“在这一时间窗口内以某速率发生一次生成事件”，路径 law 还包括未发生事件的概率。二者不能共用一个只记录成功 token 的 log-probability 字段。

以下先处理原仿射 NDU 可表示的有界路径收益。一般非线性递归 NDU 还必须微分其递归解，不能用本篇的路径公式代替 BSDE 敏感性方程。跳转时钟、壁钟执行时间和已支付计算费用是三个不同量；一个连续时间概率模型的速率不自动等于 GPU 吞吐量。

## 1. 完整路径密度与梯度

固定有限终点 T、有限 token 状态集与输入观测。参数 ψ 可以包括 encoder、生成器及一个可微的速率控制器。给定状态 x 和时刻 s，允许的跳转率为 qψ(s,x,y)，y≠x，总离开率为

\[
\lambda_\psi(s,x)=\sum_{y\ne x}q_\psi(s,x,y).
\]

在 ψ 的一个邻域内，允许边的支持不变，允许边的 q 为正；总率和 log-rate 导数有统一有界上界。q 对 ψ 可微，初始 law 有同样的固定支持与可微条件。若 encoder 是确定的输入条件映射，把它的参数依赖包含在 qψ 和收益中，不凭空给确定表示增加一个离散初态 score。

STOP 可作为真正的吸收状态；进入后总率为零、已交付候选固定。观察时域 T 固定，吸收后的继续等待不产生新事件或费用。暂不包含随参数移动的硬停止边界。

一条路径的跳转时刻为 0<t₁<⋯<tₙ≤T，状态序列为 x₀,…,xₙ。相对于固定的计数×时间测度，其密度是

\[
p_\psi(\omega)=\rho_\psi(x_0)
\left[\prod_{j=1}^{n}q_\psi(t_j,x_{j-1},x_j)\right]
\exp\!\left[-\int_0^T\lambda_\psi(s,X_{s-})\,ds\right].
\tag{C1}
\]

从而完整 score 为

\[
S_\psi=\nabla\log\rho_\psi(X_0)
+\sum_{j=1}^{N_T}\nabla\log q_\psi(t_j,X_{t_j-},X_{t_j})
-\int_0^T\nabla\lambda_\psi(s,X_{s-})\,ds.
\tag{C2}
\]

最后一项是生存概率的导数，包含每个实际等待区间以及最终未跳转区间。

令 Fψ(ω) 为同一实际轨迹的净收益，包含既定折扣、生成质量、等待与资源费用，并假定 Fψ 及其直接导数有界。则

\[
\nabla_\psi J(\psi)
=\mathbb E_\psi\!\left[\nabla_\psi F_\psi+F_\psi S_\psi\right],
\qquad \mathbb E_\psi S_\psi=0.
\tag{C3}
\]

证明：对 (C1) 直接取对数并求导得到 (C2)。总率上界使 N_T 的尾部受有限率 Poisson 计数控制；score 的范数至多随 N_T 线性增长，局部密度比的可积控制允许微分与路径积分交换。对积分 pψ=1 求导得到均值为零，再对 Fψpψ 求导得到 (C3)。若在事件或独立决策时点另抽样 actor 动作，还需加上每个真实 actor 选择的 log-policy score；不能把总率的生存项当作该项的替代。

可预测基线应乘完整补偿 martingale 的增量。设 b_s 由已观察历史决定、满足所需可积条件，则
\(\mathbb E\int_0^T b_s\,dS_s=0\)。
这里的积分指事件部分的补偿 score，初始项另计。若初始 law 也训练，初始 score 的基线只能依赖抽取 X₀ 前已有的信息；一般不能在看到 X₀ 后任取 b(X₀) 再从初始收益中扣掉。只把同一基线乘“已发生事件的 score”通常不再零均值。更新期间沿用固定合法支持；改变 rate 为零的边、硬菜单或停止边界须单独处理，不能跨越这些变化点仍声称同一光滑公式成立。

## 2. 漏掉等待项的解析反例

初始未完成，完成事件以 θ>0 的速率发生，之后吸收；期限 T，终端质量是是否在期限前完成。记 τ 为事件时间。则

\[
J(\theta)=1-e^{-\theta T},\qquad
J'(\theta)=Te^{-\theta T}.
\]

若只保留完成事件的 score 1/θ，会给出
\((1-e^{-\theta T})/\theta\)，在 θT>0 时严格大于真实导数。完整 score 为
\[
S=\mathbf1_{\{\tau\le T\}}/\theta-\min(\tau,T).
\]

把成功路径和没有完成的路径放在同一个 law 中后，
\(\mathbb E[F S]=Te^{-\theta T}\) 恢复。θ=T=1 时，事件项单独给出约 0.632121，完整导数约 0.367879。该偏差来自漏掉概率质量，增加样本数不能消除它。

进一步让实际运行期间按 c(θ)=c₀+κθ 收取费用，完成后停止收费：

\[
F_\theta=\mathbf1_{\{\tau\le T\}}-c(\theta)\min(\tau,T),\qquad
J(\theta)=(1-e^{-\theta T})\left(1-\frac{c(\theta)}{\theta}\right),
\tag{C4}
\]
\[
J'(\theta)=Te^{-\theta T}\left(1-\frac{c(\theta)}{\theta}\right)
+(1-e^{-\theta T})\left(\frac{c(\theta)}{\theta^2}-\frac{\kappa}{\theta}\right).
\tag{C5}
\]

直接导数是 \(-\kappa\min(\tau,T)\)，必须与完整 score 同时保留。费用未被算进“失败概率”后再扣第二次。对于 θ=T=1、c₀=1/4、κ=0，导数为 \(1/4+e^{-1}/2\)。

## 3. 精确有理数资格模型

为检查实现而不依赖模拟收敛，固定 N 个步长 h=T/N，每个仍活动的步以 q=θh 跳转完成，以 p=1−q 等待，且 0<q<1。第 k 步完成的概率是 p^(k−1)q；全程未完成概率是 p^N。该模型是预先声明的离散时间近似，并不把 q=θh 冒称精确指数等待概率。

第 k 步完成路径的完整 score 为
\[
S_k=\frac1\theta-\frac{(k-1)h}{p},
\quad S_{\rm none}=-\frac{Nh}{p}.
\]

活动步在开始时收费 h c(θ)，所以完成路径支付 kh，全程未完成支付 Nh。令 A=1−p^N，则闭式目标与导数为
\[
J_N=A\left(1-\frac{c(\theta)}{\theta}\right),\quad
J_N'=Nh\,p^{N-1}\left(1-\frac{c(\theta)}{\theta}\right)
+A\left(\frac{c(\theta)}{\theta^2}-\frac{\kappa}{\theta}\right).
\tag{C6}
\]

证明由有限几何和给出 \(E[\text{paid time}]=A/\theta\)，再对显式多项式求导。逐路径求和的 C3 应与 C6 作为 Fraction 完全相等。固定 θ,T,c₀,κ，N→∞ 时由 \((1-\theta T/N)^N\to e^{-\theta T}\) 得 C4–C5；实际生成器是否满足这条近似 law 仍需其实现与数据。

资格固定 θ∈{1/2,1,2}、T∈{1/2,1,2}、c₀∈{0,1/4}、κ∈{0,1/8}、N∈{8,16,32,64}，共 144 个模型、4464 条有限路径。每个模型核质量归一、score 均值零、已付时间、目标、完整导数、直接项以及两个常数基线。36 个零费用模型另外核“只留事件项”严格高估。所有价格、步长及偏差保留；不选最好项，不做随机抽样。

## 4. 对全模态生成接口的实现要求

NDU 控制一个离散 flow 骨干时，至少需要记录：实际活动区间、所用状态与模型版本、允许的事件、总率或完整 no-event 概率、所选事件概率、参数依赖、实际时长、费用与交付状态。只导出最终 token 和归一化的事件类型分布，无法反推出总等待率；相同类型分布可以对应完全不同的完成概率和延迟。

若总率由可学习时钟 vψ 乘某基础率，log-rate 包含 log vψ，累计危险率也随 vψ 改变。若实际推理采用固定数量的归一化离散更新，直接使用那条更新 law；无需凭空添加连续时间项。HIA 可实现两种明确接口的数值与账本，但应以不同 profile 表示，避免把只做事件分类的 actor 当作已训练的生成时钟。

全模态共享 backbone 的当前 logits 依赖所有可见模态时，单独改变一个模态的噪声时间或复用旧缓存，需要对应的合法条件核。只有共同时间训练数据，并不能证明任意异步模态时钟的概率语义正确。本篇没有从公开论文获得一个现成的 Hepta rate kernel，也没有新增音视频模型运行。

## 来源

[1] P. W. Glynn (1990), Likelihood Ratio Gradient Estimation for Stochastic Systems, Communications of the ACM 33, 75–84。作者正式文献页：https://web.stanford.edu/~glynn/papers/1990/G90a.html 。本篇 C1–C6 的推导与预定有限检查在此完整列出。
