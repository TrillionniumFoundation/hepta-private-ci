# HCSN 混合生成元、首达重置与全局 NDU 的局部一致性 V2

状态：SOURCE_ONLY。下文是本轮新推导；冻结实验的效用 profile、数据、模型和结果均不改变。连续时间结论是明确条件下的一步一致性与边界语义，不把它当成训练成功或一般黏性解收敛定理。

## 1. 编码初态和三类演化

一次 encoder 可生成
\[
S_0=(E,C,z_0,\ell,m,j,o,B,\nu).
\]
E/C 为持续条件，z 为 HCSN 快状态，其他分量记录长度、mask、进度、输出承诺、资源和版本/owner。一次编码与保留 E/C 的恒等演化相容。读取、head、重置、规划和输出交付均有实际费用。

在开域 D 内固定动作 a，设状态过程具有局部生成元
\[
{\cal L}^{a}\phi(s)
=b^a(s)\!\cdot D\phi(s)
+\frac12\operatorname{tr}(A^a(s)D^2\phi(s))
+\int\{\phi(R^a(s,\xi))-\phi(s)\}\,\nu^a(s,d\xi),
\quad A^a=\sigma^a(\sigma^a)^\top.
\]
假定有限活动强度 \(\sup_{s,a}\nu^a(s,\Xi)<\infty\)，系数与测试函数满足生成元域条件，相应局部条件矩展开对考虑的动作一致。纯 PDMP 取 \(A=0\)；有实际模型根据时才加入扩散。未知参数或目标的 belief 也是状态，自产 token 不能充当真实新观测。

R 是随机到达事件的实际 reset 终点，以下内点生成元要求它进入内点或吸收终点。若一次到达先落到强制边界并立即触发后续零时 reset，须先证明该 cascade 有限，再把实际结束状态与全段总费用合成为同一个联合事件标记；不能忽略其与原事件同阶的概率、风险或费用，也不能在边界层重复收费。触及边界后的强制 reset 另由边界算子规定，不能简单换成有限 Poisson 强度。自发事件、确定阈值首达和调度器主动重置应有不同事件类型和代价。

He–Xiong 的已刊模型采用资产扩散、流动性冲击和内生违约边界。把该思想用于神经元，需要另定重置后状态、输出、预算和终止条件；违约清算不提供神经元重置定义。[1] 带内部与边界跳跃的受控 PDMP 已有非局部边界 HJB/BSDE 框架；本稿的 NDU 风险函数和下面推导另行指定。[2]

## 2. 跳跃对全局风险的贡献

先无单独事件费用。在固定内点使用局部生成元条件，或已证明适当停止/局部延拓过程在首达边界前具有下述矩展开；\(\phi,\phi^2\) 只须满足这些局部条件，不同时要求二者属于含随机边界兼容条件的全局生成元域。具体地，相应小步展开成立：
\[
\mathbb E_s^a[\phi(S_\delta)]
=\phi(s)+\delta {\cal L}^a\phi(s)+o(\delta).
\]
二阶矩展开给出
\[
\frac{\operatorname{Var}_s^a(\phi(S_\delta))}{\delta}\longrightarrow
\Gamma^a(\phi):={\cal L}^a(\phi^2)-2\phi{\cal L}^a\phi
=D\phi^\top A^aD\phi+
\int[\phi(R^a)-\phi]^2\,d\nu^a.
\]
这里不隐含全局随机边界兼容条件：即使边界费用为0，同时要求 \(\phi(s)=\mathbb E\phi(R_\partial)\) 和 \(\phi(s)^2=\mathbb E[\phi(R_\partial)^2]\) 也会强迫该边界 law 下的方差为0；本稿不作此额外限制。

证明：二阶矩减均值平方，确定性漂移相消；扩散乘积法则与跳跃差分平方给出右端。时间依赖 \(\phi(t+\delta,S_\delta)\) 的确定性时间导数同样不贡献一阶方差。论证以展开和可积性为前提，不反推任意训练轨迹已有此生成元。

即使每段演化是确定性 ODE，随机重置仍可能产生非零局部价值方差。多模态共同事件必须通过同一个向量 reset R 进入联合 law；将模态独立采样会改变交叉项。

若事件产生另计的有界费用 \(k(s,a,\xi)\ge0\)，本段明确选择
\[
Y_\delta=\phi(t+\delta,S_\delta)-\sum_{\tau\le\delta}k(S_{\tau-},a,\xi_\tau)
\]
作为风险聚合器的 continuation。有限强度、局部有界费用和相应二阶矩展开给出
\[
\frac{\mathbb E Y_\delta-\phi}{\delta}\to
\partial_t\phi+{\cal L}^a\phi-\int k\,d\nu^a,
\qquad
\frac{\operatorname{Var}(Y_\delta)}{\delta}\to
\Gamma_k^a(\phi)
=D\phi^\top A^aD\phi+
\int[\phi(R^a)-\phi-k]^2\,d\nu^a.
\]
证明是对净跳跃 \(J=\phi(R^a)-\phi-k\) 的同一矩展开。平均费用相同的事件 law 不一定有相同 \(\Gamma_k\)：费用方差及费用—continuation 交叉项仍在平方内。若费用已通过增广状态和终端评分计入，不再减第二遍 k。冻结实验的根外或阶段内收费语义不由此改写。

