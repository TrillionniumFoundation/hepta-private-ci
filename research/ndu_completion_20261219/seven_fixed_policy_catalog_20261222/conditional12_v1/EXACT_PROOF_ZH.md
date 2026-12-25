# 二分可观察状态、十二变量精确候选与证书（源码阶段）

## 1. 本片完成的对象

本片实现一个固定12维系数矩阵的候选与验收：两格、每格七个完整政策，消去两格各自的baseline权重后，保留12变量。候选是有界浮点active-set；验收完全使用BigInt。新核不执行模型、AD、exp、log、NPZ解析或策略部署。源码与28个固定资格例尚未运行；旧6维资格不作为本片通过依据。

实际科学接口必须由随后独立绑定的visibility字节提取器及七列packet构造器提供。当前API即使scope为fixed_visibility_saved_F64，仍明确data_binding_verified=false、physical_dispatcher=null。没有真实七列表值、真实分区计数或成功H占位值。

## 2. 固定信息与有限LP

令P为固定1078行，C为其中已固定的512行，七政策a=0,…,6，0为baseline。公开特征唯一为s(x)=x[64]∈{0,1}，零基索引；它在完整政策选择前已可见，不用target、label或ID决定格子。ID仅用于验证来源与P/C同一行。

每格r的权重w[r,a]≥0、Σa w[r,a]=1。令y[r,a]=w[r,a]（a≥1），w[r,0]=1−Σa≥1 y[r,a]。两格各有独立simplex；不是一个12项总和≤1的simplex。

所有保存F64数先精确转为2^(−1074)整数单位。设f=(M,−Q,pixel,saved_normalized_MAC)，Δf[x,a]=f[x,a]−f[x,0]。目标整数块为
C[r,a]=Σx∈P 1[s(x)=r] M[x,a]。
目标是Σr,a C[r,a]w[r,a]/(1078·2^1074)。

ε=1/512的同一污染权重顶点为μ_k=(511/512)Uniform(C)+(1/512)δ_k。因此每个指标j、每个k对应一行
A[j·512+k,(r,a)] = 511Σx∈C 1[s(x)=r]Δf_j[x,a]+512·1[s(x_k)=r]Δf_j[x_k,a]。
原2048行均要求Ay≤0。另有12条−y≤0与两条各格Σy≤1，总2062行。

raw MAC按同样公式单独得到512行。它始终额外检查，不代替保存normalized_MAC硬行。有限LP的最优性结论指原2062行；raw失败会使额外接受谓词为false，即使原矩阵最优证书成立。

每个顶点、每格、每政策还保存
T[k,r,a]=511Σx∈C 1[s(x)=r]M[x,a]+512·1[s(x_k)=r]M[x_k,a]。
核逐项强制A[k,(r,a)]=T[k,r,a]−T[k,r,0]，并检查每个非空格的全部七个moment正、空格全部零。所有512个moment ratio在primal可行时逐个比较；不以抽样最大值代替。

该LP对应有限格子上全部确定映射{0,1}→{0,…,6}的凸包。产品混合给w的联合实现，所以它是新增合法条件完整策略类；没有把原七列常数coin目录悄悄扩大后仍声称原目录最优。真实门控随机数、非MAC开销及物理law另需准入，本片只证明保存F64系数的线性期望表示。

## 3. 仅有界提议，不假设数值搜索正确

候选起始basis为12条非负边界，y=0。各行及其rhs按同一个2的幂缩放；转换仅取BigInt最高52位，目标统一缩放。容差固定为1e−11，Gaussian pivot阈值1e−12。

每轮解B y=b_B与Bᵀλ=−d，扫描全部行的浮点可行性；选择最小原行号的负multiplier离开，解B·direction=−e_leave，再扫描全部非basis行给ratio blocker。并列用最小原行号，访问过同一无序basis就停止。最多256轮/256pivot/768次12维Gaussian solve。

