# 固定外部目标下的递归 NDU 训练闭环：角色分离、近似验证与一次精确更新

## 0. 固定依据及交付范围

本文完整读取当前 ALG-NDU-FBSDE 规范：main 26eb2d635916be55600fdd1c47cc4d07d24e2805，blob d7ecc62df03eb1cf9456787b5cc7d916c414b258，32126 B，SHA256 199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17。规范 §3、§5 区分内生偏好 P、反向递归 U、固定外部 J、参数学习和部署快照；§7 明确数值 residual 不等于统计/模型误差。本文给新的有条件证明及小型独立合成源码，不改变规范、旧动态 P 的 7/81 包或风险组合的 8/98 包。

连续模型沿已冻正文 0b12a08e28c4c8d07c2554452b583fbe21ca112b 的单 Episode、联合状态、资本和停止合同。本文独立明确所需条件，不把该文档当已实现的连续求解器。后面的有限源码仅训练 tabular critic 和两动作 logits；encoder、forward neuron、decoder、P 系数及效用均冻结。所有结果在实际调用前都是手算预期，actual 字段为空。

术语更正仅作用于本稿：Phi_P(y_next)=y_next+a(P)(y_next²-y_next) 是显式使用 continuation value 的单调反向递归步，不称为标准 implicit backward Euler，也不声称它是连续 BSDE 流的精确积分。旧包原字保持。

## 1. 四个变量以及可训练对象

| 对象 | 含义及可以优化什么 | 不能由它推出什么 |
|---|---|---|
| q(s,a) | 同一历史下下一观察、输出、时延、错误和失败的完整联合条件 law。四格 simplex/Q52 投影可修复概率表示。 | 概率非负且和为 1 不证明校准、Markov 闭合、风险上界或最优组合。 |
| w | 原先声明的策略随机化权重，或连续算力分配。必须给 seed 揭示时机、执行程序和费用。 | q 的投影不是 w 的控制解；公开早 seed 也不独自保证一般递归值对 w 线性。 |
| P | 当前 Episode 的内生偏好状态，遵循固定已选系数和合法状态/动作更新。 | 不是 encoder latent、参数梯度、风险资本或任意可调奖励。 |
| C | 在同一 root law 下承担终端逐输出风险的条件资本；参考 law 下可用密度加权资本。 | 不是风险预测分数，也不能免费替换规范 R_obs 后改变 P/物理 law。 |

一个可执行训练候选将参数组分开：

| 参数组 | 训练目标及冻结顺序 | 接受时仍需的量 |
|---|---|---|
| encoder / filter theta_E | 用允许的训练 history 拟合可见状态/条件联合 law，训练折拟合 normalizer；必要时保留 belief 更新。 | 原始完整 history 到压缩状态的统一 backup 缺陷、动作 lift、终值缺陷；小 MSE 不等于充分性。 |
| forward neuron / generator / decoder theta_H | 在固定 J 下拟合状态转移、结果、付费 readout；可用有依据的路径导数或 score estimator。 | 新 forward/outcome law、全部费用和风险门重新核；不能沿用旧 kernel 的最优性。 |
| P drift/diffusion theta_P | 先声明独立偏好观测或外部目标下的可识别校准/控制问题；训练后冻结并重新生成同一系数下 continuation targets。 | P 的状态可行性、联合协方差、参数漂移和外部效果；不能以 P 自己制造的标签证明效用。 |
| continuation critic psi | 逼近固定目标、固定 law 和已冻结策略/模型的递归解；分别记录 policy-evaluation 和 optimality residual。 | 对完整可行目录/共同值盒的残差界，而不是训练平方损失本身。 |
| actor omega | 在冻结 critic/model 上拟合合法 backup 的 argmax，或使用已证明的可微/概率梯度估计器。 | 完整可行菜单的 selector gap、可执行策略及实际风险；一条路径的拟合不能替代全菜单。 |
| utility estimator / phi | 拟合已锚定外部偏好和结果；f_phi、G_J、全部单位及 failure 映射构成一个固定比较目标。 | 不允许把常数平移/尺度变化当收益。改目标必须新 objective epoch，或相对同一参考目标证明额外偏差界。 |

