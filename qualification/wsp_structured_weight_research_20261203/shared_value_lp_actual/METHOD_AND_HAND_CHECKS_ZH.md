# B：共同价值 McCormick 必要 LP 与原球精确证书

状态：执行前完整方法稿。没有调用本研究程序、LP、源模块资格测试、模型、RN 或新 DP。准备阶段仅逐字读取已存输入、统计图的结构，并解析源码语法。A 已完成的结果不因本稿改变。

## 1. 为什么继续这一步

A 仅降低 IID_006/state7 自身上界，没有产生已证 WAIT 比较以外的新权重约束。继续同样的单点 upper 传播没有信息依据。B 保留全部 2130 个歧义状态及其 4882 个可能动作，用同一组后继价值变量连接它们，再连接到唯一共享的 Q147。

目标仍为原 16 个已见开发图、cce6 fit11 原中心 q0 与 R0²、固定 H49/B49，L=U on M134，L=V0cc elsewhere。U、V0cc、L、A 的 Ucut 都是已保存且逐式核过的精确有理数，而不是 F64 DP 显示值。没有读取 fresh128 来决定动作或约束。

A 的 WAIT、N、Ucut 是这个完整目标下的必要限制。它们不自动适用于更弱 floor、其他 anchor、扩大球或新世界。本稿不修改原 finite-cover 不外推标志，也不借独立 unit-domain 定理省略 WINNER5 条件。

## 2. 完整必要系统

所有原 fixed-B cover 比较者保留，实际 legal mask 不变。v_s 表示同一个候选策略的精确价值，L_s<=v_s<=Ucut_s。每个 Ncut_s 内动作有 z_sa，整数真实策略满足 z in {0,1}、sum z=1；LP 放宽 z in [0,1]。

每个动作的 affine value 为 u_sa=T_a v=r_sa+sum p_sat*v_t，p>=0。用精确盒得到 lo_sa=T_a L，hi_sa=T_a Ucut。只引入 y_sa=z_sa*u_sa 的四条 McCormick 必要不等式，并加 v_s=sum y_sa。所有父节点使用同一个 v_t，没有为不同动作另造后续价值。

若 L_s=Ucut_s，直接消去 v_s；若 u_sa 无自由 value 系数，则直接 y_sa=u_sa*z_sa。单例 N 用 v_s=T_a v 的等式，不引入 z/y。等式拆成两条相反行，只有完整精确常量恒等式才能删除。没有递归单例代换造成的稠密填充。

score 原必要比较为 g_ab*delta>=b_ab，其中 b=mu_b(q0)-mu_a(q0)-E_a-E_b。负 RN 误差、非严格 tie 放宽方向保持不变，不使用 INNER 正 margin。单例动作的全部 2730 条原比较逐行核对 A 的 RHS、H 字节及矩阵 hash。

多动作的 implication 写为 g_ab*delta-M_ab*z_sa>=b_ab-M_ab，M=max(0,b+sqrt_up(R0²||g||²))。固定 40 位二进制小数的整数 ceil-sqrt 给出向上有理界；源码再次核 M>=0、M-b>=0、(M-b)²>=R0²||g||²。因此 z=0 时原球任意 delta 都满足。每个动作仍与全部原 fixed-B cover 竞争者比较，包括从分析 N 删去的动作。

source49 的 E 仍固定为原域：H 有限、|H|<=1，R0<1，49 乘49 加、最大深度11，F=(1+2^-53)^11 和49 eta F，原 q0 系数/无溢出前件。固定终止通道的 score 与价值语义不同，源码分别使用原 scores 与 graph terminal，绝不互换。

## 3. 仅用于数值 LP 的原球外包

数值 LP 不含精确二阶锥。令 rhat=sqrt_up(R0²)，L1hat=sqrt_up(147 R0²)，添加有限 t_j in [0,rhat]、t_j>=delta_j、t_j>=-delta_j、sum t_j<=L1hat，并给每个 delta_j 加[-rhat,rhat]。对任何原球 delta 选择 t_j=|delta_j| 即满足：每坐标不大于R0，且 L1<=sqrt147*L2。因此这一 LP 多面体包含原球，不能称为精确保留球。

原球在最终证书中仍被精确使用。没有根据 LP 返回结果添加新方向切削、换 witness 或启动分支搜索。

## 4. 稀疏存储与精确变量盒

准备时仅用已存 canonical rational 记录相等性和图边索引清点，耗0.330807CPU秒：6399个常量 value，2289个自由 value；4882个 selector；1169个非恒定 action product，3713个 product 消去；147个 delta 和147个 t，共8634个原变量，数值提案另加1个 epsilon。

原行上界24891。包括2730个单例 score、8334个条件 score、最多4676个 McCormick 行、4260个 selector 等式侧、4260个聚合价值等式侧、336个单例价值等式侧、295个L1行。exact常量聚合价值等式可进一步删掉，因此这是上界。

系数 nonzero 粗上界1,130,311，数值 elastic 列再加不超过24891项。硬上限8700原变量、25000原行、1,200,000含elastic条目；运行时任何超界停止，不换求解器或扩大预算。

不保存百万项展开有理数的冗余文本。完整证据保存原输入身份、每行 recipe/RHS/精确缩放幂、全部变量有限盒、所有数值 CSR 原字节，以及原始 dual。每个 recipe 可由固定源码和原输入独立重建。最终证书从原 recipe 的有理系数计算，不从数值 CSR 反推。

所有 v、z、y、t 具有明确有限 rational box。y 的盒为[min(0,lo),max(0,hi)]。delta 不算辅助 box 支撑变量，其最终支撑用原欧氏球。epsilon 是数值提案器的松弛，**不进入待证原系统或 auxiliary support**。

