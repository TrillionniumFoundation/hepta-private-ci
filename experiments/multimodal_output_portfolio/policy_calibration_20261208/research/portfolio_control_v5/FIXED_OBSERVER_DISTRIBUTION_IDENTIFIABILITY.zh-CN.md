# 固定 observer payoff 不依赖声明概率分布时的不可辨识反例

## 1. 本附录解决的目标缺口

“训练一个会生成高效用样本的模型”和“恢复完整的条件生成分布”是两个可以同时研究、但必须分别声明的目标。本附录给出前者不蕴含后者的有限反例，同时构造能够进行 proper distribution fitting 的正值 harmonic NDU。结论不是任何 NDU 都不能拟合分布，也不声称当前 Hepta 模型已经发生分布坍缩。

这里使用已单独定义的 harmonic profile，而不是把仓库主线的 FixedQ32、zero-noise 回推或现有 entropic 训练重新命名。单阶段正值边界 G 给出

\[
U=i+\frac{\beta}{\mathbb E[1/G]},\qquad i\ge0,\quad\beta>0.
\]

i、β 是抽取当前随机输出前固定的常数。令 W=E[1/G]；最大化 U 与最小化 W 单调等价。后文的多阶段 inverse value 则是 1/U_t，两种位置会明确区分。

必须分清以下四个概率对象。

| 对象 | 含义 | 优化它意味着什么 |
|---|---|---|
| q(y｜x) | 给定部署可见输入 x 的外部真实条件律 | 研究对象；不是模型可以自由修改的标签分布 |
| pθ(ŷ｜x) | 模型最终交付的完整联合输出律 | 调整生成器；包括所有模态之间的依赖 |
| π(a｜h) | 给定可观察历史 h 的推理动作律 | 调整推进、查询、停止和资源选择 |
| μ(x) | 外部输入人口 | 决定如何跨输入汇总任务；不是 π 或 pθ |

在需要 latent 路径时，可进一步写完整过程律 Rθ,π(dξ｜x)，最终交付只是该路径律的一个可观察映射。不同路径律可以有相同的最终输出律；不同参数也可以表示同一个输出律。识别最终分布不等于识别内部参数、神经状态或路径。

外部 objective J 可以固定为“报告条件分布并接受 proper scoring”。下面使评分函数依赖报告 p，并没有让模型事后修改 J；改变的是预先声明的被评分对象和评分规则。proper scoring 的定义、log score 和 kernel score 的一般背景可参见 Gneiting–Raftery 原论文。[1] 本附录中的有限证明与具体 NDU 变换在下文直接给出。

## 2. 命题：固定单样本 payoff 可以只选择一个模式

固定一个部署可见 x，输出空间有限。外部 Y∼q(·｜x)，生成样本 Ŷ∼p(·｜x)，二者在给定 x 后独立。假设

\[
0<G(x,\hat y,y)<\infty
\]

是预先固定的 observer，不依赖声明的整个概率向量 p。定义

\[
f_{\hat y}(x)=
\mathbb E_{Y\sim q(\cdot|x)}
\left[\frac1{G(x,\hat y,Y)}\right].
\]

有限空间保证这些数有限且正。于是

\[
W(p;x)=\mathbb E_{p\otimes q}[1/G]
=\sum_{\hat y}p_{\hat y}f_{\hat y}.
\tag{1}
\]

令 A=argmin f。完整概率单纯形上的所有最优解恰好满足 supp(p)⊆A。证明是

\[
W(p)-\min f=\sum_{\hat y}p_{\hat y}
(f_{\hat y}-\min f)\ge0,
\]

等号恰在所有正概率输出属于 A 时成立。如果最优输出唯一，唯一最优概率律是该输出的点质量；如果所有 f 相同，所有报告都同分。这两种情形都不一般识别 q。

**量词边界。** 这是一类明确 payoff 的反例，不是所有 recursive utilities 的不可能性定理。若有额外的多样性、概率校准或跨轨迹约束，可行集合未必包含点质量。固定共享神经参数也未必能实现所有 p；此时只能说式 (1) 没有自动提供 proper fitting 性质，不能据此声称实际优化必然到达纯输出。若生成 Ŷ 与目标 Y 在给定部署信息后并非独立，必须使用实际联合律重新分析，不能暗中共享隐藏目标或 source ID。

