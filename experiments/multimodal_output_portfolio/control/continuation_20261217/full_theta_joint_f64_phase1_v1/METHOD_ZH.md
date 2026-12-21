# F64 共同参数 Phase I：有限新方案与数学边界

静态设计 v1。作者没有执行模型、VJP、范数、矩阵、LP、候选、codec、接收器或 H。本稿固定新方法的设计；完整源码、INPUT、PROCESS 与 ROOT 唯一执行另行封存，不预填本轮结果。

## 1. 原科学问题和实际前置

theta0=677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
唯一提案锚点 half=d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。
half 仍是79/96、thetaF=null。原32个kappa分别用于 continuous_q、fine64_q、legacy_hamilton16，共96坐标；不加baseline nonregression、不改kappa、不用eval选择。

共享16块827123参数，box4。四保护块adapter_w、adapter_b、head0_w、head0_b共291920词保持theta0原字，包括负零；其余535203词可改变。每个最终F32 checkpoint直接精确核相对theta0的L2<=1/8，不能把半步重设为半径原点。

PARAMETERS Git d1a66f5eaaf2d6b4774db9638099d5e0064dff82 的 endpoints[1] 给half原距离平方：
10046697302001500299162229111168579 / 1361129467683753853853498429727072845824。
从原有理数计算 n=ceil(1024*sqrt(distance_squared))、rho=(127-n)/1024；不从打印小数或布尔值计算。n>=127则没有正名义留量，保存明确失败。
原独立RESULT15ffd5caac3e08cc78a5fca72d86539a72bae335，RATIONAL03e118c64fdb68a0e392672ca1f313d9f0a10325，STRUCTURE16de0db489b91501bc90c01703c38a9b660d1355。17不足为continuous/fine七个audio context与context2 video，加legacy context3 video；它们不授权删除其余79行。

新F32-primal/F64-adjoint链：
primal32_adjoint64.py 6072b1074c5e68543b494dda9a62709d829f7ca4；
joint_ndu_bundle.py 629c309072f0d4a79d86c4131af92b53462667b6。
实际producer RESULT a24deef657af4a6a03943042fd3a7286a2b099b5 / manifest8be8bd86c4dab318c25c9b474fb03376e4c105e0；ROOT随后已独立完整接收：
RESULT a876c1aba8fb3a95ab080331bcc183f6196f40c9，59366B；
manifest b91f7a00db60618fbf0c74071e9980477f4fdb54；
nativeexit8ffb04c8d0c24331a8c93e9775b8ca9163b98b2f。
该接收核了16个原F32容器、216/960/24、480RNE与72contrast；不是完整16块实数Jacobian证明。原F32反向13失败和receiver v2命名遮蔽失败仍保留。

## 2. 与旧未知round2不同

旧round2是native F32 quality VJP、legacy固定权重。新图的legacy代理为qH(anchor)+qC(theta)-qC(anchor)，完整传播canonical共享state/policy与feedback；native反向是16块F64连续lift VJP。原F32 forward全部词仍完整比对，不使用独立JVP替代native反向，也不称硬codec/Q32/Hamilton/RNE的导数。8个root及跨context child alias必须按原独立接收核对。

静态复用发现旧round2漏项：INPUT1f7cafa仍绑定LP child c985d90e；该child第231行固定原round1根，第279行固定0f54…anchor，而round2 driver459e7cb/norm67eab产生d082…模型。它们准入不相容，但不能据此推断UNKNOWN实际轨迹。新包单独更改root/schema/anchor、保留完整差分；旧源码和UNKNOWN/退役/fence不改、不重发。

拟新根 /home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-joint-f64-v1。ROOT冻结CPU放置并独占stage、H、science与refs。

## 3. 固定梯度菜单

8个train context各1张quality图，每图6 scalar（mode1,2,3各continuous再legacy_proxy），每图6次完整native F64 VJP，共48；不建objective图，无额外refs forward。每行827123词/6616984B，完整48行317615232B，含结构性None物化的全部零块。返回tensor逐块核CPU/F64/shape/finite；真实块与structurally_unused_zero分开记录。

8图608head/72policy/64advance/8initial；808 captured linear和32 initial adapter linear；48 canonical非文字feedback forward与288 backward。原完整梯度先保存再应用保护mask，所有2304 G^T B重新收缩。fine64提案行使用continuous梯度是明确代理约定，其真实整数law仍端点验收。

