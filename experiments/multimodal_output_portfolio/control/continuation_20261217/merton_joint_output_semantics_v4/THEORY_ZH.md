# Encoder 初值、递归 NDU 与可实现的多模态输出组合

本稿给出一条可实现的数学路线：把多模态输入编码成生成系统的初值，以生成动作、资源分配及停止决策为控制，用同一个递归 NDU 评价完整后续输出。关键工作是明确控制如何改变真实生成过程；不同生成机制对应不同方差，决定了能否出现 Merton 型组合公式。第 2–7 节为本项目的独立推导（含独立复核后的预算、质量承诺、有限树Bellman与梯度补全），文献用于说明随机控制与递归效用的背景。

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
h_\Delta(y)=(1+\delta\Delta)y+\eta\Delta y^3,
\]
其中 \(\delta,\eta,\alpha\ge0\)，且每一步使用同一约定的信息集。η表示递归曲率；质量门始终用κ，二者不混用。

\(h_\Delta'(y)=1+\delta\Delta+3\eta\Delta y^2>0\)，故逆解唯一。若只细分时间而保持每步 \(h(y)=9y/8+y^3/64\)，零阶段收益、正终值 c 的确定性递推满足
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
-\delta V-\eta V^3-\alpha\Gamma_s^a(V)\}.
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
\mathcal L_s^aV-c\cdot\nabla_BV+r-\delta V-\eta V^3
-\alpha\Gamma_s^a(V)]\}=0,
\]
并给一致的终端/边界条件。即时停止和有界hazard是不同控制类。

### 4.2 全局期望质量约束的有限树等价增广

初始任务下的期望质量门不能未经证明就变成逐状态动作门。当前固定目录继续保留原32个线性质量约束；一般有限生成树可以用条件质量承诺表达同一个可行性要求。

**定理前提。** 取有限时域 T≥1、有限观察树，先固定初始 context，使初始观察信息固定。所有期望均在这个初始信息下计算。令 \(\mathcal F_t\) 为真实可观察滤过，包含已经观察到的自身动作与随机选择；\(Q\in[0,1]^M\) 对 \(\mathcal F_T\) 可测，\(\kappa\in[0,1]^M\)。原物理策略类保持不变；辅助承诺只能使用这套观察历史，增广策略投影回真实动作后仍须属于原类。

对每一个原物理策略 \(\pi\)，下列两项等价：

\[
\mathbb E^\pi Q\ge\kappa,
\qquad
\exists K:\ K_0=\kappa,\quad K_t\in[0,1]^M,\quad
K_t\text{ 为 }\mathcal F_t\text{-可测},\quad
\mathbb E^\pi[K_{t+1}\mid\mathcal F_t]\ge K_t,\quad K_T\le Q.
\]

各不等式逐分量、几乎处处解释。充分性直接由塔式法则给出
\(\mathbb E^\pi Q\ge\mathbb E^\pi K_T\ge\cdots\ge K_0=\kappa\)。
必要性取 \(K_0=\kappa\)，\(K_t=\mathbb E^\pi[Q\mid\mathcal F_t]\)（t≥1）。有界条件期望留在单位盒内；第一步承诺不等式来自原质量门，后续是鞅等式，终端可测性给 \(K_T=Q\)。这个构造没有改变动作、输出 law 或 NDU 的条件信息，所以在同一物理策略类内，原问题与增广问题的 NDU 可行值集合相同。

**等式承诺也足够。** 事实上可无损要求
\(\mathbb E^\pi[K_{t+1}\mid\mathcal F_t]=K_t\)。给定原可行策略，记 \(m_l=\mathbb E^\pi Q_l\)，取
\[
c_l=\begin{cases}\kappa_l/m_l,&m_l>0,\\0,&m_l=0,\end{cases}
\qquad K_{t,l}=c_l\mathbb E^\pi[Q_l\mid\mathcal F_t],\quad 0\le t\le T.
\]
当 \(m_l=0\) 时，可行性与非负性强制 \(\kappa_l=0\)。因此 \(0\le c_l\le1\)，K 是有界真鞅，\(K_0=\kappa\)，\(K_T=c\odot Q\le Q\)。反向仍由塔式法则成立。这一结果依赖质量非负且有界；它没有把 NDU 或质量门改成另一个目标。可实现性上，它给出了分支承诺和等于当前承诺的选择，而不是必须预知未来质量的控制输入。

**初始信息与终端可测性。** 若 \(\mathcal F_0\) 非平凡，固定 \(K_0=\kappa(\mathcal F_0)\) 对应条件门 \(\mathbb E[Q\mid\mathcal F_0]\ge\kappa(\mathcal F_0)\)。上述等式构造可使用 \(\mathcal F_0\)-可测的比值 \(c_l=\kappa_l/\mathbb E[Q_l\mid\mathcal F_0]\)，分母为零时同样取零。真正的总体门 \(\mathbb E Q\ge\kappa\) 则允许随机初始承诺并要求 \(\mathbb E K_0\ge\kappa\)：必要性取所有时点的 \(K_t=\mathbb E[Q\mid\mathcal F_t]\)，充分性沿塔式法则。当前8个 context 各自定义的32条质量门属于逐 context 约束，不能用总体门替换。

