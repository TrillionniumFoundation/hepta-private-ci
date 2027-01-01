# TV24 到递归 bounded-score 稳健下界：查重、证明接线与最小增量 V1

状态：SOURCE_ONLY。先完成只读查重和手工证明，再按§6写成同包最小源码；没有执行Python、AST、fixture、参考、数值、模型、provider或Git ref操作。
作者：/root/general_ndu_solver；本文是作者的实现依据，不把作者自查称为独立审阅或实际测试通过。

## 1. 结论与已有实现

**TV24 的完整 TV 球 CDF 核足以提供每行精确的最坏分布；配合当前有向区间标量备份，可递推可靠的稳健根下界。本包补上旧源码缺少的 bounded-score robust lower 公共入口。**
矩形乘积集合使精确数学递推等于全图最坏值；对有共同参数约束的真实集合，只要它被乘积覆盖，同一递推仍是保守下界，但其逐行极端律组不一定是真实可行的完整 P0。统计样本相关性与参数集合矩形性是两回事。

| 已有原件 | 已有能力与应复用内容 |
|---|---|
| TV24 exact_law.py，97f1e433d607ab66fda066e86c6a6fedc57e8e29 | 完整轴、稳定排序、精确两种 CDF、原位置还原、104/105 位质量、部分 work、末 checkpoint。只返回律，scalar_F_value / inverse_h_value / global_dag_extrema 都是 None。 |
| 独立 CDF 推导，6d8d37e9acc568a98b04e0320351e0d46b1013b6 §2–4 | 已证明 FOSD、共同盒单调性、矩形 DAG 归纳及共同参数反例。不要另写同一极端律算法。 |
| TV 主稿 V2，dbaab5de244a51539430be166cd2139d97978fa6 §2–6 | 已有区间端点排序、共享 DAG、矩形放松、固定 heads 的稳健凹性。 |
| TV104 接口方法，2e531d482cc2ae5559756216115fc5a63efd3956 §3–5 | 已有精确宽行到 P256、两个 worst 端点包围 inf、完整可行 P0 与近似内层 gap。 |
| 当前 signed DAG，062ad502c3ec5eb5c6641abef35cc43286a74816 | 完整固定 P0 的 signed value/gradient；robust_lower_bound=None。原 backup 0f9f84c867d6367087b791f83d4d2818992135a5 不挑律。 |
| Restart 新 fixed-P0 接口，contract edad478ad3f78436a272b638d78c41dd06847f6a；evaluation d371d2b78eababfda031c2e28a5b420cb3e501ca | TVChance 使用真正 CommonDenominatorLaw，完整 enclose 后再执行原 leaf/backup；仍只求一个 P0，不给 robust lower。ROOT已独立接受31包：db2b2ff6db37617869c228a81354ba80e80707f1；本包复用其19 runtime，未执行其ordinary。 |

TV24 的实际通过由 ROOT/Runtime 既有验收报告提供；本次不重读科学输出、不重算那 24 案，也不把其单行资格升级为新 DAG 集成实际通过。
旧 Completion-TV 并非只停在理论：保存的 CORE_FREEZE 711b37f10b7ae50bbc62b3c2712b8042a84aba21 列出 probability_sets / probability_extrema / robust_contract / robust_solver，ROOT delta 审阅 3227ea4b17c160ec5b8c7da20424e5bdbe9f52f4 确认专用集合、完整 lower-policy 和乐观 upper 实现。此次只重新读取这两份身份/审阅原件，未取回那五个旧 runtime 全文，不冒称重新独审旧包或将其旧 profile 改为 M9 DAG。

## 2. 固定当前模型，避免目标或时钟偷换