### 2.1 一个精确的二元例子

令 q=(3/4,1/4)，输出匹配 Y 时 G=2，不匹配时 G=1。因此

\[
f=(5/8,7/8).
\]

在 i=0、β=1 时，真实分布报告与纯模式输出分别得到

\[
W(q)=11/16,\quad U(q)=16/11;\qquad
W((1,0))=5/8,\quad U((1,0))=8/5.
\]

8/5>16/11：这个 NDU 更偏爱始终输出第一类，尽管真实第二类概率为 1/4。若换成当前非指数参考中的 i=1/4、β=3/4，对应 U 为 59/44 与 29/20，排序仍相同。

若 q=(1/2,1/2)，则两个 f 都为 3/4；任何 p 都达到相同效用。因而仅观察最优效用也不能反推完整条件概率。

### 2.2 多模态边缘拟合不等于联合拟合

联合输出 (Y₁,Y₂) 上，q 把一半质量放在 00、一半放在 11；另一个 p 把一半放在 01、一半放在 10。两个模态的边缘都相同，却有完全相反的依赖关系。

如果评分只包含两项边缘 proper scores，它仍不能区分这两个联合律。全模态生成器的基础拟合目标需要针对所声明的联合分布，或者给出足够的条件分解；“每个模态都校准”本身不构成联合分布校准的证据。

## 3. 正面构造：让 harmonic NDU 恰好训练 log score

任务现在明确要求报告整个概率向量 p。先取有限、固定支持，q_y>0、p_y>0，令 c>0，定义

\[
G(p,Y)=\frac1{c-\log p_Y}.
\tag{2}
\]

由于离散概率 p_Y≤1，G 严格为正。其 harmonic inverse 为

\[
\begin{aligned}
W(p)
&=\mathbb E_q[1/G(p,Y)]\\
&=c+\mathbb E_q[-\log p_Y]\\
&=c+H(q)+D_{\rm KL}(q\Vert p).
\end{aligned}
\tag{3}
\]

所以最大 U=1/W，或最大固定 i+β/W，唯一达到于 p=q。KL 非负可以直接从 log z≤z−1 得到；在 q 的正支持上，等号条件要求相同概率。这里 payoff 明确依赖报告 p，已经不满足第 2 节的固定样本 payoff 前提，故不与反例矛盾。

需要保留五项条件。

1. 必须评分外部真实 Y 与部署可见 x 下的 p(·｜x)，不能让未观察目标进入 x，再把记忆 source 的得分解释成条件分布恢复。
2. p_Y 必须是真正声明分布的概率。对带 Hepta 隐变量与随机动作的模型，一个 latent 样本下的条件 likelihood 通常不等于最终边缘 likelihood；其 Jensen 下界或粒子估计须按自身目标与偏差分析。
3. 如果允许 q 存在零概率，p 只需在 q 的正支持上为正才能使交叉熵有限；但“几乎处处正”与实现要求的“所有声明分支正”不是同一数值域。若坚持所有类别 p_y>0，而 q 有零元素，q 不在该开放报告类内，最优值可能只有下确界。不能同时宣称全支持严格正、包含 q 和必然达到唯一最优。
4. 式 (2) 没有对全部 p 提供统一的 G 正下界。若预先规定 p_y≥ε>0，且 q 也属于该约束类，则

\[
\frac1{c-\log\epsilon}\le G(p,Y)\le\frac1c.
\]

此时仍在约束类上严格 proper。若 q 不满足概率下限，得到的是该类中的 KL 投影，不是 q。

5. 式 (2) 针对有限离散概率。连续密度可能大于 1，不能直接套同一个 c 就断言分母正；必须另做密度支持、界和参考测度设计。

**外层输入人口不能省略。** 对每个 x，最大 Uθ(x) 与最小 Wθ(x) 的最优点相同；共享有限神经参数下，最大 EμUθ(X) 与最小 EμWθ(X) 一般不同。例如两个可用模型的 inverse 值分别为 W_A=(1/4,1)、W_B=(1/2,1/2)，两个输入等概率。最小平均 W 选择 B，因为 1/2<5/8；最大平均 U 选择 A，因为 5/2>2。若 q 在所有 x 上同时可实现，则 pointwise proper 最优可以同时最优；这不消除受限模型类中的汇总目标差异。