训练的参数时间与 Episode 内的物理/计算时间不同。选中参数在一个运行中不变；候选更新的训练、验证、迁移和推理开销分别计账。输出、neuron 或 DecisionCell 不是新增 NDU 主体。

一个最小反尺度例：单动作、f=0、终值 G=0，所有实际输出不变。把可训练终值写成 G_theta=theta，就能让“效用”无界增长；这不产生任何任务改善。即使只允许 G_theta=theta G、theta>0，也可能仅放大单位。必须先固定比较的 f/G/J 或外部偏好标定，critic 只逼近它。本文输入将非单位 utility_scale 直接拒绝。

## 2. 同一问题的可行性和信息前件

固定有限时域 T、同一初始信息、root law mu、目标 J，以及一个合法策略类 A。第3节取固定S0或条件于已声明F0逐点成立；若初始context尚未揭示，须另接真正的prereveal递归算子，不能自动对v取普通平均。不同 mu 比较分别采用同一个候选与同一个 baseline，绝不比较两个独立 worst 值的差。

连续状态 S 至少含任务/encoder context、必要 belief、neuron 状态 H、P、可见风险状态、全局/局部时钟、remaining/used/held、paid/completed mask、活动输出集合及目标/系数身份。以下离散字段精确保留：预算、时钟事件顺序、paid/completion、身份和菜单。若 encoder 只给 z0，必须证明它和后续更新足以决定完整条件 law；否则使用完整可见 history 或已核 filter。完整 x 初始已知时，适应性不阻止免费重算未来 head，仍须限制合法程序、已计算字段和实际收费。

同一比较类要求：
A. 所有候选及 baseline 使用同一个信息结构、物理/风险约束和可达共同值域；全结构支持包括观测零频分支。
B. 动作对应保持真实执行含义、预算、时延、可见后继和失败。双向最优值比较要求policy层面的lift也保持全部history一致性；仅每个state都有相同动作名不够。若只是 approximate→true 单向lift，则全局比较只相对于其覆盖策略类；漏掉的真策略最优值差另列为coverage gap。
C. 风险资本配置必须可行、适应且遵循同一 joint law。神经风险预测不被当作精确资本或上置信界。
D. 可拼接的全历史策略目录或其明确受限子类固定。神经 ridge 参数族一般不闭于按历史拼接；相对完整目录的上界不说明该参数族已达到它。
E. 所有 failure、deadline、未完成 outcome 均有固定外部终值/风险映射；不得只在成功轨迹上评价。

有限多个 mu_k 只证明该目录。线性终端风险可在已给凸权重多面体的顶点核查；一般 recursive value 对 mu 非线性，整个 convex U 的 inf 需要对每个 mu 的统一界或另证结构，不能自动只查顶点。下一定理先逐固定 mu 成立。

## 3. 单 law 连续近似验证：终值、HJB 和 selector

### 3.1 明列的模型假设

固定合法控制下，增广状态满足给定的强解/弱解及唯一受控 law。过滤满足 usual conditions；过程取 cadlag regular version；停止时间 tau<=T。存在所选 Brownian W 与有限互斥 mark 的计数过程、强度有界，且具有所需 martingale representation。若有未表示的正交 martingale，必须显式纳入模型/估计及比较，不能把它当已由一个 Z head 拟合。

每个连续段的 scalar utility 满足
dY=-f(t,S,Y,Z,Q)dt+Z dW+sum_r Q_r dNtilde^r。
终值包含全部成功/失败/强制边界。系数、状态和解具有所需可积性；所比较解均在已声明域。f 的差存在可测线性化
f(Y,Z,Q)-f(v,z,q)=a(Y-v)+b·(Z-z)+sum_r lambda_r gamma_r(Q_r-q_r)，
a<=L，L>=0，b、gamma 有界，gamma_r>=-1。假定相应正随机指数为真鞅并满足下面停止/积分换序所需一致可积性。标准 Lipschitz 且有界伴随系数是一个充分 profile；quadratic Z 不能未经另证直接套用。

先不含可预测 utility impulse。paid Emit 具有正时长时把 ready/busy/completion/failure 作为真实状态/边界；不是免费终止值查询。风险目标先以第2节的可行类落实；本节值误差不放宽可行性。