沿当前 kernel：Delta=1，M=9，rho=5764607523034235/2^58，lambda=5764607523034235/2^60，beta=3602879701896397/2^55；这些是原 binary64 字的精确有理值。
Phi_p(y)=sum p_i y_i-beta(sqrt(1+Var_p(y))-1)，h(u)=(1+rho)u+lambda logcosh(u)，B_p,c=h^(-1)(Phi_p-c)。
beta*M<1、rho>lambda>=0；完整 fixed-fee face 每节点 c∈[0,1/32]，叶费用0，且 1/32<9(rho-lambda)。因此真实子值/父值均在[-9,0]。原 inverse 对整个实际区间的 image 门仍执行，不绕过它。
固定同一个图、paid_mask、w、gamma/eta、模型/报告/context、objective/fee/epoch、可见信息及每个节点的时间含义；各 TV 集对整个待优化 face 不随 w 改变。值与 fee 版本未知时不能填0。
图共享的节点必须表示同一个 continuation 问题。物理上不同时钟/剩余预算的两历史，不能仅因状态摘要相同而合成一个节点。本首版仍只消费声明的有限 DAG，不验证实际 encoder/HCSN 状态充分性。
在此固定目标下，叶是已审凹二次 bounded score；非负概率行与单调、凹的备份保持每个固定 P 的根值关于 w 凹。保留 closed simplex、零概率、已付费零权重，无 log/floor 增量。

## 3. 单行极端律与有向区间的证明义务

令排序为 (y_i,原位置i) 升序，中心前缀为 F_k；F_0=0、F_L=1。最坏 CDF 为 W_0=0、W_k=min(1,F_k+r)；最好 CDF 非末项 B_k=max(0,F_k-r)，并强制 B_0=0、B_L=1。
这正是已运行 TV24 的公式，包括 L=1、r=0/1、值并列和中心零质量项。输入/输出始终按原轴绑定，不能删零标签或用节点编号替代原位置 tie。

任意球内 p 的前缀位于 B_k 与 W_k 之间，且 W/B 自身属于球；所以最坏随机值可与任意 p 的随机值有序耦合。对于有序 X≤Y、D=Y-X≥0，沿 Z_t=X+tD 有
d Phi(Z_t)/dt = E[D(1-beta(Z_t-E Z_t)/sqrt(1+Var Z_t))]≥0。
理由为 Z_t-E Z_t≤M、sqrt≥1、beta*M≤1。再用 h 严格递增，得到同一确定费用下的行极值。不是利用 Phi 对概率凸就把通用凸最小化误说成顶点枚举。

设孩子真实值 y_i 在闭盒内，可靠区间也先交该盒，得到 l_i≤y_i≤u_i。分别按 l 与 u 排序：
min_p B_p,c(l) ≤ min_p B_p,c(y) ≤ min_p B_p,c(u)。
两端都用 worst 律 q^-(l)、q^-(u)，即包围稳健 inf。若要包围所有模型的最大值，上端才改为 q^+(u)。两种“upper”不可混名。
每行端点只是精确 Fraction(units,2^256)；TV24 排序值分子≤260bit，仍在原4096bit门。必须传原准确 beta，而非另一个十进制近似。

TV104 enclose 的每个区间包含同一个准确 p_i=n_i/C；下端或上端整行不必加和1。均值/二阶矩用这些包含区间及原已验证归一事实，不能把舍入后的整行当成新概率再归一。
调用已有 backup._phi(units,probability_intervals,Arithmetic,Progress) 可复用其均值 hull、Var∈[0,81/4] 与 Phi∈[-9,0]交域；随后减同一 fee，调用原 inverse。此处只借标量 helper，不用假零梯度或伪造 Chance 绕过原名义准入。

## 4. 完整 DAG 下界、共享节点与不等深

固定权重点 w。每个 Chance v 的集合为 U_v；固定原 Chance 行是单点集，TVChance 行是其保存 counts/半径定义的完整球。令 C_product=product_v U_v，零边仍在完整图中。
叶有可靠下端 l_leaf。依已存在拓扑索引 child<parent，令 q_v^- 为针对已保存孩子下端向量的 TV24 最坏律，并用向外标量备份下端定义 l_v；固定行直接用该行。每个节点只计算一次，所有父节点引用同一 l_v。

