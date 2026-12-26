# 真实 PEN pair 的两阶段 continuation：同一联合转移与改进下界

状态：source-only。未运行新模型、资格、参考核、H 或宿主命令。NumPy 后继保持冻结；本文件不读取尚未出现的 teacher/FIT/QUALITY，不按 test 结果选择图、菜单、步长或假设。

## 1. 本次修补的具体接口

当前 PairCriticV1 在共同 (4,4) 的 192 个 F32 状态字上，一次预测三个完整终点 (8,4)/(6,6)/(4,8) 的 exp(-5r) 条件期望，然后执行所选菜单。它没有接收 (6,4)/(4,6) 活状态，也没有递归 continuation 训练目标。

新图不增加终点：
- R=(4,4)：左推进两点到 L=(6,4)，或右推进两点到 R'=(4,6)。
- L：左再两点到 A=(8,4)，或右再两点到 B_L=(6,6)。
- R'：左再两点到 B_R=(6,6)，或右再两点到 C=(4,8)。
- 每个终点随后固定付费 Emit(0)、付费 Emit(1)，两者成功才进入联合质量终点。
- Refine/Emit 失败或外部 deadline 是独立吸收边界，保留已花、held、已付输出；不能从概率分母删除。

这是四条执行路线、三个点数菜单。B_L/B_R 先保留为不同历史节点；不能先按相同点数合并。

## 2. 已读取的真实源码

固定生产父 8017ce6505a18eede6cd6fe98d5eb8057b5fbd27：
- codex-rs/hepta-neuron/src/hcsn_pen_point.rs：blob b421c3b84f95dacabecfe573ca8bff83eb82b56d。refine_inner 更新四个24维数组；emit_inner 读取 sum/8 与 last，支付480 readout FMA、24次division。
- codex-rs/hepta-neuron/src/hcsn_pen_portfolio.rs：blob ac26a4f90343f55a19e6464cd8050efc78c16121。两个non-cloneable child共用15维账户；step先reserve，按真实差量settle；契约失败保留held。
- hcsn_pen_phase.rs：blob440097e5b6f048dd55655eda80260fbd4a897c81，明确引入上述两个模块。
- 固定实验policy：blob bec768fe6e5a72b8d1e4a72e1af6ad9e4a489484。collect_prefixes 用三个fresh且完整付费session取得stop=4,6,8，final_view在Emit后保存；run_pair在任何readout前核common_four、paid_mask=0。
- 实验bin：blob01e1d181e23b5f087afbc5384f41780cc14b324b。请求没有label；保存final_view四数组、mode/stage、操作和输出字。
- pen_pair_critic.py：blob6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad。一次512×193、λ1拟合；F64估计不是认证moment区间，末端门另用有界exp和双输出错误率。

以上是源码事实与既有机制范围，不是新两阶段策略已经运行。

## 3. stop6 的合法投影，不是恢复

令 P(v)=(voltage,filtered,sum,last)，共96个u32原字。emit_inner不写这四数组，但会改变used/remaining、stage/mode、attempted_logits；成功Emit永久关闭session。

**引理1。** 相同固定模型、输入与逐算子确定语义下，一次成功teacher stop6的P(final_view)等于该fresh session刚完成六点、尚未Emit的神经投影。它不授予restore权限，不允许退回已付费用，也不证明另一live portfolio的状态已经相同。

证明：逐赋值检查emit_inner：features/logits是局部量，四数组只读；外层修改的是模式、阶段、账和输出。因此投影同值而完整状态不同。□

原common_four核了三个fresh session的四点投影；新live (6,4)/(4,6) 与teacher六点尚待直接逐字比较。失败row和缺失字不可补造。

## 4. 最小完整状态与信息限制

完整候选状态至少绑定：
S=(模型/算子/utility/runtime epoch，两个完整16字节输入，k0,k1，两个点状态，
共享15维used/remaining/held，paid_mask及已付输出，mode/错误前缀，
外部时钟/剩余deadline，所需调度/时延状态及隐藏变量条件信念)。

