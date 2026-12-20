# Encoder 初值、递归 NDU 与可实现的多模态输出组合

本稿给出一条可实现的数学路线：把多模态输入编码成生成系统的初值，以生成动作、资源分配及停止决策为控制，用同一个递归 NDU 评价完整后续输出。关键工作是明确控制如何改变真实生成过程；不同生成机制对应不同方差，决定了能否出现 Merton 型组合公式。第 2–7 节为本项目的独立推导（含独立复核后的预算、质量承诺和梯度补全），文献用于说明随机控制与递归效用的背景。

## 1. 状态、控制与目标必须先落到生成语义

令原始输入为 x，包含文字、声音、图片、视频及其缺失掩码、时间戳和任务要求。可以取

\[
X_0=(z_0,g_{1,0},\ldots,g_{4,0},B_0,\beta_0),\qquad
z_0=E_\phi(x).
\]

这里 g_m 是第 m 个生成器的 prefix/cache/latent 状态，B 是剩余计算、时间或其他资源，\(\beta\) 是尚未观察到的任务信息的条件分布。E 可以由各模态 encoder 和共享 adapter 组成。把 x 压成一个向量本身并不证明 Markov 性；所需条件是：给定 X_t 和控制后，下一步转移及终端效用的条件分布不再依赖被丢弃的历史。无法满足时，须保留历史或使用 belief 状态，并单独评价状态近似误差。

控制可含生成哪个模态、给各流多少计算、是否重算或 refine、是否 reset，以及何时 STOP。需要区分文本 token/音频块/视频帧的离散事件与连续 latent 更新。一个统一候选模型是

\[
ds_t=b_\theta(X_t,a_t)\,dt+\sigma_\theta(X_t,a_t)\,dW_t
+\int j_\theta(X_{t-},a_t,\xi)\,N(dt,d\xi),\qquad
dB_t=-c(X_t,a_t)\,dt,\quad X_t=(s_t,B_t).
\]

这里 s 汇集非预算状态；上式先采用有限活动、可积的未补偿跳跃模型。一般无限活动模型须另定补偿/截断规则。跳跃可以包括 emission、first passage 和 reset，但其强度、信息何时可见以及边界规则都须由实际实现定义。事件式资源扣除在第 4 节以增广跳跃表示。停止输出为 \(O_\tau=D_\theta(X_\tau)\)。

终端标量 G 应评价整个输出 bundle 对原任务的完成情况，包含跨模态一致性；另以质量与资源约束限定可接受控制，例如
\(\mathbb E[Q_m(O_\tau,x)]\ge\kappa_m(x)\)、\(B_t\ge0\)。
期望质量门与逐样本质量保证是不同要求。token 数、像素数、波形幅度不能未经标度直接充当可比较的“收益”。预算、实耗、外部调用成功、保存成功、内容质量也应各有字段和单位。

Merton (1971) 的背景价值在于同时组织状态动力学、预算及动态选择；Duffie–Epstein (1992) 的背景价值在于递归效用及条件下的动态一致性。下文的神经生成模型和具体 NDU 不是直接移植两篇论文的结论。[1,2]

## 2. 三种“输出组合”有三种风险项

### 2.1 同时产生并加权的可比较随机输出

如果所有 \(Y_i\) 是在同一条件信息下联合定义、可同时实现的标量结果，且当前权重对该信息集可测，最终结果确实为 \(Y_\pi=\sum_i\pi_iY_i\)，则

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

上述平均协方差是瞬时率。冻结一步起点系数，先抽 A，再取条件独立的标准创新 \(\xi\)，令 \(\Delta Z=b_A\Delta+\sigma_A\sqrt\Delta\,\xi\)，则完整有限步协方差还包括漂移选择项：
\[
\operatorname{Cov}_t(\Delta Z)
=\Delta\sum_i\pi_i\sigma_i\sigma_i^\top+
\Delta^2\left[\sum_i\pi_i b_i b_i^\top-\bar b\bar b^\top\right].
\]
共同噪声下同时叠加增量则产生前述交叉项。快速切换的极限还需非预见控制、创新结构及平均化条件；切换本身不会自动产生同时持有的协方差抵消。因此项目应在接口中声明：动作概率、事件强度、计算时间比例还是共同 latent 增量的权重。四种字段不应统称 portfolio weight 后交给同一个公式。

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