令 v(t,s) 为一个固定 critic，在各连续 regime 有 Ito 所需的 C^(1,2) 正则性及边界迹。完整 true Hamiltonian 为
H_a[v]=L^a v+f(t,s,v,z_v^a,q_v^a)，
其中 z_v=Sigma_a^T Dv，q_v,r=v(t,R_r(s))-v(t,s)，L^a 保留完整联合协方差和补偿 jump 项。任务、H、P、C 等交叉协方差不能删除。

给定 surrogate Hhat_a[v]，动作一一对齐到同一合法菜单，在所有需要比较的 s、a、mu 上有
|H_a[v]-Hhat_a[v]|<=eta(t)。                                      (T1)
这里只比较同一个 v；eta 含 representation/model/utility 参数等误差。如果这个统一界未知，不能设0。

设
rhat(t,s)=v_t+sup_a Hhat_a[v]，
|rhat|<=rho(t)，
sup_a Hhat_a[v]-Hhat_sigma[v]<=alpha(t)。                         (T2)
rho、alpha 是重新计算的真实残差/gap或其已证明上界；不是训练 loss 的别名。terminal 误差
|v(tau,S_tau)-G_kind(S_tau)|<=epsilon_T                           (T3)
在所有可能强制终端成立。误差函数非负、确定且可积；可改为有适当条件上界的随机版本，但本文数值式采用这个充分条件。

### 3.2 定理及证明

定义
A_mu=exp(LT)epsilon_T+int_0^T exp(Lt)(rho(t)+eta(t))dt，
B_mu=exp(LT)epsilon_T+int_0^T exp(Lt)(rho(t)+alpha(t)+eta(t))dt。    (T4)

**定理1。** 在第2节与3.1条件下，对固定 mu：
V_mu^*-v(0,S0)<=A_mu，
v(0,S0)-V_mu^sigma<=B_mu，
因此
0<=V_mu^*-V_mu^sigma
 <=2exp(LT)epsilon_T
   +int_0^T exp(Lt)(2rho(t)+alpha(t)+2eta(t))dt。                 (T5)
V^* 是同一合法类的 supremum；不用假定存在最优策略。sigma 本身必须属于该可行类。

**证明。** 固定任意合法 a，Ito 给
dv=[-f(t,S,v,z_v,q_v)+r_a]dt+z_v dW+sum q_v dNtilde，
r_a=v_t+H_a[v]。
对 Y^a-v 线性化，令正伴随 Gamma 满足
dGamma=a_t Gamma dt+Gamma b_t·dW
          +sum Gamma_- gamma_r dNtilde^r，Gamma_0=1。
gamma>=-1、无共同 mark 保证 Gamma>=0。乘积公式、停止局部化和已声明的可积条件给
Y_0^a-v_0
 =E_mu[Gamma_tau(G-v_tau)+int_0^tau Gamma_t r_a(t)dt]。           (T6)
Gamma=exp(int a) E(M)，E(M)是真鞅；因 a<=L，得到 E Gamma_t<=exp(Lt)，停时终端也有 E Gamma_tau<=exp(LT)。

由(T1)(T2)，任何 a 都有 r_a<=rho+eta。代入(T6)得 Y_0^a-v_0<=A_mu，取sup得第一个界。对已选 sigma，
r_sigma>=-rho-alpha-eta，
故(T6)给 Y_0^sigma-v_0>=-B_mu。两式相加得(T5)。不需要 f_y>=0；需要的是比较伴随正性和 stated linearization。证毕。

alpha 仅计一次：直接对选中动作用 surrogate gap 得下界。若先分别把近似 argmax 转成真实 gap，再重复计模型误差，会给不必要的4eta。本定理正确的充分上界是2eta。

这不是可执行 NN 全局求解器：它不证明 v 光滑、误差上界可得、控制菜单闭合或风险可行；是当这些条件能够独立检查时的验证命题。若只有单向 action coverage，V^* 换成 covered class 最优值；对全真类须再加
gap_coverage=V^*full-V^*covered>=0，
这个量未知时不删掉。

### 3.3 eta 的实现来源

