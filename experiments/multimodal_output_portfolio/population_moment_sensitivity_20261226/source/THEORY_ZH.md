# 受控有限条件律的 population C、B 与回归 Z：完整切向和反向合同

版本：独立数学研究 V1。原生 weighted-law 补丁及其已完成 25 项测试原件不变。本稿不启用 consumer、不修改 RunStart、不采用生产参数，不使用模型、银行、目标样本或外部求解器。

## 0. 本稿补什么，以及源码基准

现有原生数值链已经能将显式有限条件律的正质量、increment 与 utility 转成中心化 population 矩，再求回归系数。新的缺口是：控制同时改变质量、状态增量和 continuation 时，反向链不能只对 continuation 求导。本稿给出同一真实条件律下的完整微分，并区分协方差的时间存储约定、增量坐标、费用位置及最终精度转换。

源码事实以 SOURCE_BINDINGS.json 为准。其中研究基准为 8f2b580047987cd78ae07906e10191863797acf0。原 conditional_moments.rs 将 cross_moment 保持在 increment 单位；covariance.rs 在 RatePerSecond 下解 Z(C/h)=B/h；z_conversion.rs 将明确坐标的 Z 转到 original increment 后作 Q24 nearest/ties-to-even。数值 admission、分解、条件数与 residual 检查以及 DENY_ALL 均保留。[S1–S4]

当前研究 C0 的原字源为 weighted Bernoulli driver blob 20076b640b1f7aacb68f6b67580d5655d2917573 与 HcsnWeightedAdapter blob a22e547197003dd7dc6a15542bac5e87b74502ec。后者先计算隐式 driver，再减本层 current_fee；child 已包括 child 自己的费用。它不是将当前费用移入 cubic 反解。[S5–S6]

本稿中的所有等号首先是实数数学等号。新增精确核对使用 Fraction；没有将现有 F64 累加器的离散输出、Q24 舍入或硬 codec 解释成处处可微函数。

## 1. 固定可见条件与合法有限律

**概率与资源控制分开。** 记 π_out（若沿既有记号也可写 α）为上游四模态输出资源配置；其分量是合法配置/工作量，未必是概率，也不由本文要求和为 1。p_i=P(successor=i | 可见历史, π_out, 其他参数) 才是条件事件概率。下面的 raw weights w_i 只是该条件律的质量表示，绝不能直接解释成四模态 allocation。若上游还存在 E/A/B 等离散动作路由，另记 π_route,a；第 6 节的 π_a 专指这组路由概率。π_out→p/x/y 的实际 Jacobian 需要来源模型提供，本稿不从一张有限 law 表推断它。即使将 action 和 event 合成 joint atoms，其概率因子导数也必须分别保留；非线性 C0 的层次不能据此随意合并。

固定一个在决策边界以前可见的条件 h_vis，以及一个有限的、在邻域内共同合法的有序 successor 集合 i=1,...,n。令控制和模型参数 θ 位于开集 Θ；对每个 i 给定

w_i(θ)≥0，W(θ)=Σ_i w_i(θ)>0，p_i(θ)=w_i(θ)/W(θ)；
x_i(θ)∈R^d，y_i(θ)∈R^r。

w 是真实条件质量或与其成共同正比例的质量，不是将非等权两支伪装成两个等权独立样本。x 是明确单位的 driver increment；y 是同一条件律下的 continuation utility。固定可见历史的条件化定义、真实来源、概率与 successor 顺序必须在求矩之前确定；匹配 digest 不能证明无未来信息泄漏。

假设这些函数在考察点邻域 C1，W 有严格正下界，且所有方向所需 successor 合法。若状态本身随 θ 变化，这里 w_i、x_i、y_i 已表示把该状态路径代入后的总函数。不能用“固定条件层”遮掉变化的 belief、物理 state、encoder、policy 或时钟。反之，只给一张保存表而没有它对 θ 的导数，并不足以确定下文的切向。

对于方向 v，点表示 D_θ[·]v。质量导数为

(1)  dot p_i=(dot w_i-p_i dot W)/W，dot W=Σ_i dot w_i，Σ_i dot p_i=0。

