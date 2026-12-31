# 从原递归 NDU 到 Merton 型多输出控制：局部极限、稳健表示与实现条件

## 0. 本稿的对象与当前证据

目标是把 encoder 的输出作为生成系统的初始状态，通过控制后续生成、计算分配、观察和停止，最大化同一全局递归 NDU。这里的 portfolio 是实际多输出与资源的组合；其质量、费用及相关性必须来自同一任务、同一事件模型。

已有实际锚点是 g002 原始保存节点：3 个 q=80 严格求逆已经完成，完整 246 步轨迹及根独立 11557 项保存算术核验在同目录的 g002_strict_node_r383/actual 中。该记录仍为任务混合，没有同时生成的联合 law。本文给出连续时间候选的条件定理和可执行接口，不将该节点实验称作连续时间收敛实验或全模态模型训练完成。

下面各式以实数参数定义。实际代码的 binary64 系数 lift 需按数值合同单独接合；不能把 lift(1+rho*delta) 与 1+lift(rho)*delta 默认为同一个数。已有 delta=1 的严格 H 求解器也不因此自动支持任意 delta。

## 1. 状态、动作与同一目标

令可观测状态为

\[
 S_t=(Z_t,O_t,B_t,M_t,\nu_t),\qquad
 Z_0=E_\theta(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video}).
\]

Z 是 encoder 和生成器内部状态，O 是已发出的各模态输出前缀，B 是剩余预算，M 是已有 memory/cache/decoder 状态；若环境有隐变量，nu 应表示其 belief，或使用保留完整相关历史的状态。

encoder 初值只解决初始条件。若两个历史被编码到同一状态，却给同一动作带来不同的下一步 law、费用或合法动作，则这个压缩状态没有满足所需的 Markov 条件，不能直接对它引用 Bellman 最优性。可用历史模型做对照，通过 next-law、费用和价值预测残差检验这种压缩；通过经验预测检验仍不等于数学上的充分统计量证明。

动作 a 包括同事件资源分配 alpha、生成更新、观察动作及合法 STOP。动作的意义需要明确到实际接口：

- 同时给两个 decoder 分配计算，是联合资源控制；
- 从两个 decoder 中随机选一个，是动作 law 的随机化；
- 将两个已生成输出线性混合，是输出空间操作；
- 将两个标量质量分数平均，是效用操作。

这四种操作通常产生不同的 law。随机挑选动作的顶点结论不能代替资源组合的最优性。

在本稿扩散部分，先给定一个已定义的连续动作集合 A(s)，以及

\[
 dS_t=b(t,S_t,a_t)\,dt+\sigma(t,S_t,a_t)\,dW_t,\quad S_0=s.
\]

预算分量可取 dB_t=-c_B(t,S_t,a_t)dt；合法动作必须保证预算和输出格式等硬约束。最终 G(S_T) 汇总任务质量、跨模态一致性和终止时输出。运行奖励 r 与运行费用 c 使用同一计量单位。预算消耗 c_B 和效用费用 c 不是自动相等的量，避免把同一费用重复扣除。

## 2. 原 F/H 的实数小步长族

考虑明确声明的实数族

\[
 F_\delta(Y)=E[Y]-\beta\delta
 \left(\sqrt{1+\operatorname{Var}(Y)/\delta}-1\right),\quad
 H_\delta(y)=y+\delta[\rho y+\lambda\log\cosh y],
\]
\[
 \mathcal T_\delta^a v(t,s)=
 H_\delta^{-1}\!\left(\delta r(t,s,a)+
 F_\delta(v(t+\delta,S_{t+\delta})-\delta c(t,s,a))\right).
 \tag{1}
\]

本节取 beta>=0、rho>=lambda>=0，delta>0。因此
H_delta'(y)=1+delta(rho+lambda tanh y)>=1，H_delta 在全实线上严格递增并且满射。允许更一般 rho/lambda 时应重新保留正的全域斜率下界，不能只检查一个数值点。

式 (1) 是本稿定义的跨步长族，不是把现有 delta=1 的 source-coefficient target 静默改名。成本若是与终值同事件的随机大跳费用，须采用第 6 节的事件式，而不是把它伪装成确定性 delta*c。