括号内非负、期望为 1。对 \(Y\ge X\) 得单调性；对任意 X,Y，用 \(|Y-X|\le\|Y-X\|_\infty\) 积分得非扩张。结合 \(h_\Delta^{-1}\) 的Lipschitz常数不超过 \((1+\delta\Delta)^{-1}\)，得到局部递推稳定性。条件只在共同支持域内成立；一般 mean–variance 函数并非全空间单调。例如 \(\alpha=1\)，X恒0，Y各半概率取0、3，虽 \(Y\ge X\)，却 \(C_1(Y)=-3/4<0\)。

把这一性质用于整个时域，还要保持支持域。一组可核充分条件是终端值位于 \([a_T,b_T]\)，所有阶段收益在 \([r_{\min,t},r_{\max,t}]\)，并且
\[
2\alpha(b_{t+\Delta}-a_{t+\Delta})\le1,\qquad
h_\Delta(a_t)\le a_{t+\Delta}+r_{\min,t}\Delta,\qquad
h_\Delta(b_t)\ge b_{t+\Delta}+r_{\max,t}\Delta.
\]
若允许停止，当前停止值也须落在当前区间。由 \(C_\alpha(a)=a,C_\alpha(b)=b\) 和单调性，后向归纳即可证明所有合法continuation留在对应区间。小步长不能消除有限跳跃或远尾结果的支持宽度。

有限时域、可按状态拼接的admissible Markov控制和上述域条件下，可以用同一递推作动态规划。全局期望质量约束需要第4节的承诺增广；共享神经参数造成的跨状态耦合还须按第5节保留。

## 4. HJB、预算、质量承诺与 Merton 型局部解

### 4.1 局部与资源约束的控制方程

先考虑已由状态和资源表达的合法动作集 \(A(s,B)\)，令 \(\mathcal L_s^a\) 只作用于非预算状态 s。假设受控Markov模型成立，V足够光滑，一阶展开对控制一致，并具备所需稳定性与解性质。若预算仅按确定性速率消耗，第3节递推给出候选HJB：
\[
0=V_t+\sup_{a\in A(s,B)}
\{\mathcal L_s^aV-c(s,a)\cdot\nabla_BV+r(s,a)
-\delta V-\kappa V^3-\alpha\Gamma_s^a(V)\}.
\]
终端 \(V(T,s,B)=G(s,B)\)。这里
\(\Gamma_s^a(V)=\mathcal L_s^a(V^2)-2V\mathcal L_s^aV\)。
对diffusion，\(\Gamma=\|\sigma_a^\top\nabla_sV\|^2\)；确定性预算漂移不增加二次变差。也可以直接用完整增广生成器，此时不能再次扣同一 \(-c\cdot\nabla_BV\)。

推导是
\[
\mathbb E_tY=V+\Delta(V_t+\mathcal L_s^aV-c\cdot\nabla_BV)+o(\Delta),
\quad
\operatorname{Var}_tY=\Delta\Gamma_s^a(V)+o(\Delta).
\]
它是有条件的方程识别；具体神经jump/reset系统的比较原理、边界与网格收敛仍须证明。

若token、refine或调用在事件发生时整块耗费资源，应使用
\[
(s,B)\longmapsto(T_i s,B-k_i),\qquad
\mathcal L_{\rm jump}^aV=\sum_i r_i[V(T_i s,B-k_i)-V(s,B)].
\]
风险项用同一个增广差值的平方，并禁止无法支付的动作。随机资源变化还会产生状态/资源的交叉二阶项，不能沿用仅确定性预算的简式。

当某预算耗尽且无合法零成本继续动作、必须输出时，设对应边界为 \(V=G_{\rm stop}\)。若仍有零成本动作，应使用受限控制或state-constraint边界，而不能强制同一Dirichlet条件。多个资源在各边界面分别处理。

