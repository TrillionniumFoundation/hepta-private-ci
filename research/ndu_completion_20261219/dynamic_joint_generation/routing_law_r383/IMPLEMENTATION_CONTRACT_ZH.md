# 有限路由接口合同与未执行规格

状态：SOURCE_ONLY；两份Python源码只生成和全文审阅，未AST、未import、未调用。没有新owner、模型、风险、sqrt/H、采样或provider执行。

## 1. 模块和唯一职责

routing_polytope.py：
enumerate_vertices(dimension,equalities,inequalities,journal)
只处理K包含于n-simplex的完整有理线性约束。自动加入sum p=1和-p_i<=0；额外等式/不等式完整保留。

routing_stage.py：
flatten_components(p,actions,continuations,common_binding,common_rate,journal)
将固定成分P_a的原子按p_a P_a展开，保留(a,omega,next,cost)，构造child区间减同事件成本；rate为common_rate+sum p_a rate_a。
select_strict_stage(vertex_result,strict_continue_rows,stop_interval,common_binding,journal)
仅合并已给的严格continue值区间和直接STOP，选择最大lower见证。它不自行证明输入区间有效。

## 2. 有限预算与失败含义

dimension为1..4，额外等式<=4，额外不等式<=8。
sum p=1保证等式秩至少1，所以完整活动基组合最多C(12,3)=220。
每个基只消元一个至多4列的有理系统；原等式消元至多5行。
输入线性系数/成分概率/费用/rate均为显式Fraction，外部位宽<=128。
经消元得到的顶点及后继区间可使用已受检的内部8192位上限，避免128位输入矩阵产生更长合法顶点后发生接口歧义。

guard检查约分后的分子/分母；乘法和比较的交叉乘积可能达到16384位，有理加法的未约分分子可能多一进位。不是所有原始中间整数都保持8192位。源码没有硬CPU/AS监督，若未来执行，由Root用完整外部owner约束。

完整枚举后无可行顶点，或等式有精确矛盾行，才能返回COMPLETE_EMPTY。
任何位宽/类型/预算/运行失败都保留FAILED_OR_REFUSED，不是K为空，不是“最优已闭合”。
journal由调用者预先持有，记录每个basis STARTED与完成状态；宿主负责在finally保全，不由函数自身写文件。

## 3. 事件与状态身份

common_binding恰含：
context_id、state_id、parameter_generation、continuation_generation、
profile_target、clock_contract、cost_contract。
各动作与continuation必须逐字段相同。字符串/哈希相等只是身份接合，不能替代真实源与数学前件的验证。

每个action：
{id,binding,rate,atoms}，
atom=(outcome_id, nominal_probability, next_state_id,event_cost)。
每成分1..16原子、总声明原子<=64、条件概率严格正且精确和1。
p可含0；函数先校验全部固定成分，再显式删除零p整组，返回零组索引。
next_state_id必须在同一continuation表中；真实合法transition仍须由宿主通过原CompositeState.child等检查。这里不平均或插值离散next state。

R381接线使用common_rate=-1/64、每个action.rate=0；等价地可只在每action.rate中填-1/64而common_rate=0，不能两个位置都收费。setup rate0且独立调用原层。

cost是非负精确有理数且与原子绑定。允许它与输出/next state相关。
不能把E cost从相关随机payoff中取出，也不能让同一函数调用中P_a、cost或W随p改变。

若展开后超过现有dag_interval_kernel的4原子上限，本接口的64原子运输上限不自动放宽旧风险primitive。当前R381每mask一个确定child，总数<=4，可以接旧完整支持；更大支持必须使用另行已审且保原profile的风险入口。

## 4. 严格stage输入

vertex_result必须来自这次完整有理枚举及其保留journal。
strict_continue_rows与规范排序顶点逐个相等，无遗漏；每行都绑定相同目标和代。
STOP为独立区间或None，不经过continue H。
没有合法continue的强制STOP节点直接沿原DAG STOP通道，不调用dimension=0枚举。
若线性K确为空但STOP合法，可以将COMPLETE_EMPTY与STOP区间交给selector；若连STOP也不合法，明确拒绝。

外部必须证明：
- 所有可行route/真实child payoff同一原F、同一H与clock；
- 全continuation盒的原F单调性与H逆域，而不是只查点处密度；
- lower child来自同一可拼接可行策略，upper包含最优child；
- 每个提供的F/H区间都由独立严格数值入口得出；
- 策略类允许此类Markov动作/拼接，额外跨时间约束已经包含在state。

返回CONDITIONAL_STAGE_BOUNDS而非无条件全局最优。regret_upper=upper-lower只在上述前件成立时具有P8含义。
输入普通机器点即使包装成(lo=hi)也不会因此自动成为严格包围。
选择次序是STOP优先，其后顶点按有理向量字典序；选择lower而非区间中点。

## 5. 固定纸面接口规格，尚未运行

以下只列可复核的最小输入/期待，不自动启动任何新科学菜单。

R1：n=2，无额外约束。全部顶点规范排序((0,1),(1,0))，完整基数2。
R2：加p1<=1/2。顶点((0,1),(1/2,1/2))，完整基数3。
R3：等式p1=1/3。唯一顶点(1/3,2/3)，rank=2，活动子集为空，完整基数1。
R4：不等式p1<=1/2、p1<=1/2、2p1<=1。基数5，退化重复顶点去重后仍为R2的两点。
R5：p1<=-1。完整3个基均不可行，COMPLETE_EMPTY，不能提前把第一个不可行基当全域空。
R6：额外等式p1+p2=0与自动sum p=1矛盾。精确矛盾行给COMPLETE_EMPTY，无需基枚举。

R7：p=(1/3,2/3)。
成分A原子概率(1/4,3/4)，child值(-1,-2)，同事件cost(1/8,3/8)，rate=-1/64；
成分B单原子child=-3、cost=1/2、rate=-3/64。
展开概率(1/12,1/4,2/3)、payoff(-9/8,-19/8,-7/2)、affine rate=-7/192。
common_rate=0。所有identity字段相同，原子与child/cost一起保留。

R8：R7改p=(0,1)，A原件仍先校验但零组显式删除；唯一原子概率1、Y=-7/2，zero_weight_actions=(0,)。
R9：R2两顶点给continue区间[-2,-3/2]、[-5/4,-1]，STOP点-4/3。
选择第二个混合顶点，返回[-5/4,-1]，条件regret上界1/4。
R10：两个continue lower与STOP lower均=-1，STOP upper=-1/2且其他upper不超过它；按固定顺序选择STOP。该规格仅核选择规则，不制造新的H区间事实。

N1：某action的clock_contract与common_binding不同，拒绝same state profile clock cost and continuation。
N2：输入线性系数Fraction(1<<128)为129位，拒绝rational bit cap。
N3：缺少一个顶点的strict row，拒绝every vertex has a complete strict row。
N4：component概率总和非1，拒绝exact normalized fixed component law。

这些期待是纸面合同；没有结果文件、运行时长、谓词数或资源释放记录。Root若决定资格，应先冻结真实调用脚本、所有输入和运行边界。本批不复跑FW20、旧oracle或任何joint模型。

## 6. 当前真正待接的数据

既有R381四mask生成器的p属于非线性受限像；自由simplex顶点只为扩大控制类提供上界。
部署到无target的新context还需可用状态、策略近似/学习误差和真实成本说明。
原固定64完整joint日志未接入严格DAG时保留WAIT_INPUT，不用合成规格替代它。