点状态含四数组、decay/model_delta、spike_count、mode/stage/active_cell；若合同依赖reset历史，还需原events。192神经字只是critic特征φ(S)，不自动是Markov充分状态。

当前完整输入下PEN是确定性计算；未算后续点不是Brownian噪声。若引入随机服务时延、失败、共享设备或流式输入，必须另提供同一过滤与joint kernel。teacher没有这些证据。在线policy不读label、未来paid logits或teacher未来分数；标签只离线构造固定target。

## 5. 两条 (6,6) 的交换性边界

**命题2。** 固定模型/输入/数值环境，child每点映射只依赖自身状态与下一点，两个路线全部合法成功，且共享账户不改数值运算，则“左两点后右两点”与相反顺序的两个神经投影、累计15维模型操作相同。

证明：两点映射T0、T1只更新不同child坐标，故交换。每个hit/实际差量由相同child前缀确定，共享账相加交换。中途合法是前提；固定12-point账户和原POINT+未付head储备可逐步验证，不能只由末端和反推。□

动作历史不同；真实耗时、deadline、外部状态或非线性stopped driver的完整option可能不同。合并B_L/B_R还需在所有相关continuation上算子等价。新native门应逐字核192神经字、相关child状态、15维账和最终paid logits，分别保存不同actions/时间。未知费用/时延为null，不用allclose。

## 6. 同一联合 option