### 命题 1：局部一致性

固定 (t,s,a)。假设一个测试函数 phi 及过程满足

\[
 E[\phi(t+\delta,S_{t+\delta})]
 =\phi(t,s)+\delta(\partial_t+\mathcal L^a)\phi(t,s)+o(\delta),
\]
\[
 \operatorname{Var}(\phi(t+\delta,S_{t+\delta}))
 =\delta\,\|\sigma^\top\nabla\phi(t,s)\|^2+o(\delta).
 \tag{2}
\]

例如，有界的足够光滑 phi、局部光滑有界系数和通常的二阶 Itô 展开满足这两项。若要把 supremum 与极限交换，(2) 的余项还需在实际动作集合上一致；逐个动作的展开不够。

则

\[
 \frac{\mathcal T_\delta^a\phi-\phi}{\delta}
 \longrightarrow
 \partial_t\phi+\mathcal L^a\phi+r-c-\rho\phi-\lambda\log\cosh\phi
 -\beta\left(\sqrt{1+\|\sigma^\top\nabla\phi\|^2}-1\right).
 \tag{3}
\]

证明：确定性 delta*c 不改变方差；将 (2) 代入 F_delta，连续性给出右端目标
phi+delta k+o(delta)，其中

\[
 k=(\partial_t+\mathcal L^a)\phi+r-c
 -\beta(\sqrt{1+\|\sigma^\top\nabla\phi\|^2}-1).
\]

设 u_delta=H_delta^{-1}(phi+delta k+o(delta))。由 H_delta' >=1，
u_delta-phi=O(delta)，并由定义

\[
 (u_\delta-\phi)/\delta =
 k-\rho u_\delta-\lambda\log\cosh u_\delta+o(1).
\]

令 delta 趋于零即得 (3)。这里没有将 sqrt(1+x) 截成二阶近似；风险项保留原根式。证毕。

因此继续区域中的候选 HJB 为

\[
 0=\partial_t V+\sup_{a\in A(s)}
 \left\{\mathcal L^a V+r-c-\rho V-\lambda\log\cosh V
 -\beta(\sqrt{1+\|\sigma_a^\top\nabla V\|^2}-1)\right\}.
 \tag{4}
\]

终值为 V(T,s)=G(s)。若允许即时停止并领取 G_stop(t,s)，继续时间与 STOP 的比较写成

\[
 \max\!\left\{G_{\rm stop}-V,\ 
 \partial_t V+\sup_a[\mathcal L^aV+r-c-\rho V-\lambda\log\cosh V
 -\beta(\sqrt{1+\|\sigma_a^\top\nabla V\|^2}-1)]\right\}=0.
 \tag{5}
\]

STOP 不是一个额外耗时的 H selector；没有实际时间、费用和状态变化的 selector 不能凭空获得一次继续变换。

### 一致性与收敛的区别

(3) 证明一个明确的局部极限。它本身没有证明现有随机训练过程收敛到 (4)。

离散 F 的导数为

\[
 q_i=p_i\left[1-\frac{\beta(Y_i-\mu)}
 {\sqrt{1+\operatorname{Var}(Y)/\delta}}\right].
 \tag{6}
\]

在完整共同 payoff 盒、直径 D 且 beta*D<=1 时，q_i>=0，sum q_i=1。这个条件可用于保持离散方案单调；必须对递推中实际用到的所有端点和动作成立。没有这样的控制时，原 F 在任意无界随机变量上并非全局单调。

所以完整数值收敛还需要稳定性、边界一致性、状态/动作逼近、比较原理和单调离散方案等实际条件；不能只凭 (3) 宣布离散神经网络已实现连续 HJB。

## 3. 固定策略的 BSDE 与全局目标

对一个给定可实施策略 a，定义

\[
 f^a(t,s,y,z)=r(t,s,a)-c(t,s,a)-\rho y-\lambda\log\cosh y
 -\beta(\sqrt{1+\|z\|^2}-1),
\]
\[
 Y_t^a=G(S_T)+\int_t^T f^a(u,S_u,Y_u^a,Z_u^a)\,du
 -\int_t^T Z_u^a\,dW_u. \tag{7}
\]

