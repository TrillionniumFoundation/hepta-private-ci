# R360 连续初态与离散输出全局 NDU 训练：独立数学同行报告

## 0. 原稿、范围与结论

原稿 Git blob：4a7f2a279f1b08df6cf50e91a129b1a141d1a754。
12,730 B，SHA256 5c2eea49c604cf09d9a5dd39c4d786c5688930f5151a0395fd83024cbde5d96b，252 行。本报告依据这完整原稿逐节审阅，不改该原件，不调用模型、梯度、采样、求根、H 或普通 Git ref。

**结论：H1–H7、H8 的递推形式及离散 token 反例的系数均正确。H8 应显式补上近似梯度的构造定义，防止将一个反向递推误差界当成任意 critic 的自动微分误差界。** 当前原文已经把所需递推暗含在其差值恒等式中，但没有独立定义 hat G。所附唯一最小补丁补明该构造，并说明实际递推有残差时应加何项；不改变风险、Bellman 或训练目标。

另外两项范围应在实现中保持：
1. H2 的空间传播包含 D_zF。参数 credit 的 alpha 收缩不自动成为空间梯度的收缩。
2. H6 给的是 sum L_k hat C_k，即固定初态坐标的 G 部分二阶矩；完整 H4 还包含 encoder Jacobian 乘 K0，需自己的 L2 界。

这两项不判为原公式错误：原稿 H6 本来只写前一随机和，H8 最后也把 eK0 作为另给输入。本报告给具体反例，防止调用方扩大范围。

## 1. 不变盒与当前 alpha 为什么成立

固定 delta>0，风险
R(U)=mu−delta beta(sqrt(1+Var(U)/delta)−1)
的值方向导数为 E[omega h]，omega=1−beta(U−mu)/r。

U∈[−B,0]、beta B<1、r≥1 给 omega≥1−beta B>0，E omega=1。沿同一 law 下两个合法值向量/函数之间的线段积分可得单调性和 supnorm 1-Lipschitz。常量保持 R(b)=b，因而 −B≤R(U)≤0。这里要求完整支持上的共同盒，不是样本 min/max。

令 x=R−g−c。x≤−g，且 H(A)≥A 对 A≥0 成立；psi(x)=max(0,H^{-1}(x)) 因而 0≤psi(x)≤−g。故 g+psi(x)∈[g,0]⊂[−B,0]。STOP 被保留为零 advantage，即使所有继续动作不利也不会掉出盒。

在正 advantage A>0 上
H'(A)=1+delta rho+delta lambda tanh A≥1+delta rho，
所以 d≤alpha_a=(1+delta rho)^−1。此处 driver 的输入是非负 advantage；这与以前把负总值直接放入 H 的模型不同，不能机械用那一模型的 rho−lambda 常数。psi 在零点两侧虽可能不可微，但全局 Lipschitz 上界 alpha_a 仍成立；导数公式只用于严格同分支区域。

费用 c 是完整步费用；若物理给的是费率，应先乘 delta。原稿把 delta_a 在固定动作下视为不依赖 theta,z，rho/lambda/beta 固定，因此 H2/H3 无 delta 或偏好参数的额外偏导。放开这些前件时必须增加对应项，不能直接沿用本文公式。

## 2. H1：混合离散概率与连续路径导数

在固定 j 和基准噪声 epsilon 下对 U 求路径导数。基准噪声与 theta,z 无关，离散概率 p_j>0 且归一化，有
E s=Σ_j ∂p_j=0，s=∂log p_j。

因此
∂mu=E[∂U+U s]，
∂E U²=E[2U∂U+U²s]，
∂Var(U)=2E[(U−mu)∂U]+E[(U²−2mu U)s]。

又 ∂R=∂mu−beta ∂Var/(2r)，得到
∂R=E[(1−beta(U−mu)/r)∂U+
      (U−beta(U²−2mu U)/(2r))s]。
所以 omega 与 A 的公式、两个不同的系数和完整联合律均正确。

这里 A−omega U=beta U²/(2r)，其与 score 的期望一般不为零。用 omega U 替 A，或者遗漏概率分支，会改变导数；不是等价化简。

