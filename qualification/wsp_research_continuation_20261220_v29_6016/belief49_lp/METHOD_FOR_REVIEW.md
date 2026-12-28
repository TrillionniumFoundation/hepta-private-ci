# SAME50 原B49权重的单次有限规划
## 1. 当前准入范围

这是独立于旧unknown joint-Q+B云任务的新问题。消费原finite50当前H、BP4实际Q0..3、原label/mask/identity和已经完成的Belief50概率区间。仅允许修改第四W2行的48个F32参数及b2[3]一个偏置，其余整个Checkpoint字节不变，含Q147、W1/b1、header和其它所有字。阶段一最多调用一次LP，产生至多一个F32候选；实际head/Actor/H/训练/DP预算均0。阶段二实际50头复核须在候选真实SHA出现后另行冻结，不能预先声称通过。

本次原R4不是从名称推测。已静读原原始证据重构源verify2288_from_raw_inputs.py（10980字节，SHA41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b），其明确合同为全196个头参数到原R的L2距离不超过4。协议固定平方16，并用原proof的remaining_Q_radius_squared与原F32 BP4/R中的Belief49原距离作精确绑定。新问题改为固定Q147、允许B49变化，必须重新算Q已占半径。

## 2. 输入与低成本运输

12个数据角色：原BP4、原R、当前H的固定50×48原字、原HEAD_ROWS、原Q6、原HEAD_RESULT、原HEAD_PROTOCOL、已完成BELIEF_RESULT、BELIEF_PROTOCOL、BELIEF_INTENT、原domain源码、原domain proof。

H50的准备操作只复制原CURRENT_H48.f64le中50个冻结偏移的384字节行。准备器先验证全部878592字节原件SHA，再核对每行与原HEAD_ROWS的saved_H_row_sha256相同；不解码H数值、不计算head、不调用数学worker。云端再次逐行SHA核对，并在HEAD_PROTOCOL中绑定原full-H及BP4身份。原50身份和顺序保持，其他2238行不进入本次规划，不能据此给出全2288结论。

源码、helper、method、协议及全部12输入组成16件普通inline payload。压缩前后逐件SHA、ZIP全件字节回读，最终INLINE_COLAB_PROGRAM.py完整源码必须<=262144字节才可READY。走标准HeptaCompute Colab inline源路径，不访问旧private-input stage，也不读写旧任务ledger/lease。它是明确不同的新数学任务，不是同key重投的替代方式。

## 3. 先做精确几何预检

从实际F32原字解析四个49参数行，均含偏置。记BP4的Q部分为Q0、Belief为b0，R中心为(RQ,RB)。

固定Q消耗C_Q=||Q0−RQ||2^2，剩余rho_B^2=16−C_Q。若C_Q>16，固定Q已经使整个B49问题在原R4外，直接0 LP结束，限定为理想/参数范数域结论，actual-FP动作排除不作宣称。

对预注册i=2277、j=2117，d=h_i−h_j含最后一个零偏置坐标；delta=1163239188807095/144115188075855872。两个原区间要求p_i−p_j>delta。理想sigmoid及sigmoid(clip(z,−700,700))均1/4-Lipschitz，因此必要条件d·B>4delta。

在剩余B球中，d·B上界是d·RB+sqrt(rho_B^2||d||2^2)。程序不调用sqrt：若T=4delta−d·RB>=0且T^2>=rho_B^2||d||2^2，则严格必要条件不可能，直接0 LP结束。相等也排除，因为原目标要求严格胜出。d=0及rho=0的退化情况由同一不等式正确覆盖。其余情况只说明此必要条件未排除。

同时保存d·b0、R_needed=4delta−d·b0；R_needed>0且d!=0时给严格下界||Delta B||2^2>R_needed^2/||d||2^2及||Delta B||infinity>R_needed/||d||1。偏置消去；saved-z不替代精确点积。这里的平方/点积是计入的精确线性约束代数，不是新BLAS head或新H。