全局控制目标是 sup_a Y_0^a，或包含停止时刻的对应目标。训练损失、局部模态损失和资源代理指标必须服务于这个同一对象，而不能在训练与推理时各自替换效用。

### 命题 2：有限时域适定性及光滑验证

在由 W 生成并通常增广的 Brownian 滤过上取有限 T，数据适应或渐进可测，系数满足使前向受控方程存在的条件。设 G(S_T) 平方可积，r-c 在时间与概率上平方可积，且 rho、lambda、beta 为固定有限非负数。则

\[
 |f(y,z)-f(\bar y,\bar z)|
 \le(\rho+\lambda)|y-\bar y|+\beta\|z-\bar z\|.
\]

理由是 |tanh|<=1，且 z -> sqrt(1+||z||^2) 的梯度范数小于 1。因此经典有限时域 Lipschitz BSDE 结果给出唯一平方可积解。

进一步，若一个 C^{1,2} 函数 V 满足 (4) 及终值条件，Itô 项具备所需可积性，且每个实际策略的标量 BSDE 比较适用，则 V(t,s)>=Y_t^a。若存在一个可实施选择器 a*(t,s) 达到 (4) 的 supremum，并使前向方程可解，则 V(t,s)=Y_t^{a*}，得到该已定义控制类中的全局最优策略。

验证：对任一 a，令 Z= sigma_a^T grad V，并令

\[
 \eta^a=-[\partial_tV+\mathcal L^aV+f^a(t,s,V,Z)]\ge0.
\]

Itô 公式给出 V(S_t) 的 BSDE driver 为 f^a+eta^a，终值与 (7) 相同；标量比较得到 V>=Y^a。达到 supremum 时 eta=0，唯一性给出相等。证毕。

这证明的是指定状态、动力学、效用和可实施控制类下的验证定理。存在光滑 V、可实施最优选择器和已训练网络能够表示它，是不同的义务；共享神经网络的非凸权重空间没有在此变成凸问题。

## 4. 风险根式具有精确的有界漂移稳健表示

令

\[
 \Phi(z)=\beta(\sqrt{1+\|z\|^2}-1).
\]

beta>0 时其凸共轭为

\[
 \Phi^*(\vartheta)=
 \begin{cases}
 \beta-\sqrt{\beta^2-\|\vartheta\|^2},&\|\vartheta\|\le\beta,\\
 +\infty,&\|\vartheta\|>\beta.
 \end{cases}
\]

因此

\[
 -\Phi(z)=\inf_{\|\vartheta\|\le\beta}
 \left\{\vartheta^\top z+\beta-\sqrt{\beta^2-\|\vartheta\|^2}\right\},
 \quad
 \vartheta^*(z)=-\frac{\beta z}{\sqrt{1+\|z\|^2}}. \tag{8}
\]

证明：旋转对称性将共轭的最大化约化为一维半径；对 q=||vartheta||<beta，一阶条件 q=beta*r/sqrt(1+r^2)，解 r=q/sqrt(beta^2-q^2)。代回得上述式子。q=beta 取极限，q>beta 沿该方向令 r 趋于无穷。取负号并使用共轭的对称性得到 (8)。beta=0 的退化情况只有 vartheta=0，风险项为零。

对有界终值、运行奖励和有界渐进可测 vartheta，指数密度满足 Novikov 条件。取
dQ/dP = exp(int vartheta dW - 1/2 int ||vartheta||^2 dt)，则
W^Q=W-int vartheta dt 为 Q Brownian motion。利用 (8)，BSDE 可以解释为对受控生成噪声加入有界漂移扰动，并支付精确的非熵型惩罚。

这种表示给出一个具体的稳健训练接口：critic 估计 Z 后，最不利扰动有闭式 vartheta*(Z)，不必另训一个任意无约束 adversary。但只有当噪声空间、密度和动作语义真实匹配时才能使用；它不是修改名义 p 的许可，也不允许把 q_i 当作环境采样概率。

