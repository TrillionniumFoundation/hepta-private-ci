# Episode 内生偏好与连续输出组合控制：条件验证及有限动态 P profile

## 0. 源依据与范围

本稿固定读取 ALG-NDU-FBSDE：main 26eb2d635916be55600fdd1c47cc4d07d24e2805，blob d7ecc62df03eb1cf9456787b5cc7d916c414b258，32126 B，SHA256 199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17。§3 的 forward 是资源约束主体的内生偏好 P，backward 是递归效用 U；§3/5 明确选中参数、目标 J 和观察标准固定；任务状态 X、cell memory H、偏好 P 与参数学习不可混为一物。

这里只有一个 Episode 主体。多个输出、神经元、DecisionCell 和数值节点不是多个 NDU 主体。System/Domain/Agent/Episode 层级不变。本稿是新的有条件数学 profile 和独立合成参考；不修改现有源码、Q32 协议、frozen-P 8/98 包、PEN 或 UJI。不宣称选中了生产参数、连续随机模型已识别、全局 NN 优化或物理运行性能。

新增模型中 P 随合法动作和已批准状态变化；它不是 encoder 的 task embedding，也不是反向梯度 Z。选中 θ、φ、J 固定，控制不允许修改成功标准。G_J(P,Y) 和 f_φ 是预先固定的函数；允许 P 进入它们，不允许把估计器自报值上升当作外部质量改善。

## 1. 状态、信息与受控联合过程

一个已核 Markov 状态写作
S=(X,H,P,R_obs,B_used,B_held,B_rem,m_paid,m_done,A,c,t,ell)。
X 含任务/生成状态、已批准 encoder context 和必要可见 belief；H 是各输出的神经或执行记忆；P 是本 Episode 的内生偏好；R_obs 是原模型声明的风险观察/估计状态。B 是共享资源账，m 是精确掩码，A 是活动输出集合，c 是各输出局部时钟，t 是全局时钟；ell 是使 law 条件化闭合时需要的状态。离散坐标在模式之间跳变，不对 bit mask 作连续微分。

在固定 regime 中，物理连续坐标 Z=(X,H,P,R_obs,B,c,ell) 满足声明的联合 SDE。可选一个向量 Brownian W 和有限互斥 mark 的计数过程 N^r，强度 lambda_r；没有共同跳。补偿形式为
dZ=b_comp^a dt+Sigma^a dW+sum_r kappa_r^a dNtilde^r。
这是额外的已核表示假设，不从文档中的两个逻辑 martingale driver 自动推出。M^P、M^U 可由同一较大基底的不同线性映射表示；若没有完整表示，则需要额外强正交 martingale，不能隐藏进一个拟合 Z head。

偏好块必须单列：
dP=b_theta(t,P,O,COST,R_obs,a)dt+sigma_theta(...)dM^P，
task/encoder/neuron 块有各自的 drift/diffusion/reset。Sigma 是整个联合矩阵，不能仅保留每输出的边际协方差。共享噪声给 X/H/P 及不同输出的交叉二阶项。确定计算可以有 Sigma=0；未计算的未来不是自动存在的 Brownian 观测。

Markov 假设要求条件未来联合 law、可行动作、费用、停止和结果仅由 S 及控制确定。若隐藏任务变量不能由 X/H 概括，应加入可见 belief 及其更新；有限维闭合需另证。相同 latent、相同终点 logits 或 LR/RL 交换性都不能证明闭合。

偏好域为 [-1,1]^d。连续模型须另有随机可行性条件（例如适当边界退化及向内 drift），或声明反射过程及其边界项；离散 project_P 并不自动等于反射 SDE。以下定理条件于过程保持已声明域。

## 2. 资源、Emit、停止和 reset

所有结构可能分支均核 B_used+B_held+B_rem=B_limit；Refine/Emit 先足额预留，失败也保留已花与未释放 held。任何未知费用不能置零。数学系数的有界已知费用是假设，不是实际物理计费证据。

