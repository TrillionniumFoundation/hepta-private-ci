# Gate 角点、连续 allocation 与同情景 exposure 的联合最优值界

状态：新接合推导，数学组合定理与实现源码均已独立审阅；组合器实际资格尚未运行。沿用已发布 gate 顶点定理、alpha 全区间 cover 与 FW 阶段定理；不重复报告旧的凹性证明或固定菜单为新实际。本稿新增它们的组合量词、一个更紧的全域 allocation 模数和完整控制上/下界接口。

## 1. 原源码的两个控制量不能混淆

原 composite_training.py（10670 B，136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9）的 joint_probabilities 将 allocation=(x,1-x) 乘到两个 latent 的 sigmoid rates 上，再按硬预算条件化。CompositeState.child 只按二元 mask 增加各模态 step，并不接收 x。原 composite_refinement.py（10348 B，f85071d42807b532c251b788cc22be0bac098c1a858c2ce69c3ce6fdac7760b7）的两路输出始终保留，terminal 读各自 prefix 的真实误差。因此原 x 是 mask-law allocation；不能直接把已验证的固定 P、线性 payoff exposure FW 算法套在 x 上。

既有 FW_INTERVAL_STAGE_ZH.md 的 F8 已给严格反例。本稿接着将两种优化组合：先处理 gate 对 law 的多仿射结构；对原 x 保留完整一维 cover；仅当新增控制 u 具有同情景线性 exposure 语义时，才在每个固定 gate/x 内用 FW。原系统没有 u 时令 U 为单点，内层 gap 为 0，组合定理仍适用。

## 2. 声明目标、共同数据与约束

固定一个非强制 STOP 的物理 state、context、全部 continuation W、参数代、clock、profile、费用合同与 reference setup。五维 gate g=(w,a0,b0,a1,b1) 属于闭矩形 G⊂[0,1]^5；x∈[0,1]。完整合法 mask index 含端点的零质量项；这是声明实数延拓，不替代原机器正质量/log 准入。

若有外生情景，令 e=(mask,j)，固定条件分布 nu_mask(j)≥0、sum_j nu_mask(j)=1，且其值不随 g、x、u 改变。共同联合 law 是
P_g,x(mask,j)=p_g,x(mask) nu_mask(j)。
它允许不同 mask 的条件情景分布不同；同一个 e 的未来值、随机费用及各 exposure 列必须共同观测/定义。不能从互不配对的数据边际构造未知联合情景。

令 U 是固定非空紧凸可行域，至少包含全部必须保留的资源/质量约束。对新增 exposure 控制要求
Y_e(u)=sum_k X_e,k u_k - c_e，
其中 X 与 c 在本次优化中固定，c_e 是同情景随机费用。另有不随 g、x 改变、在 U 上连续的确定凸费用 C(u)。无新增 exposure 时 Y 是原固定 child continuation 减 same-mask cost，C 可并入固定费用。

定义
f(g,x,u)=F_delta(P_g,x;Y(u))-C(u)+delta r，
Q(g,x,u)=H^{-1}(f(g,x,u))。
beta≥0、delta>0、rate r 固定；所有合法控制 RHS 都在共同 H 逆域，相关根区间 H'≥m>0。这里 r 是单位 clock 的 rate，所以明确乘 delta；旧 δ=1 的实例相符。若使用已累计 rate 输入，则其合同必须明确它已等于 delta r。

G×[0,1]×U 是本定理的乘积域。若额外约束依赖 gate 或 allocation，使某些角点不合法，不能删除约束后仍宣称原目标等号；完整矩形只能作显式 relaxation upper，lower 必须来自原全部约束下的见证。

## 3. 角点归约与内层凹性可以同时成立

令 V 是 G 的全部不重复角点。对固定 x、u，已证明
p_g,x = sum_v alpha_v(g,x) p_v,x，
alpha_v=lambda_v(g) Z_v(x)/Z_g(x)≥0，sum_v alpha_v=1。
budget1 的全盒 Z≥3/4、budget2 的 Z=1 保证每个角点都可定义。乘上固定 nu_mask 后，同一恒等式在完整 e 上仍成立。

固定 payoff 的 F_delta 对 law 凸，共同 C(u)、r 不改变它；共同递增 H^{-1} 给
Q(g,x,u) ≤ max_v Q(v,x,u)。
因此在上述完整连续乘积域上
max_g,x,u Q(g,x,u)=max_v max_x max_u Q(v,x,u)。
证明右侧控制包含于左侧且逐点左≤右；连续性与紧域给最大值存在。没有用一次贪心坐标搜索代替全部角点。

固定 v、x 后 P 固定，f(v,x,u) 是凹函数。使用既有 FW 阶段算法时，还须满足其可微/全域光滑和线性优化 oracle 前件。共同 H 递增保证最优 u 与最大 f 相同；不需要也不声称 Q 对 u 凹。原 x 同时改变 P，故仍不得用此凹性替代其外层 cover。