若 w_i 在一个开邻域非负、可微且在内点为零，则该点 dot w_i=0。若只考虑参数域边界的一侧、允许支撑出现或消失，必须使用合法的单侧导数和直接 dot p 公式；dot p/p 的 score 写法在零质量点不适用。特别是不存在的 branch 不能为方便求导而虚构 continuation。

定义

μ=Σ p_i x_i，ν=Σ p_i y_i，
a_i=x_i−μ，b_i=y_i−ν，
C=Σ p_i a_i a_i^T∈R^(d×d)，
B=Σ p_i b_i a_i^T∈R^(r×d)。

这是 population 矩：没有 n/(n−1) 或权重版 Bessel 修正。样本数是支持大小，不是 iid 置信度或有效样本量。权重缩放不改变理想 p；原生 max-weight scaling 仅是数值实现策略，不能由其 normalization_residual 单独得出原实数 law 的误差外包。

## 2. 完整切向公式及证明

均值导数为

(2)  dot μ=Σ dot p_i x_i+Σ p_i dot x_i，
     dot ν=Σ dot p_i y_i+Σ p_i dot y_i。

**定理 1。** 在上述条件下，

(3)  dot C=Σ dot p_i a_i a_i^T
             +Σ p_i(dot x_i a_i^T+a_i dot x_i^T)；

(4)  dot B=Σ dot p_i b_i a_i^T
             +Σ p_i(dot y_i a_i^T+b_i dot x_i^T)。

证明：逐项微分 C。由 dot a_i=dot x_i−dot μ，出现的两个 dot μ 项分别乘 Σ p_i a_i=0，因此消失。逐项微分 B 同理，dot ν 与 dot μ 的项分别乘中心化零均值。质量项 Σ dot p_i aa^T 或 Σ dot p_i ba^T 不消失。式 (3)–(4) 在 dot p、dot x、dot y 三个方向上都线性，所以可以按计算路径分解，但不能省去任何一个实际存在的路径。

等价的 raw-moment 表达为 C=E[xx^T]−μμ^T，B=E[yx^T]−νμ^T。它适合独立符号核对；数值实现仍可选择有界、中心化的 two-pass 计算以减轻消减。数学等价不代表两种 F64 累加顺序逐字相同。

若 p_i>0，可令 s_i=dot p_i/p_i，将质量项写为 E[s aa^T]、E[s ba^T]，E[s]=0。这只是同一导数的改写，不能用在零权重或缺失合法 successor 上，也不能把“真实 law 的 score”替换为任意拟合 score 而不改变声明。

### 2.1 回归系数

设 C 正定。定义

(5)  Z=B C^(-1)，即 ZC=B。

**定理 2。** Z 在该满秩邻域 C1，且

(6)  dot Z=(dot B−Z dot C)C^(-1)。

证明：正定矩阵集合是开集，逆矩阵映射在那里光滑。对 ZC=B 微分得 dot Z C+Z dot C=dot B，再解同一线性系统即可。算法上不需要显式构造逆；应对每个 utility 行求解 dot Z C=dot B−Z dot C，并使用与 primal 相同的坐标与秩合同。

若 λ_min(C)≥λ*>0，则以兼容算子范数有

(7)  ||dot Z|| ≤ (||dot B||+||Z|| ||dot C||)/λ*。

所以小 primal residual 并不消除几乎奇异的条件律所带来的导数放大。真实实现仍须检查分解、条件数、最小尺度及 residual，且这些 F64 diagnostic 本身不是严格实数谱外包。

### 2.2 支撑秩是识别限制

设 s 为正质量原子数。写 A=[sqrt(p_1)a_1,...,sqrt(p_s)a_s]，则 C=AA^T，而 A(sqrt(p_1),...,sqrt(p_s))^T=0。因此

(8)  rank(C)≤min(d,s−1)。

两个正质量原子最多识别一个 driver 方向，不能提供 d>1 的满秩 covariance。n≥d+1 只是必要条件；中心化支持还须张成 R^d。400 个物理 state 坐标不等于由两支创新能识别的 400 个独立随机 driver。多 utility 行 r 不会增加 C 的秩。