Emit 是有费用的程序。正时长 head 由 ready→busy_emit→success/failure 模式及其持续时间描述；busy 期是否能并行分配其它输出必须明确。只有实际费用/完成事件才能改变 paid/done。不能把已失败或已 Emit 的 session 恢复成免费 Ready。非预见策略只能读取已公开且已付费生成的字段；完整 x 初始已知时，单靠适应性并不能阻止免费重新计算未来 head，仍须可执行动作和费用合同。

自然 token/环境事件用 kappa_r 更新完整联合状态，默认自然跳的 utility 边界为 identity。若要非线性自然 jump aggregator，必须另写与 BSDE 相容的变换 driver，本稿不把它藏入普通 generator。

可预测 impulse/reset e 有明确状态映射 R_e 和固定非递减、Lipschitz utility aggregator J_e(s,y)。其算子
M_e v(t,s)=J_e(s,v(t,R_e(s)))。
资源扣减在 R_e 中，或通过已注册 utility/cost profile；非平移不变 f 时不能普遍写 v-cost。J_e 不能改变目标、观察者或硬门。假定 impulse 数至多 N_imp，或另证排除 Zeno 的条件。此处 R_e 是无新增随机揭示的可预测确定映射；辅助风险资本和 law 密度在该边界保持不变。若 impulse 自带随机观察，必须改成完整条件 kernel 并核资本条件均值分配，不能沿用这个确定 M_e。

最终时间为 deadline T、不可恢复 failure、规定完成或合法终止的第一次边界。各终端有固定 G_kind(P,X,Y,J)。成功、失败、deadline 的评分互斥；成功后的 J_success 不能应用于失败终值。成功要求 required paid/done mask，未完成若要算错误必须由固定外部 outcome 映射给出，不能默认为成功或删行。reset 是旧边界到新状态的已声明变换；新 Episode 不是当前 Episode 内免费清账。

## 3. 递归 U 与显式假设

固定一个目标 law μ 和一个合法完整策略。两次可预测边界之间，用标量 BSDE
dY=-f(t,S,Y,Z_U,Q)dt+Z_U dW+sum_r Q_r dNtilde^r，
终端 Y_tau=G_kind；impulse 边界 Y_-=J_e(S_-,Y_+)。
本文的 Z_U 是 utility integrand，与物理坐标 Z 区分；Q 表示 jump integrand，不是 Q24/Q32，也不是某个 action critic。

采用以下充分假设：
A1 usual filtration，相关过程取 cadlag regular version；停时≤T，有限互斥 mark，强度有界；系数可测，SDE 有唯一非爆炸强解，完整状态及控制保持域。
A2 所选基底有平方可积 martingale representation。若不满足，BSDE 写出独立强正交 N；下面仅 W/N^r generator 的 HJB 不能据此自动覆盖 N。
A3 f 的 y,z,q 差可沿所比较解写成 alpha*delta_y+beta·delta_z+sum lambda_r gamma_r delta_qr；alpha、beta、gamma 绝对值有共同上界，gamma_r≥-1。lambda=0 坐标不凭空贡献。可微时这是相应偏导条件；不可微时需全段的可测斜率条件。
A4 G_kind 属于 L∞(F_tau)，终端观察属于完整联合 kernel；若独立结算揭示不被所选基底表示，须回到A2的缺项。f(t,S,0,0,0) 有界，J_e(0) 有统一界且 Lipschitz 常数有限；解、Ito 项和比较伴随积分具有所需可积性。所选 BSDE profile 的存在唯一性需其已核理论，本稿不从有限数字例推断。
A5 所有参数、偏好更新、终端/失败映射及同一 law 固定。可行动作目录在状态/资本域内合法且允许所用拼接；同一可见filtration不因辅助资本增大，实际读取/计算critic或资本仍需合法程序和费用；实现中的受限 ridge 家族不自动满足拼接闭性。

