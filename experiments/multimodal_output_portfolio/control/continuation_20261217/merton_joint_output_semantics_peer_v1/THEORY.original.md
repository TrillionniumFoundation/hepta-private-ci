# Encoder 初值、递归 NDU 与可实现的多模态输出组合

本稿给出一条可实现的数学路线：把多模态输入编码成生成系统的初值，以生成动作、资源分配及停止决策为控制，用同一个递归 NDU 评价完整后续输出。关键工作是明确控制如何改变真实生成过程；不同生成机制对应不同方差，决定了能否出现 Merton 型组合公式。第 2–7 节为本项目的独立推导，文献用于说明随机控制与递归效用的背景。

## 1. 状态、控制与目标必须先落到生成语义

令原始输入为 x，包含文字、声音、图片、视频及其缺失掩码、时间戳和任务要求。可以取

\[
X_0=(z_0,g_{1,0},\ldots,g_{4,0},B_0,\beta_0),\qquad
z_0=E_\phi(x).
\]

这里 g_m 是第 m 个生成器的 prefix/cache/latent 状态，B 是剩余计算、时间或其他资源，\(\beta\) 是尚未观察到的任务信息的条件分布。E 可以由各模态 encoder 和共享 adapter 组成。把 x 压成一个向量本身并不证明 Markov 性；所需条件是：给定 X_t 和控制后，下一步转移及终端效用的条件分布不再依赖被丢弃的历史。无法满足时，须保留历史或使用 belief 状态，并单独评价状态近似误差。

控制可含生成哪个模态、给各流多少计算、是否重算或 refine、是否 reset，以及何时 STOP。需要区分文本 token/音频块/视频帧的离散事件与连续 latent 更新。一个统一候选模型是

\[
dX_t=b_\theta(X_t,a_t)\,dt+\sigma_\theta(X_t,a_t)\,dW_t
+\int j_\theta(X_{t-},a_t,\xi)\,N(dt,d\xi),\qquad
dB_t=-c(X_t,a_t)\,dt.
\]

跳跃可以包括 emission、first passage 和 reset，但其强度、信息何时可见以及边界规则都须由实际实现定义。停止输出为 \(O_\tau=D_\theta(X_\tau)\)。

终端标量 G 应评价整个输出 bundle 对原任务的完成情况，包含跨模态一致性；另以质量与资源约束限定可接受控制，例如
\(\mathbb E[Q_m(O_\tau,x)]\ge\kappa_m(x)\)、\(B_t\ge0\)。
期望质量门与逐样本质量保证是不同要求。token 数、像素数、波形幅度不能未经标度直接充当可比较的“收益”。预算、实耗、外部调用成功、保存成功、内容质量也应各有字段和单位。

Merton (1971) 的背景价值在于同时组织状态动力学、预算及动态选择；Duffie–Epstein (1992) 的背景价值在于递归效用及条件下的动态一致性。下文的神经生成模型和具体 NDU 不是直接移植两篇论文的结论。[1,2]

## 2. 三种“输出组合”有三种风险项

### 2.1 同时产生并加权的可比较随机输出

如果所有 \(Y_i\) 是在同一条件信息下联合定义、可同时实现的标量结果，最终结果确实为 \(Y_\pi=\sum_i\pi_iY_i\)，则

\[
\mathbb E[Y_\pi]=\pi^\top\mu,\qquad
\operatorname{Var}(Y_\pi)=\pi^\top\Sigma\pi,
\quad\Sigma_{ij}=\operatorname{Cov}(Y_i,Y_j).
\]

证明由期望线性性和协方差双线性性直接得到。这个模型需要联合生成机制与联合观测；单独跑四种模态后只保存四个边际方差，不能确定交叉协方差。对异构原始媒体，线性组合可发生在共同 latent 更新或已定义的效用增量层，而非任意相加字节。

### 2.2 随机选一个完整生成器