对给定当前状态下确定的停止值，有界hazard贡献
\(\lambda[(G_{\rm stop}-V)-\alpha(G_{\rm stop}-V)^2]\)。
停止还带随机mark时，须对这两项按其条件law积分。允许立即自由停止则可写候选obstacle方程
\[
\max\{G_{\rm stop}-V,\;V_t+\sup_a[
\mathcal L_s^aV-c\cdot\nabla_BV+r-\delta V-\kappa V^3
-\alpha\Gamma_s^a(V)]\}=0,
\]
并给一致的终端/边界条件。即时停止和有界hazard是不同控制类。

### 4.2 全局期望质量约束的有限树等价增广

初始条件下的 \(\mathbb E[Q_m(O_\tau)]\ge\kappa_m\) 不能未经证明就隐含进逐状态 \(A(s,B)\)。任意拼接两个局部控制可能破坏其整体期望约束。当前固定有限目录可以保留原32个线性质量不等式；一般有限生成树还可通过**条件期望承诺**准确恢复动态可行性。

考虑有限时域、有限观察树和有界 \(Q_m\in[0,1]\)，控制及承诺都仅依赖实际可观察滤过 \(\mathcal F_t\)。随机停止可先吸收为有限终端。在状态中加入 \(K_t\in[0,1]^M\)，规定
\[
K_0=\kappa,\qquad
\mathbb E[K_{t+1}\mid\mathcal F_t]\ge K_t,\qquad
K_T\le Q(O_T).
\]
动作除真实生成控制a外，还选择各个**可观察下一分支**的承诺 \(k'(s')\)，并按同一真实转移law满足
\(\sum_{s'}P_a(s'|s)\,k'(s')\ge k\)。
终端仅接纳 \(k\le Q(s)\)。私有未观察信息不能用于分配分支承诺。

这个增广与原期望可行性等价：

1. 任意增广可行策略，由条件期望的塔式法则，
   \(\mathbb E Q\ge\mathbb E K_T\ge K_0=\kappa\)，故原策略可行。
2. 任意原可行策略，取 \(K_t=\mathbb E[Q\mid\mathcal F_t]\)（\(t\ge1\)）、\(K_0=\kappa\)。除起点可能是严格不等式外，承诺满足鞅等式，且 \(K_T=Q\)，故可扩成增广可行策略。
3. 这些承诺没有改变真实生成控制或输出law，因此同一递归NDU目标的可行值集合也相同。

在有限观察树、有限生成动作、连续递归聚合及第3节单调支持域条件下，分支承诺在闭的有界集合中选择；加上终端可行条件，可用增广状态 \((s,B,K)\) 作后向递推。若动作集连续，还须保证相应紧性、转移与聚合连续性和可测选择。该论证提供有限模型的准确实现，不声称已经建立一般连续状态随机目标PDE。

如果质量门只约束起始任务总体的平均值，则起始承诺分配也只须满足 \(\mathbb E K_0\ge\kappa\)；不能擅自强化成每个输入各自达到同一κ。当前仓库32条门按8个固定context分别定义，必须保留其逐context范围。

共享神经参数 \(\theta\) 不会因增加K而变得可自由拼接。若同一episode中θ固定，控制仍被 \(a=q_\theta(s,B,K)\) 限定，θ须作为常量状态或外层决策保留。

### 4.3 对偶与风险目标不能混写

另一条研究路线是原约束的外层Lagrangian
\[
L(\pi,\lambda)=J_{\rm NDU}(\pi)+
\lambda^\top(\mathbb E_\pi Q-\kappa),\qquad\lambda\ge0.
\]
任意λ对应的 \(\sup_\pi L\) 是原最大化问题的上界；非凸共享网络情形不能默认强对偶或可行策略自动恢复。

把 \(G+\lambda Q\) 直接送入NDU通常会改变目标。即使只有一步，
\[
C_\alpha(G+\lambda Q)=C_\alpha(G)+\lambda\mathbb E Q
-2\alpha\lambda\operatorname{Cov}(G,Q)-\alpha\lambda^2\operatorname{Var}(Q).
\]
原Lagrangian没有最后两个风险项，递归h还带来额外非线性。实现可保留独立期望质量状态或上述承诺，不能把未经等价证明的奖励塑形写成原约束已求解。

### 4.4 可以精确求解的 Merton 型子模型