对没有 jump 的 y-only profile，A3 简化为 f 在 y 上 Lipschitz，条件比较不要求 f_y≥0；但数值显式步的比较性另需其导数非负。一般 quadratic/entropic Z_U driver 不自动属于这些有界斜率条件。

**引理1（条件比较与 tower）。** 在 A1–A5 及解存在唯一性下，同一策略/driver/边界且较大终值、较大非负 source defect 给较大初值；允许停时拼接。

证明。在一个连续段线性化两解差。令 Gamma 解
dGamma=alpha Gamma dt+Gamma beta·dW+sum Gamma_- gamma_r dNtilde^r，Gamma_start=1。
无共同跳且 gamma≥-1 保证 Gamma≥0；所需真鞅/可积条件由 A4 明列。Ito 乘积中 beta、lambda gamma 的交叉项抵消线性化噪声项。停止、局部化再按 A4 取期望，得到差初值等于 Gamma 加权终值差与 source defect 积分之和，故非负。可预测边界的差为 j_e 差后值加非负 defect，其中0≤j_e≤L_Je；用有限边界数反向归纳完成。停止 tower 是同一唯一解在子区间的限制与拼接，不是对不同 law/driver 的 CE 平均。证毕。

## 4. 共同根 law 与风险资本

先固定有限 catalogue μ^1,...,μ^K 和共同参考 law Pbar。所有策略使用同一可见 history，不能读取“真实 μ 的编号”。假定各受控 law 由同一 reference construction 支配，密度 L^k_t=Ebar[dμ^k/dPbar|F_t] 有已核共同状态更新；对以下光滑 HJB，可进一步假定密度严格正且所需系数有界。允许零密度的有限模型只在其支持上定义正规化，不凭零概率放宽物理门。不同 covariance 导致的非等价 law 不自动满足此假设。

各过程在 Episode 停时吸收，之后不增加观察；可在这一停止 filtration 上延至共同 T，以下 L_T、C_T 和 e 指吸收后的终端量。

两个输出最终错误 e_j∈[0,1] 包括规定的 failure/deadline 评分。风险上界 b_j^k 是在同一 μ 下评价的固定 baseline 期望，独立于候选成功条件化。定义辅助资本
C_j^k(t)=Ebar[L_T^k e_j|F_t]。
它是 cadlag 鞅，0≤C≤L。当 F0 平凡、L0=1 时 C0=E_{μ^k}e_j。它不应未经转换就写入规范中 [0,1] 的 R；C/L 在 L>0 时才是条件风险量。

**必要的解耦条件。** C 是证明/分配用的辅助坐标，不直接改写原物理 drift、P 更新、utility 或结果合同。它可用于选择已合法 action，但实际计算/读取仍要付费；仅作证明的虚拟资本不授予新观察或免费运行能力；原 R_obs 仍是原模型固定的观察/估计状态。若直接把 C/L 输入原 b_theta 或 f 并容许任意重新分配，则改变了物理/偏好 law，下面的“资本存在性等价于原根风险门”不再自动成立。那是一个另行声明的资本耦合控制问题。

**定理2（固定根风险与资本目标的等价）。** 固定初始状态，F0平凡、每个L0=1，b_j^k∈[0,1]。在上述解耦、完整表示与同 law 条件下，一个原完整策略满足所有 E_{μ^k}e_j≤b_j^k，当且仅当存在同一策略的扩展及适应资本鞅，满足 C_j^k(0)=b_j^k、0≤C≤L、终端 C_j^k(T)≥L_T^k e_j。物理预算仍逐路径满足，不能跨 seed/history 补贴。