C 奇异时，本稿不以 pseudoinverse 或 ridge 偷换问题。固定秩广义逆的导数、正则化目标及其 bias 都需要另立合同；现有原生拒绝行为保持。

## 3. 反向模式：可接全局目标的 cotangent

采用 Frobenius 内积 <A,B>=tr(A^T B)。给 Z 的 cotangent G∈R^(r×d)。令

(9)  D=G C^(-T)=G C^(-1)，
     A=−sym(Z^T D)，sym(M)=(M+M^T)/2。

由式 (6)，

<G,dot Z>=<D,dot B>+<A,dot C>。

因此 bar B=D、bar C=A。C 的合法扰动是对称的，故只保留对称部分；漏转置或把 Z^T D 写成 D Z^T 会在 r≠d 时直接出现维数错误。

若同一全局目标还直接使用 μ、ν，令 h=bar μ∈R^d、k=bar ν∈R^r。把式 (2)–(4)代入，得到一个方便的 simplex cotangent 表示：

(10) bar p_i=a_i^T A a_i+b_i^T D a_i+h^T a_i+k^T b_i；
(11) bar x_i=p_i[2A a_i+D^T b_i+h]；
(12) bar y_i=p_i[D a_i+k]。

bar p 可加任意共同常数，因为 Σ dot p=0。中心化均值项 h^T a_i、k^T b_i 与非中心化写法的差正是这样的共同常数。

对未归一化质量，

(13) bar w_i=(bar p_i−Σ_j p_j bar p_j)/W。

于是 Σ bar w_i w_i=0，表达共同正缩放的不可识别方向。对严格正 softmax logits ℓ_i，

(14) bar ℓ_i=p_i(bar p_i−Σ_j p_j bar p_j)。

若实际 actor 是带 floor 的混合、依赖合法动作 mask 的归一化或其他概率参数化，必须用该真实映射的 Jacobian；不能直接套未加 floor 的式 (14)。

证明式 (9)：将 dot Z=(dot B−Zdot C)C^(-1) 放入 Frobenius 内积并循环移项，得到 bar B=GC^(-T)、未对称 bar C=−Z^TGC^(-T)。再对称化。式 (10)–(12)由逐原子收集系数得到；式 (13)由式 (1)收集 dot w 系数得到。

这些是原子数据的 cotangent。共享 encoder、初值、物理 rollout、policy 和 continuation 参数必须累加各原子的所有链路；不能把每个原子当成独立可训练参数，也不能把“初值反传一次”变成各 branch 再重复一次。

## 4. 时长、increment 和 whitening

### 4.1 原生 RatePerSecond 的确切含义

令 h>0 为同一条件层所有原子的 duration（秒）。原生 Increment 存 C；RatePerSecond 存 Σ=C/h，但 B 始终保留 increment 单位。现有 solver 解

(15) Increment: ZC=B；
     RatePerSecond: ZΣ=B/h。

因此两种合法存储表达给出同一个 original-increment Z。对实数时长族：

(16) dot Σ=dot C/h−C dot h/h²，
     dot R=dot B/h−B dot h/h²，R=B/h；

(17) dot Z=(dot R−Zdot Σ)Σ^(-1)
             =(dot B−Zdot C)C^(-1)。

最后一个等式中的显式 dot h 相消，使用的是 B=ZC。若只对 Σ 除 h 而忘记 RHS，或只微分其中一侧，就会产生伪 duration 梯度。新增精确例保留两个错误单侧转换的非零差作为见证。

这不表示物理时长无影响：若 x_i(θ)=sqrt(h(θ)) ξ_i(θ)，则 dot x_i 包含 ξ_i dot h/(2sqrt h)，并进入 C、B 和 Z；y_i、p_i、费用以及偏好时钟也可能依赖 h。例如 y、ξ 与 h 无关且 ξ 已中心化时，Z=B_ξ C_ξ^(-1)/sqrt h，故仍有 −Z dot h/(2h)。实际扩散 continuation 往往也随 h 改变，必须一并计算。

