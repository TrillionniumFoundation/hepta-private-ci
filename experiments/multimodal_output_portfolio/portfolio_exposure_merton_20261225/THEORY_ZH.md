# 同时组合、随机路由与 NDU 的局部 Merton 型化简

状态：纯数学与源文档审读。本文没有运行模型、原子评价、资格程序或新实验。
下列结论区分固定奖励法则上的动作空间优化与真实生成动力学上的控制。
所有概率法则、任务评分和费用合同均须在比较前固定。

## 0. 与仓内已有工作的关系

主干原生联合 NDU 文档已经明确区分真实暴露、计算时间份额与 categorical
路由，给出一般条件性 BSDE/HJB、联合律的重要性和全局 root CE 口径。
本文不将这些已存在的结论重新计为新研究。这里补齐三项可直接审查的联系：

1. 同时组合的完整 Hessian 与随机选单个动作的线性指数矩；
2. 共同物理噪声下，状态风险与 累积产出风险交叉项的完整局部二次型；
3. 何时可平移为 entropic 特例，以及三次项和贴现分别为何阻止这种替换。

已实际读取的不可变源码依据：

- [native_joint THEORY_ZH.md，c85ff8b89a7111f5deb37e0c42434ab78dac2026](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)，文件 Git blob cc407ed1ab1a50e032e78f39149cdb26653a1e34。
- [continuous_allocation ADMISSIBILITY_ZH.md，bf90514c6b4c5ba890dafd69ae81b6a866b52744](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf90514c6b4c5ba890dafd69ae81b6a866b52744/experiments/multimodal_output_portfolio/continuous_allocation_20261225/ADMISSIBILITY_ZH.md)，文件 Git blob 9bd962c0112173ae54ef7128e424fc95207ef34c。

与已经完成审阅的连续时钟、参数切向和预算承诺理论衔接时，仍分别保留它们
自己的条件和边界：[continuous7375](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7375be7da782e54683699cd15f6cafb0871fef7d/experiments/multimodal_output_portfolio/continuous_ndu_clock_20261225)、
[参数梯度 aff835](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/aff8358511f06df758b65dcf24e698bd4a74ec2d)、
[CE promise0262](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0262bd427adc24710f3d208e6f982a5a85cc568c/experiments/multimodal_output_portfolio/ce_promise_budget_20261225)。
本稿不重跑、替换或重新验证这些已发布程序。

## 1. 固定联合奖励上的同时组合

设 R=(R_1,...,R_m)^T 是同一 episode 中定义的联合随机奖励。
取 eta>0、非空凸控制集 C，并令确定性费用 c 在 C 的邻域内二阶可微且凸。
先假设 R 有界；更一般地，只需相关指数矩及一、二阶导数在局部具有可交换
微分与期望的统一可积支配。本文不从有限样本拟合推断这些总体条件。

同时组合的真实净奖励为

  G_alpha = alpha^T R - c(alpha),
  J(alpha) = CE_eta(G_alpha)
           = -c(alpha) - log E[exp(-eta alpha^T R)]/eta.             (1)

“同时”表示这个线性联合奖励确实会被实现并按同一法则评分，而不是把一个
分类抽样概率改名为仓位。原始文本、图像、音频、视频本身没有由本公式赋予的
共同线性加法空间；如果任务定义不产生 (1)，本命题就不是它的目标函数。

定义严格正归一倾斜密度

  dP_alpha/dP = exp(-eta alpha^T R) / E exp(-eta alpha^T R).

对任意方向 h，密度的方向导数是
-eta (h^T R-E_alpha[h^T R]) dP_alpha/dP。因此

  grad J = E_alpha[R] - grad c,
  Hess J = -eta Cov_alpha(R) - Hess c.                              (2)

证明中费用从期望中提出，是因为 c(alpha) 在这里是确定数。若费用随机、依赖
路径，必须把它作为联合净奖励的一部分重新求导，不能照搬这一拆分。

(2) 在任意方向 h 上给出
h^T Hess J h=-eta Var_alpha(h^T R)-h^T Hess c h<=0。
故在固定联合法则、固定凸 C 上这是凹目标。若右侧在 C 的每个非零可行切向
方向严格为负，则相应可行区域上严格凹；紧 C 上最大值存在，严格凹时唯一。
一般一阶最优条件是
grad J(alpha*)^T(alpha-alpha*)<=0 对所有 alpha∈C；
它不是将各模态独立 CE 排序后自动得到的权重。

若只约束 alpha>=0、sum alpha=1，alpha 是总暴露的组成比例。
若 C 还编码真实资源、必需输出或可交付性，必须保留这些约束。不能为了使
数学组合好看而省略多输出生成、控制器或解码器的成本。

## 2. 随机只执行一个动作的目标不同