latent 交换在整个 e/payoff/费用模型中不变，且 G 的 weight 端点互补、两 latent 的 rate 区间相同，才可使用最多 16 个完整 law 等价类。只证明 mask 边际相同而未保持 latent-dependent 费用时不能合并。非对称 G 保留全部至多 32 角点。

## 4. 原两模态 allocation 的全域模数

固定 latent rates a,b∈[0,1]，未条件化 q(x) 是 Bernoulli(ax) 与 Bernoulli(b(1-x)) 的乘积分布。概率向量的 l1 范数为 1，两因子的导数 l1 范数分别为 2a、2b。乘积求导、三角不等式给
||q'(x)||_1 ≤ 2a+2b ≤ 4。
两个 latent 的固定非负权重相加仍满足该界，不要求 a 与 b 不相关，也没有将 E[ab] 偷换为 E[a]E[b]。

对原每个非强制 state，budget∈{1,2} 且两 modality 都仍 active。budget2 无条件化，故 TV(p_x,p_z)≤2|x-z|。budget1 只删除 mask11，Z=1-q11≥3/4，
p'_legal=q'_legal/Z-q_legal Z'/Z²，
||p'_legal||_1≤(||q'_legal||_1+|Z'|)/Z
              =||q'||_1/Z≤16/3，
其中 Z'=-q11'。因此
TV(p_x,p_z)≤(8/3)|x-z|。
完整固定零质量 index 使导数及积分估计在闭区间端点仍成立。

乘固定 nu_mask 不放大 l1 距离，实际上其 l1 范数逐 mask 相同。因此联合 P 也具有系数 kappa_b=2（budget2）或 8/3（budget1）。这是解析上界，没有浮点 finite-difference 拟合或模型调用。

设全部 u∈U 的 Y(u) 事件 span≤D。对同一个 Y，
|E_P Y-E_R Y|≤D TV(P,R)。
方差可写 min_c E[(Y-c)^2]，最小 c 在 Y 的范围内；比较两个分布各自的最小点，得到
|Var_P(Y)-Var_R(Y)|≤D² TV(P,R)。
sqrt(1+v/delta) 的导数≤1/(2delta)，所以
|F_delta(P;Y)-F_delta(R;Y)|
 ≤(D+beta D²/2) TV(P,R)。
这里确定 C(u) 对所有事件作同一平移，不改变上述比较；固定 delta r 也消去。

于是可取整个 x×U 统一的
L_x=kappa_b (D+beta D²/2)/m。
对 M_v(x)=max_u Q(v,x,u) 也有 |M_v(x)-M_v(z)|≤L_x|x-z|，因为同一 u 集上的函数族具有共同模数。若事件值、nu、rate 或费用本身随 x 改变，必须加入其已证明误差项；上述公式不能漏掉这些变化。

## 5. 一个有限全域上界，三种可核的误差来源

对每个必须保留的角点/已证明等价类 v，给 [0,1] 的完整有序闭区间划分 C_v,k，无洞、无遗漏角点。每个叶选择 x_v,k∈C_v,k 和满足全部约束的 u_v,k，保留：
1. 该完整目标所选动作的严格值带 [l_v,k,h_v,k]；
2. 同一个 v,x 的 inner regret eta_v,k≥0，使 max_u Q(v,x,u)-Q(v,x,u_v,k)≤eta_v,k；
3. 对整个叶与 U 有效的 allocation 模数 L_v,k。

若使用 FW，一般 U 上定义 Gamma_U=sup_{z∈U} grad f(u)·(z-u)，其严格上包围 Gamma 给 eta=Gamma/m。现有 simplex 顶点公式直接用于 simplex；U 为其子集且当前 u∈U 时，它仍可给保守 gap，但提议点须重新通过全部 U 约束，或使用合法的 U 上线性优化 oracle。不能无条件执行 simplex 顶点更新。直接无 exposure 的原目标，inner action 集是单点，eta=0。未知内层最优不能伪填 eta=0。值带与 gap 必须绑定同一完整 continuation、action、state、profile、clock 和费用。

记 rho_v,k=max(x_v,k-left,right-x_v,k)，则
U_v,k=h_v,k+eta_v,k+L_v,k rho_v,k。
对完整可行域有
L=max(B_STOP.lower, max_v,k l_v,k)，
U=max(B_STOP.upper, max_v,k U_v,k)，
0≤V*-L≤U-L。
若没有 STOP 则去掉其项。证明：任意控制先被对应角点支配，再落在其一个完整叶；统一模数将其内层最优移至锚点，再由严格值带与内层 gap 上包围。lower 来自保留的实际可行控制，不能由 relaxation 的假见证提供。