原生 duration_micros 是整数，实数时长导数不能直接宣称为整数 rounding 的精确梯度。连续时钟、离散部署时钟和计价表须事先冻结；不能事后缩 h 使费用或惩罚变小后宣称同目标收益。

### 4.2 参数依赖的坐标变换

若原增量 m=L ξ，L 可逆，则 Z_ξ=Z_m L。固定 L 时按原 z_conversion 的约定解 Z_m L=Z_ξ；若 L 也依赖参数，则

(18) dot Z_m=(dot Z_ξ−Z_m dot L)L^(-1)。

省掉 dot L 是另一条独立漏链。实际 covariance V1 以 original increment 坐标求矩；已有 conversion 支持显式 admitted whitening matrix，但不是从任意数据自动推断坐标。当前固定 profile 并不授权训练中无记录地更换 L。

Q24 nearest/ties-to-even 及其域/误差检查发生在实数/F64数值步骤之后。舍入在非边界邻域通常为常值，在跳点不可微；这里的连续 cotangent 不冒充 q24_raw 的真实导数。任何 surrogate/STE 都必须另行命名并保留真实硬接受门。

## 5. continuation、共同费用和本层费用

令 y_i=v_i−c_i，则

(19) dot y_i=dot v_i−dot c_i。

c_i 的参数、状态和时长依赖全部属于 dot c_i。若 c_i=c 是每支相同的确定费用，则 b_i 不变，B、Z 及其总导数对共同平移不变；但 ν=E[v]−c 与 dot ν 仍改变。这说明仅看 regression Z 无法判断费用对总价值的影响。

当前 C0 的真实位置是：

(20) (1+ρ)u+κu³=ν−A tanh²(z)，
     Q=u−k_current。

child 值 y_i 已包括 child 后续费用；k_current 在反解后扣。本稿不把二者交换。κ≠0 或 ρ≠0 时，这种交换通常改变目标，即使共同费用从 B 消失也不能删除它。[S5–S6]

对 h=1、scalar z，写 φ(z)=tanh²z，φ'(z)=2tanh(z)sech²(z)，D=1+ρ+3κu²>0。在邻域保持合法 continuation box 和参数域时，