例如，起点已观察到各半概率的 C∈{0,1}，终端 Q=C。总体均值满足 κ=1/2，但 C=0 分支不能支持固定承诺1/2。若所有观察信息平凡、终端还有一个未观察的 Bernoulli 质量 Q，则强制可观察常量 \(K_T\le Q\) 会迫使 \(K_T\le0\)，同样不等价于均值门。隐藏质量有两种准确处理：按真实时点与成本观察评分 mark；或仅对期望质量约束采用终端界 \(\bar Q_T=\mathbb E[Q\mid\mathcal F_T]\)。后者保留期望约束，但要求正确的条件质量模型。不能因此把带风险的终端 NDU payoff 也直接替换成条件均值。

**有限树的 Bellman 方程。** h 表示完整可观察历史，或已经证明充分的 Markov 状态；真实动作 a 后的可观察分支为 j，概率为 \(p_j^a\)。定义
\[
\mathcal K_h=\{k\in[0,1]^M:\exists\pi,\ \mathbb E_h^\pi Q\ge k\}.
\]
终端在 \(k\le Q(h)\) 时取 \(V_T(h,k)=G(h)\)，其余标记不可行。实现使用独立 feasibility 标志，不能把负无穷放入 mean–variance 平方。

记 \(J_+(a)=\{j:p_j^a>0\}\)，仅给实际正概率分支配置承诺：
\[
\mathcal A_h(k)=\{(a,(k_j)_{j\in J_+(a)}):\
k_j\in\mathcal K_{hj}\ (j\in J_+(a)),\
\sum_{j\in J_+(a)}p_j^ak_j\ge k,\quad
a\text{ 满足原资源、信息和控制约束}\}.
\]
零概率分支即使没有合法 continuation，也不因无法分配 \(k_j\) 而排除根动作。以下均值、方差与递推中的 j 均只遍历 \(J_+(a)\)。