可分配误差预算为值带宽≤epsilon_value、eta≤epsilon_inner、L rho≤epsilon_outer。每个锚点都可作同一实数目标 lower 时，
U-L≤epsilon_value+epsilon_inner+epsilon_outer，
若保留 STOP，则上界为 max(STOP带宽, epsilon_value+epsilon_inner+epsilon_outer)。因此给定正容差与统一有限 L，可先给完整网格，再按固定 inner 误差预算调用已有 FW/严格逆接口。该值界不保证共享 NN 能实现这些 statewise 控制。

若仅有一部分锚点通过原机器域/原全部约束核验，它们可以成为 lower，全部叶上界仍须保留。没有任何合法见证且没有合法 STOP 时，返回 upper 与 lower=None，不声称 gap 已闭合。上界超过当前 best 的叶不能因为其锚点未通过准入而删除。

本节首先是同一个声明实数目标。若要界原数值目标，另须给从其全部合法控制到 relaxation 的映射及统一 |Q_num-Q_real|≤epsilon_num。此时 U_num≤U+epsilon_num；lower 读真实数值见证，gap≤U+epsilon_num-L_num。理想 sigmoid 盒、word-lift 盒、观测 Torch 备份概率不能未经映射就混用。原完整机器域、signed density、log、Trace/fence 以及严格 H 的前件继续保留。

## 6. 同一全局目标的递归和 setup 接合

本稿是 fixed continuation 的单节点全域控制界。只有共同完整 payoff 盒满足原 F 的单调性条件、H 有统一斜率和全部节点都覆盖时，才按已有递归 regret 定理传播；任意近似 W 的两端误差不能删掉。STOP 直接终值要与 continue 的 NDU 值比较，不能作为额外 Bernoulli 模态。

若最后的 reference setup S 固定，原单原子映射 H_setup^{-1}(V-S) 保序，前述 gap 至多再乘 1/m_setup。若实际规划访问节点、gate 调用数和 setup 随候选变化，必须重新记全部真实费用或明确使用已冻结共同 reference；不能将 statewise 上界冒充已完成的整策略净值。

完整多模态生成仍要求 encoder/state/decoder 的可控动力学和真实联合输入。G002 的固定128任务混合不提供这里所需的同情景 X；重新命名不能消除该缺口。已有构造 image+speech 任务也只证明其已声明的构造语义。

## 7. 与 Merton 问题及 HIA 的实施关系

Merton 1971 的预算动力学让 portfolio weights 同时进入累计状态的漂移与扩散系数，再对未来效用作动态规划；参见原论文第3节式(14)及第4节式(15)。本项目对应的建模步骤是先定义每项输出改进的资源响应、联合随机情景和状态转移，然后选择递归 NDU。金融解析解不直接给神经生成器的最优权重。

当前可实现的控制层可复用三件已分开核验的组件：gate 全角点/等价类、allocation 完整区间 cover、适用时的固定 law exposure FW。每个候选都附同一 target binding、严格值带、真实控制见证和工作费用。这为训练提供 statewise teacher/oracle 与 gap，而不是将 teacher 的值上界误记为共享 NN 的训练完成。共享策略需要真实 holdout、完整闭环重评和保留已有失败/负结果。

HIA 的直接用途是将这一明确接口与原 HCSN cell 状态更新、mask 执行、严格标量算子、计费及日志映射为原生算子。HIA 不能从 disjoint task rows 创建未知 joint law，也不能由语言/ABI 安全替代 encoder 充分性或策略收益实验。待冻结新原生接口时应复用既有 HIA 资格结果，单独验收新增算子；本稿没有新增 native execution。

## 8. 紧域最大值的必要连续性检查

连续费用前件不能仅由“凸”代替。例如 U=[0,1]，Y=0，beta=0，H为恒等，C(0)=1而C(u)=u（u>0）是凸函数，但sup(-C)=0不取到。第2节明确C在U上连续，故有限情景目标连续且紧域最大值取得；若外部费用不满足此条件，只能另按sup和可达见证分析。这个反例由独立审阅指出并保留。

## 9. 原件与参考

- 原 joint PUBLIC 包：Git blob 4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd。本轮全文重读 composite_training.py、composite_refinement.py、composite_costs.py；它们的控制/成本语义是第1节与第6节依据。
- gate 顶点与归一重权源码：commit 2355a7216d977d9bb52f319bea744ecbcc25f565；独审完整包 d9a7755e073bf8a79683217e180d99728dbfdd99。
- FW 区间接口：commit 6775ef0155cee9ce97925844b09473fe2c8e9d29；固定20实际 commit e68f9e772ee842c1e0ee45dfe4586c591f86342c。旧实际不作为本新组合器的执行成绩。
- allocation cover 固定20实际：commit e7701dc8971992138afc621083644b310be33992。
- Merton, R. C. (1971), Optimum consumption and portfolio rules in a continuous-time model, Journal of Economic Theory 3(4), 373–413, https://doi.org/10.1016/0022-0531(71)90038-X 。原刊全文 https://www.sfu.ca/~kkasa/Merton_71.pdf ，本文只用其建模关系作参照；第3--5节是针对本项目固定原F的新组合推导。