证明。由条件期望构造 Cmin。若 r=Cmin0<1，令 a=(b-r)/(1-r)∈[0,1]，C'=Cmin+a(L-Cmin)；则根值b、0≤C'≤L，终端 C'=L[e+a(1-e)]≥Le，且为鞅。r=1时必须b=1，取C'=L。扩展策略可忽略新增C输入，因此解耦保证旧轨迹不变；完整表示给资本的 Brownian/jump integrands。反向用鞅期望得 Ebar[Le]≤Ebar C_T=C0=b，即原同μ风险门。证毕。

允许超鞅时同向结论仍成立，但本等价已有鞅构造，不需把非绝对连续的 K 漂移塞入光滑 HJB。若 F0 含初始context，Cmin0须写条件期望；逐点 Cmin0≤b≤L0 时，a=(b-Cmin0)/(L0-Cmin0) 为F0可测，分母0单列。若原门只限制根平均风险，则应优化 F0-可测资本配置 C0(I) 并限制其根期望；不能强制每个I同一个b，也不能把非线性 prereveal valuation 自动写成 E v(I)。

## 5. 固定单 μ 的增广 HJB/QVI

本节只对一个固定目标 law。辅助风险资本可以同时约束声明的多 μ catalogue，但必须在同一 reference 下带完整密度状态；将 objective BSDE 变换到 reference 后使用其真实 transformed driver。为简洁先令目标 law 就是参考 law。

增广状态为 Sbar=(S,L,C)。资本动力学
dC=ζ dW+sum_r η_r dNtilde^r；
密度过程也有其指定的 martingale 系数。把它们和物理过程放进同一个 Sigma_aug、kappa_aug 和补偿 drift b_aug。资本 integrands 的 admissible 类须包含定理2所构造的平方可积表示；额外数值帽若排除了该表示，只保留受限类的验证，不能再宣称与全部原根可行策略等价。资本的补偿 drift 是0；若改写成 dN 非补偿形式，它的 drift 必须含 -sum lambda_r η_r。不能漏这一项。

对每个合法连续 action a 和资本 integrands ζ,η，
L^{a,ζ,η}v=b_aug·Dv+1/2 tr(Sigma_aug Sigma_aug^T D²v)
 +sum_r lambda_r[v(t,R_r(Sbar))-v(t,Sbar)-Dv·kappa_aug,r]。
z_v=Sigma_aug^T Dv，q_v,r=v(t,R_r(Sbar))-v(t,Sbar)。
所有 X/H/P/C/L 交叉二阶项均保留。资源/掩码/模式离散项通过 R_r 或 predictable impulse，不假装连续坐标。

在可行域内部的候选 QVI 为
max{ max_e [M_e v-v],
      v_t+sup_(a,ζ,η) [L^{a,ζ,η}v+f(t,S,v,z_v,q_v)] }=0。
只有确属合法立即停止的 profile 才把其 G_stop-v 加入障碍；正时长 paid Emit 进入 busy regime，不能以免费 terminal peek 代替。边界包括 deadline、失败、其它强制终止及风险目标 C_T≥L_T e。不可达/不满足目标的状态不得以有限成功值继续。

**定理3（有条件验证）。** 假定 A1–A5，资本解耦和状态可行性成立；v 在每个连续 regime 内有足够 C^{1,2} 正则性，跨规定边界有相容迹，所有 Ito/伴随项满足 A4。
若对每个合法控制有 v_t+L v+f≤0，每个合法 impulse 有 v≥M_e v，每个强制终端有 v≥G_kind，则 v 是该固定初始资本、固定 law 的可达递归效用上界。
若存在可测、可执行且可积的 feedback/impulse 策略，沿轨迹达到上述等号，满足终端风险目标和全部物理门，则 v 等于该可行策略类的最优值。

证明。固定任意合法完整策略，用 Ito 作用于 v(t,Sbar_t)。其连续 drift 为 -f-a，其中a≥0，martingale integrands 正是 z_v,q_v；终端差和 impulse defect 非负。引理1分段比较得 v0≥Y0。所比较策略的资本目标经定理2给原风险门，故对全部合法策略取sup仍有上界。对达到等号的 feedback，a、边界defect及终端差全为0；Ito轨迹满足同一BSDE和边界，由唯一性 v=Y。该策略可行并达到上界，所以最优。证毕。