这些选择仅保证可复现和有界，不证明数值正确、终止到最优、Bland定理适用或存在任何“全局求解保证”。numerical_singularity、cycle_detected、floating_infeasible、iteration_limit、no_numerical_blocker都只是诊断。最终basis只有一次整数重建机会；不枚举备用basis，不把浮点无blocker称为精确无界。

候选失败保存当前trace、attempted计数、validation工作及首错。浮点0轮可给baseline且dual失败，这只能形成feasible_only；不能推“没有改进”。所有精确验收仍独立读完整输入。

## 4. 精确恢复与primal/dual

取候选的12个不同合法行，B为12×12、rhs=b_B。用Bareiss计算D=det B，再分别对B的12列作Cramer替换得到N。令d[r,a]=C[r,a]−C[r,0]；对Bᵀ的12列以−d替换得到M。共25个12×12行列式，不使用13×13增广行列式。D=0拒绝；D<0时同时取负D、N、M。

候选y=N/D，原不等式multipliers在basis为M/D、其它行为0。验收逐项检查：

- D>0、全部数的类型和位帽；
- 两格七个权重非负；
- 全部2062个Ay−bD≤0，另检查全部512个raw行；
- 全部12个basis残差等于0；
- 全部M≥0和每坐标dD+BᵀM=0；
- 完整目标与dual lower之间gap等于0。

弱对偶直接由dD=−BᵀM及M≥0给出，任何可行z满足
Cbase+d·z ≥ Cbase−(M/D)·b_B。
因此可行候选及gap0证明这个固定矩阵的全局最优；不需要相信浮点搜索。

核还独立恢复原14列的块dual。令t_r为第r个simplex行的basis multiplier（缺省0），z_r=C[r,0]D−t_r。对每个格及每个原政策，检查
C[r,a]D−z_r+Σhard_i M_i A[i,(r,a)]≥0，
baseline项为t_r。并要求z_0+z_1等于同一lower numerator。这给原完整块simplex的证书，不只报告消元变量的stationarity。

整数目标和行采用不同缩放。报告M/D是整数LP的multiplier；对归一化硬行，λ=M/D·512²/1078；对边界行，λ=M/D/(1078·2^1074)。该缩放解释不改变符号或gap。

只有有效dual lower≥baseline才允许no_uniform_improvement。数值停滞、奇异basis、负dual、操作超帽或unknown没有这一含义。raw失败不会被原矩阵optimality字样抹掉。

## 5. 完整ratio与CE界

对每个k，混合numerator为Σr,a T[k,r,a]w_num[r,a]，分母为DΣr T[k,r,0]>0。核以整数交叉乘比较全部512个ratio，保留最大值及其索引。因第一组硬行与T逐项绑定，严格max(A_moment N)<0当且仅当最大ratio<1。

η=5时CE改进是−log(r)/5。核不计算log；对任意r>0，1−r≤−log r≤(1−r)/r，所以输出[(1−r)/5,(1−r)/(5r)]。这是保存moment ratio的有理包围，不是机器q+、总体误差界或新域泛化结论。

## 6. 独立十二维位长证明

所有原及Cramer替换矩阵项严格满足|a|<2^2120。b仅0/1；C非负且各项受同帽，所以两项之差d也在此帽内。对k≤12的任意minor，展开行列式给
|det| < k!·2^(2120k) ≤ 12!·2^25440 < 2^25469。
因而D及24个Cramer numerator的certificate_bits为25469。

Bareiss每轮只在尚未处理的行中交换，保留已确定pivot minor；行交换符号另记。Sylvester行列式恒等式给
next=(pivot·entry−column·row)/previous，
分子被previous整除，商仍为对应minor。源码每次仍实际检查exact division。当前列以下全0时该square determinant为0；非零主det才进入恢复。所有替换矩阵也独立走此算法，不假定它们非奇异。

除前两乘积之差的绝对值<2^(2·25469+1)=2^50939。逐mul先预约两个operand位长之和，sub的neg与add分别计费；add先预约max位长+1。这里65536足够，旧32768不足。资格Q12用diag(2^2119)明确生成超过32768位的中间乘积；Q13只将总位帽降为32768，必须在乘法预约拒绝。

