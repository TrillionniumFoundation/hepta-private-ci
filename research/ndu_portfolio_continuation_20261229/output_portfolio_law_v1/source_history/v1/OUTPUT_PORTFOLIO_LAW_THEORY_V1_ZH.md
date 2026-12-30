# 输出随机选择、同时组合与可学习概率：NDU 的数学接口

状态：SOURCE_ONLY。本文给出当前限定 NDU 下的证明与实现条件；没有新增模型运行、根求解、训练更新、数据配对或性能结果。当前分块梯度资格仍固定样本概率；本文的可学习概率结论是下一层接口的推导。

## 1. 固定的 NDU

固定一个决策状态及原限定参数：Δ>0，0≤λ<ρ，β≥0，Y∈[-M,0]，βM≤1，r∈[-r_max,0]，r_max≤(ρ−λ)M。定义

\[
 h(u)=(1+\rho\Delta)u+\lambda\Delta\log\cosh u,\qquad
 \phi(v)=\sqrt{1+v/\Delta}-1,
\]
\[
 \mu=\mathbb E[Y],\quad v=\operatorname{Var}(Y),\quad
 F(Y,r)=\mu+\Delta r-\beta\Delta\phi(v),\qquad U=h^{-1}(F).
\]

这是已资格 scalar core 的方程，不是对任意 recursive utility 的统一结论。原实现身份为 qualified_implicit_ndu.py，6398 B，SHA256 74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535。Profile 固定，默认实验的 Δ=1、ρ=.02、λ=.005、β=.1、M=4、r_max=.02 只是其中一例。

在已声明不变区间内，D=h'(U)=1+ρΔ+λΔ tanh U>0，h''(U)=λΔ sech²U≥0。令 a=1+Δ(ρ−λ)，b=1+Δ(ρ+λ)，则 a≤D≤b，逆函数 g=h^{-1} 递增且凹。该事实将下述 F 的比较转成 U 的比较。

## 2. 定理：随机抽选一个输出不能凭混合优于最佳候选

设有有限个候选动作 j。动作 j 的条件输出效用为随机变量 Y_j，其均值 μ_j、方差 v_j，费用率 r_j。先按概率 w_j 选择动作 J，再从相应的条件输出分布产生一个输出。w 是概率向量；总费用率为 r_mix=Σ_j w_j r_j；NDU 参数和可行范围对全部动作相同。

这一定义是“随机抽一个”，不是同时构造 Σ_j w_jY_j。它只要求每个条件分布，不需要不同动作潜在输出间的联合耦合。

全方差公式给出

\[
 \mu_{\rm mix}=\sum_jw_j\mu_j,\qquad
 v_{\rm mix}=\sum_jw_jv_j+\sum_jw_j(\mu_j-\mu_{\rm mix})^2.
\]

φ 递增且凹，因此

\[
 \phi(v_{\rm mix})\ge\phi\!\left(\sum_jw_jv_j\right)
 \ge\sum_jw_j\phi(v_j).
\]

代回定义，

\[
 F_{\rm mix}\le\sum_jw_jF(Y_j,r_j)\le\max_jF(Y_j,r_j),
 \qquad U_{\rm mix}\le\max_jU(Y_j,r_j).
\]

这已是完整证明。它没有把非线性 U 的平均误认成混合分布的 U，也没有假设动作输出为确定值。即便每个候选本身随机，结论仍成立。

当 β>0 且全部非零权重候选的均值不全相等时，全方差的额外项使第一步严格；当均值相同但候选方差不全相等时，φ 的严格凹性使第二步严格。若均值及方差都相同，费用差异仍可能使最终平均严格低于最大值。β=0 时退化为线性 F 的比较。

若还存在熵奖励、探索要求、跨请求公平约束或强制随机化，目标或可行集已经改变，应显式加入相应项；上述定理不删除这些约束。若硬预算禁止某个动作，则先从可行动作集合移除它。以平均费用约束替代逐轨迹硬预算也会改变问题。

### 有限递归决策的推论

在有限状态、有限时域的 Markov 决策树中，固定后续最优 continuation 后，若一个当前随机策略的 transition law 就是各可行动作条件 law 的混合，且即时费用率随混合线性，逐状态应用上述定理，再后向归纳，可取得确定性的最优 Markov 策略。这里的确定性动作本身可以是一个“同时生成多个输出的资源分配向量”。