## 3. 离散递归到混合 HJB 的一致性

固定偏好 \(\rho>\lambda\ge0,\beta\ge0\)，定义
\[
h_\delta(u)=(1+\delta\rho)u+\delta\lambda\log\cosh u,
\quad
T_\delta^a\phi=h_\delta^{-1}\!\left[
\mathbb E Y_\delta+\delta r(s,a)
-\beta\delta\left(\sqrt{1+\operatorname{Var}(Y_\delta)/\delta}-1\right)
\right].
\]
r 是尚未通过 Y 或增广状态计入的运行效用率。假设含费用后的全部 continuation 位于统一合法盒 \([-M,0]\)，\(\beta M\le1\)，备份闭于声明值域。费用有界不自动保证这一点：Poisson 事件数没有确定上界，必须另证预算停止或其他条件给出所需净值域。合法动作和下一状态 law 由充分状态决定；最优状态反馈还须非空有限动作，或每层取得与可测选择，并允许策略可测拼接。

**命题 1（局部一致性）。** 在前述内点、生成元域、矩展开和有界条件下，
\[
\frac{T_\delta^a\phi-\phi}{\delta}\to
\partial_t\phi+{\cal L}^a\phi-\int k\,d\nu^a+r
-\beta\left(\sqrt{1+\Gamma_k^a(\phi)}-1\right)
-\rho\phi-\lambda\log\cosh\phi.
\]
若余项对动作一致且上确界有限，最优一步备份的极限是右端对 a 取上确界。