固定每个动作的完整净奖励 X_m，包括该动作的费用；记
M_m=E exp(-eta X_m)>0。在当前可见信息下，以概率 alpha_m 抽取一个动作，
随机器在给定可见历史 h 后与完整潜在结果独立，即
P(A=m | h,(X_j)_j)=alpha_m(h)，不能额外偷看隐藏目标或未来随机性。于是

  M_route(alpha)=sum_m alpha_m M_m,
  CE_route(alpha)=-log M_route(alpha)/eta.                          (3)

由于 log 单调，最大化 (3) 等价于最小化 simplex 上的线性函数。
它至少有一个顶点最优解，而且

  CE_route(alpha) <= max_m CE_eta(X_m).                            (4)

这没有说随机路由的 Hessian 等于 (2)。它只用了“只实现一个净奖励”的
完整混合律；联合奖励间的协方差不会产生同时持有的抵消。

(4) 有四个必须保留的范围：

- 若 alpha 随可见历史 h 改变，该论证逐 h 适用。确定性反馈策略可以按历史
  选择不同动作，因此不能据此说它不会胜过所有常数静态路线。
- 有额外跨历史资源约束、完整策略约束、动作概率下界、外部风险门时，可行
  simplex 被截断，最优点可能需要分数权重；先前可见 gate LP 就是这种情形。
- 另加 entropy/KL 奖励或非线性 c(alpha) 后，(3) 的线性目标已经改变。
- 一般非 entropic 的 NDU 聚合器、或随 alpha 改变的物理后继和偏好，不由
  (3) 推出“所有策略都应为纯动作”。必须分析实际递归目标。

如果 alpha(h) 使用了真实未观察标签或未来结果，得到的是另一个信息类，
上述可部署策略解释失效。

## 3. 一个同一联合法则下的严格反例

令 Y 为等概率的0/1变量，R_1=Y，R_2=1-Y，费用为零。
两个纯动作都有

  CE_eta(R_1)=CE_eta(R_2)
    = 1/2 - log cosh(eta/2)/eta < 1/2.

同时使用 alpha=(1/2,1/2) 的奖励逐样本恰为1/2，故 CE=1/2，
比任一纯动作高 log cosh(eta/2)/eta。
但独立抽取一个动作时，无论 alpha 是什么，结果仍是等概率0/1，
其 CE 一直等于两个纯动作的 CE。

这是精确符号例，不是数值实验或自然任务效果。它要求同一 Y 的联合配对。
若把两份 R 的关联换成另一个法则，组合值也会改变。它也不证明实际生成两个
输出的费用与只生成一个相同；实际资源可行性需另行成立。

## 4. 计算时间分配是第三种控制

例如各分量由独立 Brownian 噪声驱动，真实时钟满足 d tau_m=alpha_m dt。
在合适的时间变换合同下，

  dX_m = alpha_m b_m dt + sqrt(alpha_m) sigma_m dW_m.

单分量方差率是 alpha_m sigma_m sigma_m^T，生成元对份额通常线性。
这和同一真实噪声暴露 alpha^T sigma dW 的二次方差
alpha^T sigma sigma^T alpha 不同。若时钟共享噪声、相互耦合或有异步信息，
还须单独推导联合时间变换；本例没有给出任意时间共享的通式。

仓内已有连续 allocation profile 通过有界 driver 份额改变真实 QVI 演化，
并已证明该固定网格实数模型的可行性和局部训练条件。该 driver 经非线性边界、
质量推进、状态读出和 decoder 才产生奖励，所以它并不自动具有 (1) 的
固定线性 R，更不自动具有下一节的财富扩散系数。其原资格和费用保持不变。

## 5. 共同噪声下的条件性 NDU 控制模型

以下引入一个独立、明确受限的连续模型，只作光滑候选 HJB 的代数化简。
设 Brownian 维数为 q，外生/伴随状态 X∈R^n，累积标量产出 S∈R，
控制 alpha∈R^m。这里 (X,S) 必须是控制者实际可见的充分 Markov 状态，
W 在该可见过滤中为 Brownian，alpha 对此过滤渐进可测。若只有更大物理过滤
满足这些性质，应先完成过滤/信念建模，不能直接把隐藏状态提供给控制器：

  dS = (alpha^T mu - (1/2) alpha^T K alpha)dt + alpha^T sigma dW,
  dX = b dt + Sigma_x dW.                                         (5)

尺寸为 mu:m，K:m×m，sigma:m×q，Sigma_x:n×q。
K 对称半正定表示此局部二次费用。系数可依赖 (t,x,s)，但在这个化简中
b、Sigma_x、mu、sigma、K 本身不另依赖 alpha。若它们依赖 alpha，应保留
该依赖重新优化，而不能仍调用下面的矩阵逆。

固定共同常数 A>=0，取标量 BSDE driver

  f(t,x,s,y,z)=r-rho y-kappa y^3-A||z||^2,                         (6)