对任何完整 P∈C_product，归纳假设 l_child≤V_child(P)。单调性及行极值给
l_v ≤ B_{q_v^-,c_v}(l_children) ≤ B_{p_v,c_v}(l_children) ≤ B_{p_v,c_v}(V_children(P)) = V_v(P)。
故 L=l_root≤inf_{P∈C_product}V_P(w)。每一步向外数值误差已包含在区间中，不额外当作另一次统计/表示误差重复相加。
只要真实/耦合集合 C⊆C_product，也有 L≤inf_{P∈C}V_P(w)。此下界方向不需要行独立、也不需要样本独立；需要共同事件上的完整行覆盖。

精确数学值递推在字面乘积集合上还能取得全图同时最坏值：先固定叶，再按拓扑顺序选择每个节点自己的最小行；后来的选择不会改变已固定的后代。共享子节点始终是一份值/一份行，故不冲突。紧球和连续备份保证每步取得。
这个精确取得论证不覆盖多个不同节点强制共享未知参数的情况。即使每个首步行都合法，整个行组仍可能不属于 C；见第7节反例。
不同深度使用各节点真实的一次备份，不把所有叶补成相同深度，不给短路径额外折现。带环/reset固定点需要另一个迭代/残差合同，本次不接入。

## 5. 稳健 L 和一个完整 P0 的 U0/gradient 必须分开

最小实现先接受并求值一个完整可行固定 P0；可以是各球中心，也可以是调用方提交的另一组完整行。新 Restart 入口核每行 TV 成员性，但这只给字面乘积可行性，不能自动证明共享物理参数约束。
同一调用内获得原 fixed-P0 Evaluation，再从其已完成叶值复用同点叶区间作第4节下界。这样不用重复运行叶或编造梯度；P0 的完整图、费用和点在全部推导中保持不变。

设 U0=Evaluation.value.hi/2^256，G=其同一点、同一完整 P0 的有号梯度坐标包络。则对所声明乘积目标 f(w)=inf_P V_P(w)，
L≤f(w)≤V_P0(w)≤U0，E_inner=U0-L≥0。
上下端排序得到的行一般不在真实值处活跃，不把它们的梯度直接叫 robust gradient。采用这些行作 P0 时，须先冻结整个行组，再在实际同一 w 完整重新求值/求导，额外调用照常计费。
若只有耦合 C 的乘积放松，下界仍可用；但未证明 P0∈C 就不输出针对 C 的 gap。不能由一个布尔字段、单行成员检查或把各节点的好梯度拼接来升级全图可行性。

原近似内层方法 ad849889d6ccf4b30141063b6334831131387f3e 给
f(v)≤V_P0(v)≤U0+g·(v-w)，
Delta=min(0,U0+S_G)-L，
S_G=max_j sum_i[g_hi,i max(v_i^j-w_i,0)+g_lo,i min(v_i^j-w_i,0)]。
这是现有 Gap22 的原输入关系，不新增 gap 数学核。要绑定同一非空合法 face/epsilon、同点 w、完整目标参数与费用版本；跨付费支持集的比较另需完整目录。
E_inner不能删除；L>U0 或负 Delta 是不一致拒绝，不 clip 成0。稳健 inf 的某个上端 U_inf 也不能擅自替代 U0：它未必覆盖同一个 V_P0(w)，不能和 P0 梯度拼成切平面。
P256 root/gradient 端点可精确转为≤260bit有理数，落在 Gap22 的512bit输入门。新包只交出这些绑定字段，不把真实采样、physical producer、费用或自然校准 unknown 置0。


## 6. 最小可实现增量：复用一次 fixed P0，再做 values-only 遍历

采用独立 namespace rectangular_tv_joint_bounded_v1，不改 TV24、M20、CommonDenominatorLaw、原 signed backup 或 Restart 的入口；不新建 runner。