该推论不能直接用于一般部分观测问题的有限记忆策略类：如果没有把充分 belief 或完整必要历史纳入状态，逐状态替换的前提可能不成立。对于无限状态、非紧动作、循环不收缩问题，也还需要额外的存在性条件。

## 3. 同时组合产生分散化收益，需要联合情景

现在在同一个情景 ω 下，同时定义输出效用向量 R(ω)=(R_1,…,R_m)。仅在组合的效用定义本身是线性的情况下，令 Y_w=wᵀR，其中 w≥0、Σw=1。这时

\[
 \mu_w=w^\top\mu,\qquad v_w=w^\top\Sigma w,
 \qquad \Sigma=\operatorname{Cov}(R).
\]

均值向量与完整协方差矩阵共同决定 F。不同列来自互不对应的输入、不同测试集或任意拼接时，所算的交叉协方差没有这里要求的联合情景含义。

### 具有相同边际分布的两个不同结论

令 Z 以相同概率取 0、1，R_1=-Z。第一种联合 law 取 R_2=-(1-Z)。两列边际分布均为等概率的 -1、0，均值 -1/2、方差 1/4。

- 抽签选择一列时，输出仍为等概率的 -1、0，方差为 1/4。
- 同时取半数权重时，Y_(1/2,1/2)=-1/2 恒定，方差为 0。

在共同费用率为零、β>0 时，同时组合的 F 比任一单列严格增加 βΔ(√(1+1/(4Δ))−1)，所以 U 也严格增加。

第二种联合 law 取 R_2=R_1。所有单列边际统计与第一种完全相同，但任何凸组合仍为 -Z，方差仍为 1/4；分散化收益消失。这证明仅凭各模态各自的质量均值/方差无法识别最优组合或断言存在分散化收益。

该例是精确数学构造，不是新跑的图像/语音实验，也不说明应当对文字和像素做数值平均。真实输出应先由明确的任务效用函数映射到共同单位；组合效用能否写成 wᵀR 是待验证的建模假设。

## 4. 线性情景组合的凹性与全局最优范围

令 r(w) 为凹函数；线性成本 r(w)=-cᵀw 是特例。固定合法配对情景和参数，定义 s(w)=√(1+wᵀΣw/Δ)。若 r 二次可微，

\[
 \nabla F=\mu+\Delta\nabla r-\beta\frac{\Sigma w}{s},
\]
\[
 \nabla^2F=\Delta\nabla^2r-\beta\left[
 \frac{\Sigma}{s}-\frac{(\Sigma w)(\Sigma w)^\top}{\Delta s^3}\right].
\]

对任意方向 q，半正定矩阵的 Cauchy–Schwarz 不等式给出
(qᵀΣw)²≤(qᵀΣq)(wᵀΣw)。故中括号的二次型至少为 qᵀΣq/s³≥0，F 凹。由于 g 递增且凹，U=g∘F 也凹。等价地，

\[
 \nabla^2 U=\frac{\nabla^2F}{D}
   -\frac{h''(U)}{D^3}\nabla F\nabla F^\top\preceq0.
\]

若可行凸集非空紧致且保持所有不变区间约束，连续 U 达到最大值。在 β>0 且 Σ 在可行集的差分子空间上具有正下界 σ_* 时，记 v_max=sup_w wᵀΣw，可得 F 的强凹常数
m_F=βσ_*/(1+v_max/Δ)^(3/2)，U 的强凹常数至少 m_F/b。于是最优点唯一。Σ 退化、β=0 或可行集没有相应曲率时不能声称唯一。

对 simplex 等有限线性约束，可使用既有 Frank–Wolfe gap、近似梯度及外向数值误差结论来界定当前配置的最优性差距；所用 covariance 必须是对称半正定的同一冻结 law。浮点经验矩阵的 PSD 偏差和近似梯度误差要计入原误差界，不可静默投影后仍称求解原问题。