(21) dot Q=[dot ν−φ(z)dot A−Aφ'(z)dot z−u dot ρ−u³dot κ]/D
                −dot k_current。

若上游给 bar Q=t，则局部 seeds 为

bar ν=t/D，bar z=−tAφ'(z)/D，
bar ρ=−tu/D，bar κ=−tu³/D，bar A=−tφ(z)/D，
bar k_current=−t。

固定外生偏好映射不等于状态常数：ρ、κ、A 可由当前 state 经已固定映射生成，所以这些 seeds 仍反传到 state；不能把共同偏好映射本身自由重训而不声明目标尺发生变化。

### 5.1 与真实两点 C0 导数逐式一致

令 p∈(0,1)、q=1−p，标准化单位方差创新为

x_−=−sqrt(p/q)，x_+=sqrt(q/p)。

则 E x=0、C=1，且 B=Z=sqrt(pq)(y_+−y_−)=z。因为 x 也依赖 p，完整切向是

(22) dot z=sqrt(pq)(dot y_+−dot y_−)
       +(1−2p)(y_+−y_−)dot p/[2sqrt(pq)]。

在 child 和系数固定时，把式 (22)代入式 (21)，得到

(23) ∂Q/∂p=[Δ−A(q−p)Δ² tanhc(z)sech²(z)]/D，
     Δ=y_+−y_−，tanhc(0)=1。

这与冻结 weighted driver 的 probability_derivative 原式一致。这里的 C=1 来自连同 x(p) 一起变化的标准化 profile；若只改变 p、固定原 x，则 C 一般也变化，属于另一种条件律。不得为了消除 dot C 而默认标准化永远固定。

p=0/1 时标准化原子坐标本身不再有限。当前 driver 对不可能 branch 要求 None，概率 cotangent 返回 None；本稿不将内点式在端点的形式极限当作已有部署 successor 和可用导数。

### 5.2 若另行启用可变时钟 profile

已经讨论的 clock 变体须作为独立已声明 profile 使用，不能在本次 h=1 源中偷偷改式。用物理增量 x=sqrt h ξ 且单位协方差 ξ 时，original-increment Z=Cov(y,ξ)/sqrt h。可写

u+hρu+hκu³=ν−hAφ(Z)，Q=u−k。

其微分为

(24) dot Q={dot ν−h u dot ρ−h u³dot κ−hφ(Z)dot A−hAφ'(Z)dot Z
                  −[ρu+κu³+Aφ(Z)]dot h}/(1+hρ+3hκu²)−dot k。

若改用标准化 z=Cov(y,ξ)，必须代 Z=z/sqrt h，并把该换元的 dot h 项保留。式 (24)只给出一致接口，不授权新时钟实验。费用在入口扣或摊入后续 driver 是不同合同。

## 6. 接全局递归 NDU 与独立外部 CE

有限可见树的每条 child value 先汇回其父 C0；bar ν 与 bar z 经过式 (9)–(13)回到完整 law、increment 和 child continuation。然后叠加原物理回传、belief/Bayes、encoder、actor 等其他路径。各路径是同一全局目标的分解，不能把局部回归残差优化当作全局 NDU 已改善。

在节点上，若动作值 Q_a 按 η>0 的熵确定性等价聚合：

V=−(1/η)log Σ_a π_a exp(−ηQ_a)，
ω_a=π_a exp(−ηQ_a)/Σ_b π_b exp(−ηQ_b)，

则

(25) dot V=Σ_a ω_a dot Q_a−(1/η)Σ_a ω_a dot log π_a。

对无 floor 的 softmax actor，logit cotangent 为 (π−ω)/η。内层真实创新概率 p 与外层动作概率 π 是两个不同映射，两个导数都要保留。深度上限强制 Emit 的 [1,0,0] 只在合法支撑上聚合；不计算 0·log0，不为无动作补虚构值。固定 context 先验的最外层 CE 再给一层倾斜权重；不能把各 batch CE 的算术均值当全数据 CE。

独立外部 CE 使用真实物理终止路径，而非把非线性 C0 的中间值当作路径奖励。若 M=Σ_l P_l exp(−ηR_l)，且各项对应同一个完整联合目标/观测法则，定义倾斜概率 tilde P_l=P_l exp(−ηR_l)/M，则

(26) dot CE=Σ_l tilde P_l dot R_l−(1/η)Σ_l tilde P_l dot log P_l。

若 leaf 仍有隐藏 target 风险，宜保留 leaf 条件指数矩 J_l，M=Σ_l P_l exp(ηc_l)J_l：

(27) dot M=Σ_l [dot P_l exp(ηc_l)J_l
           +P_l exp(ηc_l)(η dot c_l J_l+dot J_l)]，
     dot CE=−dot M/(ηM)。

dot J_l 必须含真实 target conditional law 与 generator 的全部依赖。用联合 atom 或 Bayes posterior 任一表示都可以，但不能同时把同一条件化导数重复加入。固定 η 的费用项如上；若 η 本身变化，就是目标尺度变化，须独立声明。

对约束 CE≥B_fixed，等价 M≤exp(−ηB_fixed)。局部 primal/dual 候选可对 max NDU、M≤B_M 写 L=NDU−λ(M−B_M)、λ≥0，参数方向由完整两条链合成。这里不提供共享神经类全局最优保证。hard codec 的 argmax/round 输出和 Q24 都有不光滑边界；Gaussian proposal 的既有有限样本偏差声明继续有效。真实硬生成、全 cohort CE、同 owner static 对照和固定 baseline 的接受程序不由本稿替代。

## 7. 数值误差与原生接口边界

若理想 C 正定，实际矩为 C+E_C、B+E_B，且 ||E_C||<λ_min(C)，实算 solver 返回 Zhat，residual R=Zhat(C+E_C)−(B+E_B)，则精确恒等式为

(28) Zhat−Z=(E_B−ZE_C+R)(C+E_C)^(-1)。

从而

(29) ||Zhat−Z||≤(||E_B||+||Z||||E_C||+||R||)/(λ_min(C)−||E_C||)。

这是条件误差分解，不是现有 F64 normalization_residual、Cholesky condition_estimate 或 stored residual 自动给出的 outward certificate。原矩舍入误差、正质量丢失、参数量化、坐标转换、求解误差要分别控制。max-weight 正质量下溢仍按已完成原生补丁拒绝；未给界的普通 F64 误差不得记为零。

本稿不把 RunStart 或 authority 作为微分变量。已有 admission/receipt 与生产选择门继续独立；数值模型合法不意味着 artifact 已被批准部署。当前 solve_backward_regression 只有 primal 数值 API；本文的 reference JVP/VJP 尚未挂入生产训练 consumer。若后续实现，只应在 hepta-ndu 内新增纯数值切向/反向函数并复用内部线性求解，不伪造 cross_moment=梯度的 ConditionalMomentsV1，不另造调度器。

## 8. 预先固定的独立有理数例子

取 |θ|<1/8，三个 raw weights 为 (1+θ,2−θ,1+2θ)，三个 x 为 (−1+θ, θ/2, 2−θ)。令

v_i=x_i²+θ r_i，r=(1,−2,3)；
c=(1/8+θ/8，3/8−θ/8，5/8+θ/4)，y=v−c；
h=1/2+θ/4。

质量与费用在邻域内均严格正；continuation 对 θ 非线性。θ=0 时的独立手算目标为：

p=(1/4,1/2,1/4)，dot p=(1/8,−1/2,3/8)；
μ=1/4，ν=7/8，dot μ=7/8，dot ν=1/32；
C=19/16，B=5/4，Z=20/19；
dot C=−5/16，dot B=75/128，dot Z=2225/2888。

按路径拆分 dot Z：
质量 125/1444；状态 235/361；continuation 2/19；费用 −11/152。
四项之和为 2225/2888。省略任意一项都改变这个方向导数。

独立参考不调用式 (3)–(6) 的实现。它先以 Fraction 系数多项式构造 W、Sx=Σwx、Sy=Σwy、Sxx=Σwx²、Syx=Σwyx，随后形成

N_C=W Sxx−Sx²，N_B=W Syx−Sy Sx，
C=N_C/W²，B=N_B/W²，Z=N_B/N_C。

最后只对多项式比值取 θ=0 的系数导数。这与中心化 tangent/VJP 的计算路径不同。另一个四原子、二维 increment、二维 utility 的非均匀多项式例使用原始矩的二阶 adjugate 分式核对全部矩阵导数及 VJP–JVP 配对，防止只验证 scalar 情形而漏转置。

固定七个数学块详见 PROTOCOL.json：非线性三原子；四路径/共同费用/反向配对；二维矩阵参考；duration 双侧转换；两原子二维秩拒绝；参数依赖坐标变换；标准化非等权两点的完整概率链。只用标准库 Fraction，不调用 Rust 旧测试、模型、LP、银行、codec、exp、log 或 tanh。来源源文件先冻结，实际结果另记；本稿正文不预写运行成功。

## 来源

[S1] hepta-ndu/src/conditional_moments.rs，Git blob b0ab72d328508013f07aa915e7ab258924d43d7e。
[S2] hepta-ndu/src/covariance.rs，Git blob 985df3333fc8b7664ac867c53a9f7111e6dd999f。
[S3] hepta-ndu/src/covariance_profile.rs，Git blob 4c288a14e6f1763515a325d9d7bf21deb7a0c12a。
[S4] hepta-ndu/src/z_conversion.rs，Git blob 23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6。
[S5] weighted implicit driver，Git blob 20076b640b1f7aacb68f6b67580d5655d2917573，SHA256 12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd。
[S6] HcsnWeightedAdapter，Git blob a22e547197003dd7dc6a15542bac5e87b74502ec。
[S7] 已完成原生新增 weighted_conditional_moments.rs 最终 SHA256 49b28d3041c99690f4a6c289840ac4be1026522dcade2b1b42e27537991999f2；既有 25 项实际结果及两次失败归档在独立旧目录，不在本片重跑。