其中 r、rho、kappa 与控制无直接依赖，rho,kappa>=0。
设各合法反馈控制下 BSDE 适定且具有所需比较性质；候选 V 为 C^{1,2}，
相应 Itô/积分可合法使用。这里只推导条件性 Hamiltonian；不宣称新 HJB 的
存在、一般比较、reset/first-passage 边界或全400模型的连续化已经解决。

同一 Brownian 驱动带来

  Z = Sigma_x^T V_x + V_s sigma^T alpha.                           (7)

这里 V_x 和 V_xs 都是 n 维列向量。完整扩散生成元是

  L^alpha V =
    b^T V_x + (1/2)tr(Sigma_x Sigma_x^T V_xx)
    + V_s alpha^T mu - (1/2)V_s alpha^T K alpha
    + (1/2)V_ss alpha^T sigma sigma^T alpha
    + alpha^T sigma Sigma_x^T V_xs.                               (8)

最后一项是共同噪声的交叉二阶项，没有额外1/2。若把各状态噪声误当独立，
该项及下一式的一阶风险对冲项都会丢失。

令 C_Sigma=sigma sigma^T。把 (7) 的平方完整展开，并与 (8) 相加，得

  L^alpha V + f(t,x,s,V,Z)
    = H_0 + ell^T alpha - (1/2)alpha^T H alpha,                    (9)

  ell = V_s mu + sigma Sigma_x^T (V_xs - 2 A V_s V_x),              (10)

  H = (2 A V_s^2 - V_ss) C_Sigma + V_s K,                              (11)

  H_0 = b^T V_x + (1/2)tr(Sigma_x Sigma_x^T V_xx)
        + r-rho V-kappa V^3-A||Sigma_x^T V_x||^2.

尺寸检查：Sigma_x^T(V_xs-2 A V_s V_x) 为 q 维，
再乘 sigma 得 m 维，与 V_s mu 一致；H 为对称 m×m。
HJB 是 V_t+sup_alpha{右侧}=0，合法停止还需独立的 obstacle 与费用合同。

如果 X 包含由 alpha 消耗的剩余预算 B，则其漂移通常依赖 alpha；
这时 (5) 的 b 不受控制假设已不满足，必须加入 V_B b_B(alpha) 等项并重新
收集线性/二次项。不能只把 budget 塞入 X 的名字而漏掉它的生成元。
外部全局 CE 门的 promise-state 同理：它有自己的动态与交叉项。

## 6. 矩阵逆和 metric QP 何时成立

若 H 严格正定，无约束最大化 (9) 有唯一解

  alpha* = H^{-1} ell.                                            (12)

这是配方：
ell^T alpha-(1/2)alpha^T H alpha
=(1/2)ell^T H^{-1}ell-(1/2)||alpha-H^{-1}ell||_H^2。
对非空闭凸集 C，严格正定使该二次目标在无穷远趋向负无穷且严格凹，因而
唯一最大值等价于

  argmin_{alpha∈C} ||alpha-H^{-1}ell||_H^2.                        (13)

它一般不是逐坐标裁剪。若 C 处于低维仿射子空间，也可在该子空间上检查
正定性并约简坐标；这不等于宣称原 H 的全矩阵逆存在。

V_s>0 是把 S 理解为更有价值的累积产出、并使凸费用乘上正边际价值的自然
附加条件。在 V_s>0 时还能写有效风险曲率
2 A V_s - V_ss/V_s。但严格代数上，V_s>0 并不是 (12) 的必要条件：
只要 H 正定，配方即成立。若论文希望使用 Merton 式单调财富解释，
应显式假设 V_s>0，而不把它和“矩阵可逆”的必要条件混为一谈。

一个方便的充分条件是 A>0、V_s>0、V_ss<=0，并且
ker(C_Sigma) 与 ker K 没有非零公共方向。此时 (11) 正定。
这些曲率条件不是从“使用NDU”自动推出的；三次 driver 也没有保证 V 对 S
在整个状态域凹。

若 H 半正定但奇异：
ell∈range(H) 时无约束最优可有一族平坦解；ell 在 nullspace 有非零投影时，
目标沿该方向无界。若 H 有负特征值，无约束二次目标沿相应方向向正无穷。
紧约束集仍可保证有最大值，但非凹情形不能由 (12) 或普通凸 QP 保证全局性。

最后，逐状态的最大化只产生候选反馈。要称它最优，仍需选择器可测且合法、
受控正向过程/BSDE适定，以及对应验证定理的比较与积分条件。神经参数共享
策略类可能无法逐状态实现 (13)，有限数值求解也不自动满足这些前提。

## 7. 平移、贴现与 entropic 特例

### 7.1 单位平移不是三次NDU的默认性质