对任意已准入certificate（包括最后primal失败者），每个N绝对值<2^25469，baseline权重D−Σ6N绝对值<7·2^25469<2^25472。故：

- 12项A·N再减bD位长上界27594；
- 14项完整moment/目标点积位长上界27596；
- 两个ratio交叉乘保守位长上界55192（实际primal域更小）；
- gap、块dual及CE有理分子分母均位长上界27600；
- D·1078·2^1074、D·512²·2^1074位长上界分别26555、26562。
以上均低于65536，且代码每个实际primitive仍检查；不存在先越界运算后才检查的乘法/加法通道。除法及gcd余数不增加位长。不同归一化分母不会被合成一个未经界定的13阶矩阵。

保存F64本身的整数单位绝对值<2^2098；两项差<2^2099，512项求和、511与512倍和再相加给远小于2120位的系数界。1078项正moment目标也满足2120位。最终实际构造器仍须逐系数检查，不能只依理论常量免检。

## 7. 有限工作账与失败保留

一次recover+verify在K=512时，完整问题校验两遍，各40132个系数单元，共80264≤100000。候选另用独立validation工作对象校验一遍，不能把第三遍挤入这两遍账内。所有工作对象共享更早的同一20秒绝对截止；不能靠新建对象续时。

每个12阶Bareiss有Σj=1..11 j²=506个更新，每次两个mul、sub的neg+add、整除的mod+divide，共6个整数primitive。包括行交换符号和最后乘号，每det≤3048，25det≤76200。全部残差、ratio、块dual及其它非gcd整数primitive保守少于200000。

12次以下的有理约分，分子/分母位长≤27600。Euclid每两次余数至少折半，因此每次≤55202个余数步，总≤662424；gcd_steps帽750000。每个余数步同时算一个integer_op。总integer_ops帽1000000，integer_checks帽1500000。这些是代码显式BigIntprimitive账；JS类型、数组索引、固定小循环计数和条件比较不是声称被逐CPU指令计量，而由完整有限维度和统一时间门约束。

matrix_cells是累计矩阵写槽/复制预约：25det最多18450，B/BT共288，24次列替换3456，总22194≤26000。全部约束、raw、ratio行累计2062+512+512=3086≤4096。checkpoints帽10000；每det各轮及每1024整数ops做截止检查。

浮点proposal另限64,000,000 float_ops、1,100,000行评估、327680矩阵槽预约、256轮、256pivot、768次linear_solve。每Gaussian solve≤2214个已登记浮点primitive；每轮全部feasibility与blocker扫描及三solve保守少于171000，256轮加全部转换少于44,000,000。完整行评估≤256·(2062+2050)=1,052,672。表26818槽、每轮512个外围槽预约及每solve156个augmented槽，总277698以内。float每4096ops及每轮检查同一绝对截止。这里Gaussian内部的12×13数字工作区只用于浮点解方程，不是精确13阶行列式；精确位证明仅依12×12整数矩阵。

输入必须是本包固定fixture或后来受限、已固定身份的plain data构造器输出，无getter/Proxy/可执行回调。接口不承诺任意宿主对象或调用前已建立的超大BigInt可以在此预算内被检查。真实packet的尺寸/读取/解码费用由后续准入单列，不被本数学核预算掩盖。

独立的bit/ops/rows/steps/checkpoint预约在触发时保留attempted计数及first_error；乘法预约失败不算已实际完成该乘法。constructor首次checkpoint抛错时异常携带该工作对象，资格外层仍保存它。首个非预定错误停止后续固定例并标not_run。真实调用任何失败或非最优返回都不是证书成功。

## 8. 二十个精确固定例的手算预期

这些是数学核资格例，不是假装来自真实1078行或真实visibility样本。K可缩小以便独立手算；Q16仍完整覆盖512顶点、2062约束。