如果需要精确对应平均条件 log loss，可以预先把输入随机性也放入同一个 harmonic 聚合：

\[
U_{\rm population}(p)
=\left(c+\mathbb E_{X\sim\mu,Y\sim q(\cdot|X)}
[-\log p(Y|X)]\right)^{-1}.
\tag{4}
\]

这与 Eμ[U(p;X)] 是不同的声明目标。

## 4. 不要求可计算边缘 likelihood 的有界 proper 构造

有限输出空间上的对称矩阵 K 满足 0≤K_{ij}≤1，并且对于所有非零、坐标和为零的向量 d，有 dᵀKd>0。最直接的例子是完整联合输出空间上的单位矩阵。

定义需最小化的 kernel score

\[
S(p,y)=p^\top Kp-2(Kp)_y.
\tag{5}
\]

其期望满足

\[
\mathbb E_q S(p,Y)-\mathbb E_q S(q,Y)
=(p-q)^\top K(p-q).
\tag{6}
\]

所以它严格识别 q。S∈[−2,1] 是一个保守全域界。取 c>2，再令 G=1/(c+S)，即可得到正值且有统一上下界的 harmonic proper profile。这个有限矩阵证明不依赖参数可辨识性，也没有声明任何特定神经模型可以达到全局最优。

若模型只提供独立完整样本 Z₁,…,Z_m∼p，m≥2，可以用

\[
\widehat S_m
=\frac1{m(m-1)}\sum_{i\ne j}K(Z_i,Z_j)
-\frac2m\sum_iK(Z_i,Y).
\tag{7}
\]

给定同一个可见 x，所有 Z_i 必须相互独立，且与外部目标 Y 条件独立。则 E[Ŝ_m｜Y]=S(p,Y)，并且每个实际 Ŝ_m∈[−2,1]。把终端随机变量声明为

\[
\widehat G=\frac1{c+\widehat S_m}
\]

后，有

\[
\mathbb E[1/\widehat G]
=c+\mathbb E_q S(p,Y).
\tag{8}
\]

c=3 时，1/4≤Ĝ≤1，不需要 p 的概率下限。这里 p 通过多个独立生成样本的联合律进入目标，式 (1) 的单样本线性结构已经改变。

这为实际 Hepta sampler 提供了一条可研究的拟合接口：在相同部署可见编码状态下运行 m 个完整、条件独立的生成过程，以完整多模态联合 bundle 计分，保留每条 latent、动作和 emission 的 score／transport 梯度路径。它没有要求把一个不可得的 marginal likelihood 当作已知。但是，它也没有证明有限 m 时的梯度方差、计算效率或真实语义质量已经可用；共享子树、重复同一噪声或只打分边缘会改变目标。

不能把式 (8) 替换成最大 EĜ，或对一次随机 Ŝ 取倒数后当作原期望 reciprocal 的无偏估计。多个粒子所需物理计算量也必须记录；它们不是一条部署路径的免费操作。已有 proper-kernel 研究可与这个方向比较，但当前冻结的 0.05 anchor 或当前 recursive bridge 并没有因此自动改成式 (8)。

## 5. Forward KL 正则给出什么样的 Gibbs 解

回到固定 f 的样本质量目标。选择固定参考分布 p⁰，所有 p⁰_y>0，τ>0，明确声明新的目标

\[
\mathcal L_\tau(p)=\sum_y p_y f_y
+\tau D_{\rm KL}(p\Vert p^0).
\tag{9}
\]

其中 f 有限，p 遍历完整有限单纯形。定义

\[
Z=\sum_y p_y^0 e^{-f_y/\tau},\qquad
p_y^\tau=\frac{p_y^0 e^{-f_y/\tau}}{Z}.
\tag{10}
\]

直接展开可得全局恒等式

\[
\boxed{\mathcal L_\tau(p)
=-\tau\log Z+\tau D_{\rm KL}(p\Vert p^\tau).}
\tag{11}
\]