此处的全局结论只覆盖上述冻结线性情景组合。真实 HCSN 的算力分配 w 会改变隐状态、事件时间、输出分布和非线性的任务效用 Q；一般 Y(θ,w,ω) 不等于 wᵀR(θ,ω)。其关于 w 的 Hessian 包含模型的二阶响应项，不能凭当前定理宣称全局凹性，也不能据此宣称神经网络权重训练全局最优。

## 5. 一次 NDU 的完整一阶导数

在有限 joint law p_i>0、Σp_i=1 下，令 d_i=Y_i−μ，s=√(1+v/Δ)，并保持 Profile 固定。沿可微参数变化、满足 Σdp_i=0，

\[
 dU=\sum_i\alpha_i\,dY_i+\sum_i\frac{q_i}{D}\,dp_i
       +\frac{\Delta}{D}\,dr,
\quad
 \alpha_i=\frac{p_i(1-\beta d_i/s)}{D},
\quad q_i=Y_i-\frac{\beta d_i^2}{2s}.
\]

证明来自 dμ=Σp_i dY_i+ΣY_i dp_i 和
dv=2Σp_i d_i dY_i+Σd_i² dp_i，再对 h(U)=F 隐式求导。由于 Y∈[-M,0]、βM≤1，α_i≥0，Σα_i=1/D。

若 p=softmax(ℓ)，则

\[
 \frac{\partial U}{\partial\ell_i}
 =\frac{p_i(q_i-\bar q)}{D},\qquad
 \bar q=\sum_i p_iq_i=\mu-\frac{\beta v}{2s}.
\]

这与原 qualified_implicit_ndu.backward 的 continuation、logits、rate 三类导数一致。当前 finite_law_cotangents 只持有 α，因此只覆盖固定 logits/rate 的路径；若学习输出策略，还必须保留 logits 与费用通路，不能把原固定-law资格直接当作完整 actor 梯度资格。

## 6. 固定任务分布与可学习输出策略必须分开

设任务上下文 x_k 的权重 w_k 固定，而上下文内可行动作的概率 π_(k,a)(θ) 可学习。joint law 为 p_(k,a)=w_kπ_(k,a)，不是跨全部任务做一个任意可学习 softmax。

在一个跨上下文定义的固定 global law 上，局部动作 logits 的导数为

\[
 \frac{\partial U}{\partial\ell_{k,a}}
 =\frac{w_k\pi_{k,a}}{D}(q_{k,a}-\bar q_k),
 \qquad \bar q_k=\sum_a\pi_{k,a}q_{k,a}.
\]

μ、s、D 来自同一个全局 law；中心化基线来自对应上下文。若 r=-Σ_(k,a)p_(k,a)c_(k,a)，且 c 暂时固定，公式中的 q 应替换为 q−Δc。若 c 也由 θ 改变，还需额外的 -(Δ/D)Σp dc 项。费用单位是每步费用率；把一次性费用放入 Y 或 Δr 时必须保持一致。

允许任务权重 w_k 任意学习会改变任务分布，并可能仅靠降低困难任务的权重提高目标；这不是原固定任务分布下的模型改善。动作集合或 mask 必须在本次普通导数附近固定。阈值触发导致支持变化、reset 或 first-passage 的情形，需要另行处理事件/边界项。

## 7. 有限递归 law 的伴随传播与分块重放

考虑有限有向无环图，每个内部节点 v 有自己的合法固定 Profile、局部 logits、费用率，并用子节点值作为 continuation。若一个子节点由多条边复用，必须累加全部父节点贡献。

设 z_v=∂U_root/∂U_v，初值 z_root=1；沿根到叶的拓扑顺序传播
z_child += z_v α_(v,edge)。节点的直接参数贡献为

\[
 z_v\left[\sum_e \frac{p_e(q_e-\bar q_v)}{D_v}\nabla_\theta\ell_e
       +\frac{\Delta_v}{D_v}\nabla_\theta r_v\right].
\]

再加叶节点的 Σ_leaf z_leaf∇θY_leaf，得到根目标的一阶梯度。局部 logits/费用的导数在 continuation 固定时取；子节点 continuation 的参数影响由伴随项计入，以免重复计算。若存在不属于该值图的共享 encoder 状态，应保留其真实计算图或另建状态伴随，不能把它从梯度中丢掉。