## 4. 一次固定精度的有理logit包含域

每个有限端点p在(0,1)，r=p/(1−p)=2^k m，1<=m<2。置t=(m−1)/(m+1)，按24项计算：
L=2 sum(n=0..23)t^(2n+1)/(2n+1)，
U=L+2t^49/(49(1−t^2))。
log2用相同24项、t=1/3的包含区间；负k乘区间时交换端点。全部运算为Fraction/整数，不调用log、exp或sigmoid。原F32权重、H/Q6的F64字和求解器向量F64字均通过纯整数IEEE字段解码为Fraction；不依赖浮点装载或次正规模式来证明后验。端点分子/分母bit_length至多128，|k|<=128；每个最终logit区间宽度必须<=2^-64，否则原执行拒绝，不提高N重跑。最多100端点请求，重复端点可复用一次同值包含式，log2只求一次。

点态p=0或1的有限实数单点不可达，程序保留“有限理想端点不可达”的原因。对普通下界0/上界1不产生额外有限logit约束。0<L<1时用logit包含区间上端作为充分下界；0<U<1时用下端作为充分上界。再对每个有限端点加固定logit内缩mu=2^-16：下界加mu，上界减mu。这个正余量对闭界也保守使用，故满足时完整保留原tie严格性，而内域失败不排除原问题。

所有候选还要求精确preclip logit位于[-700,700]，因此在本充分候选域内理想clip不会改变数值（端点也相同）。无需在本协议内求clip平台阈值。若内缩或量化reserve使区间空，则0 LP报告固定内域空；不把它当原B49全域无解。

## 5. 明确单次LP与量化reserve

只取一个事前固定编辑盒|Delta B_j|<=eta=1/2，不扫eta、mu、N。49个Delta B、49个u及一个t，共99变量。要求u_j>=|Delta B_j|、t>=u_j，u_j,t均在[0,eta]，目标min t。因此这是该连续充分内域中的最小L-infinity修改提案，不声称原开域或F32离散域最优。

RN32量化界：M_j=|b0_j|+eta，epsilon_j=2^max(floor(log2(M_j))−24,−150)。完整数值helper用整数/有理指数确定，覆盖次正规、零及幂边界。实际候选由精确有理值直接舍入到binary32 ties-to-even，不经F64双重舍入。每行reserve E_s=sum_j |h_sj| epsilon_j。规划中的pre-round logit下界为内缩下界+E_s，上界为内缩上界−E_s；存储后仍满足理想内域。

设d0=b0−RB，G=C_Q+||d0||2^2。对|Delta_j|<=eta且u_j>=|Delta_j|，有
||B−RB||2^2+C_Q <= G+2d0·Delta+eta sum u。
舍入后的范数额外增长至多
E_norm=sum_j [2(|d0_j|+eta)epsilon_j+epsilon_j^2]。
加入线性约束2d0·Delta+eta sum u <=16−G−E_norm。这样原全196 R4门已包括Q固定消耗、全部49偏置/权重以及量化余量。

约束共248条：100条状态上下界、98条绝对值、49条t epigraph、1条全196球内域；另有99变量边界。单次scipy.optimize.linprog(method=highs-ds)，presolve=true，time_limit=12秒，maxiter=10000，primal/dual feasibility tolerance均1e-9；threads=1是传给求解器的请求，警告全部保存，不把它当已证明的native线程数。环境线程变量置1，真正资源封套为下述单affinity和进程CPU限制。time_limit是求解器选项，不伪称独立12秒CPU硬隔离。

完整float64 LP literal矩阵先保存NPZ及SHA，LP_INTENT在调用前保存。只一次调用，无refit/warm-start/grid或第二solver。官方SciPy文档说明highs-ds是HiGHS dual simplex并列出time_limit/feasibility tolerance/status：
https://docs.scipy.org/doc/scipy/reference/optimize.linprog-highs-ds.html
运行版本记录实际NumPy/SciPy/Python，不能从今天文档版本推定云环境版本。