同一已计费quality forward捕获detach references，所有头/状态/policy完整F32词对照原quality/FORWARD.bin。当前固定half的7 child classes、8不同root是准入条件，不把这个固定构图接口冒称适用于任意未来thetaF。

## 4. 有限F64基底和精确范数

旧F32范数核的已证指数桶不能套到native F64。新定义：g为保护mask后的保存F64行，h_i=min(1,4-|theta_bar_i|)。非零g取e=ceil(log2(max|g|))，由frexp及等号分支求整数，范围[-1074,1024]，不浮点构造可能溢出的2^1024；全零g单列e=0。
u=RNE64(ldexp(g,-e))，v=RNE64(h*u)。
使用CPU F64及int64指数tensor；校finite、|u|<=1、|v|<=h。分别记录归一化/乘h中的非零到零，h=0有意清零另列。下溢不能藏成精确梯度：基底被定义为实际表示词，原g完整保留。

PyTorch2.14官方ldexp文档及normal Git取得的BinaryOps.cpp blob381bc35f093d8ea3dd50ab20c72eedc3d1056a59（1572–1608）、BinaryOpsKernel.cpp（1433–1443/1501）表明整数exponent CPU路径用std::ldexp。它是公开源码依据，不冒充已装二进制逐函数证明；实际固定小fixture检验必要边界，原F32 forward另有逐字门。

对实际|v|<=1的F64词排除±0。Ebits=0时M=mantissa,bucket=0；其余M=2^52+mantissa,bucket=Ebits-1。于是
|v|=M*2^(bucket-1074)，0<=bucket<=1022。
M=a+2^18*b+2^36*c，a,b<2^18,c<2^17。五系数
a²、2ab、b²+2ac、2bc、c²
均<2^37。每桶至多P<2^20项，任意部分和<2^57；CPU int64一次(5,N) scatter_add到(5,1023)桶无溢出/舍入，次序不影响整数结果。完整5115桶含零保存。
Q=sum_{r,b} bins[r,b]*2^(2b+18r)，则sum v_i²=Q/2^2148，Q<2^2168；不以浮点平方和代替。

固定扫描k=0..20共21项，取最小使 Q/2^2148<=rho²*2^(2k) 的k。存在性来自||v||<=sqrt(P)<2^10且rho>=2^-10。全零v保留且最小k=0。
名义Btilde=2^-k*v精确范数<=rho；实际B=RNE64(ldexp(v,-k))。向下二次幂缩放只可能在subnormal区间舍入，每词误差<=2^-1075；非零到零数量如实保存。RNE单调且h可表示，故|B_i|<=h_i。Q精确对应v，不能谎称已经重算实际B的精确范数；Btilde界加显式误差才界定B。

固定8个fixture共13词：±0；min-subnormal；max-finite；max-finite+min-subnormal跨度；h=0的±1；min-subnormal+1；min-normal+1；g=127/1024的rho等号。其规范化/乘h/缩放原词用独立Python float/ldexp对照，平方和用逐词Fraction，最小k预写为0,4,4,4,0,4,4,3（fixture rho=127/1024）。不能根据真实梯度改菜单。48真实norm+8fixture=56次、286440桶、每次一次scatter。fixture不是神经候选。

## 5. 原单位矩阵、LP与方向

2304项全部新算：固定48文件，202个4096词块（末块3827），每块按同一e/k重建u/v/B、完整48x48 F64乘积、固定块序累加。完整SHA覆盖native finite读取、matrix stream、方向构造和publication postimage共四轮。Gram仍是浮点收缩，exact LP证书只针对保存represented A，不是实数神经导数证书。

保留single HiGHS-ds：195x97、96 signed d=kappa-Q(anchor)、48正/48负L1和tau；gamma=ceil_pow2(tbar0)、正dyadic行缩放；4s/10000iter/单线程、primal/dual1e-10、small_matrix_value1e-12。记录全部18915提交项的small-entry位置。exact d与least-upper F64 dbar分别认证，cleanup后48实际F64系数exact L1<=1。原单位96行primal与弱dual不由status0替代。

新child只调整新root/schema/anchor和compact basis provenance，solver/cleanup/原单位证书主体保留。完整5115桶/列存FRESH_BASIS；child MODEL只含e/k/gradientSHA/完整basis pin及紧凑记录，不能把原2MiB child输入帽套到约5MiB桶报告。child不重算VJP/范数。

无合格有限系数则保存完整LP并无候选退出，不能造零系数充数。存在系数则无论两proxy flags真假都完整评估3端点。D按48次separate F64 multiply/add构造，原顺序；不事后清mask并沿旧Gram。