至少应分列，而非把 critic fitting loss 当作 eta：
- 同历史表示误差：相同 compressed state 对应真 history 的 complete backup 差；
- transition、joint observation/time/failure kernel 误差；
- 当前选中 P/decoder/forward 系数相对拟合模型的漂移；
- 固定外部 f/G 的校准与数值转换误差；
- 算子离散化和舍入误差。

对光滑连续坐标及同一 v，若 |Dv|<=M1，||D²v||op<=M2，已对齐动作/reset，则例如
eta <= M1 eps_b + (M2/2) eps_A
      +sum_r[eps_lambda,r B_psi,r+lambda_hat,r eps_psi,r]
      +eps_f+L_z eps_z+sum_r L_q,r eps_q,r，                     (T7)
A=Sigma Sigma^T，eps_A 用 trace dual 所需范数；
psi_r=v(R_r)-v-Dv·kappa_r，
eps_z<=M1||Sigma-Sigma_hat||，eps_q 是实际 reset continuation 差。
psi 和 q 的界必须含 reset/map 误差及补偿项。discrete mask/budget mismatch 不能靠一个连续 Lipschitz 常数吞掉，应拒绝。任何转换到参考 law 的 f 也使用完整 transformed driver。模型改变后旧 eta 证据不自动沿用。

对粗糙/压缩模型宜使用后面的有限 complete-backup 缺陷；不要声称光滑神经网络输出就证明了真实状态 Markov 或 Ito 适用。

## 4. 带 paid-head、reset 与 impulse 的误差边界

本节只扩展已声明的有界可预测边界，不把自然跳的缺陷遗漏。自然 jump 的完整变换 aggregator 如有，应先进入(T1)的 Hamiltonian/driver误差。可预测边界 e 有真 J_e 与近似 Jhat_e，均在同一 continuation 盒内，真 J_e 非递减且 Lipschitz 常数<=L_J；边界数逐路径<=N。positive-duration paid head 在真实 global clock 上运行，其结束 J 同样算一次边界；不是只数零时 reset。

设在全部合法可预测边界上
Mhat_e v-v<=beta，
|J_e(s,y)-Jhat_e(s,y)|<=eta_J。                                 (T8)
对 sigma 实际选择的边界还需
v-Mhat_e v<=beta+alpha_J。                                      (T9)
sigma 等待的连续段须有(T2)所导出的下界；对所有合法连续控制须有其上界。单独一个 max(obstacle,HJB) 的小 residual 不保证 actor 在应停止时仍选择等待的损失小，不能省略等待/边界 selector 条件。

令 K_J=max(1,L_J)^N。在共同盒、同一停止/边界语义和第3节可积条件下，一个保守界是
V_mu^*-V_mu^sigma
 <=K_J{2exp(LT)epsilon_T
       +int_0^T exp(Lt)(2rho+alpha+2eta)dt
       +N exp(LT)(2beta+alpha_J+2eta_J)}。                      (T10)

证明：每个连续段用(T6)，在边界用
J_e(Y_+)-v_- =
 j_e(Y_+-v_+)+[J_e(v_+)-v_-]，0<=j_e<=L_J。
按实际时间和事件次序拼接，同一正运输包含此前全部 j_e 乘子。任何控制的 additive boundary defect 上界为 beta+eta_J；sigma 的下界为-beta-alpha_J-eta_J。所有乘子总乘积<=K_J；同一个拼接随机指数的停止期望界<=exp(LT)。将连续 source、terminal 与最多N个boundary defect 一起估计，分别给上/下界并相加，得(T10)。这使用同一运输的联合误差表示；不能把两个分别取sup的随机时长误差拼成虚假的 T 常数。证毕。

该界不覆盖不受控的无限reset、改变菜单或信息时序、不匹配终止分类、未知head费用或免费decode。若只有局部同盒条件，必须验证整个比较轨迹处于盒中；不能由均方误差推得。非平移不变 f 下，额外费用通过预算或注册的 J/cost aggregator进入，不普遍使用 V-cost。

## 5. 有限目录中的可执行误差/改进界