**证明。** 写 \(\mathbb E Y_\delta=\phi+\delta m_a+o(\delta)\)、
\(\operatorname{Var}(Y_\delta)/\delta=\Gamma_k^a+o(1)\)。
风险项等于 \(\delta\beta(\sqrt{1+\Gamma_k^a}-1)+o(\delta)\)。
将右端减去 \(h_\delta(\phi)\)，得到所述极限乘 \(\delta\)，余项为 \(o(\delta)\)。
均值定理把该差除以 \(h'_\delta(\xi)=1+O(\delta)\)；根和中间值局部有界，结论成立。一致余项允许对动作取上确界。证毕。

候选内点方程为
\[
0=\partial_tV+\sup_{a\in A(s)}
\left\{{\cal L}^aV-\int k\,d\nu^a+r
-\beta(\sqrt{1+\Gamma_k^a(V)}-1)\right\}
-\rho V-\lambda\log\cosh V.
\]
终端评分、停止和边界条件是方程的一部分。局部一致性本身不提供黏性解比较、数值稳定性或全域收敛；替换既有有限模型还需分别满足这些条件和边界一致性。

## 4. 强制首达边界及双时钟选择

设边界上必须立即重置，标记 law 为 \(Q_\partial(s,\alpha,d\xi)\)，重置后状态 \(R_\partial\)，费用 \(k_\partial\)。先明确使用“物理耗时趋于0、偏好参数固定、运行率有界”的语义。

**命题 2（零时边界风险极限）。** 对统一有界的净 continuation Y，
\[
0\le\beta\delta\left(\sqrt{1+\operatorname{Var}(Y)/\delta}-1\right)
\le\beta\sqrt{\delta\operatorname{Var}(Y)}\longrightarrow0.
\]
同时 \(h_\delta^{-1}(x)\to x\) 在有界集上一致。因此该零时语义给出
\[
V(t,s)=
\sup_{\alpha\in A_\partial(s)}
\int\left[V(t,R_\partial(s,\alpha,\xi))-k_\partial(s,\alpha,\xi)\right]
Q_\partial(s,\alpha,d\xi),\quad s\in\partial D,
\]
其中取上确界需要适当一致性，取得需要有限动作或另给可测选择条件。确定性重置在固定选择 \(\alpha\) 下给出
\(B_\partial^\alpha V=V(t,R_\partial(s,\alpha))-k_\partial(s,\alpha)\)，
但可控边界仍为 \(V(t,s)=\sup_{\alpha\in A_\partial(s)}B_\partial^\alpha V\)。只有选择唯一或已明确取得最优选择 \(\alpha^*\) 时，才能写成对应的单个等式。

**证明。** 使用 \(\sqrt{x+y}\le\sqrt x+\sqrt y\) 得风险上界；h 的偏离恒等映射项在有界集为 \(O(\delta)\)，其导数有正下界。对每个边界选择取极限，再在一致条件下取上确界。证毕。

这表明，当前平方根方差 NDU 的“零物理时间重置”不会自动保留非零瞬时风险罚项。若希望风险作用于一次随机首达重置，需另外声明正的事件步长 \(\delta_{\rm event}\)，或独立的事件聚合器，并重新推导边界备份。不能把零时间、原固定风险参数和非零事件风险三者同时当作上述公式的结论。

生成决策时钟与实际 wall 时间要分别记录。当前有限实验固定槽长为1；把槽改细或按硬件耗时临时改 \(\delta\) 会改变有限步效用问题。只有在相同连续模型、价格单位和收敛条件下，才可讨论时间离散加密的一致极限。

**命题 3（有预算的重置次数界）。** 若每次强制/主动重置都在同一个实际预算账户上扣除至少 \(b_{\min}>0\)，总初始预算为 \(B_0<\infty\)，且无透支、返还或账户替换，则路径上
\[
N_{\rm reset}\le\lfloor B_0/b_{\min}\rfloor.
\]
证明是累计扣费不超过 \(B_0\)。此门排除由这些重置造成的无限次零时循环；有限时间内有统一有界强度的其他自发跳跃还须保持其非爆炸构造。若重置免费、扣错账户或恢复时清零费用，此界不适用。

## 5. 与 Merton 型输出组合的精确连接

在一个可验证的局部代理模型中，固定所考虑的状态和动作族，要求 G 与事件测度 \(\nu\) 不随配置权重 w 改变，连续净噪声载荷为 \(w^\top G\)，且共同事件的**净**增益为 \(w^\top\ell(\xi)\)。这里 \(\ell\) 已包含任何按 w 线性分配的事件费用，或该事件没有另计费用。在这些条件下，
\[
\Gamma(w)=w^\top Qw,\qquad
Q=GG^\top+\int\ell(\xi)\ell(\xi)^\top\,\nu(d\xi).
\]
展开平方即可证明；共同事件产生的非对角项不能忽略。若 \(\ell\) 表示毛增益，而另有不依赖 w 的事件费用 \(k(\xi)\)，则净增益是 \(w^\top\ell-k\)，相同的固定 G/\(\nu\) 下应改用
\[
\Gamma_k(w)=w^\top Qw-2w^\top\int\ell(\xi)k(\xi)\,\nu(d\xi)
+\int k(\xi)^2\,\nu(d\xi).
\]
例如 w=0 时仍可能有事件费用的二阶矩，不能用一个只调整均值的费用函数消去它。以下齐次二次式只用于前述净线性情形；毛增益加固定事件费用时须将其中 \(w^\top Qw\) 替换为 \(\Gamma_k(w)\)，并对平均费用只扣一次。

在净线性情形，局部配置问题具有
\[
\sup_{w\in K}
\left\{\mu^\top w-c(w)-\beta\big(\sqrt{1+w^\top Qw}-1\big)\right\}
\]
的形状。这里 c(w) 只承接尚未计入净均值的平均费用，不代替随机费用的风险项，也不重复扣除已经进入净增益的费用。K 必须编码实际预算、支持模态、进度、停止和输出承诺。深网络一般具有非线性 value/readout 和依赖动作的 reset law，不能仅凭“portfolio”名称就取得线性代理的闭式解；需要校验该局部代理或直接优化原有限合法动作。

本轮已完成的十计划结果仍是相同捕获条件下的有限经验联合 law。它没有测得扩散系数、连续跳跃强度或真实全历史条件分布，因此不被改称上述连续系统的验证实验。

## 6. 源码接口及下一项可核验工作

- 状态：以 E/C、快状态、输出承诺、预算与版本为完整恢复对象，额外记录事件种类、事件前后状态及费用账户。
- 动力学：分别实现 flow、随机事件 transition、强制 boundary reset；避免让同一 reset 在 flow 与事件积分中扣费两次。
- 价值：从同一 joint law 计算均值和净跳跃二阶矩，保留共享冲击交叉项；critic 绑定 task/model/law/target 世代。
- 时钟：profile 明列 decision delta、事件 delta 与 wall 秒；训练不得通过调整效用时钟而冒称输出改善。
- HIA：可承载预算/事件准入、流更新与矩计算的底层算子。已有局部整数准入证明和若干原生算子不等于整个混合网络已获证明；F64 误差、边界触发和真实调用费用仍需逐模块验证。
- 数值资格：后续固定有限标记 law 应分别核 k=0、确定费用、随机费用与共同模态跳跃的一阶矩/方差/风险一致性，以及强制边界极限。模型训练和真实编码器实验需另行绑定，不能由数值夹具替代。

## 参考文献与使用范围

[1] Zhiguo He and Wei Xiong (2012), “Rollover Risk and Credit Risk,” The Journal of Finance, 67(2), 391–430. DOI: 10.1111/j.1540-6261.2012.01721.x. 作者提供的已刊全文：https://www.princeton.edu/~wxiong/papers/rollover.pdf 。本稿只引用其扩散、冲击和内生边界建模背景，未把其金融闭式解称为神经网络定理。

[2] Elena Bandini (2019), “Constrained BSDEs Driven by a Non-Quasi-Left-Continuous Random Measure and Optimal Control of PDMPs on Bounded Domains,” SIAM Journal on Control and Optimization, 57(6), 3767–3798. DOI: 10.1137/18M1171205. 期刊：https://epubs.siam.org/doi/abs/10.1137/18M1171205 。本稿据期刊摘要核对内部/边界机制的区别；没有移用其完整存在、唯一性或比较定理来宣告本 NDU 系统已证明。

本稿数学推导未调用模型、求根器、native、provider，也未生成或修改科学实验结果。