令dtilde=sum c_j Btilde_j。exact L1<=1给||dtilde||<=rho。基底缩放、48项乘加、lambda乘法及锚点加法的每词累计误差可保守包在2^-40内：|B|<=rho<1、有限96次binary64舍入及subnormal绝对误差均远小于该界。最终box投影不增加到盒内theta_bar的距离；F32 RNE每词<=2^-23。因此
||theta_candidate-theta0||
<=n/1024+rho+sqrt(P)*(2^-40+2^-23)
<127/1024+2^10*(2^-40+2^-23)<1/8。
此式解释预留1/1024的用途；仍逐字精确验三个最终F32距离。保护块从原字copy，不add-zero。

## 6. 原科学门与独立冷加载

lambda固定1、1/2、1/4；三个checkpoint全部先冻结。同一真实model/codec/tree重新建立24树、1824 head/emit/decode/feedback/quality、三份完整三law assessment和288质量位置。每个theta的8context共用一个新public字典，不跨不同theta复用。root classes和全cohort child members即使domain不可用也保存。

原规则不变：H=max(kappa-Q)_+，S=sum(kappa-Q)_+。actual_valid要求完整/domain/text原字/全部5动作/保护块/原theta0精确范数。filter为H<=Hbar且[H<=15Hbar/16或S<=Sbar-Hbar/16]，候选按(H,S,actual norm squared,lambda固定序)排序。cell/partition改变单列，不把真实全部门通过者错误弃掉，也不声称固定cell导数在跨界仍成立。NDU值只报告，不用H/S替代全局NDU目标训练。

生产者只给selected_restoration_label及selected_common_feasible_label_pending_cold；thetaF_label保持null。即使96门全过，必须独立新进程冷加载与ROOT接收后才可称thetaF。冷合同固定所有三个checkpoint×8context，不按得分省例；从磁盘完整读取F32/layout，重建codec字节/public classes/三law quality/profile，逐字核24保存TREE/CALLS/media档案及有理assessment，重验原点距离和四保护块。它没有VJP/LP/新方向/新候选/额外选择轮。完整cold正常且原固定选中的checkpoint全部96门满足才给thetaF，否则保留partial或明确mismatch。

## 7. 预算设计和未闭合边界

拟生产者保留180CPU/240wall工作、189CPU/250wall出版、单CPU、1GiB实际cgroup/swap0，CPU放置ROOT冻结。48F64梯度保存317615232B、四轮读1270460928B；8个完整quality forward另29182848B。原256MiB总输出帽已不足，新帽明确512MiB/单件8MiB，不声称字节预算未变。完整norm整数桶报告约5MiB，child只拿紧凑映射。LP子进程12CPU/20wall工作、15CPU/25wall出版仍计入同一cgroup父总额，非额外CPU信用。新增IO/桶处理没有未测性能保证；超限保留失败前缀，不续跑/删菜单。

独立cold另固定90CPU/140wall工作、99CPU/150wall出版、1GiB/单CPU/单件8MiB/总128MiB，完整24树。预算依据已有24树端点完整作业及原运行时，而不是把旧纯数据接收器29CPU当作冷模型耗时；最终契约还须给完整源/输入/产物字节闭包，估计不是保证。

本稿先冻结方法和数据清单；后续完整执行源/计数/INPUT/PROCESS/冷合同由ROOT审后唯一运行。尚无本轮梯度、系数、候选评分或胜者。旧round2未知/退役请求不重发。F64固定功能通过不证明所有方向实数误差，不证明硬codec可微，不证明非线性可行或NDU最优；LP正下界只限制本轮48列代理族。eval、基础encoder训练、目标臂、HIA、Rust/MP1均不在本轮。

## 原始读集

原round2 driver459e7cb992219129009fbee402cead4e3b9c4e3d、norm67eab8fd5699d8f0c9a0257aefe923c0254cbff0、proxyb47509d1885cca302cf98d85d562e21cbb12c566、childc985d90eb3f5137b5f92c97f3f7524ba0fee5391已正常Git取得且本轮全文静态读取，未import/AST/compile/运行。INPUT1f7cafa和PROCESS1b0b256目前仅必要字段/段读取，最终复用合同另全文核。
F64 authorDELd6ed97759db139105eb40ca96b2e255d02ca3218，peer a22316347732da5bec8df8cf109ca94e3fa854b0。
官方ldexp文档：https://docs.pytorch.org/docs/2.14/generated/torch.ldexp.html 。
旧文稿和所有实际负结果完整保留。