若 A 按 \(\pi\) 取值，给定 A=i 后只产生 \(Y_i\)，记其均值、方差为 \(\mu_i,v_i\)。在抽取 A 之前的信息下，全方差公式给出

\[
\operatorname{Var}(Y_A)
=\sum_i\pi_i(v_i+\mu_i^2)-(\pi^\top\mu)^2.
\]

其中包含生成器均值之间的差异，通常不等于 \(\pi^\top\Sigma\pi\)。例如两个确定输出分别为 0、1，权重各一半：同时加权输出恒为 1/2，方差为零；随机选择一个的方差为 1/4。对 \(C_\alpha(Y)=\mathbb E Y-\alpha\operatorname{Var}Y\)，两种值分别为 \(1/2\) 与 \(1/2-\alpha/4\)。

进一步，一步完整输出的 categorical 目标是

\[
C_\alpha(Y_A)=\pi^\top\mu
-\alpha\pi^\top(v+\mu\odot\mu)+\alpha(\pi^\top\mu)^2.
\]

当 \(\alpha\ge0\) 时它对 \(\pi\) 为凸函数。在没有附加约束的概率单纯形上，至少有一个最优顶点：由凸性
\(C(\pi)\le\sum_i\pi_iC(e_i)\le\max_iC(e_i)\)。
所以不能仅凭“风险惩罚”预言随机混合一定有分散收益。质量约束、未来动态状态和共同输出任务可以改变最优控制问题，但必须显式进入模型。

若风险评价发生在 A 已观察之后，信息集已经不同。先对各 A 条件评价再平均也可能得到另一准则。实现应固定评价时的信息集，不能随结果改变 conditioning。

### 2.3 每个短时间步选择一种生成动作

若一个离散事件生成器的强度由 \(r_i\) 控制，

\[
\mathcal L^r f(x)=\sum_i r_i[f(T_i x)-f(x)],
\qquad
\Gamma^r(f)=\sum_i r_i[f(T_i x)-f(x)]^2.
\]

两者都对 r 线性。若持续时间 \(\Delta\) 内随机选一种 diffusion 模式，以 \(\pi_i\) 分配时间，平均协方差为
\(\sum_i\pi_i\sigma_i\sigma_i^\top\)，而不是
\((\sum_i\pi_i\sigma_i)(\sum_i\pi_i\sigma_i)^\top\)。

后一个式子描述共同噪声下同时叠加增量。两者的交叉项不同；快速切换控制不会自动产生同时持有的协方差抵消。因此项目应在接口中声明：动作概率、事件强度、计算时间比例还是共同 latent 增量的权重。四种字段不应统称 portfolio weight 后交给同一个公式。

## 3. 与时间尺度一致的递归 NDU

采用明确步长 \(\Delta\) 的局部递推

\[
h_\Delta(V_t)
=r_t\Delta+\mathbb E_t[V_{t+\Delta}]
-\alpha\operatorname{Var}_t(V_{t+\Delta}),\qquad
h_\Delta(y)=(1+\delta\Delta)y+\kappa\Delta y^3,
\]
其中 \(\delta,\kappa,\alpha\ge0\)，且每一步使用同一约定的信息集。