在本节非负有界质量前提下，也可使用等式 \(\sum_{j\in J_+(a)}p_j^ak_j=k\)。局部证明如下：若 \(m=\sum_jp_j^ak_j\ge k\)，逐分量取 \(d_l=k_l/m_l\)（\(m_l=0\) 时取0），并令 \(k'_j=d\odot k_j\)。\(\mathcal K_{hj}\) 向下封闭，故新承诺仍可行且其期望恰为 k；V 对承诺非增，因此降低子承诺不会降低子值。在下一段的局部单调性条件下，父值也不降低。这证明“≥”与“=”两种承诺递推的 sup 相同，不要求质量可行集凸。定义
\[
\mathcal T_h^a(u)=h_\Delta^{-1}\!\left(r(h,a)\Delta+
\sum_jp_j^au_j-\alpha\left[\sum_jp_j^au_j^2-
\left(\sum_jp_j^au_j\right)^2\right]\right).
\]
若原控制类可按实际观察分支拼接，并满足第3节的共同支持域、单调性和不变性条件，则
\[
V_t(h,k)=\sup_{(a,k')\in\mathcal A_h(k)}
\mathcal T_h^a\!\left((V_{t+1}(hj,k_j))_j\right).
\]
证明分两向：任意合法策略的子分支值不超过对应 continuation 最优值，局部单调性给上界；反向选择各分支的最优或 ε 最优策略并拼接，承诺约束保持，有限分支与局部非扩张性控制 ε 误差。无单调性时，子分支值提高可能通过父层方差惩罚降低父值，所以这一标量 Bellman 递推需要实质的支持域条件。

**取到性与上半连续性。** 在完整有限树、有限节点动作下，令原 admissible 条件策略集合 \(\Pi_h\) 为有限条件概率单纯形的完整乘积，或该乘积的非空闭子集；因此 \(\Pi_h\) 本身紧。不能只要求它“属于”紧空间。固定真实转移核、有限 payoff 与上述有界连续递归聚合时，\(\pi\mapsto(\mathbb E_h^\pi Q,J_h(\pi))\) 连续。条件概率趋零处，统一有界的 continuation 使 \(p_j u_j\)、\(p_j u_j^2\) 趋零；完整条件策略空间提供同一连续延拓，不对零质量组做未定义的除法。

集合
\[
\{(\pi,k):\pi\in\Pi_h,\ 0\le k\le\mathbb E_h^\pi Q\}
\]
紧，故它在 k 上的投影 \(\mathcal K_h\) 是紧的下闭集合。每个可行 k 对应非空闭紧策略集，连续 J 取到最大值。若 \(k_n\to k\)，沿实现 \(\limsup V_h(k_n)\) 的子列选择最优 \(\pi_n\)，再由紧性取收敛子列 \(\pi_n\to\pi\)。连续性给 \(\mathbb E_h^\pi Q\ge k\) 及
\[
\limsup_n V_h(k_n)=J_h(\pi)\le V_h(k),
\]
所以 V 对 k 上半连续；可行集的包含关系给逐分量非增。一般闭策略类在质量阈值处切换仍可能造成跳变，此处不要求 V 连续。连续动作模型另需相应紧性、转移连续性和可测选择条件。

紧策略集合本身并不推出前面的 Bellman 拼接条件：该等式还要求原类对合法观察分支拼接封闭。零概率历史必要时可作有界形式补全，但不得扩张任何真实可达历史上的合法动作集。一个说明闭性必要性的有限例子是两动作收益0/1、质量恒0、原类只允许 \(p\in[0,1)\) 选择收益1；其 sup 为1但不取到。该例不满足上面明确的闭集合前提。

随机停止可以吸收成有限终端，但停止后的 utility、质量和成本必须保持原义，不额外重复折扣。若动作随机化的标签尚未被控制器观察，也不能把标签当成可单独分配承诺的已知分支。

**共享网络的范围。** 原控制头若是 \(q_\theta(s,B)\)，K 可以做可行性记账，但物理动作仍须服从同一个 \(q_\theta(s,B)\)。改为 \(q_\theta(s,B,K)\) 一般扩大或改变函数类，即使 episode 内 θ 不变也不能宣称两类等价。新含 K 的控制头是一个可研究的新模型，需要独立参数域、训练协议和同结构对照；原共享90类的上下界不能自动转移给它。固定共享 θ 的不同子状态最优策略也未必可以拼接，θ仍应保留为常量状态或外层参数决策。

一个直接例子是等概率观察 L/R 后选择动作，收益为动作与观察匹配的0/1值；原共享类只允许在两个分支使用同一概率 θ 选择 L，质量恒1，偏好参数取 \(\alpha=\delta=\eta=0\)。任一 θ 的全局值均为1/2，而各子分支分别最大化再拼接会错误给1。承诺记账或把 θ 作为常量状态不能授权分支改变 θ。训练共享网络时应直接优化同一全局 θ，或在保留参数一致性的策略集合上构造有效上界。

### 4.3 对偶与风险目标不能混写

另一条研究路线是原约束的外层Lagrangian
\[
L(\pi,\lambda)=J_{\rm NDU}(\pi)+
\lambda^\top(\mathbb E_\pi Q-\kappa),\qquad\lambda\ge0.
\]
任意λ对应的 \(\sup_\pi L\) 是原最大化问题的上界；非凸共享网络情形不能默认强对偶或可行策略自动恢复。

把 \(G+\lambda^\top Q\) 直接送入NDU通常会改变目标。即使只有一步，
\[
C_\alpha(G+\lambda^\top Q)=C_\alpha(G)+\lambda^\top\mathbb E Q
-2\alpha\lambda^\top\operatorname{Cov}(Q,G)-\alpha\lambda^\top\operatorname{Cov}(Q)\lambda.
\]
原Lagrangian没有最后两个风险项，递归h还带来额外非线性。实现可保留独立期望质量状态或上述承诺，不能把未经等价证明的奖励塑形写成原约束已求解。

### 4.4 可以精确求解的 Merton 型子模型

取共同标量latent z、控制 \(\pi\in A\subset\mathbb R^d\)：
\[
dz=(b_0+\mu^\top\pi)\,dt+\pi^\top S\,dW,\qquad
\Sigma=SS^\top,\qquad
r=r_0-\ell^\top\pi-\tfrac12\pi^\top Q\pi.
\]
共同噪声下的增量必须真实按π同时叠加。Q与下式C均取对称部分；反对称部分不改变二次型，但不能直接带入对称矩阵的投影与KKT公式。若资源消耗为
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

### 4.5 固定承诺扩散下的交叉项

第4.2节的等式承诺允许研究一个明确的连续模型：假设实际滤过具有所需 Brownian 表示，所选质量承诺是有界真鞅且有
\(dK=\Xi\,dW\)。这里 \(K\in[0,1]^M\)，\(\Xi\in\mathbb R^{M\times r}\)，z与K使用同一个 r 维 Brownian 噪声，\(S\in\mathbb R^{d\times r}\)。这些是附加模型条件；有限树等价性本身不证明一般质量过程具有纯 Brownian 表示。

令 \(V=V(t,z,B,K)\) 足够光滑，在一个给定状态固定承诺扩散控制 \(\Xi\)。联合二次变差给
\[
\Gamma(V)=\|V_zS^\top\pi+\Xi^\top\nabla_KV\|^2.
\]
二阶生成器相应为
\[
\tfrac12V_{zz}\pi^\top\Sigma\pi+
\pi^\top S\Xi^\top\nabla_KV_z+
\tfrac12\operatorname{tr}(\Xi\Xi^\top D^2_{KK}V).
\]
代入与第4.4节相同的阶段收益和确定性预算成本，π的 Hamiltonian 系数变成
\[
b_{\rm eff}^{K}=V_z\mu-\ell-V_Bd+
S\Xi^\top\big(\nabla_KV_z-2\alpha V_z\nabla_KV\big),
\qquad
M_{\rm eff}=Q+V_BC+(2\alpha V_z^2-V_{zz})\Sigma.
\]
因此在固定 \(\Xi\)、独立给定的非空闭凸π可行域、\(M_{\rm eff}\succ0\) 下，第4.4节的完成平方与投影结论仍成立，改用 \(b_{\rm eff}^{K}\)。不含π的承诺项为
\(\tfrac12\operatorname{tr}(\Xi\Xi^\top D^2_{KK}V)-\alpha\|\Xi^\top\nabla_KV\|^2\)。

若同时优化 \(\Xi\)，上述“不含π”项会参与联合优化，交叉项也不能删去；必须给出满足单位盒、终端承诺和真实信息限制的联合可行控制域。不能任意裁剪 K：裁剪通常改变鞅性质及生成器。在纯连续鞅模型中，某分量到达0或1后必须保持该边界值，扩散选择须与之相容。存在 emission/reset 或质量观察跳跃时，还需加入相应的承诺跳跃、联合生成器和风险项。

这完成了固定 \(\Xi\) 子问题的系数推导；一般增广随机目标问题仍需要自身的可行域、边界、比较原理与近似收敛分析。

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

一个有限目录的存在性结论可以准确成立：若 \(\Theta\) 为上述紧域、状态与 payoff 固定、真实连续 head 法则连续、所有continuation group的总概率质量在整个域上一致满足 \(W_g\ge\varepsilon_{\rm mass}>0\)、质量约束连续且可行集非空，则整个有限递归 J 连续，闭的可行子集紧，故共享类最优值能够取到。证明是有限次连续函数复合加 Weierstrass 定理。这个存在性结论不等于某次 SLSQP 或梯度训练已经找到该最优参数；实际 F32 运算或 Hamilton 量化另有各自的法则。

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

若α、δ、η也学习，固定Δ下完整隐式微分为
\[
h_\Delta'(V)\,dV
=\Delta\,dr+dC_\alpha\big|_{\alpha\ {\rm fixed}}
-\operatorname{Var}(Y)\,d\alpha-\Delta V\,d\delta-\Delta V^3\,d\eta.
\]
偏好参数的非负及单调支持域条件仍须保持。把这条局部伴随沿有限生成图反向传递，并收缩共同head、encoder、generator的Jacobian，可形成全局NDU训练梯度。

### 6.2 continuation group的两条链

先令各 continuation group 构成叶集合的互不相交分割。设无条件叶概率为ρ，组质量与条件概率为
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

当固定叶值、阶段收益、偏好参数及h，仅对概率坐标取光滑延拓导数时，当前mean–variance/h形式可取
\[
D_{g,i}=\frac{y_i-\alpha_g y_i^2+2\alpha_gm_gy_i}{h_g'(v_g)},\quad
\frac{\partial F_0}{\partial v_g}
=\frac{W_g[1-2\alpha_0(v_g-m_0)]}{h_0'(J)}.
\]
若阶段收益也依赖概率，D的分子还须加 \(\Delta\,\partial r/\partial p_i\)；偏好参数或叶值同时变化时，使用第6.1节的完整隐式微分。若组互相重叠，须按实际外层模型对所有包含该叶的组求和，不能直接沿用单组链式系数。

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

本版在 v2 的原结构上吸收[第二轮独立数学复核](../merton_joint_output_semantics_peer_v2/PEER_REVIEW_ZH.md)：补明固定初始信息、终端质量可测性和同一物理控制类；证明有界非负质量可无损使用鞅等式承诺；给出准确的有限树 Bellman 递推及其取到性、单调性和上半连续边界；补全固定承诺扩散下的 Merton 交叉项。另明确二次成本矩阵对称部分、向量质量对偶、分组梯度的分割假设与收益概率导数，并用η区分递归曲率与质量门κ。

v1、v2和两轮复核原件全部保留。v2原件为26419字节，SHA256为7bf866446685c811e70c0a79ac46e19c91c552ba2ee529b1e0d05cd2c1cc4842。本版本的文字处理不执行模型、优化器或科学脚本，不新增实验分数。有限树定理与有条件局部控制推导均不代替实际端到端训练、一般PDE比较或全局共享参数最优性证明。