为避免过度延伸，本文对扩散 Brownian 情形使用该表示。带跳过程的变化强度还必须非负，需额外检查第 6 节的条件。

## 5. Merton 类比准确地落在哪一层

Merton 的连续时间消费/投资模型用受控状态动力学和动态规划产生组合选择；递归效用研究进一步允许 HJB 含递归价值项。本稿借用的是这一控制结构。encoder、decoder 和任务质量不自动具有证券的可加财富或自融资性质。

举一个限定的标量财富式模型，用于辨认方程结构。设

\[
 dW=(r_fW-c+\alpha^\top\mu)dt+\alpha^\top\Sigma^{1/2}dB,\quad
 \Sigma\succ0,
\]

并且其余运行效用不依赖 alpha。给定 V_W、V_WW，alpha 的 Hamiltonian 部分为

\[
 \mathcal H(\alpha)=V_W\mu^\top\alpha+
 \tfrac12 V_{WW}\alpha^\top\Sigma\alpha
 -\beta(\sqrt{1+V_W^2\alpha^\top\Sigma\alpha}-1). \tag{9}
\]

若 V_WW<0，(9) 在无约束空间严格凹且强制趋于负无穷，因此有唯一最大值。其条件为

\[
 V_W\mu+\Sigma\alpha
 \left[V_{WW}-\frac{\beta V_W^2}
 {\sqrt{1+V_W^2\alpha^\top\Sigma\alpha}}\right]=0. \tag{10}
\]

当 V_W 非零时，alpha* 是 Sigma^{-1}mu 的有号倍数，比例为 V_W/[ -V_WW+beta*V_W^2/sqrt(1+V_W^2 alpha*^T Sigma alpha*) ]，由 (10) 的标量方程确定。分母为正，V_W<0 时比例为负；mu=0 或 V_W=0 时唯一解为零。beta=0 恢复这一模型下的经典局部二次项解；beta>0 增加原 NDU 风险惩罚。一般多模态生成状态不具有 (9) 的线性漂移/二次协方差结构，因此不能把这个闭式方向直接当作所有 decoder 的分配规则。

### 真正的同事件组合可获得可计算的全局阶段界

固定联合场景 law p、同事件收益向量 X_i，令 Y_i(alpha)=X_i^T alpha-C(alpha)，其中 C 为确定性凸费用，alpha 属于一个给定紧凸集合 A。于是

\[
 F_\delta(Y_\alpha)=\mu^\top\alpha-C(\alpha)+\beta\delta
 -\beta\sqrt\delta\sqrt{\delta+\alpha^\top\Sigma\alpha}. \tag{11}
\]

这是 alpha 的凹函数。若 C 可微，则对任意可行 alpha，

\[
 0\le F^*-F(\alpha)\le
 \max_{\tilde\alpha\in A}\nabla F(\alpha)^\top(\tilde\alpha-\alpha). \tag{12}
\]

证明只需凹函数的支撑超平面不等式，再对可行 tilde alpha 取上确界。若 H 和 r 对所有 alpha 相同，H^{-1} 的斜率界把 (12) 变成该节点价值差的界。

这是可以直接实现的控制器验收条件：每次返回实际可行 alpha、目标值区间及可计算的线性优化 gap，而不是仅返回优化器的 success 标志。对于线性约束 A，右端是一个线性规划；对于 simplex，等于 max_j grad_j F - grad F·alpha。

(11) 要求真实 payoff 对 alpha 具有这个形式。若 alpha 控制计算量、生成器权重或实际 decoder，从而改变 X 的 law；若先混合 waveform 再算非线性 MSE；或随机费用依赖 alpha，则必须重新建立其动力学和目标，不能套用固定场景凸性。

## 6. Hepta neuron 的 reset / first-passage 接口

reset、离散发射、停止和外部工具返回通常是事件。有限 DAG 或半马尔可夫模型可以直接保留这些事件的真实 law，无需把它们先拟合成 Brownian 噪声。