| 新文件 | 具体职责 |
|---|---|
| contract.py（54行） | Bound/Progress：保存原 Problem/expected_scope、完整 fixed-P0 Evaluation、逐行极端律和转换原件、逐节点 lower、同一个 Work、首异常/tb、最后 provisional；明确计算字面 product-of-node-TV-balls，物理/耦合目标 gap 默认未知。 |
| lower.py（139行） | 一次调用 tv104_joint_bounded_dag_v1.evaluate；全部成功后，重用本次 Evaluation 的叶区间，按原拓扑处理固定行/TV行；复用原 _phi、inverse，不计算 lower 梯度。 |
| extrema_call.py（74行） | 同一 Work 有界预留后调用原 extremal_joint_laws；传真实 Fraction 下端、准确 beta/M，共同 deadline 回调；保留 fresh TV 字典及两份返回律；显式等值重标整数质量，再构造原名义 CommonDenominatorLaw 并调用原 enclose。 |

具体顺序：完整 P0/图准入与求值 → 复用已返回叶值 → 每 TV 行从实际子 lower 调用旧 CDF → 原 enclose → 标量 Phi/fee/inverse → root lower 与原 P0 上界/gradient 配对。原固定 Chance 是其原 singleton law。
只有一次公共 fixed-P0 evaluate；原叶不重复求值。这里直接使用函数内刚返回的原件，不接纳外部手造 Evaluation 作为已验证缓存。
公共入口为 bound(problem, *, expected_scope, work, progress)。problem必须是 Restart 真正的 Problem/Scope/TVChance 类型。各不确定集取自 node.law 的原 counts/sample_count/radius_numerator/radius_denominator，不能从已挑 numerators 反推新的经验中心。
输出另存完整 uncertainty_spec：每个节点/有序children/中心/半径或固定行、共同目标/费率/报告版本；明确与 P0 的已选质量、point_id、w分开。外层做全face Gap22 时须绑定同一个固定 uncertainty_spec，不得随w换集合。
声明的是字面乘积目标，不设“rectangular=true”或“P0_feasible=true”布尔值认证物理集合。共享参数 C 的可行性仍须另一份实际完整模型来源，本小核不替它证明。

**具体新接线必需项：原半径可能没有约分。** 已读 adapter.py 4b5cc6d9539a44ec1d533df4180cc26678353b71 接受合法原 A/B 而不要求gcd=1；TV24 接收 Fraction(A,B)，会用约分后 A'/B'，返回 C'=N B'。直接把返回质量/C' 与旧 A/B 拼装会在 COMMON_DENOMINATOR_PRODUCT 拒绝。
为完整保留原字，推荐显式 scale=C/C'=B/B'，核正整数整除后，把每个 TV24 输出质量 n'_i 乘 scale，仍用原 A、B、C=N B、N、counts、scope。保留未缩放的 TV24 原返回及完整重标记录；概率未变化，没有新舍入或新观测。
预乘先核 0≤n'_i≤C' 且 C=scale*C'，故缩放结果≤C<2^104；同一有理律的TV成员性再由原enclose真实复核。r=0且原B>1也必须走这条显式等值关系。此项是下一增量义务，不是原TV24或P0入口的缺陷。

每节点保存 child lower units、稳定排序、TV结果/partial、重标关系、准确Law原件与RowProgress、Phi包含区间、fee包含区间、inverse输入/输出。末checkpoint前保存provisional；失败原对象/tb及已完成行/节点保留，不返回半图成功。
不得用原 backup 配假零 child gradients来省事。借用原 _phi 的版本与源码身份须冻结；若另作公开helper增量，保持数值逐字/等价并单独审，不能暗换旧实现。
Bound输出lower_units、完整fixed_p0原件、fixed_upper_units、fixed_gradient、inner_gap、uncertainty_spec与source bindings。real_calibration_coverage、physical_cost、coupled_target_global_gap、新objective生命周期仍未知。实际调用Gap22是明确后继接线，不因输出字段可读就声称已经运行优化器。

## 7. 四个实质边界和反例