每个合法history/state和动作a绑定一次完整stopped kernel：
K_s^a(dh',dτ,dc,dmode,dreset,doutput; 内部过滤)。
τ是完成或强制终止时刻，c是实际资源差量；成功、失败、deadline、已付输出属于同一对象。

一般递归NDU固定同一个已锚定driver f和边界G/J。B_s^a[v]是该option的stopped evaluation：成功用v(Sτ)及声明的J，failure/deadline分别用原G_fail/G_deadline，三者互斥。训练critic不得通过改变G/f的平移/尺度提高自报值。

对一般非线性driver，仅(endpoint,τ,c)的joint law仍不足：内部过滤的揭示时序进入B。这里复用已核stopped-operator条件；用有限表压缩option前，必须证明它表示完整B，或给指定continuation盒上的统一算子缺陷界。

明确affine profile可写为
B_s^a[v]=q_s^a+Σ_j w_saj v(saj)，w_saj≥0。                (1)
w包含物理概率p与同段discount/linear terminal map的正运输，一般不和为1，也不等于p；q含已锚定running/失败项。duration/reset/费用/后继必须同源，不能独立配边际。

固定η5 entropic特例也可在M=E exp(-5R)坐标备份；令U=-M成为正系数仿射最大化。增量费用的exp因子须按真实同一分支入w，失败moment不删。当前一个terminal M估计不识别一般y,z driver的B。

## 7. 资源、正支与根同 μ

路径资源用物理正支。每个p_saj>0必须逐分量满足
c_saj+b_saj≤b_s，且child预算包含未付Emit的完整预留。       (2)
失败已用/held不退为0，不能以w代p，也不能以期望门冒路径门。

若本门确为条件期望约束，则promise应为
Σ_j p_saj(h_saj+b_saj^h)≤b_s^h。                         (3)
signed negative-quality promise与非负操作余额分开。所有child promise/菜单须可实现可拼接，同一可见状态不能用隐藏分支区别选动作。

**命题3。** 有限DAG、所有物理正支终止、实际支撑/费用与K一致、每边满足(2)，则任意目录策略满足根路径余额；(3)在同一条件law下同样给根期望约束。
证明：(2)逐路径相加望远镜消去child预算；(3)对同一条件law逐层tower。没有用风险运输w或重新选择μ。□

根固定重加权集不等于逐节点rectangular集合。当前256经验行的μ_k=(511/512)U_256+(1/512)δ_k不能替换为每节点独立inf。过程内若需保证这些门，须携带每个根顶点一致posterior及条件promise，或证明更强逐输入约束；普通无约束DP不授予根可行性。最终新完整策略仍须按原同一μ比较。

随机化若是动作目录的一部分，须把coin及揭示时序纳入完整B；一般非线性NDU不能用Σπ_a B_a冒充该随机option。以下max是在已给定有限完整option目录上，不假定覆盖所有随机控制。

## 8. 可计算的 continuation 改进下界

设已证明预算可行、可拼接的有限目录C，固定G，每状态紧盒I_s。真实B单调，两策略全部continuation在相应盒内。给非负仿射近似
Bhat_s^a[v]=q_s^a+Σ_j what_saj v(saj)。
每个可比较动作必须有已证
sup_{v_j∈I_j}|B_s^a[v]−Bhat_s^a[v]|≤η_s^a。               (4)
η可由完整有限真表的有理区间外包或另行证明的误差包络给出；未知不能置0，训练MSE不能代替。本参考逐atom分别取系数差的端点，重复child可能使该有理外包保守；不承诺它等于紧supremum。

固定incumbent π、candidate σ、critic u_s∈I_s。对同一合法菜单计算actor gap：
α_s=max_{a∈C(s)}Bhat_s^a[u]−Bhat_s^{σ(s)}[u]≥0。           (5)
从真实terminal误差E_t=|u_t−G_t|开始，
ρ_s=|u_s−Bhat_s^{π(s)}[u]|，
E_s=ρ_s+η_s^{π(s)}+Σ_j what_sπj E_j。                    (6)
再设L_t=0，
A_s=Bhat_s^{σ(s)}[u]−u_s−η_s^{σ(s)}−E_s
    −Σ_j what_sσj E_j，
L_s=A_s+Σ_j what_sσj L_j。                              (7)

**定理4。** 在上述完整条件下，
|Vπ_s−u_s|≤E_s，Vσ_s−Vπ_s≥L_s。
根L>0是同一外部NDU严格改进的充分条件；L≤0仅不获证。

证明：第一式从terminal开始，用(4)、非负仿射系数及三角不等式：
|Vπ_s−u_s|≤ηπ_s+Σwhatπ_j|Vπ_j−u_j|+ρ_s≤E_s。
第二式先由(4)把candidate真B从下方换成Bhat：
Vσ_s−Vπ_s≥Bhatσ_s[u]−u_s−ησ_s−E_s+Σwhatσ_j(Vσ_j−u_j)。
写Vσ_j−u_j=(Vσ_j−Vπ_j)+(Vπ_j−u_j)≥L_j−E_j，利用what≥0得到(7)。有限秩归纳完成。□

用(5)，A的首项可写max Bhat[u]−u_s−α_s。critic residual、full-box模型误差、actor argmax误差因此分别进入。资源无效候选先拒绝；被筛掉动作不在max中。单调性/正权重是证明条件，不能由Lipschitz代替。

随机时长若进入η，必须是同一联合运输的界；不能把两个不同Γ supremum相加后宣称只付Tε。未获得(4)的一般非线性B不在本实现保证内。

## 9. 根外部目标与终端moment的限制

在固定entropic的U=-M坐标，L>0给ΔM≤−L。仍须同一个root μ、完整执行law及external reward。r∈{0,1/2,1}时M_old≤1；若全部原μ顶点ΔM上界Umax<0，则整个凸集CE_new−CE_old≥−Umax/5，无新exp/log。错误率、资源、物理费用独立核。

一般driver的Y不能直接填这个terminal-moment门；必须用同一B或已证变换。root平均局部CE也不等于联合root CE。

## 10. 三个识别/资源反例

令a=ln2/5。策略A确定reward=a；B以1/3给0、2/3给2a。η5 moment都为1/2，但期望reward分别a、4a/3。因此一个terminal moment不能识别另一固定affine profile，更不能识别任意y,z driver。参考源码只算有理系数，不计算ln/exp；a定义固定。

再令good reward=2a、bad=0，各概率1/2；duration∈{1/2,3/2}各1/2，deadline=1，超时reward=0。K1把good与短时配对，K2把good与长时配对。两者reward、duration边际完全同，无deadline的M都是5/8；真实deadline下M1=5/8、M2=1。仅保边际或把失败行删掉会错判。

物理p=(1/2,1/2)、正运输w=(1/4,3/4)、资源c=(2,0)时，Σw c=1/2，真实期望是1。期望预算3/4和路径预算3/2都被真实law违反。w不能充当资源概率。

## 11. 预先固定的后继方案

当前三菜单、512fit/128calibration/256exposed-test、λ1、α1/8 actor包不动。以下是独立新任务/critic epoch提案，不是对当前冻结包的修订。

1. 原teacher完整接受后，只用已付费训练/校准stop4/6/8原字组成φ44、φ64、φ46。输入、模型、数值epoch、shard顺序和dataReceipt逐字绑定；六点用P(final_view)，不借其mode/余额恢复。
2. 新算法预定：φ64两head拟合菜单0/1；φ46两head拟合菜单1/2；冻结它们后，用训练行各自选出的真实terminal target，为φ44拟合两种先左/先右。每个相位一次λ1、193维同标准化约定，总3次solve；没有步长搜索、test refit或按test重选图。
3. 目标沿原fit target words：只是F64提案，不称精确exp。评分仍用原两个认证exp值和联合correctness计数。可复用已付fee三终点，不能因此免去live路线资格。
4. child按菜单自然顺序破平局，root先左优先。候选对原未改7776B incumbent、原calibration固定baseline分别核门。原α actor接受规则不改，也不根据其未来test表现选择本提案。现数据已暴露，独立泛化为空。
5. 在线两个192维标准化、各两head顺序F64，总向量[384,384,384,768,768,2]，原一次三head为[192,192,192,576,576,2]。额外[192,192,192,192,192,0]必须计账；这不在原15维PEN模型操作里，view/控制/加载/物理价另计。
6. 新机制资格预定取critic_fit前两对，完全不看label选择路线。每对四路线，共8 portfolio、16 child begins、96 point、16 paid head。每条从真实start/common44继续；没有restore。模型操作上界为8×limit_for_points(12)，hit相关项仍按实际计数。
7. B_L/B_R仅比较声明的神经/模型账投影，保留不同动作/时间。真实时延未知不得设0；stochastic completion profile必须另提供joint完成/失败/时延/资源及过滤，然后才能给(4)。
8. 新native逐字、余额、付费门通过前，离线新选择不叫实际执行。完成后按全部256行原same-μ moment、双输出错误率及操作账，对两个固定参照分别核；不改善拒绝并保留。

### 为何离线评估可以复用旧末端，但有条件

给同一冻结模型、raw inputs、数值profile与相同private操作序；新policy只按两个实际可见神经投影选择同一三个终点；没有追加质量改变的转换、费用reward、失败/deadline或不同readout。若live严格证明新路线的末端paid输出等于对应旧teacher原字，则每个输入的新terminal正确数可由该旧对应输出与同一标签精确取得。于是其经验M、双输出错误和所声明的模型操作可从保存表计算。

证明只是逐输入替换相同的末端随机变量/操作值，然后对同一μ线性求和。它不把离线计算称native执行，不覆盖额外critic操作或未知physical cost；出现任何输出、支撑、失败/时延变化就必须重建完整law。一般recursive B还要求整段stopped-operator等价，末端字相同本身不够。

## 12. 最小参考实现与尚缺事实

随包的有界有理参考只消费显式有限联合表：同一atom含物理p、真/近似正运输、资源、duration、后继。它完整检查正支资源和盒闭合，再逐atom用有理算术计算统一η外包（重复child时未必紧），枚举合法菜单，输出ρ、α、E、L及独立真表旧/新值。参考fixture是新代数验证，不执行PEN、不生成时延数据，不创建Owner。

尚待：新live六点原字与两个顺序的paid输出；真实新critic拟合/运行；额外critic/selector/decoder物理价格；随机completion或一般driver的完整算子和统一误差界；192维商状态充分性；全模态/全神经全局最优。任何未知不能用既有terminal gate填成已闭合。