有限 DAG 可以跨 rank；以下用逐 child 递推，不假定都是 t+1。terminal、结构支持、动作、预算/时钟和信息图固定。所有实数值都在不变共同盒中。对真单步 B_s^a 和近似 Bhat_s^a，假设
|B_s^a(x)-Bhat_s^a(x)|<=d_s，
|Bhat_s^a(x)-Bhat_s^a(y)|<=L_s ||x-y||infty，L_s>=0。            (T11)
单调性是独立前件，不能由 Lipschitz 性替代。d_s 是对完整 child 向量统一的 joint-backup 缺陷，包含表示/transition/driver/terminal分支；编码混叠不因采样更多自动消失。

定义 terminal Delta_s=epsilon_model,s，非终端
Delta_s=d_s+L_s max_(a,child) Delta_child。                      (T12)
同菜单双向coverage下，任意同一lift策略及两目录最优值的差均<=Delta_s。证明：terminal成立；固定动作三角不等式和(T11)给右边，max算子保sup范数界，按拓扑归纳。单向coverage仅对lift策略和covered真目录最优值成立。

对当前 critic u、完整近似可行菜单定义
rho_s=|u_s-max_a Bhat_s^a(u_child)|，
alpha_s=max_a Bhat_s^a(u_child)-Bhat_s^sigma(u_child)>=0。        (T13)
terminal e_s=|u_s-Ghat_s|，然后
E_s^*=rho_s+L_s max_child E_child^*，
E_s^sigma=rho_s+alpha_s+L_s max_child E_child^sigma。             (T14)
terminal两者均e_s。拓扑归纳给
|u_s-Vhat_s^*|<=E_s^*，|u_s-Vhat_s^sigma|<=E_s^sigma，
V_s^*-V_s^sigma<=2Delta_s+E_s^*+E_s^sigma。                     (T15)
证明：固定动作及max的Lipschitz界，结合(T13)，分别与真近似最优递推和sigma递推比较；再用(T12)的两次model偏差。terminal误差初始化不能无条件置0。已inline到d_s的terminal assessment误差不在child重复加入。该式是(T5)的有限可计算对应，不把它冒充连续收敛率。

**改进而非仅regret。** 另取baseline pi的评估残差
rho_s^pi=|u_s-B_s^pi(u_child)|，
E_s^pi=rho_s^pi+L_s^pi max_child E_child^pi。                    (T16)
若B只是估计，加入对应d_s后才作真实baseline误差。对candidate的独立预测值 vhat_sigma、baseline预测 vhat_pi 及真实误差上界 F_sigma,F_pi，
gain_mu >= vhat_sigma,mu-vhat_pi,mu-F_sigma,mu-F_pi,mu。          (T17)
必须按相同mu相减。所有要求的mu下右边严格正且物理/风险门成立，才能宣布该有限目标的有界策略改进。

更细的单调 signed-gain传播：若所有线段上
0<=m_i<=partial_i B_s^sigma<=M_i，
真实baseline误差<=E_s，定义
a_s=B_s^sigma(u_child)-u_s-E_s-sum_i M_i E_child,i。
若child真实增益>=g_i，则
gain_s>=a_s+sum_i[m_i max(g_i,0)+M_i min(g_i,0)]。               (T18)
证明：先把baseline continuation和root值分别以E控制；再沿candidate与baseline child向量间线段积分。对正增益用导数下界，对负增益必须用上界。单调性使已知下界g能代替实际增益。重复child若想tight界需合并同变量系数；逐原子处理仍可给保守界。不能把“negative part”误读为非负 max(-g,0)。

上述均为同一受控law和固定菜单。完整policy类的递推上界不等于ridge参数空间已最优。冻结的神经proposal只能经实际alpha、误差和风险门进入。

## 6. 风险资本与独立风险门

真实风险为固定终端 e_j∈[0,1] 的条件期望，而utility一般非线性递归。对同一共同根mu，使用其条件joint kernel计算R_j；参考law下使用
C_j^mu(h)=Ebar[L_T^mu e_j|F_h]。
非平凡F0须条件初值/外层资本配置；固定初始资本的HJB界不能代替这层优化。辅助C只用于证明或已计费控制，不额外改变物理/P系数，也不增加观察。