**共同参数。** 沿原文例：beta=0、h(u)=2u、费0，两个子节点对同一p使用(-1,0)与(0,-1)，根各半。真实根恒-1/8；独立选两行最坏得-1/4。后者是合法外包lower，却不是共同p可实现模型，更不能当该耦合问题的fixed-P0 value上界。
**删零质量边。** 中心(1,0)、r=1/4、值(0,-1)，beta=0、h(u)=2u、费0。完整球允许1/4移到坏结果，稳健根-1/8；删掉中心零概率边会得0，破坏lower。已审DAG结构可达性和TV24完整轴防止此错。
**律相关费用。** 完整两类球内，值(-1/64,0)，令p为第一类质量，c(p)=(1-p)/32。按值的CDF最坏律p=1给rhs=-1/64，而p=0给更低的-1/32；两端方差均0，结论不依赖beta。即使费用始终非负且≤原1/32帽，按值排序仍不足。随机费用也不能未经等价证明先取平均再扣。
**越出单调域。** 原CDF稿中M=1、beta=3、X恒-1，Y以(3/4,1/4)取(-1,0)，有序耦合却有Phi(Y)=(9-3sqrt(19))/4<-1=Phi(X)。beta*M条件不能删；本M9 profile在合法域内。

提前叶不能添加虚构零费层：h(u)=2u时，终值-1与额外备份后的-1/2不属同一时钟目标。共享DAG允许不等深，不等于允许重解释叶发生时刻。
没有发现要求修改原TV24 CDF或当前signed DAG的数学缺陷。这些反例约束错误的新集成主张，不指称旧实际发生了这些错误。

## 8. Completion-TV 的已有实现和本次边界

条件校准V2（76cb088ef7ca76b831a0d8d9176aa1cc33f85d35）令已确认计数k_i/n=l_i、未确认比例alpha=1-sum l_i。凸补全集H={s>=l,sum s=1}是有限整数补全的convex hull，不能把它误称离散补全集本身；几何附记2aa51de3e1b9fb10c4563ecc785ec1205b27bc09已澄清。
专用集合U={p:sum_i(l_i-p_i)_+<=epsilon}的有序前缀极值是worst=min(1,L_k+alpha+epsilon)，best非末=max(0,L_k-epsilon)，两端强制0/1；alpha=0退化为普通TV球。旧冻结/独审证明该专用实现存在，但本次没有读取其全部runtime，也不将它复制成当前M9消费者。
若取一个真实完整s0∈H，则U包含于TV(p,s0)<=min(1,epsilon+alpha)，这是可供现有普通TV核的保守外包；中心/半径还必须满足当前整数格式。它不是不用成本的自动转换，更不是已解决任意missing的真实校准。
反例：n=2，已知计数(0,1)、一个missing、epsilon=0、值(-1,0)、beta=0、h(u)=2u。完整补全允许前一类1/2，稳健根=-1/4；只把已观察计数归一成(0,1)并用半径0会错给0。
N=0仍由原接口拒绝。weighted/RN约束、矩约束、共享参数或变化后的支持并非自动属于本普通TV球。本新入口只消费原counts/radius定义的字面完整球。

## 9. 当前源码、有限预算与未执行普通测试