\(h_\Delta'(y)=1+\delta\Delta+3\kappa\Delta y^2>0\)，故逆解唯一。若只细分时间而保持每步 \(h(y)=9y/8+y^3/64\)，零阶段收益、正终值 c 的确定性递推满足
\(0<V_0\le c(8/9)^N\)，固定总时长下会随 N 增加而趋零。这是更换了偏好强度，不能当作原连续时间问题的网格细化。

同理，固定每步 STOP 概率 p 会使平均物理等待时间不超过 \(\Delta/p\)。固定连续 hazard \(\lambda\) 对应
\(p_\Delta=1-e^{-\lambda\Delta}\)。
原离散问题的概率下限与新时间尺度必须分别声明；不能同时保持一个严格正的每步 STOP 下限并声称任意精细网格保持同一有限 hazard。

本目录的 continuous_time_ndu_scaling_v2 已给出一个确定性实例的完整有理包围。它检验上述时间尺度区别；随机生成器、未知任务分布及 PDE 的解性质各有额外条件。

### 单调性与动态递推的条件

在共同确定区间 \([a,b]\) 上，若 \(2\alpha(b-a)\le1\)，则 \(C_\alpha\) 单调且对一致范数为 1-Lipschitz。令 \(Z_s=X+s(Y-X)\)，有

\[
\frac d{ds}C_\alpha(Z_s)
=\mathbb E[(1-2\alpha(Z_s-\mathbb EZ_s))(Y-X)].
\]

括号内非负、期望为 1。对 \(Y\ge X\) 得单调性；对任意 X,Y，用 \(|Y-X|\le\|Y-X\|_\infty\) 积分得非扩张。结合 \(h_\Delta^{-1}\) 的导数不超过 1，得到局部递推稳定性。条件只在共同支持域内成立；一般 mean–variance 函数并非全空间单调。

有限时域、可按状态拼接的 admissible Markov 控制和上述条件下，可以用同一递推作后向动态规划。共享神经参数造成的跨状态耦合必须另行保留，见第 5 节。

## 4. HJB、跳跃与 Merton 型局部解

假设受控 Markov 模型成立，V 足够光滑，以下一阶条件展开对所考察控制一致，并有适当的稳定性与解的唯一性条件。将第 3 节递推除以 \(\Delta\) 并令其趋零，得到候选 HJB：

\[
0=V_t+\sup_{a\in A(x,B)}
\{\mathcal L^a V+r(x,a)-\delta V-\kappa V^3-\alpha\Gamma^a(V)\},
\quad V(T,x)=G(x).
\]

其中 \(\Gamma^a(V)=\mathcal L^a(V^2)-2V\mathcal L^aV\)。对 diffusion，
\(\Gamma^a(V)=\|\sigma_a^\top\nabla V\|^2\)；对跳跃，还包括
\(\int[V(x+j)-V(x)]^2\nu_a(dj)\)。
这是依赖已声明假设的控制方程推导；对具体神经 jump/reset 系统仍需验证这些假设、边界和解理论。

停止若采用有界 hazard，会贡献
\(\lambda[(G_{\rm stop}-V)-\alpha(G_{\rm stop}-V)^2]\)。
允许立即自由停止则属于 obstacle 问题，不能直接等同于有界 hazard 项。

### 可以精确得到局部组合公式的子模型

取一个共同标量 latent 状态 z，控制 \(\pi\in A\subset\mathbb R^d\)：

\[
dz=(b_0+\mu^\top\pi)\,dt+\pi^\top S\,dW,\quad
\Sigma=SS^\top,\quad
r=r_0-\ell^\top\pi-\tfrac12\pi^\top Q\pi.
\]

这里共同噪声下的增量确实按 \(\pi\) 同时叠加，Q 对称。令
\(b=V_z\mu-\ell\)、
\(M=Q+(2\alpha V_z^2-V_{zz})\Sigma\)。
所有依赖 \(\pi\) 的 Hamiltonian 项准确等于

\[
H(\pi)=b^\top\pi-\tfrac12\pi^\top M\pi.
\]

若 \(M\succ0\)，无约束最优为 \(\pi_0=M^{-1}b\)；在非空闭凸 A 上，

\[
\pi^*=\arg\min_{\pi\in A}
(\pi-\pi_0)^\top M(\pi-\pi_0)
\]

是唯一最优。证明只需完成平方：
\(H(\pi)=\tfrac12 b^\top M^{-1}b-\tfrac12(\pi-\pi_0)^\top M(\pi-\pi_0)\)。
这给出一个明确可实现的约束二次规划。M 半正定时须处理零方向和存在性；M 非正定时不能照抄这个唯一性公式。增加预算状态时，\(-V_B c(\pi)\) 也应进入 Hamiltonian，其线性或二次部分相应改变 b、M。

这就是可借鉴的 Merton 型结构：给定状态、价值函数导数、可实现的联合噪声与成本，求局部控制。它没有直接给出未知 encoder、decoder、价值函数及所有网络权重的闭式解。若真实过程属于第 2.3 节的 categorical 调度，Hamiltonian 的噪声结构要换成相应的线性生成器。

## 5. 共享神经头与逐节点最优的区别

部署中的同一个参数 \(\theta\) 在所有状态产生 \(q_\theta(x)\)。因此应求

\[
J^*_{\rm shared}=\sup_{\theta\in\Theta_{\rm feasible}}
J(E_\phi,G_\psi,q_\theta).
\]

逐节点独立选任意 q 的 Bellman/occupancy 松弛允许更大的控制集合。它可以形成上界，但不能把各节点各自最优的 q 拼成一套共享网络参数。若把 \(\theta\) 纳入状态并规定 episode 内 \(\dot\theta=0\)，固定参数条件的动态评价与外层参数选择可清楚区分；在线改变参数则需要把更新动作、成本及状态变化纳入新控制问题。

在当前固定目录，原五动作各23个 box4 参数可准确投影成每动作16个共享 state 系数和 root/child 两个 offset，即至多90个有效系数。offset 的必要充分域为
\(|a|\le24,\ |2b-a|\le24,\ |a-b|\le4\)。
它保持所有72节点的 state 权重共享，不能改成每个节点一套 head。

一个有限目录的存在性结论可以准确成立：若 \(\Theta\) 为上述紧域、状态与 payoff 固定、真实连续 head 法则连续、所有 group 质量有严格正下界、质量约束连续且可行集非空，则整个有限递归 J 连续，闭的可行子集紧，故共享类最优值能够取到。证明是有限次连续函数复合加 Weierstrass 定理。这个存在性结论不等于某次 SLSQP 或梯度训练已经找到该最优参数；实际 F32 运算或 Hamilton 量化另有各自的法则。

当前 research 线把严格可行候选作为 lower，把包含共享类的松弛作为 upper。两者相减只能给最优性差距的上界。新数值提案没有通过原质量门、精确实数法则和递归值包围前，不能更新严格 lower。

## 6. 全局 NDU 怎样产生训练梯度

设局部下一层值为 \(Y_\theta\)，其条件分布也依赖 \(\theta\)，均值为 m；令 \(s_\theta\) 为条件概率密度或质量函数的 score，且合法交换微分与期望。对固定 \(\alpha\)：

\[
\partial_\theta C_\alpha(Y_\theta)
=\mathbb E[(1-2\alpha(Y-m))\partial_\theta Y]
+\mathbb E[(Y-\alpha Y^2+2\alpha mY)s_\theta].
\]

证明：分别微分 \(m-\alpha(\mathbb E[Y^2]-m^2)\)。第一项来自值/生成状态的变化，第二项来自条件 law 的变化；score 期望为零，因此可从第二项的 influence 中减去任何条件常数作中心化。

再除以 \(h_\Delta'(V)\)，并计入阶段收益的导数，便得到局部递归伴随。沿有限生成图反向传递，再收缩共同 head、encoder、generator 的 Jacobian，可形成全局 NDU 梯度。若 \(\alpha,\delta,\kappa\) 也学习，须把它们的显式导数加回，不能沿用固定参数公式。

公共 continuation group 的权重和组内归一 law 都随 policy 改变。某叶概率的灵敏度包含
\(\partial R_{\rm outer}/\partial W_g+
(\partial R_{\rm outer}/\partial R_g)
(\partial R_g/\partial\mu_i)\)；
漏掉第一项会变成另一训练方向。当前共享90内核正是保留这两条链后，合并到全部共同参数。

对离散 token 和 first-passage/reset，须采用对应离散概率导数、合法的重参数化或明确的边界项。平滑替代的导数应按替代问题评价，不能直接声称为原混合过程的精确导数。

## 7. 实现顺序与推理结构

第一层是可重复的生成状态协议：各模态 encoder 产物、mask、时间轴、prefix/cache、预算及可观察信息都有来源和布局，初值能被真实生成器消费。

第二层是原生成动作和质量/成本观察：实际执行器返回输出及正常结束、失败、缺失状态；评价器产生有单位、可对照的全局 terminal utility 与各模态约束。先用有明确真值的有限任务闭合数值链，再扩展到真实媒体；shadow receipt 和 budget 字段不能代替实测。

第三层是训练。冻结生成器时，先训练共享控制头，并用同结构、同初值、同调参菜单的 mean/普通 RL 对照。随后逐步解冻 adapter、encoder 和 decoder，将终端与 continuation NDU 的梯度传入。数据分布、质量标度或生成器改变后，原固定目录上界及质量门的结论也须按新问题重建。不能把控制头进步描述成整个 foundation model 已训练成功。

第四层是推理。价值网络近似未来 NDU，用当前状态和预算求合法动作；具有第 4 节二次结构时可以解小型约束 QP，其他情形用相应有限控制或受限优化。动作执行后用真实结果更新状态并重规划，STOP 由同一目标比较。所有模式共同使用 terminal utility 和质量约束，而不是分别最大化四个互不相容的局部分数。

HIA 的近期作用是有界动作控制、状态协议、整数票据/预算和特定程序验证。浮点张量、tanh/softmax、递归伴随、任意精度区间和设备调度应由明确的数值后端提供并绑定语义。编译等价与学习后效用提高需要不同的验证：改变 policy 以提高 NDU 本来就可能改变行为，不能伪装成保持行为的编译优化。

## 8. 可检验的判定标准

| 目标 | 需要的结果 |
|---|---|
| encoder 成为生成初值 | 真实四模态数据、缺失/时间轴信息、初值消费者及可复现 forward |
| NDU 动态控制有定义 | 同一信息集、归一 law、支持与单调性域、停止/重置规则 |
| Merton 型公式可用 | 实现的联合增量与协方差形式吻合；M 的条件与可行控制集明确 |
| 新训练法优于强基线 | 同任务/状态/预算的对照，全部结果及失败保留，独立质量与效用验收 |
| 共享类最优性差距缩小 | 新可行 lower 与覆盖原类的 upper；分别绑定实数、Torch 与执行量化 law |
| 全模态大模型成立 | encoder/decoder 参数实际更新、持久 checkpoint 后续真实加载，未见输入/跨模态任务验证 |
| HIA 承接计算 | 对应数值/设备语义、实际后端和正常完整执行记录 |

由此，用户提出的方向在数学建模上可行，且能给出训练和推理的具体接口。它的核心可研究贡献是“共同生成状态上的递归全局效用控制与共享参数学习”；组合公式的形式应由真实生成机制导出。当前有限目录的严格上下界、时间尺度验算和实际小模型 forward 是沿这条路线的实质子结果，完整大模型和全局最优仍需要表中相应结果。

## 文献与项目推导

1. Robert C. Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3, 373–413. [刊出原文扫描](https://www.sfu.ca/~kkasa/Merton_71.pdf)。本轮已实际打开，文献背景限于随机控制、预算、状态与组合选择。
2. Darrell Duffie and Larry G. Epstein (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394. [作者保存的刊出原文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本轮已实际打开，文献背景限于递归效用及其条件性质。
3. 本目录 continuous_time_ndu_scaling_v2/THEORY_ZH.md：时间尺度、支持域、HJB/跳跃的条件推导及独立确定性验算。
4. 本目录 continuous_policy_shared90_research_v1/SHARED90_ZH.md：固定目录共享参数投影与必要耦合约束。
5. 本目录 continuous_policy_shared90_interval_research_v1/STRICT_REAL_LAW_ZH.md 和 ERROR_DETAILS_ZH.md：最终 F32 参数作为准确实数系数时的固定有理包围及误差细节。

本文新增的是推导与实现约束；没有把本稿写作计作新训练、模型调用或新的候选分数。