对按深度展开的有限树，若每个节点 Σα≤C<1，深度 h 的伴随质量不超过 C^h。局部直接梯度范数统一≤G、终端梯度范数≤G_T 时，深度 H 的梯度范数可界为 GΣ_(h=0)^(H-1)C^h+C^H G_T。共享 DAG 可通过展开路径证明同样的按路径深度界；不同深度合并的节点不能只凭节点数替代路径质量。该上界不提供非零梯度下界。

实现可先计算并冻结全部局部 law 的值及 cotangent，再按真实不变参数、输入、RNG、mask 和图结构逐块重放各叶/局部计算图。每块只反传一次并累加 detached 参数梯度。此时使用的是冻结点的一阶链式法则；每一块单独重算 NDU 后平均，或者中途更新模型参数，都会变成另一个梯度。

## 8. 经验 law 的精确梯度不等于总体无偏梯度

在精确已知 μ、v、U 以及常规可交换微分条件下，第 5 节可以写成 pathwise 与 score 两项的期望形式。使用随机计算图中的 score/pathwise 组合可以实现相应导数，但把同一小样本估计的 μ、s、D 代回非线性式子，并不能自动获得总体目标的无偏梯度。

一个反例取 λ=0、r=0、Y∈{0,-d}，P(Y=-d)=p，β>0。令 d≤M。真实 F 为
-dp-βΔ(√(1+d²p(1-p)/Δ)−1)。若每次只用一个样本构造经验 NDU，经验方差恒为零，其期望目标为 -dp/(1+ρΔ)。真实目标还包含非零风险项；当 p≠1/2 时，相应策略梯度一般不同。

因此，“完整冻结经验 law 的精确分块梯度”“针对总体 law 的近似梯度”“随机采样无偏估计”须由各自条件和证据支撑。固定 empirical law 很适合复现实验和发现实现错误；扩大训练样本或估计真实条件 law 仍需独立的统计验证。

## 9. 接到 Hepta 当前工作的实现条件

1. 保持任务 context 和 raw provenance 真正对应。现有四模态独立请求注册不能直接充当同一情景的四列联合 payoff；shared-capture 派生视图只是获取同一场景输入的接口步骤，还没有证明语义效用已经标定。
2. 分开两种控制：离散选择器决定执行哪个候选动作；资源组合动作决定一个请求内各生成过程的共同算力、时序和输出。随机选择器可用于探索和可微训练；分散化收益应通过真实联合终端效用验证。
3. 固定任务分布和 NDU 参数，将 continuation/策略概率/真实成本三类导数连接起来。把 β 或质量评价器本身随意作为效用最大化变量，会改变偏好或评价标准，应另设约束与评价。
4. 先在冻结的配对有限情景上核验均值、全协方差、凹优化和独立误差界，再把可训练 HCSN 对资源分配的响应接入。后者需要实测非线性及 held-out 结果。
5. HIA 可承载固定 ABI 的 joint-law 聚合、协方差/向量运算、有限图伴随、费用计数和 owner 校验。必须使用已实现数值类型与界限；源解释器通过不能替代机器码等价性或浮点误差门。现有 Rust 标量/cold-table 资格与将来的 HIA 实现是分别需要证据的执行后端。

## 10. 与已发表方法的关系

Sutton、McAllester、Singh、Mansour 的 NIPS 1999 论文讨论参数化策略的梯度及局部优化。Schulman、Heess、Weber、Abbeel 的 NIPS 2015 论文将 score 与 pathwise 梯度放入随机计算图，并构造可反传的 surrogate。本文在当前特定 NDU 方程下显式推导所需系数；不能直接把这些关于期望目标的结论移植为非线性 NDU 的总体无偏性或全局最优性。

- Sutton et al. (1999), Policy Gradient Methods for Reinforcement Learning with Function Approximation. https://papers.nips.cc/paper/1999/hash/464d828b85b0bed98e80ade0a5c43b0f-Abstract.html
- Schulman et al. (2015), Gradient Estimation Using Stochastic Computation Graphs. https://proceedings.neurips.cc/paper_files/paper/2015/file/de03beffeed9da5f3639a621bcab5dd4-Paper.pdf

第 2–8 节的特定 NDU 等式、不等式和反例均在本文给出推导。本文不将源码审阅、符号推导或文献背景计为新的神经网络实验。