## 5. 唯一数值调用与乘子映射

固定 NumPy2.3.5/SciPy1.17.0 的本地已安装 primary source/HiGHS binary 身份。源码不安装依赖。固定 linprog(method='highs-ds')，presolve，devex，单线程，parallel=False，20000次迭代上限，15秒 solver time_limit，primal/dual tolerance均1e-9。这些只是提案参数，不是数学证明精度。保留 scipy 返回全部 warning。

原行统一为 A_i x>=d_i，其中 x=(delta,w)。取精确 s_i=2^-e_i，使 max(1,|A_i|,|d_i|)*s_i<=1。唯一数值 LP 是

    min epsilon, epsilon>=0;
    -s_i*A_i*x - epsilon <= -s_i*d_i;
    outward-rounded numerical variable bounds.

epsilon 在缩放之后加入，因此度量的是归一化行的共同松弛。CSR 系数/RHS 的 nearest F64 及 HiGHS 内部处理只影响提案；每个原精确 row 保留。有限非零数值系数若被转换为0，会计数，不能默默视为原系数为0。

已读安装版 _linprog_highs.py：ineqlin.marginals 是返回 RHS 的目标导数，原 SciPy >= 到 <= 变换后所需非负乘子为

    lambda_i = max(0, -marginal_i) * s_i.

乘幂缩放用 Fraction 精确完成，不经另一次 F64 乘法。先检全部原 marginals 有限、长度正确，后按固定规则截断正 marginal 为零。保留所有原字。此过程只产生任意非负证书候选，不要求它是精确最优 dual。数值求解状态为非success但完整有限返回时仍可核同一任意lambda；没有完整finite vector则记录未定，不造替代乘子。

上界/下界 marginals 也保存，但不加入原行 lambda；原辅助 box 支撑已处理其约束。不要把 epsilon 的列、elastic RHS 或 bound marginals 错配到原 rows。

## 6. 精确 support/Cauchy 判据

原必要 rows 写 G delta+B w>=d，所有 w 有完整有限盒。对任意lambda>=0，精确计算

    beta=d^Tlambda, g=G^Tlambda, h=B^Tlambda;
    S=sum_j max(h_j*lower_j,h_j*upper_j);
    t=beta-S.

真实目标可行模型必有 t<=g*delta<=sqrt(R0²||g||²)。仅在 t>0 且 t²>R0²||g||² 时，宣布这个完整原目标在原球内排除；边界等号不能排除。如果g=0而t>0，是原线性行加辅助盒的矛盾，但 BigM/域仍来自原球，不推广模型球。

不假定数值 B^Tlambda=0，不把近似消元当精确。完整h的剩余代价由精确盒扣除。完整g、非零h、每个support项、全部lambda和比较两边保存。任何未通过只记未定。LP reported feasible/optimal、epsilon近零及分数z都不证明存在一个实际RN权重头。

## 7. 可手算的负控设计（尚未执行）

这个例子将随源码审查，不在准备阶段调用 solver 或测试程序。

取一维delta²<=1、w in[0,1]、原行 delta+2w>=4。按本源码的固定归一化，s=1/4，数值行是 -delta/4-w/2-epsilon<=-1；其正常 elastic 最优为delta=1,w=1,epsilon=1/4，RHS marginal=-1。映射得原lambda=1/4，beta=1,g=1/4,h=1/2,S=1/2,t=1/2。于是1/4>1/16，严格排除原无elastic系统。

负控把原 RHS 改为3，固定归一化仍为s=1/4，真实点delta=1,w=1可行。相同非负lambda给beta=3/4,S=1/2,t=1/4，t²=R0²g²=1/16，必须不排除。这同时检验 strict inequality 与 auxiliary support：若漏掉S会错误排除真实可行点。

再将输入 marginal 改为+1，固定规则应clip为0，t=0，不能排除。NaN/Inf不能经过clip藏起来；必须拒绝vector。epsilon为无界proposal维，不能以假的有限upper加入support后声称证书完成；原系统本来定义epsilon=0且完全不含该维。

## 8. 预算、失败和统计

唯一全流程60CPU/90wall；预算包括原件读取/输入等式核验、sparse build/压缩/写盘、imports/LP、全部精确证书及输出，不只报solver秒数。15秒是 solver 内部time_limit，不能保证整个方法15秒。

调用LP之前要求全childCPU<35、phase wall<64，保留15秒提案和证书空间；否则0LP而完整记录失败。child全CPU在59秒软限、60秒硬限，wall88秒内部guard；owner90秒会kill并reap整个child组。完整结果仍需 waited child+full owner<=60CPU、观测wall<=90。maxRSS达到1,500,000KiB时按周期guard拒绝，不把它称为硬内核内存隔离。

0.330807CPU仅是此前结构元数据清点，不计成新B科学执行。A4.321172CPU及旧finite-cover10.235512CPU是成本参考，不是B速度测量。以约8.6k变量/25k行/1.2M条目预留60CPU是保守有限上限，不能保证HiGHS一定返回有用dual。

唯一LP有限返回并完成精确检查可得到“完整未定”；任何超预算、异常或输出不全都保持失败。即使失败前保存了一个数学证书，也只能另交独立复核，不把整次称为within-budget成功。保留原prefix/dual/warnings，不换seed、分支、solver、floor、中心、容差或时长重跑。

本阶段0神经反向、0神经训练、0新RN、0策略DP、0upperDP、0新候选、0fresh世界；它明确包含1次数学LP优化器，不能概括为“没有任何优化”。