若近似单步核与真核的TV<=epsilon_p，child风险都在固定区间[l,u]，则
|sum p_i r_i-sum phat_i r_i|<=(u-l)epsilon_p。                 (T19)
证明：减去区间中点，或用正负质量和均等于TV，得span乘TV。端点取到时可紧。逐child误差再由正条件期望或保守max传播；另加terminal/表示缺陷。必须对完整joint支持和可执行政策统一，不能从逐输出边际拟合推得跨时law。

候选的根风险上界应形如 Rhat_j^mu+zeta_j^mu<=b_j^mu，或直接核同世界paired差上界<=0。每个条件资本分配在其真正支持上保持tower/终值支配；未观测分支不免除预算。近似预测clip到[0,1]只是点预测，不是zeta=0的证据。风险余量不足则拒绝，即使(T17)严格正。训练选policy后复用同数据的保证需要全目录/全值盒同时界；独立校准的统计桥另需固定policy、独立条件抽样/整episode独立等前件，本文不凭精确算术制造这些事实。

可复用的已冻统计桥索引44ae4124def87db9db43372c1c130a3805bae437由Root另行审执行；本稿没有调用它、没有读取其数据，也不把Root提供的摘要扩大成全文独审。它与这里相容的接口是nodewise完整joint缺陷和同mu独立风险门，未闭合的外部gain前件仍未闭合。

## 7. 可以训练的目标、冻结顺序和停止条件

训练数据按完整episode/信息时间分组，训练、控制选择、最终评价分开。可用的最小迭代如下：

1. 固定J、外部f/G标尺、failure映射、joint信息/费用profile、可行集合、root-law范围和当前参数快照。保留baseline及其全风险/费用。
2. 只在训练折拟合encoder/filter/forward/P模型。若更新这些参数，先冻结一个候选完整模型，重新产生同模型下的continuation targets；旧suffix或旧P的target不能宣称仍相同。
3. 冻结模型和baseline策略，拟合critic。一个合法的离散policy-evaluation目标是
   L_eval(psi)=sum_s nu_s/2 [u_psi(s)-stopgrad B_s^pi(u_psi_old)]²。
   可以另拟合optimality目标max_a B，但需说明完整菜单及可行性。训练后重新计算(T13)/(T16)，不把对旧target的loss直接当新residual。
4. 冻结critic，给actor每个合法动作的Q_s(a)=B_s^a(u_child)。有限菜单可用贪心或centered-Q蒸馏。若score的统一误差<=epsilon_score，则argmax score的Q gap<=2epsilon_score；证明是把真正最佳与所选的两个误差相加，并用所选score不小于最佳score。平方蒸馏loss下降本身不提供这个统一界。
5. 把候选完整策略固定。对同mu重新核残差、模型/表示缺陷、terminal误差、全菜单gap、风险资本/独立风险上界、全部费用。只有同mu gain下界为正且所有门通过才提交；否则保留baseline和全部负结果。不更改阈值、split或law救通过。

当整个有限目录被直接枚举、nu_s>=nu_min>0，且loss使用的是当前完整精确residual时，有max_s|r_s|<=sqrt(2L/nu_min)。这个代数式不适用于随机单样本TD loss、只走过的states或对旧critic的冻结targets。连续状态下有限样本loss更不能代替全域rho。

固定可微动作/图和系数参数theta时，有限递归的真实参数敏感度满足
dU_s/dtheta=partial_theta B_s(U_child)
             +sum_i partial_i B_s(U_child) dU_child,i/dtheta。   (T20)
证明是拓扑链式法则；terminal从固定外部G对真实状态/参数的导数初始化。partial_theta包含已声明的状态、P、joint kernel和成本变化；不能只保留一个local critic梯度。动作/停止/支持改变的不可微事件需另一个有依据的概率/边界估计器和偏差界。本稿的actor使用冻结Q蒸馏，不把argmax的形式导数当policy gradient。对一般递归B的随机策略梯度，seed位置和完整条件law先固定，不能套用一次线性期望的sigmoid公式。

训练终止可由预先固定epoch/更新次数、训练预算、残差上界足够或无可行严格gain触发。数值收敛、统计可靠与实际外部改善是三个门。本例只有一次critic步和一次可选actor步，不运行自适应搜索。