| 名称 | 手算或指定预期 |
|---|---|
| Q01 | 两格分别pure alt1；目标9，ratio9/10，gap0 |
| Q02 | 各格alt1=alt2=1/2；目标17/2，ratio17/20，gap0 |
| Q03 | 一条pixel约束Σ12y≤0与非负性迫使baseline；目标10，dual证明无改进 |
| Q04 | 把一个N加D，使第一格simplex越界；primal false |
| Q05 | 把一个M加D；stationarity false |
| Q06 | baseline的nonnegative basis给负dual；可行但不能证明无改进 |
| Q07 | 固定奇异basis拒绝 |
| Q08 | 重复basis索引拒绝 |
| Q09 | 11列的坏row拒绝 |
| Q10 | D=0拒绝 |
| Q11 | 2^2120系数为2121位，拒绝 |
| Q12 | diag(2^2119)行列式=2^25428，位长25429；大中间值允许 |
| Q13 | 同一矩阵、总帽32768，multiply_reservation拒绝 |
| Q14 | 原四组矩阵仍最优，但raw行值1/4>0，额外接受false |
| Q15 | P目标9/2低于baseline5，但C ratio=1；不混淆两个分布 |
| Q16 | 第1535行即第512个pixel顶点单独违约；完整2062/512行被检查，primal false |
| Q17 | 只改moment表一项，A未同步，moment_row_binding拒绝 |
| Q18 | integer_ops=0，第一次操作预约即拒绝并记attempt |
| Q19 | 2^25469的D超过certificate位帽，拒绝 |
| Q20 | 第二观测格为空；其七moment均0、baseline权重仍合法，目标9/2、ratio9/10 |

Q01–06、Q12、Q14–16、Q20共11个正常返回；其余9个指定拒绝。fixture setup另做预先cells/operations上界预约，不冒充精确primitive已执行计数。

## 9. 八个候选固定例与统一执行合同

P01同Q01：按固定规则两pivot、三轮trace，整数目标9。P02同Q03：有限候选得到baseline的精确dual。P03用完整512个顶点，在最后pixel行约束y0≤0；该行必须出现在entering_row，整数结果为第一格baseline、第二格alt1，目标19/1078、ratio19/20。

P04把pivot帽降0，保留第一次attempt/当前trace且精确阶段未开始。P05把float_ops帽降0，输入校验完成、首个两项转换预约被拒且精确阶段未开始。P06用越位系数，任何浮点运算前拒绝。P07把iterations降0：整数baseline可行，但dual负，必须feasible_only，不能宣称全局最优或没有改进。P08同Q02：每格半半、目标17/2、ratio17/20。

八例5正常返回、3指定拒绝，与二十例合计28。五个JS按SOURCE_MANIFEST顺序拼接，唯一资格入口runConditional12AllQualification()，返回result和完整JSON text。先跑20例，若有非预期错误，候选八例整体not_run。无require/import、模型或额外数据依赖。

统一源内工作20秒、最终JSON≤2MiB；拟外层一次H为30秒/256MiB/CPU100，外层仍须由Root绑定真实JS运行器身份、保留stdout/stderr与RESULT及失败。此包不伪填未观察的Node路径/版本，也不新建Owner。五源总量小于64KiB；已固定输入和固定运行器以外的任何实际读取不在本资格中授权。

## 10. 明确后续准入缺口

真实使用还需完整消费：重评分当前epoch/producer/result/MF，七列42个原NPZ与提取packet，真实P/C ID原字节，以及本包FEATURE_EXTRACTION_PLAN指定的两NPZ及feature projection。必须绑定整个packet与矩阵构造来源，不能让scope字符串代替这些原件。

后继构造器输出同一固定problem后，候选与精确核可直接调用。成功只证明冻结binary64有限表、单次root可观察bit gate的条件完整策略类最优。物理混合执行、encoder质量、连续参数全局最优、一般递归NDU、端到端训练、q+、总体保证均不在该结论内。

原6维源码保持，首片work/qualification两个immutable旧blob亦保留。本最终版仅增异常工作对象保留与共享较早截止；差分另列。新增12维候选不放宽旧6维的接受域或预算。