若另行定义有限强度的跳扩散模型，本节使用未补偿的 Poisson 计数过程 N(dt,de)，其补偿测度为 nu(de)dt，b 表示两次跳跃之间的漂移。事件 e 将 s 映射到 R(s,e,a)，并在同事件支付 K(s,e,a)，定义

\[
 \Delta_e V=V(t,R(s,e,a))-V(t,s)-K(s,e,a).
\]

在适当光滑、有限二阶矩和小步长余项条件下，运行均值新增
int Delta_e V nu(de)，条件方差率新增
int (Delta_e V)^2 nu(de)。因而根式的候选参数成为

\[
 \Gamma^a V=\|\sigma_a^\top\nabla V\|^2+
 \int(\Delta_e V)^2\nu^a(de). \tag{13}
\]

若改用补偿计数过程书写状态方程，必须同步调整漂移与生成元，不能重复加入已吸收的补偿项。这保留 reset 后的状态价值与实际 reset 费用的同事件相关性。可预测边界的 first-passage reset 还需要明确边界条件及到达/重置规则；不能仅把一个强度项写进 (13) 就算完成边界建模。

跳 BSDE 的比较与稳健测度解释另需非负强度条件。形式最不利跳扰动为
vartheta_e=-beta*Delta_e V/sqrt(1+Gamma V)，其 1+vartheta_e 必须非负。包含 0、直径为 D 的完整共同增量盒（从而每个 |Delta_e V|<=D）以及 beta*D<=1 是一个可核查的充分条件；没有这个约束时，不引用 Brownian 的全局比较来替跳模型背书。等号可以使新强度为零，因此这里不声称等价测度或严格比较。

## 7. 实施顺序与原仓库的接合

可执行的短链条如下：

1. 固定一个真实 episode 的联合状态/动作/同事件成本和输出 law；训练、critic、planner、验收四处使用同一合同。
2. 对有限 DAG 先完成精确实数端点递推、合法 STOP 和确定性策略上下界。已完成的 g002 单节点严格逆用于数值目标接合，不为未采集 joint 表填数据。
3. 训练共享 encoder/生成动力学/critic，critic 的目标来自同一递归 NDU。模型误差、状态压缩误差、采样误差和 H 数值误差分列，并逐层传播。
4. 离散动作采用已验证动作集合上的策略改进；只有证明真实同事件 payoff 具有 (11) 结构的分配子问题才使用其凹优化与 gap。
5. 连续时间路线先验证跨 delta 的原始实数合同与实际采样动力学，再检验 (2)。训练基准仍需 held-out 质量、预算公平、共同随机数及同等规划成本。
6. HIA 优先承载确定的二进制输入合同、同事件统计、区间 H、策略比较、资源执行与回滚。GPU/NPU encoder/decoder 算子和大规模权重训练需要自己的真实后端与性能验证；少量 HIA 核通过不能替代整模型原生实现。

这条路线保留用户提出的 encoder 初值、forward 生成过程和全局 NDU 控制；当前缺口变成可检验的状态与 law、真实联合数据、递推误差、可实施策略和训练泛化问题。

## 8. 参考文献与来源边界

- Merton, R. C. (1971), “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” Journal of Economic Theory 3, 373–413. 原文：https://www.sfu.ca/~kkasa/Merton_71.pdf 。本文借鉴受控动力学与动态规划结构，不将其市场假设直接移植到多模态生成。
- Duffie, D. and Epstein, L. G. (1992), “Stochastic Differential Utility,” Econometrica 60(2), 353–394. 作者原文：https://people.bu.edu/lepstein/files-research/SDU1992.pdf 。该文为递归效用和 HJB 的理论背景；本文的根式、跨 delta 一致性及具体扰动共轭是上述定义下的直接推导。
- Pardoux, E. and Peng, S. G. (1990), “Adapted Solution of a Backward Stochastic Differential Equation,” Systems & Control Letters 14(1), 55–61, DOI:10.1016/0167-6911(90)90082-6。用于有限时域 Lipschitz BSDE 适定性的标准结果；本文另外写出本 driver 的 Lipschitz 常数与光滑验证步骤。

本稿未加入论文之外的新经验结果，未替换既有 F/H，也未将本提案标成已运行的全模态训练系统。