因此 pτ 是唯一最优概率律，并在 p⁰ 的所有正支持上严格为正。全局唯一性针对该概率向量，不针对生成器参数。如果 p⁰ 某些概率为零，有限 KL 要求 p 不超出其支持；这些类别不能由该目标重新获得正概率。

这是一种**新的正则化 inverse-risk 目标**。它不是原始未正则 NDU 的最优分布，也通常不是最大 U(p)−τKL(p｜p⁰) 的解。后者一阶条件包含 U 关于 W 的导数，温度随未知最优 W 改变；单调变换只在没有额外可变项时保持最优化问题。

设 A=argmin f，则

\[
p^\tau\longrightarrow p^0(\cdot\mid A)\quad(\tau\downarrow0),
\qquad p^\tau\longrightarrow p^0\quad(\tau\uparrow\infty).
\]

有限 τ 保留支持，但 τ 很小时可任意集中到模式，不能把 full support 直接解释成准确恢复 q。与 p⁰(·｜A) 比较还给出

\[
0\le E_{p^\tau}f-\min f
\le\tau\log\frac1{p^0(A)}.
\]

如果神经模型只可实现一个受限的集合 {pθ}，式 (10) 可能不可实现。它最多是放宽问题的基准；不能将倾斜后的路径律或概率表直接当作 Hepta 控制器的可行解。

### 5.1 固定惩罚和指定 KL 预算不同

对约束问题 min p·f subject to KL(p｜p⁰)≤κ，固定 τ 只有在正确满足对偶与可行性条件时才对应指定 κ。κ=0 强制 p=p⁰；若 f 不恒定，且 0<κ<log(1/p⁰(A))，活跃约束对应某个有限正温度。

写 t=1/τ、p_t∝p⁰exp(−tf)，则

\[
\frac{d}{dt}D_{\rm KL}(p_t\Vert p^0)
=t\,\operatorname{Var}_{p_t}(f)\ge0.
\]

由连续性和边界可得到该区间的对应关系。κ≥log(1/p⁰(A)) 时可以达到未正则最优值，可能有多个可行最优分布。预设一个 λ=0.05 并不证明已解某个预声明的 KL 或 anchor 约束。

### 5.2 Proper likelihood anchor 不等于 forward KL Gibbs

若 q 全支持，优化

\[
\operatorname{CE}(q,p)+\alpha\,p\cdot f
\]

的内部最优条件为

\[
p_y=\frac{q_y}{\nu+\alpha f_y},
\qquad \sum_y\frac{q_y}{\nu+\alpha f_y}=1,
\]

分母严格正。这不是式 (10) 的 forward KL 倾斜。更直接地，在 p=q 处，交叉熵沿任意概率单纯形切向方向 d 的导数为 −Σd=0，但风险项导数为 αf·d。除非 f 为常数或另有特殊约束，有限正权重的复合目标会移动最优点。

因此即使 anchor 本身 strictly proper，有限权重的“效用 + anchor”通常也只是声明过的折中，不自动保证恢复 q。当前研究的 0.05 anchor 还须按它实际采用的具体 score 与外层目标解释，不能直接套本节公式追认其最优性。

## 6. 把 KL 放进哪个递归位置，才能得到明确的动态问题

固定生成核 Pθ、有限时域和部署可见状态 s。s 至少包含充分的可观察历史、剩余预算、时间、已交付前缀和必要信息状态；隐藏目标不是部署状态。合法动作集 A_t(s) 非空有限，硬约束逐状态落实，STOP 只能在真实满足交付约束时合法。

以下是一个**另行声明**的、可向后求解的正则化 harmonic profile：

\[
\begin{aligned}
W_T^\pi(s)&=1/G(s),\\
Q_t^\pi(s,a)&=\int W_{t+1}^\pi(s')P_\theta(ds'|s,a),\\
W_t^\pi(s)&=
g_{t,s}\left(
\sum_a\pi_t(a|s)Q_t^\pi(s,a)
+\tau_t(s)D_{\rm KL}(\pi_t(\cdot|s)\Vert\pi_t^0(\cdot|s))
\right),\\
g_{t,s}(z)&=\frac{z}{\beta_t(s)+i_t(s)z}.
\end{aligned}
\tag{12}
\]