## 8. 严格限定的 Merton 式连续组合子类

考虑当前状态与固定critic导数，瞬时控制
w in K={w>=0, 1^T w=1, D w<=b}，
K为非空紧凸集；连续共享资源条件已正确转成这组约束。假设drift对w仿射、联合diffusion对w线性，并额外假设完整Hamiltonian（含f、共享协方差、风险资本耦合与jump项）确实化成
H(w)=h0+g^T w-(1/2)w^T A w，A=A^T>=0。                       (T21)
线性diffusion本身不保证这个条件：D²v可能不负、非线性z-driver和action-dependent jump会破坏凹二次。固定critic或一个错误风险模型的凹QP也不自动给真实全局最优。

在适当约束资格下，最优w满足
g-Aw-lambda*1-D^T zeta+nu=0，
zeta>=0，nu>=0，
zeta_i((Dw)_i-b_i)=0，nu_i w_i=0，w in K。                    (T22)
即使不先用乘子存在定理，只要给出满足这些式子的可行点和乘子，也能直接证其最优：对任意v in K，凹性给H(v)-H(w)<=grad H(w)^T(v-w)；代入stationarity，等式约束项为0，资源项与非负约束项均<=0。若A在可行差方向上正定，最优唯一。

当A正定，
argmax H = argmin_(w in K) (w-A^-1g)^T A(w-A^-1g)。             (T23)
直接使用Euclidean simplex projection Pi_Delta(g/kappa)的明确充分子类是A=kappa I，或A=kappa I+c11^T，kappa>0，且额外资源约束无效/不活跃；后者在simplex上只增加常数二次项。仅有A在simplex切空间上的曲率等于kappa I还不足以保留未调整的中心g/kappa。若A=kappa I+1u^T+u1^T，则在1^T w=1上Hamiltonian的线性项变为(g-u)^T w，正确中心是(g-u)/kappa。更一般切向表述必须先显式推导对应线性偏移。若资源约束活跃，即使A=kappa I也是对K投影，不是仅对simplex；若A一般正定，则是A-metric投影。特殊输入碰巧给相同点不构成一般等价。

切向条件的具体反例：kappa=1，g=0，A=[[3/2,1/4],[1/4,1]]=I+1u^T+u1^T，u=(1/4,0)。对1^T delta=0有delta^T A delta=||delta||²，但最优为(3/8,5/8)，并非Pi_Delta(0)=(1/2,1/2)；用调整中心(-1/4,0)投影才得到(3/8,5/8)。这是纯手算边界澄清，不增加固定执行案例。

一个手算反例：A=diag(1,4)，g=0，两维simplex上最优为(4/5,1/5)，而Pi_Delta(0)=(1/2,1/2)。再加w_R<=1/10，最优变成(9/10,1/10)。四格outcome q的Euclidean projection和这个w控制问题属于不同变量/目标，不能互换。这是有条件的瞬时QP，不是一般FBSDE、整个NN权重或跨时间非矩形控制的闭式解。

## 9. 下一最小可运行 profile 与独立手算

### 9.1 固定真问题

一个Episode、两个隐藏世界w0/w1，root laws mu0=(1/2,1/2)、mu1=(3/4,1/4)。同一个actor在两law下执行。root先选L或R：耗1 point、逻辑时长1，把P从0改到+1/4或-1/4，保留确切游标、预算和paid/completion。之后只有固定Emit0→Emit1，分别耗1 head、逻辑时长1/4；成功paid=done=3，总used=(1,2)、held=(0,0)、remaining=(0,0)。本合成profile在两head之间只公开进度marker，完整world/outcome在terminal统一揭示；不是PEN逐side返回logits的真实filtration。

point/head只是本profile的明确子账；critic、actor、特征、训练和验证的算术在独立work中记录，不把它们当免费物理计算，也不据此声称全成本不高于baseline。逻辑时长不是实测秒数，物理价格仍未知。

另有root abstain：无操作，固定errors=(1,1)。它物理合法，但其右风险大于baseline，所以不在两个风险可行动作中。完整物理目录[L,R,abstain]被检查，训练菜单[L,R]是对此固定完整程序的精确风险筛选，不从预测risk做伪上界。