此定理不证明经典解存在、不构造 measurable maximizer、不证明任意神经近似能达到等号。退化扩散、非光滑状态约束、反射、非绝对连续风险耗散、无限 impulse 或未知 martingale 表示都需另论证。文档中的数值 residual、有限例和 HIA 不会补足这些前件。

## 6. 非矩形根目录：共用控制的 coupled target

若目标是有限目录上的同 μ baseline 改进，正确定义
g*=sup_π min_k [Y_0^{k,π}-Y_0^{k,π0}]，
并同时约束各 k,j 风险。不能写 supπY^k 后再min，也不能在每时刻独立选最坏μ。

假定 reference Pbar 下
dW^k=dWbar-theta^k dt，dNtilde^{k,r}=dNtilde^{bar,r}-(lambda_k,r-lambda_bar,r)dt。
则固定策略的 reference driver 为
f_tilde^k=f^k+z·theta^k+sum_r(lambda_k,r-lambda_bar,r)q_r。
需重新核该完整 driver 的比较/可积条件，不从原 f 自动继承。

可用的精确 coupled target 表述是：选择一个共同 action/stop/impulse 程序，K个 initial utility y_k 及其 integrands，资本变量/ integrands，要求每个 k 的 forward-in-time BSDE 动力学与终端 G_k、全部 J_e 边界关系精确相接，并要求
y_k-Y_0^{k,π0}≥g（全部k），C0=b，C_T≥L_T e。
各k共享同一个物理目标J、preference更新和评分函数；上标k只表示同一合同在该law/表示下的过程，不允许逐law改效用标尺。

这些 y_k 是满足终端等式的变量，不是可自由增大的 critic 输出。由同策略BSDE唯一性，它们必等于真实 Y_0^{k,π}；反过来任何合法策略的真实解给一个可行 target。因此此目标与 g* 等价，但并未给连续数值求解器。非可逆 J_e 使用边界关系约束，不虚构免费的正向 inverse。

这里始终是同一个 π，不是 K 个各自最优策略。密度/belief继续同一根law，不作逐节点 rectangularization。无限凸 U 需要对每个 μ 的约束/一致界；一般递归值对 μ 不线性，有限顶点不能自动代替整个凸集。

## 7. 最小动态 P 有限 profile

新参考只用精确有理数，P维度1、两输出、两隐藏世界。θ、J、全部 outcome table 与 source 固定；无训练、无随机样本、无 exp/log。原8/98包不改。

可达程序有 LL、LR、RL、RR、abstain 五类；没有终端前外部随机观察，所以每类可扩成完整非预见 history 策略，所有两次 Refine 程序均已覆盖。这里按可达程序去重，不把不同反事实表的重复计为新策略。允许读精确的当前 P/H/资源；不读隐藏世界、未来错误或标签。abstain是固定外部失败评分的合法选项，不保证通过相对baseline风险门。

初始 P=0，H=(0,0)，point预算2、Emit预算2，全部used/held为0。Refine_L/R各耗1 point及逻辑时长1，H对应游标加1，动态偏好更新 P'=P±1/4。两次Refine后，逐side paid Emit_L→paid Emit_R，每次时长1/4、耗1 Emit，P不变。本玩具的 Emit 只公开 paid/completion marker；结果内容及评分在终端统一揭示。这是明确的信息合同，不冒充真实 PEN 逐side返回内容的 filtration。成功时 paid=done=3，逻辑时长5/2。所有费用是声明的合成操作单位，物理价格未知。

只在 Refine 段使用
Phi_P(y)=y+(1+P)(y²-y)/4。
Emit段driver0。它是原 backward Euler 型 y-only离散profile，不是连续流的精确解。P∈[-1,1]时，Phi保持[0,1]且导数在[1/2,3/2]，故有限递归唯一、比较成立。P使用该动作之前的状态，不能偷用未来P。