i≥0、β>0、τ>0、π⁰ 及合法动作集合在抽取当前动作前已确定；π⁰ 对每个合法动作有正概率，非法动作不在该单纯形内。它们不能事后取决于实际抽出的动作。假设可测、有限且正值边界成立；需要统一数值界时，还需全域的 β、i、τ 和参考最小概率界。约束必须对条件历史具有可分解性；额外的跨轨迹期望约束要加入正确预算状态，不能隐含使用无约束 Gibbs。

因为 g 严格递增，给定最优后继 W*，节点上先解

\[
\min_\pi\left\{\sum_a\pi_a Q_t^*(s,a)
+\tau_t(s)KL(\pi\Vert\pi_t^0)\right\}.
\]

应用式 (11)，得到

\[
\pi_t^*(a|s)=
\frac{\pi_t^0(a|s)\exp(-Q_t^*(s,a)/\tau_t(s))}
{\sum_b\pi_t^0(b|s)\exp(-Q_t^*(s,b)/\tau_t(s))},
\]

\[
W_t^*(s)=g_{t,s}
\left(-\tau_t(s)\log\sum_a\pi_t^0(a|s)
e^{-Q_t^*(s,a)/\tau_t(s)}\right).
\tag{13}
\]

内部 soft minimum 是正的：它等于正的 Q 平均加非负 KL。向后归纳证明最优性：后继最优 inverse value 不大于任意其他可行后继值；条件平均和递增 g 都保持该顺序；当前 Gibbs 达到节点最小值。相同嵌套目标和相同剩余状态在未来重新求解时保留同一最优 continuation，因此在这些条件下具有动态一致性。它并未证明共享神经 θ 的全局联合训练最优。

式 (12) 的 τ 单位是 inverse utility 的惩罚尺度，并不是 entropic 风险厌恶参数 η。把 KL 放在 g 的里面是本 profile 的一个实质选择，不能不作声明便解释为所有 NDU 的标准形式。

### 6.1 换一个位置会改变算法

若改成

\[
\widetilde W_t=g_{t,s}(\pi\cdot Q)+\tau KL(\pi\Vert\pi^0),
\]

这也可以单独声明为一个嵌套动态目标，但内部一阶条件变成