取共同标量latent z、控制 \(\pi\in A\subset\mathbb R^d\)：
\[
dz=(b_0+\mu^\top\pi)\,dt+\pi^\top S\,dW,\qquad
\Sigma=SS^\top,\qquad
r=r_0-\ell^\top\pi-\tfrac12\pi^\top Q\pi.
\]
共同噪声下的增量必须真实按π同时叠加，Q对称。若资源消耗为
\(c=c_0+d^\top\pi+\tfrac12\pi^\top C\pi\)，确定性预算项给
\[
b_{\rm eff}=V_z\mu-\ell-V_Bd,\qquad
M_{\rm eff}=Q+V_BC+(2\alpha V_z^2-V_{zz})\Sigma.
\]
多资源对各 \(V_{B_k}d_k,V_{B_k}C_k\) 求和。依赖π的Hamiltonian准确等于
\[
H(\pi)=b_{\rm eff}^\top\pi-\tfrac12\pi^\top M_{\rm eff}\pi.
\]
预算记录真实可支付资源；r中的额外成本是目标偏好，两者的单位与是否重复处罚须明确。

若 \(M_{\rm eff}\succ0\)，令 \(\pi_0=M_{\rm eff}^{-1}b_{\rm eff}\)。无约束最优为π0；在非空闭凸A上，唯一最优为
\[
\pi^*=\arg\min_{\pi\in A}
(\pi-\pi_0)^\top M_{\rm eff}(\pi-\pi_0).
\]
完成平方证明该结论：
\(H=\frac12b_{\rm eff}^\top M_{\rm eff}^{-1}b_{\rm eff}
-\frac12(\pi-\pi_0)^\top M_{\rm eff}(\pi-\pi_0)\)。
正定性给严格凸距离和强制性，因此A无需紧。等价KKT条件为
\(0\in M_{\rm eff}\pi^*-b_{\rm eff}+N_A(\pi^*)\)。

无约束半正定M时，若b在其值域内，最优集为 \(M^+b+\ker M\)；否则有非零零空间线性方向导致目标向上无界。若A紧，无论M是否半正定，连续目标都有最优，但不定情形一般属于非凹二次问题，不能用凸QP唯一性结论。

这里得到的是给定价值导数、真实联合噪声、成本及局部可行域的控制解。加入质量承诺后的完整价值函数取决于K，若K也有随机变化，生成器和风险项要包含其梯度、交叉项及合法承诺控制。上面的简化QP并未求解该完整增广系统，也没有给出未知encoder/decoder和所有共享权重的闭式解。真实过程属于categorical调度时，要换成第2.3节的生成器结构。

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

一个有限目录的存在性结论可以准确成立：若 \(\Theta\) 为上述紧域、状态与 payoff 固定、真实连续 head 法则连续、所有continuation group的总概率质量在整个域上一致满足 \(W_g\ge\eta>0\)、质量约束连续且可行集非空，则整个有限递归 J 连续，闭的可行子集紧，故共享类最优值能够取到。证明是有限次连续函数复合加 Weierstrass 定理。这个存在性结论不等于某次 SLSQP 或梯度训练已经找到该最优参数；实际 F32 运算或 Hamilton 量化另有各自的法则。

当前 research 线把严格可行候选作为 lower，把包含共享类的松弛作为 upper。两者相减只能给最优性差距的上界。新数值提案没有通过原质量门、精确实数法则和递归值包围前，不能更新严格 lower。

## 6. 全局 NDU 怎样产生训练梯度

### 6.1 固定取导坐标