想令 V(t,x,s)=s+v(t,x)，至少需要终端任务对 s 单位平移、正向系数与动作
可行域适当不依赖 s，并且 driver/费用合同保持这种平移。
在 (5) 没有 rho s 漂移补偿时，直接把该形式代入 (6) 得

  -rho(s+v)-kappa(s+v)^3.

在其他系数、r及可行域都不依赖 s 的标准平移设定下，其余 Hamiltonian 项
不含 s。kappa>0 产生不能消去的 s^3 等项，因此不能用 s+v 化简。
即便 kappa=0，rho>0 仍产生 -rho s：单有“没有三次项”不够。
这些项虽然不直接出现在固定状态下 (10)(11) 的控制系数里，却通过整个
值函数改变 V_s,V_ss,V_x,V_xs，不能据此说它们不影响最优控制。

若 kappa=0 且 rho=rho(t) 为确定函数，在其余平移条件下可另试
V=a(t)s+v(t,x)，其中 a'=rho a、a(T)=1，
即 a(t)=exp(-integral_t^T rho du)。这已不是单位平移；
(11) 变成 2 A a(t)^2 C_Sigma+a(t)K。
若 rho 依赖 x，a 的状态导数又引入交叉和风险项，更不能自动套同一简式。

### 7.2 固定常数A与真正的熵CE

取 A>0、eta=2A、rho=kappa=0。对固定合法控制，若相应指数积分和鞅条件
成立，BSDE

  dY = -r dt + A||Z||^2 dt + Z^T dW

在 U=exp(-eta Y) 下由 Itô 公式变为

  dU = eta r U dt - eta U Z^T dW.

于是

  Y_t = -log E_t exp[-eta(G+integral_t^T r du)]/eta.                (14)

这才是相同固定 eta 的终端/累计 entropic 形式。
A=0 的风险中性极限应另写为条件期望，不用除以零的变换。

如果终端为 s+phi(x)，r、mu、sigma、K、b、Sigma_x 及控制域适当不依赖 s，
且相关解和策略类保持真正单位平移，则 V=s+v 给出

  V_s=1, V_ss=0, V_xs=0,
  H=eta C_Sigma+K,
  ell=mu-eta sigma Sigma_x^T v_x.                                 (15)

没有伴随状态风险或其交叉项为零时，(12) 才进一步化为
(K+eta C_Sigma)^{-1}mu。一般仍有 (15) 的对冲项。这是该特定加性状态/熵效用合同
的局部 Merton 型关系，不是任意模态、大模型或一般递归NDU的通用权重。

若把 S 当作不受限 Brownian 财富而令 G=S_T+phi(X_T)，G 通常无界。
即使其指数矩在有界控制/系数条件下有限，也不能直接引用此前要求有界终端的
S-infinity BSDE定理。应另给相应指数可积/鞅/验证条件，或在新的有界状态合同
中工作。本节没有用财富类比偷偷扩大已资格的有界理论。

## 8. 对 Hepta output-portfolio 接线的具体含义

| 拟使用的权重 | 必须实际固定或实现的对象 | 本稿给出的结论 |
|---|---|---|
| 同时组合 alpha^T R | 同一episode的完整联合R、线性实现、费用c、合法C | (2)的凹性与联合风险曲率 |
| 随机选择单个动作 | 各动作完整净law、合法可见概率、一次真实执行 | (3)(4)，不产生同时持有的对冲 |
| 计算时间份额 | 明确的受控时钟、噪声和资源账本 | 需时间变换生成元，通常不是暴露协方差 |
| 有界driver连续控制 | 真实Hepta推进、完整carry和实际decoder | 沿实际动力学优化；已有可行性不能替代(5) |
| Merton型局部QP | (5)(6)及光滑值函数、正确cross项、H正定/合法约束 | 条件性的(12)(13)，仍需验证与策略可实现性 |

Encoder 可以给出合法的初始 (X_0,S_0) 或完整 Hepta 初态；它没有因此提供
一个充分的控制状态或奖励法则。若 S 是推理时不可见的真值任务评分，不能
直接把它输入 (12)，而须另建可见充分状态或条件信念模型。可见输入记忆、belief、输出前缀、偏好状态和
真实预算若影响未来，应进入合法状态及条件law。物理输出完备性、隐藏目标的
过滤和实际控制开销继续沿原合同处理。

整个策略的外部 CE 门也不是固定状态的一条瞬间盒约束；需要合法的 promise-state
动态保证或另行固定的完整候选选择。用于训练时，(2) 或 (10)(11) 只是选定
模型的数学导数/局部控制结构，不能取代已资格的全state、policy score、
posterior和decoder反向链。用于推理时，必须保持冻结目标、状态/预算可行域
和控制器实际费用。本文没有新控制器实现、机器码资格、模型收益或全局神经
最优的主张。