已完成四个新生产文件：contract54行、extrema_call74行、lower139行、init5行，共272行；ordinary tests141行，共413新Python行。它们是源码增量，不修改21个继承runtime，不另建runner/oracle。源码身份在SOURCE_FREEZE和packet/map完整绑定。
一次bound先通过原fixed-P0入口全部准入/全部行转换/全部叶/全部backup，再复用其返回叶。每个TV下界行调用原CDF一次并保留worst/best两份实际返回，计入同一Work；只消费worst作lower。原P0进程、权重点、值/梯度对象原样保留。
CDF接口有自己的fresh dictionary和同一work.check回调。为每行d预留R(d)=4096+256d+32d*ceil(log2 d)个逻辑预算单位；这是外层明确预留，不把TV字典的pair/assignment/checkpoint三个计数冒充全CPU。原TV字典仍保留这些实际计数，失败时不退款。
这份宽松预留可分配为固定4096、每完整坐标256、每归并层每坐标32。源码的准入、三份质量/CDF、归一/TV验证和结果容器的线性扫描均可逐阶段放入每坐标项；merge的dH赋值、至多dH-d+1比较及至多d-1检查块放入dH项。分配/大整数/gcd的硬件指令、墙钟和物理费用不以此上界冒称已测。
令N=L+J<=257、L>=1、E<=512、R<=J为TV行数、E_T<=E为其边数。继承fixed-P0上界U_P0<=51,707,224；新层采用
U_add=4096+128N+128E+200064J+94R+24E_T+sum_row R(d)。
其中标量_phi最多8d+11个原有预留单位；减fee、inverse的200000预留及交域/完成标记可放入200064J+128E。原enclose额外30R+24E_T、重标和完整scope/源比较放入94R+128E；两份完整图的控制/末记录放入4096+128N。预算中的所有数均为纸面上界，不是observed。
粗统一上界U_P0+U_add<=104,373,208，超过原Work的100,000,000上限。代码不抬帽、不重新计时、不重置库计数，也不根据保守上界预先删掉结构合法输入；预算不足时实际take抛回原BudgetStop，保留固定P0及lower前缀，不返回完整Bound。不能宣称每个257节点输入都可在原预算或300秒内返回。
正常路径公共调用为1 fixed-P0、L leaf、R extrema、额外R enclose；共2J inverse、3J Phi、4J moments；P0与lower的实际计数分开，Work的reserved/attempted/library_observed保持原定义。lower没有slope或gradient调用，root_gradient完全来自同一个P0。
P256子下端是n/2^256，|n|<=9*2^256：分子<=260bit、分母<=257bit；两项比较交叉乘积<=517bit。TV质量C<2^104，中间CDF/L1<=105bit；原C和约分C'重标因子<=64bit，但结果由0<=n'<=C'及C=scale*C'先证<=C，未约分乘积亦<=104bit。后续P256概率乘S<2^360；原32bit固定行累加门及原4096bit P256门不改。
9个ordinary方法共9次bound，计划6返回/3拒绝（scope、实际预算截断、末check注入）；内部计划9次P0进入/8返回、15 leaf、9 P0 backup、8 lower backup、7 extrema和15 enclose。没有额外基准evaluate、参考或数值oracle。以上均未执行。fixture只在test方法构造，模块导入不运行case。
测试包含原A/B未约分、0/B、稳定tie、r=1、中心零质量、单标签全零效用、共享节点/不等深、坏scope、P0完成后同一预算耗尽、最后check保留完整provisional；不会为这些源案例生成第二套通用运输。
原异常对象和traceback保存在Progress；每个TV dictionary/缩放前后/RowProgress/节点Phi与inverse前缀均在调用前接入外部Progress。最后Bound先写provisional，再由原Trace末check决定是否返回；failed不伪作完整成功。序列化/外层总文件容量和实际host计费由后续既有执行载体绑定，本小API未新增文件IO。

## 10. 可直接交给Gap22的字段与仍未闭合的目标

Bound.lower_units/S为L，fixed_upper_units/S为同一P0的U0；fixed_gradient保留原P256有号区间，inner_gap=Fraction(U0_units-L_units,S)精确不截断。inner_order拒绝L>U0，global_policy_gap/coupled_target_gap/robust_gradient保持None。
Gap22的payoff_range可显式传Fraction(9)，原核心只要求M>0，不是固定M4；值/梯度端点<=260bit和原权重<=128bit符合512bit输入门。转换和真正Gap调用仍是外层要计入的工作，本包未调用Gap22。
f(w)=inf_{P∈C_product}J_P(w)在固定策略/图、固定报告与费用、同一冻结不确定集合上凹，可用任一完整可行P0的支持平面。若再对控制策略取max_pi，一般max凹函数不再凹，当前Gap22不能自动升级全动态policy gap。
若自然law依w变化、共同参数产生跨行约束、额外模型调用改变fee、joint预测producer不存在、未来漂移未知或统计事件未建立，需另补真实证据。源码hash、字符串scope、名义类型都不认证这些事实。
本次闭合的是旧CDF→完整values-only DAG lower→同一固定P0 U0/gradient的实际源码接口。自然四模态内容质量、H36全continuation、owner lifecycle、训练和全神经参数全局最优未因本包完成。