## 6. 一次F32候选与独立精确后验

只在LP返回有限99维向量时形成一个候选，原blob只改17384..17575及17588..17591字节（按0起始偏移），分别对应第四W2行及b2[3]。其余所有Checkpoint字节逐字相等，完整原safetensors格式、shape、偏置与四行重解析。

对实际存储后的F32候选精确验证：
1. 全196到原R距离平方<=16；
2. 同50的精确线性logit满足内缩后的有理界和[-700,700]；
3. 非B原字不变，Q147原字不变；
4. 另报原LP向量的盒/248条精确规划约束与实际舍入误差是否满足reserve。

原LP浮点矩阵舍入和求解器容差不作证书。理想资格仅来自F32存储后的独立Fraction后验。若status1仍返回候选而后验全通过，可报告理想可行；没有精确最优性证书就始终minimum_Linf_optimality_exactly_verified=false。若规划浮点向量有微小内域违反，但最终候选的完整原目标充分证据/范数均通过，也分开报告，不能混成LP内域/最优性全证。

status2、无有限向量、固定内域空、后验拒绝均保留原失败；除了前述精确几何排除，不宣称原B49或实际浮点域不可行。没有自动尝试另一个半径、余量、精度、算法或候选。

## 7. 后续实际50门与质量边界

阶段一actual-head预算0。候选真实SHA和全部后验回执出现后，才为它准备独立实际50 readback：复用同H50、同状态和mask/label，以原Actor公式对F32权重提升F64后按行计算out=W2@H+b2及原clip/exp/sigmoid/双terminal。新平台Q0..3若与旧保存字不同需全部保存，不能偷偷替换理想规划输入或称平台等价。实际50的逐行动作及原字、profile前后、每次head/sigmoid计数另gate；失败自动不准部署，保留原Checkpoint，回滚表现为不采纳候选而不是继续重算。

即使全部50实际通过，也只有已曝光same50合格候选；完整2288、固定reference/parent收益、NDU、OOS和与训练对比仍未完成。其余2238原head若要补，另冻结唯一未测行集合，不能重算这50来夸大样本量。当前不执行该后续步骤。

## 8. 资源和一次性边界

优先普通Colab inline源码<=262144B；不自动fallback、不安装依赖或改配额。缺SciPy、SDK失败、lease不确定、未知终态均保留并追原key，不能另起同科学任务。科学child一个，载入科学helper/NumPy/SciPy前由父封套施加CPU soft45/hard46、wall60、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单可用CPU affinity、nice15。child内部边界检查40CPU/55wall，不是额外硬上限；supervisor成本单独记录，不伪称cgroup aggregate预算。程序禁止网络及额外child，未安装包。

每件输出4MiB、总8MiB，create-only目录。全部输入/源码/协议前后SHA检查。包准备只做文件复制/压缩/哈希/AST语法检查，数值工作0；本METHOD及READY不授权执行。root全文审阅并使用正常plan/execute/collect后才可运行唯一科学key。actual_FP_Belief_domain_exclusion_admitted、actual_FP_head_or_action_quality_verified、full2288_or_NDU_verified、OOS_evaluation、deployment_eligible始终false，等待后续独立资格。

## 9. 执行前源码修订记录

v1准备已完整Library保全且从未plan/execute。v2只把F32/F64原字反序列化改成整数IEEE字段解析，另显式要求LP向量的宿主为little-endian。避免在Colab上隐含假定浮点装载保留次正规字。数学问题、12输入、全50、R4、eta/mu/N、99变量/248行和一次LP/零actual-head预算不变。v1 protocol SHA5038e9047a7541364041e7468b41a0009990e32b170b60f3b41edca47e36afb4保持未执行，不能将v1和v2当作两次科学机会。