对零概率分支使用 Σ_j(∂p_j) E[A|j] 的直接形式还要求分支函数在所讨论方向上已定义、p 本身有合法方向导数以及原文的支配交换条件。本文没有为任意参数变化的 support 自动证明可微性。固定有限分支、局部正概率是 log-score 定理的实际域。

|U−mu|≤B，且
U²−2mu U=(U−mu)²−mu²∈[−B²,B²]。
故 |A|≤B+beta B²/2=L_B。减掉仅依当前状态/控制的 score baseline 合法，因为 E s=0。若系数供自动微分使用，H1 是一阶导数的已展开表达；对它再求导会在计算二阶导数，而不是为一阶式额外补漏项。

微分—积分交换并非由“有限分支”单独保证：epsilon 仍可能连续无界。原稿给的局部统一可积控制是必要前件，本报告没有把它省去。

## 3. H2/H3/H4：空间、参数和初态信用

固定当前最优动作 a，最优 envelope 的 C1 条件允许不添加 da/dtheta 项。这只对实际已解、满足 envelope 前件的最优控制成立；任意近似 actor 仍有其策略误差或导数。

在同次 forward：
∂theta U=G_next(s')+(Dtheta F)^T K_next(s')，
∂z U=(Dz F)^T K_next(s')。

对 g+H^{-1}(R−g−c) 微分为 (1−d)g'−dc'+dR'。代入 H1，正好得到 H2、C 定义及 H3；参数直接项与传向未来参数的项未重复计数。未来离散标签变化由 j 承担，不能另把不可微 token ID 当连续坐标求普通路径导数。

STOP 与 terminal 的 K/G 为对应 g 的偏导。需要所有实际可达分支上的这些偏导有定义及积分控制；只在初始状态有严格 margin 不足以替代原稿对后续价值 C1 的前件。

对固定、theta 无关的输入 law，链式法则给
∇theta J=E_x[G0+(Dtheta E)^T K0]。
该形式不要求 encoder 诱导的 Dirac measure 在 TV 范数可微。它要求完整状态能够支持实际后继条件律、同一参数快照与真实局部 Jacobian，而不是只把输入包装成一个对象。

## 4. H5：路径展开与相关性

取物理轨迹过滤 F_k，使 L_k 与 d_k 在 F_k 可测，U_k=V_{k+1}(S_{k+1}) 在 F_{k+1} 可测。继续时 L_{k+1}=L_k d_k omega(U_k)；STOP 后置零。由于条件 E[omega|F_k]=1，
E[L_{k+1}|F_k]=L_k d_k≤alpha L_k。

将 H3 逐步代入并用塔性质，G0=E Σ L_k C_k。STOP/terminal 项必须真实计入，不能只数继续节点。

若用单步随机项 hat C_k 替换其条件均值，因为 L_k 是 F_k 可测，
E[L_k hat C_k]=E[L_k E(hat C_k|F_k)]=E[L_k C_k]。
不需要该局部项与未来项独立。特别是 hat C_k 和 L_{k+1} 可以共享同一个 j,epsilon；只要用的是同一真实条件矩和同次 value/derivative，塔式不受影响。

原稿的 Cmax 几何和界正确。若 STOP 节点出现在 N 之前，其 ∂theta g 必须包含在该 Cmax 中；不能用“之后不生成”把已经存在的交付梯度删除。

## 5. H6：二阶矩及其完整范围

直接展开：
E omega²=1+beta² Var/(1+Var/delta)。
因为 Var≤B²/4，且 v/(1+v/delta)≤min(v,delta)，
E[(d omega)²|F_k]≤
[1+beta² min(B²/4,delta)]/(1+delta rho)²。
条件期望递推得到 E L_k²≤q2^k，未用跨阶段独立性。

若随机 hat C 本身逐路径范数有 Cmax 界，L2 Minkowski 给
||Σ L_k hat C_k||_{L2}≤Cmax Σ q2^{k/2}。
仅 C_k 的条件平均有界，或 score 只有 L1 界 S_theta，都不足以推出随机 hat C 的 L2 有界；原稿写明的更强前件必须保留。

rho≥beta²/2、rho>0 是充分条件，因为
1+beta² delta≤1+2rho delta<
(1+rho delta)²。
delta_min>0 且 delta_max<∞ 给 uniform strict q2<1。不能把 delta_min→0 的不同模型族也自动当成同一个 horizon 无关常数。

### H6 不是完整 H4 随机梯度的界

若还要界完整训练 estimator，须对 Z=(Dtheta E)^T K0 给独立 L2 界，再以 Minkowski 加上 ||Z||_{L2}；必要时还要处理共享输入/路径相关性，不能简单相加方差。

明确反例：beta=lambda=c=0、delta=rho=1；输入 x=±1 各半，encoder z0=theta x，F(z)=z，g0=−1，g1(z)=−1/2+(1/4)tanh z。固定状态的所有直接 theta 偏导为零，所以 C、G 和 H6 的路径和都为零。但 theta=0 时 K0=1/8、Dtheta E=x，完整梯度样本为 x/8，二阶矩 1/64。原 H6 的零界正确约束 G 部分，不能误用于完整 encoder 样本。

这只是纸面反例，不是新增采样。

## 6. H7：各系数逐项核对

设同一真 law、同一控制、同一严格继续分支，U、Uhat 均在 [−B,0] 且差≤e0。

1. |mu−muhat|≤e0。
2. |E U²−E Uhat²|≤2Be0，|mu²−muhat²|≤2Be0，所以 Var 差≤4Be0。
3. |r−rhat|=|Var−Varhat|/[delta(r+rhat)]≤2Be0/delta；r,rhat≥1 给 reciprocal 的同样上界。
4. |(U−mu)−(Uhat−muhat)|≤2e0，故
   e_omega=2beta e0(1+B²/delta) 合法。
5. U²−2mu U 的差≤6Be0，绝对值≤B²，故
   e_A=e0(1+3beta B+beta B³/delta) 合法。

R 的 1-Lipschitz 与正分支 inverse 的 alpha_a Lipschitz 给 advantage 差≤alpha_a e0。d(A) 的导数绝对值≤delta lambda alpha_a²，故
e_d≤delta lambda alpha_a³ e0。
lambda=0 时 d 真正与 U 无关，该项恰为零。

写 C=g_theta+d(I−g_theta−c_theta)，其中
I=E[omega (Dtheta F)^T K_next+A score]。
拆 d 差及 I 差，分别使用原给 Gg/Gc/LB/S_theta/LF/Lv/e1，恰得 H7。其 (1+beta B) 某些处可用归一化进一步收紧，但作为统一充分上界没有错误，不需为取更小常数改变原合同。

此处默认 g/c、概率 score 和 F Jacobian 的相同实际量用于两侧。若它们也近似，必须另计这些误差；e0 不能包办所有 VJP/装配/真实 law 误差。

分支条件是实质条件。例如真 raw advantage 至少 m>0，且只有 continuation 误差 e0，则 e0<m 足以保继续。有限动作值间隙大于 2alpha e0 时可保同赢家。没有这类保证，近似对象可能改 STOP/action，不能仅由小 value residual 继续使用光滑导数界。原稿已明确同分支，本报告未删除该限制。

## 7. H8：正确递推及必须明示的近似对象

Q f=d E[omega f] 是正线性算子；E omega=1 给 ||Q||≤alpha_a。近似 Uhat 在同盒、近似条件矩为同一真 law 的精确矩时，hat omega 同样非负且归一化，故 ||hat Q||≤alpha_a。

分离 Q−hat Q 可得
||(Q−hat Q)f||≤(e_d+alpha_a e_omega)||f||，
与原 e_Q 一致。这里不能以一个不归一化样本权重集替代 hat Q 后继续声称这个 operator bound。

### 7.1 必要定义补充

原稿要使用其差值恒等式，必须定义：
hat G_N=∂theta g_N；
严格 STOP 行 hat G_k=∂theta g_k；
继续行 hat G_k=hat C_k+hat Q_k hat G_{k+1}。

在这个意义下，恒等式和向后几何和证明完全正确：
||G0−hat G0||≤(c*+q*G*)(1−alpha^N)/(1−alpha)，terminal 无误差。

**不能将 hat G 自动解释为任意函数逼近 critic 的 ∂theta vhat。** 函数近似本身未必满足上述 backward equation。

一阶段明确反例：g0=−1、g1=−1/2、delta=rho=1、beta=lambda=c=0，无 theta-dependent kernel，且只有一个继续动作。真值 V0=−3/4，正 advantage=1/4，真 G0=0。continuation 与 terminal 完全准确，所以 e0=e1=eC=eQ=0，terminal derivative 一致。令独立 critic
vhat0(theta)=−3/4+theta/8，|theta|<1。
它 C1、仍在合法值盒，theta=0 时连当前值也完全相同，但其自动微分为 1/8。若将这导数直接代入 H8，右侧是 0、左侧是 1/8。

这不反驳按指定 backward equation 计算出的 hat G：那个量在此例恰为 0。问题是需把构造写清，不能把一种量的定理借给另一种量。

若实际实现存在 backward residual
r_k^G=hat G_k−hat C_k−hat Q_k hat G_{k+1}
且统一 ||r_k^G||≤r*，则 H8 右侧再加
r*(1−alpha^N)/(1−alpha)。
terminal derivative 若有误差，再加 alpha^N e_terminal。原 theorem 保持 terminal 一致时无需这最后一项。

所附 proposed successor 仅补这一段定义和 residual 说明，不改任何 H1–H8 系数或原实验。

### 7.2 空间梯度不可无条件继承 alpha 收缩

H2 的空间传播是
S_k f=d_k E[omega (D_zF_k)^T f]，
operator norm 至多 alpha_a L_{F,z}；并非普遍至多 alpha_a。把 H7 的参数导数界换成空间导数界可获得一个局部误差式，但若要把 eK0 从末端自动推出来，必须保留这个额外 Jacobian 因子。

纸面反例：beta=lambda=c=0、delta=rho=1、确定性 F(z)=m z，所有前期 g=−1，terminal g_N(z)=−1/2+(1/4)tanh z。所有值仍在 [−1,0] 且沿此域严格继续，
V0(z)=−1+2^(−N)(g_N(m^N z)+1)，
K0(0)=(m/2)^N/4。
当 m>2，credit mean 仍按 alpha=1/2 衰减，空间梯度却增长。原稿把 eK0 作为另给误差的做法是正确的；不能省去这个输入。

H4 的最后补项 LE eK0 正确，前提 encoder Jacobian 精确且其 norm≤LE。近似 Jacobian、输入 law、初态数值和直接费用的误差还须独立追加。

## 8. 离散 token 反例复核

beta=lambda=0、delta rho=1、terminal j=0 为0、j=1 为−1、p(j=1)=theta：
R=−theta，
V=−1+(1−theta)/2，
V'=−1/2。
固定分支路径导数为零，score 项 E[U ∂theta log p]=−1 恰给完整导数。

beta>0、delta=1 时：
R'=−1−beta(1−2theta)/(2sqrt(1+theta(1−theta)))。
theta=1/4 的 −1−beta/(4sqrt(19/16)) 也正确。直接概率导数式与混合式相同；它证明原输出 ID 的普通连续反传不够，不证明任何 soft-token surrogate 与原目标等价。

## 9. 逐节覆盖与实施边界

已全文覆盖原 1–10 节、H1–H8、两个 token 式以及前后范围陈述。未发现需要改动原目标、omega/A 定义、q2 或 eC/eQ 系数的错误。

实际实现必须分别绑定：
- 同次 theta snapshot、联合 p/F/noise、g/c/delta 和所有 child value/gradient；
- continuation 在完整支持上的合法值盒及共同严格控制分支；
- 精确/外向条件矩误差与空间 critic 误差；
- 离散概率导数与连续 VJP 两条不同的 credit；
- 按定义计算的 hat G 和真实 backward residual；
- encoder 初态 Jacobian、费用/clock/交付质量及独立输入 law。

HIA 一个 leaf 的资格不覆盖这些接口。当前所有符号结果仍为条件定理；不证明真实模型的校准、取消所有 BP、或外层非凸训练全局最优。原先正负实验均未改变。

本报告全部推导为纸面代数/范数论证，没有进行数值实验。源码引用为固定原稿及既有 R359 peer；本报告不依赖网页摘要来替代证明。