令条件参考空间与积分变量ω不随参数变化，
\(P_\theta(d\omega)=p_\theta(\omega)\nu(d\omega)\)，并固定原始可观察历史/滤过。\(Y_\theta'(\omega)\) 在固定ω下取导，
\(s_\theta=\partial_\theta\log p_\theta(\omega)\)。
需要可微性、支配可积性和支持/边界处理，才能交换微分与积分、得到 \(\mathbb E_\theta s_\theta=0\)。encoder状态可作为固定原始历史的可微函数；不能默认随参数改变的信息压缩具有同一条件微分算子。

对于固定α，均值m满足
\(m'=\mathbb E[Y']+\mathbb E[Ys]\)，二阶矩导数为
\(\mathbb E[2YY']+\mathbb E[Y^2s]\)。因此
\[
\partial_\theta C_\alpha(Y_\theta)
=\mathbb E[(1-2\alpha(Y-m))Y']
+\mathbb E[(Y-\alpha Y^2+2\alpha mY)s_\theta].
\]
score均值为0时，可从其influence减去与当前积分变量无关的条件常数作中心化。

完整重参数化和物理输出密度score不能重复计算同一分布移动。例如 \(Y_\theta=\theta+\varepsilon,\varepsilon\sim N(0,1)\)：固定基础噪声表示下 \(Y'=1,s=0\)；固定输出坐标y表示下 \(Y'=0,s=y-\theta\)。两种表示各自给导数1，混用二者会错误得到2。离散/连续混合估计器必须逐部分固定坐标，每次概率迁移只计一次。

若α、δ、κ也学习，固定Δ下完整隐式微分为
\[
h_\Delta'(V)\,dV
=\Delta\,dr+dC_\alpha\big|_{\alpha\ {\rm fixed}}
-\operatorname{Var}(Y)\,d\alpha-\Delta V\,d\delta-\Delta V^3\,d\kappa.
\]
偏好参数的非负及单调支持域条件仍须保持。把这条局部伴随沿有限生成图反向传递，并收缩共同head、encoder、generator的Jacobian，可形成全局NDU训练梯度。

### 6.2 continuation group的两条链

设无条件叶概率为ρ，组质量与条件概率为
\[
W_g=\sum_{j\in g}\rho_j>0,\qquad p_{g,i}=\rho_i/W_g,\qquad
v_g=F_g(p_g,y_g),\qquad J=F_0(W,v).
\]
固定叶值，记 \(D_{g,i}=\partial F_g/\partial p_{g,i}\)，取光滑延拓。由商法则，
\[
\frac{\partial v_g}{\partial\rho_i}
=\frac{D_{g,i}-\sum_{j\in g}p_{g,j}D_{g,j}}{W_g}.
\]
所以对组g中的叶i，准确链式系数是
\[
\frac{\partial J}{\partial\rho_i}
=\frac{\partial F_0}{\partial W_g}
+\frac{\partial F_0}{\partial v_g}
\frac{D_{g,i}-\sum_jp_{g,j}D_{g,j}}{W_g}.
\]
第一项是外层组概率质量的变化，第二项包括组内归一law；遗漏任意一项、中心化或分母都会改变训练方向。总叶质量为1时，导数最终作用在 \(\sum_i d\rho_i=0\) 的切向扰动上；共同常数的梯度自由度不影响结果。叶值也依赖参数时，再加入相应值路径导数。

当前mean–variance/h形式可取
\[
D_{g,i}=\frac{y_i-\alpha_g y_i^2+2\alpha_gm_gy_i}{h_g'(v_g)},\quad
\frac{\partial F_0}{\partial v_g}
=\frac{W_g[1-2\alpha_0(v_g-m_0)]}{h_0'(J)}.
\]
令所有h为恒等、α和阶段收益为0，必须恢复
\(J=\sum_i\rho_i y_i\)。上述式子给
\(v_g+W_g(y_i-v_g)/W_g=y_i\)，直接通过这个必要一致性检验。
当前共享90数值内核保留两条链并与逐叶标量实现对照；该实现事实由实际实验记录支持，纸面公式不代替执行证据。

对离散token、first-passage和reset，须采用对应概率导数、合法重参数化或明确边界项。平滑替代的梯度只对应其替代问题。未知真实生成器的端到端梯度和其数值实现仍须在实际训练中验证。

## 7. 实现顺序与推理结构

第一层是可重复的生成状态协议：各模态 encoder 产物、mask、时间轴、prefix/cache、预算及可观察信息都有来源和布局，初值能被真实生成器消费。

第二层是原生成动作和质量/成本观察：实际执行器返回输出及正常结束、失败、缺失状态；评价器产生有单位、可对照的全局 terminal utility 与各模态约束。先用有明确真值的有限任务闭合数值链，再扩展到真实媒体；shadow receipt 和 budget 字段不能代替实测。

第三层是训练。冻结生成器时，先训练共享控制头，并用同结构、同初值、同调参菜单的 mean/普通 RL 对照。随后逐步解冻 adapter、encoder 和 decoder，将终端与 continuation NDU 的梯度传入。数据分布、质量标度或生成器改变后，原固定目录上界及质量门的结论也须按新问题重建。不能把控制头进步描述成整个 foundation model 已训练成功。

第四层是推理。价值网络近似未来 NDU，用当前状态和预算求合法动作；具有第4.4节二次结构且其正定条件成立时可以解小型约束QP，其他情形用相应有限控制或受限优化。动作执行后用真实结果更新状态并重规划，STOP 由同一目标比较。所有模式共同使用terminal utility与按任务定义的质量约束。全局期望门采用原有限轨迹约束或第4.2节承诺状态，不能仅以逐模态局部分数代替。

HIA 的近期作用是有界动作控制、状态协议、整数票据/预算和特定程序验证。浮点张量、tanh/softmax、递归伴随、任意精度区间和设备调度应由明确的数值后端提供并绑定语义。编译等价与学习后效用提高需要不同的验证：改变 policy 以提高 NDU 本来就可能改变行为，不能伪装成保持行为的编译优化。

## 8. 可检验的判定标准

| 目标 | 需要的结果 |
|---|---|
| encoder 成为生成初值 | 真实四模态数据、缺失/时间轴信息、初值消费者及可复现 forward |
| NDU 动态控制有定义 | 同一信息集、归一law、不变支持域、停止/重置、可支付预算与全局质量承诺 |
| Merton 型公式可用 | 实现的联合增量与协方差形式吻合；M 的条件与可行控制集明确 |
| 新训练法优于强基线 | 同任务/状态/预算的对照，全部结果及失败保留，独立质量与效用验收 |
| 共享类最优性差距缩小 | 新可行 lower 与覆盖原类的 upper；分别绑定实数、Torch 与执行量化 law |
| 全模态大模型成立 | encoder/decoder 参数实际更新、持久 checkpoint 后续真实加载，未见输入/跨模态任务验证 |
| HIA 承接计算 | 对应数值/设备语义、实际后端和正常完整执行记录 |

由此，用户提出的方向在数学建模上可行，且能给出训练和推理的具体接口。它的核心可研究贡献是“共同生成状态上的递归全局效用控制与共享参数学习”；组合公式的形式应由真实生成机制导出。当前有限目录的严格上下界、时间尺度验算和实际小模型 forward 是沿这条路线的实质子结果，完整大模型和全局最优仍需要表中相应结果。

## 文献与项目推导

1. Robert C. Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3, 373–413. [刊出原文扫描](https://www.sfu.ca/~kkasa/Merton_71.pdf)。本轮已实际打开，文献背景限于随机控制、预算、状态与组合选择。
2. Darrell Duffie and Larry G. Epstein (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394. [作者保存的刊出原文](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本轮已实际打开，文献背景限于递归效用及其条件性质。
3. [连续时间NDU理论](../continuous_time_ndu_scaling_v2/THEORY_ZH.md)：时间尺度、支持域、HJB/跳跃的条件推导及独立确定性验算。
4. [共享90参数推导](../continuous_policy_shared90_research_v1/SHARED90_ZH.md)：固定目录共享参数投影与必要耦合约束。
5. [严格实数法则](../continuous_policy_shared90_interval_research_v1/STRICT_REAL_LAW_ZH.md)与[误差细节](../continuous_policy_shared90_interval_research_v1/ERROR_DETAILS_ZH.md)：最终 F32 参数作为准确实数系数时的固定有理包围及误差细节。

本文新增的是推导与实现约束；没有把本稿写作计作新训练、模型调用或新的候选分数。

## 独立复核与修订记录

本版吸收[独立数学复核](../merton_joint_output_semantics_peer_v1/PEER_REVIEW_ZH.md)的预算、信息、质量承诺及梯度修订。原17,331字节稿与复核原件保留；本版新增有限观察树质量承诺的双向等价证明，并明确其与连续状态问题和共享参数约束的边界。没有新增求值分数、训练调用或全局最优结论。