\[
\pi_a\ \propto\ \pi_a^0
\exp\{-g'_{t,s}(\pi\cdot Q)\,Q_a/\tau\}.
\]

温度依赖尚未求出的 π。g 在 i>0 时为凹函数，因此不能沿用式 (9) 的严格凸性或直接套固定温度 Gibbs。

一个无随机分支的两阶段算术见证已足够区分位置。取 g(z)=z/(3/4+z/4)、终端 inverse 为 1，同一个非负惩罚数值为 1：

\[
g(g(1+1))=32/23,\qquad
g(g(1)+1)=8/5,\qquad
g(g(1))+1=2.
\]

在子节点、根节点和根聚合之后放惩罚，给出三个不同值。路径总 KL 也不能未经推导就等同式 (12)；若目标确实要用路径总 KL，应从该目标另推动态规划与必要状态。

Todorov 的 KL control 给出了特定 additive Markov 控制问题中的 Gibbs 最优控制和可线性化 Bellman 结构。[2] 本节只是使用有限单纯形上的 KL 变分恒等式；非线性 harmonic g 并没有因此成为该线性可解问题。

## 7. 动作正则、生成分布正则与输入风险不能互相代替

若 θ 固定、初始分布与环境核完全相同，仅改变 π，则在绝对连续与可积条件下，两个完整路径律的 KL 可以按条件动作拆解：

\[
KL(R_{\theta,\pi}\Vert R_{\theta,\pi^0})
=\mathbb E_{R_{\theta,\pi}}
\sum_t KL(\pi_t(\cdot|H_t)\Vert\pi_t^0(\cdot|H_t)).
\tag{14}
\]

证明直接来自路径似然比相乘、取对数再条件求期望；相同的环境转移项抵消。随机时长与 STOP 可以通过共同终止后的吸收符号对齐，并要求双方支持一致。

如果 θ 同时改变，core、emission 甚至初始随机状态的条件律也可能改变；其 likelihood ratio 不能被动作 KL 代替。确定性状态映射或支持不匹配还可能使路径 KL 无穷，不能凭一个 actor 的 softmax 就断言全部过程绝对连续。

最终输出是路径的映射。相同映射下，输出边缘 KL 不超过完整路径 KL；这可由有限或可积条件下的条件 KL 分解得到。反方向不成立：不同内部路径可以给出相同输出。因而限制动作 π 的变化、限制完整生成路径 R 的变化、限制最终联合输出 p 的变化，是不同的约束。

即使完整输出 KL(pθ｜p⁰) 很小，也只是相对参考 p⁰ 的保持；只有另有证据 p⁰≈q 时，才有条件把它解释为保持真实条件分布。输入人口 μ 的风险偏好又是另一层。不能把单输入动作的高熵、完整输出的多样性和跨输入的公平风险汇总当成同一件事。

## 8. 对 Hepta 训练与推理设计的直接含义

基础生成分布的拟合应有单独、明确的 proper joint objective：可计算的真实条件 likelihood，或经过条件独立与联合可辨识性证明的 proper sample score。价值目标可以用于预算、查询、停止和交付选择，但应承认它可能有意倾向高效用输出，因而改变原数据分布。

若同时优化 fitting 与效用，需声明复合目标或真正求解已声明的约束；报告 fitting、calibration、联合依赖和实际 NDU／成本各自的结果。固定权重不是约束可行性证明，有限样本得分不是完整分布识别证明。

这里的实现接口只是一项后续设计：不可把旧 entropic 实验、原 0.05 anchor、当前 finite-L recursive bridge 或已封存的 action-CV λ=0/1 研究直接改名为本附录的新目标。本附录没有修改这些源、人口或统计端点，也没有新增神经 forward、autograd 或 optimizer 更新。

## 9. 可执行有限检查及证据范围

独立脚本 portfolio_math/verify_ndu_distribution_identifiability_v1.py 只使用 Python 标准库，不导入项目 solver、Torch、模型或实验数据。其检查包括：

- 二元固定 observer 的 9 个报告和一个均匀目标完全同分反例；
- 21 个三分类正报告之间的 441 个 cross entropy = entropy + KL 精确形式对数恒等式；
- 81 个二元 kernel-score 期望风险差；每对 p、q 下 m=2、3 的 162 个完整采样律、共 1,944 个 tuple／target 结果，精确核验 U-stat 无偏与正值边界；
- 相同模态边缘、不同联合依赖在 additive kernel 下不可区分，而完整联合单位核可区分；
- 一个 p⁰=(1/2,1/3,1/6)、f_j=1+j log 2、τ=1 的 Gibbs 例子，精确最优 p*=(12/17,4/17,1/17)。45 个单纯形网格报告及 p* 本身都满足目标差 = KL(p｜p*)；另检查 3 个一阶条件；
- 递归惩罚位置的 32/23、8/5、2 以及输入人口平均目标的严格排序反转。

有理数用 Fraction。正有理数的对数用质因数形式恒等式表示；化成形式零足以证明这里的对数恒等式。脚本没有把近似 exp／log 数值当成严格实数排序证书；全域 KL 非负、Gibbs 唯一性与极限由前述解析证明支持。它没有枚举或证明一般神经模型的全局最优，也没有测量实际模型是否发生模式退化。

实际回执路径为 portfolio_math/NDU_DISTRIBUTION_IDENTIFIABILITY_EXACT_CHECK_V1.json。源与回执 SHA 另在审阅索引中绑定，不能把这份有限代数检查写成神经资格已通过。

## 参考资料

[1] Gneiting, T. and Raftery, A. E. (2007), Strictly Proper Scoring Rules, Prediction, and Estimation. 原论文支持 proper scoring 的定义、log／quadratic／kernel scores 与概率预测估计背景；本附录的 harmonic 变换与有限算例独立推导。
https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf

[2] Todorov, E. (2006), Linearly-solvable Markov decision problems. 原论文支持其特定 Markov 控制类的相对熵控制惩罚与 Gibbs／线性变换结构；本附录不把该结论外推为 harmonic NDU 的线性可解性。
https://proceedings.neurips.cc/paper/2006/file/d806ca13ca3449af72a1ea5aedbed26a-Paper.pdf