共同外部效用函数固定为
G_J(P,eL,eR)=(1+P)(1-eL)/2+(1-P)(1-eR)/2。
成功错误表：LL两世界均(0,1)，RR均(1,0)，LR/RL为(0,0),(1,1)。abstain/failure/deadline显式评为(1,1)。只在最终外部评分边界揭示完整世界；无控制继续。两个根law固定为(1/2,1/2)、(3/4,1/4)，baseline=LR。每个候选使用同一个程序、每个μ分别评价风险和值。

动态 P 下，可行非abstain程序恰LR/RL。LR的P轨迹0→1/4→0，RL为0→-1/4→0；终态H=(1,1)、P=0、paid/done、输出joint law和费用全同。其值为：
μ0：V_LR=5913/16384，V_RL=6409/16384；
μ1：V_LR=167265/262144，V_RL=174033/262144。
同μ增益分别31/1024、423/16384，最小为423/16384>0。风险分别仍(1/2,1/2)、(1/4,1/4)，准确率没有改变。

证明手算：令p为全正确世界概率。末端期望p；倒推第二Refine分别为 p+(5/16)(p²-p) 与 p+(3/16)(p²-p)，再施加Phi_0。p=1/2得到27/64、29/64，再得上述分数；p=3/4得到177/256、183/256，再得上述分数。Emit段不改变utility，但必须实际支付。因为Phi_0严格递增且p∈(0,1)，RL严格优于LR。LL/RR分别有一个输出错误风险1，违反同μbaseline门，不能凭更高utility入选。

frozen-P消融保持同一G/f函数和outcome、资源，仅冻结P=0：LR/RL的值均为385/1024、10665/16384；没有同μ严格增益。动态效用收益来自已声明P路径和递归聚合，不是外部准确率提升，也不是参数训练结果。

## 8. 其它固定边界与实施字段

P-state alias：相同X/H/资源/时钟、相同terminal y=1/2，但P=±1/4时单步值分别27/64、29/64。删除P的一个critic值至少有1/64最坏绝对误差。这个alias例使用两个不同的predecessor偏好，不断言它们都能从本主例固定P0=0到达。主例恰有P=(H_L-H_R)/4这一可重建不变量；保留P是为了明确其语义/更新接口。一般模型不能据此删除P，需另证重建/充分性。

failure例在左Emit扣费后失败：P/H的两次Refine已发生，paid=1、done=0、used=(2,1)、remaining=(0,1)、clock=9/4，右Emit不发生。deadline例T=2：完成两次Refine后强制终止，不能启动左Emit，paid=done=0，used=(2,0)。二者外部错误明定(1,1)，不伪造成功或免费回滚。abstain另保留零操作结果。held在无异步中断的已返回帧结算为0；这不是异常中断未返回帧的持久保证。

同μ差例：baseline=(1/4,3/4)，candidate=(3/8,5/8)。两个独立最坏值相差+1/8，但同μ差为(+1/8,-1/8)，严格改进门拒绝。有限P profile以min_k真实同μgain比较，baseline固定且可保留。

建议接线字段为：selected objective/coeff revisions；X/H与encoder profile；精确P前后/观察来源；risk_observation与auxiliary_capital分开；每个root-law身份/条件更新；每步action、dt、reserve/debit/release、paid/done、completion/failure reason；固定terminal observer outcome；critic以同一P与联合continuation为target。未观测输出不提供free peek；critic训练与在线policy都不能读未来label。参数更新只能形成独立下一快照，不替换运行中的θ或效用标尺。

本参考只能证五个预先声明程序、两个有限law和固定操作预算下的机制及精确最优。下一实现前仍需真实P来源/更新、条件联合模型、资源实账、误差与外部风险验证；它不证明连续全局NN求解、动态偏好实际有效或全模态生产闭合。