固定外部terminal utility为g=1-(eL+eR)/2，P不改变该正确性标尺：
L的两个world错误为(1,1),(1,0)；
R为(0,1),(0,0)。
baseline=L，因此两个law下R的左风险差=-1、右风险差=0。

root及paid-pair option采用注册的离散递归：
child_a(mu)=E_mu[Phi_(P_a)(g_a(world))]，
V_a(mu)=Phi_0(child_a(mu))，
Phi_P(y)=y+(1+P)(y²-y)/4。                                    (T24)
[0,1]是不变盒；P in[-1,1]时导数在[1/2,3/2]，故单调且Lipschitz<=3/2。paid-pair的内部动作/费用明确，其B是本profile定义的整段离散算子；不能由逻辑时长推定成同一连续driver的精确流。没有Brownian、额外随机采样或真实模型。原始world表仅由离线目标/验证器使用，在线actor只读已允许的state及固定scores。

在uniform参考law下density为2mu(world)。两个候选的资本根承诺都取baseline b=(1,mu(w0))；terminal承诺取(2mu(world),2mu(world)*1{world=w0})。其uniform条件均值恰b，且分别支配L/R的density-weighted错误。P、paid等执行字段不因资本重分配改变。这个已知两world的exact tower不等于真实任务风险已校准。

真值手算：
| law | child L | child R | V_L | V_R | V_R-V_L |
|---|---:|---:|---:|---:|---:|
| mu0 |27/128|93/128|11097/65536|44361/65536|2079/4096|
| mu1 |27/256|151/256|21465/262144|138769/262144|14663/32768|

### 9.2 零policy-evaluation残差并非最优

对每个law，给critic(root,Lchild,Rchild)其精确值(V_L,childL,childR)。baseline L的全部评估残差严格0；actor仍选L。但完整可行root菜单的optimality residual分别为2079/4096、14663/32768，R严格更好。甚至连续最小例f=0、两个即时终端动作G0=0/G1=1也有同样现象：精确解action0的BSDE只给0，不给最优动作。缺的是policy improvement/最优性验证，不是再降低该policy的BSDE残差。

### 9.3 非平凡 bootstrap 的一次critic与actor更新

仅以mu0拟合，critic tuple顺序固定(root,Lchild,Rchild)，初值为(1/4,1/4,1/2)。baseline L的冻结Jacobi targets为
(13/64,27/128,93/128)。
half-squared training loss为451/16384；一步lr=1的tabular梯度更新到targets，旧target上的loss变0。但是在新critic上重算root Bellman evaluation residual为2215/65536，并非0。

冻结新critic，Q=(11097/65536,44361/65536)。actor旧logits=(0,0)，tie顺序L。centered-Q targets=(-2079/8192,2079/8192)，half-squared loss=4322241/67108864；一步lr=1达到targets、选R，完整菜单selector gap从2079/4096降为0。这里是有界Q蒸馏，不声称直接优化了非线性神经参数目标。

重新为每个law计算，不以真实oracle gain直接充当接受证据：
E_A=|u_A-childL_mu|，E_B=|u_B-childR_mu|，
rho0=2215/65536，
F_baseline=rho0+(3/2)E_A，
F_candidate=(3/2)E_selected。
以Q_selected为candidate root预测、u_root为baseline预测，(T17)的lower gain为
mu0:14417/32768，
mu1:2513/32768，
都严格正，均不大于上表真实gain。风险差为[-1,0]且全部物理门通过，才允许该新toy actor提交。

控制组保持同一critic更新而跳过actor步：训练loss仍0，但选L、真实gain0；lower gain分别为-2215/32768、-12583/32768，严格门拒绝。另外两个固定输入在拟合前拒绝：删除P/精确执行状态的接口、以及把utility_scale改成2。它们不会被“模型误差默认0”救回。

上述动态P和费用只是公开固定合成profile；实际实现/外部质量、神经生成器训练效果、全模态推广、运行性能和物理价格均未声称。真正可交付的是五个新固定输入、纯有理JS、完整失败前缀/工作帽以及Root审阅后唯一一次执行入口；旧7/81和8/98不调用。
