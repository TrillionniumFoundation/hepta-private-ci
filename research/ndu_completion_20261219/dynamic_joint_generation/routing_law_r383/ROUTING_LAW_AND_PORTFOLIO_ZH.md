# R381 路由概率、线性约束与真正的同事件 portfolio：条件全局接口

状态：SOURCE_ONLY。0新模型、0训练、0采样、0风险/H评价、0provider、0参数写入。R381原68件源、正在处理的原请求、64条件样本权重与旧负结果均不改。本稿不增加熵奖励，不强迫随机路由保持活性。

范围：概率law凸性在既有R376/R383稿中已有基础推导。本稿把它严格接到R381实际mask生成器、线性可行域、完整DAG和严格区间见证，补齐“自由路由概率”与“alpha/神经参数所能生成的概率集合”之间的差别。

## P0. 保留原目标与一个固定状态的完整事件

原profile：
F_p(Y)=mu-beta delta(sqrt(1+v/delta)-1)，beta>=0，delta>0，
mu=E_pY，v=Var_pY。
继续值为Q=H^{-1}(r+F_p(Y))，H在声明根域严格递增。
STOP直接取G，不通过这一continue H。全部比较的B(p)=r(p)+F(p)必须位于H声明逆域；只检查顶点不能自动替代完整K/continuation盒的域前件。

在一个固定状态s，列出n个合法continue动作a。每个动作有固定有限事件law P_a，以及同一代continuation W下的
Y_a(omega)=W(T_a(s,omega))-C_a(s,omega)。
输出、随机费用和next state属于同一个事件，保留其全部相关性。
条件law、transition、费用、W在以下对路由权重p求导时全部固定。

随机路由的定义是：先按p选一个动作a，再按P_a生成omega；完整事件是(a,omega)，其概率p_a P_a(omega)。这不是把所有动作的输出按p作线性组合；也不是把下一状态写成sum p_a T_a。

记mu_a=E_Pa Y_a，nu_a=E_Pa Y_a^2。所有分支二阶矩有限，有限实现中payoff有共同界。p>=0、sum p=1允许零权重；仅在正支撑上调用要求正概率的数值接口，删去零质量须保留其显式索引映射。

## P1. 原F对固定成分law的权重凸

mu(p)=sum p_a mu_a，
nu(p)=sum p_a nu_a，
v(p)=nu(p)-mu(p)^2。

v是概率单纯形上的凹非负函数，sqrt(1+v/delta)是递增凹函数，所以F(p)是凸函数。这个证明包含单纯形边界，不需要p_min或q>=0。

逐式检查：沿可行线p(t)=p+t d、sum d=0，设
b=sum d_a mu_a，c=sum d_a nu_a，psi=sqrt(1+v/delta)。
则mu'=b，v'=c-2mu b，v''=-2b^2，得到

d²F/dt² = beta b²/psi
          + beta(c-2mu b)²/(4 delta psi³) >= 0。        (1)

beta=0退化为仿射均值。delta在第二项分母保留，不能把原profile换成sqrt(delta²+v)而不重参数化。

若r(p)=sum p_a r_a+r_common，则B(p)=F(p)+r(p)仍凸。
共同H只保证argmax_p H^{-1}(B(p))=argmax_p B(p)以及顺序；H^{-1}复合后不必凸，证明不需要该额外断言。

## P2. 无约束概率单纯形：不能严格胜过最好纯动作

对任何p，由凸性
B(p)<=sum p_a B(e_a)<=max_a B(e_a)。
H递增使Q(p)<=max_a Q(e_a)。
因此自由随机路由不能严格提高到最佳合法纯continue动作之上。
比较直接STOP后，最优值是
max(G, max_a H^{-1}(r_a+r_common+F_Pa(Y_a)))。          (2)

这个结论允许每个纯动作本身产生随机多输出/随机成本；“纯动作”不等于环境或decoder完全无随机性。它只消除本层额外随机选择动作的潜在严格收益。

对beta>0、delta>0可核等号：
Var_mixture(Y)=sum p_a v_a+Var_p(mu_a)。
sqrt严格递增且严格凹给
F_mixture<=sum p_a F_Pa(Y_a)，
若至少两动作有正权重，等号须且只须这些动作的mu_a全部相同且v_a全部相同。
加affine rate后要达到最佳顶点，还需所有正权动作B(e_a)都达到同一最大值。
不要求其完整分布相同；原F只看均值、方差。beta=0时只需正权动作的mu_a+r_a都并列最佳。

若只允许严格正p的开单纯形且最佳顶点唯一，通常只有sup而没有达到它的有限p；不能把logit趋于无穷的极限写成有限参数已经实现。R381另有更强的生成器限制，见P6。

## P3. 线性约束K：极点可能是混合

令K是非空紧致多面体，
K={p>=0，1^T p=1，A p=b，G p<=h}。
固定全部约束与同一个B/H/profile。若漏掉非线性质量约束或生成器可实现性，所求只能是放松域上界，不是原可行域最优。K有有限顶点集V(K)，任意p可写成其顶点凸组合，因此

max_{p属于K} B(p)=max_{v属于V(K)} B(v)，
max_{p属于K} Q(p)=max_{v属于V(K)} Q(v)。               (3)

这里的顶点不必是原单纯形的e_a。约束可能使某些纯动作不可行，甚至要求必须混合。也不能把硬预算的每个分支合法性替换成期望预算约束：先删去真实不合法的动作，再定义K。

最小例：两确定payoff 0、-1，p表示第一动作概率，K要求0<=p<=1/2。
取原delta=1及任意0<=beta<=1/4（含当前binary64 .1实提升）。
唯一可行纯动作是p=0，值F=-1。
在p=1/2，
F=-1/2-beta(sqrt(5/4)-1)>-9/16>-1，
因为sqrt(5/4)-1<1/4。
凸性给K上的最大值在p=0或1/2，而混合顶点1/2更好。
这是一个明确的路由比例/期望资源合同，不能冒充逐事件最多半次调用。

有限exact算法：先对等式作有理消元，秩r；从全部不等式（含-p_i<=0）中选择n-r行。联合矩阵满秩时解唯一p，再逐条核原等式和所有不等式，去重保留可行点。遍历所有这样的行子集后，得到全部顶点。
退化顶点可能有更多活动约束，但活动法向与等式行必包含一个满秩子集。否则存在非零可行双向局部扰动，与顶点矛盾。
K受simplex约束有界，所以完整枚举后无顶点才可推出K空。预算或位宽拒绝不等于K空。

## P4. 不能沿用凹portfolio的FW上界

对凸的路由B，切线是下支撑；凹最大化使用的
max_v grad B(p)·(v-p)
不自动是全局最优gap上界。

例：两确定payoff 0、-1，delta=1、beta>0，在p=1/2有F'=1，
所以按凹函数错误解释的FW gap是1/2。
真正最佳p=1、F=0，与当前差为
1/2+beta(sqrt(5/4)-1)>1/2。
共同payoff盒[-1,0]在beta<=1时甚至满足原F单调条件；单调性仍不能把概率权重凸性变成凹性。

与之相对，真实同事件线性组合为固定P、X和随机c，
Y_alpha=sum alpha_m X_m-c。
F是线性均值减去一个增广Hilbert范数，所以对alpha凹；再减共同凸成本仍凹，适用此前FW严格gap接口。
两种控制不能凭“portfolio”名称互换。

既有内点反例也保持：同事件两个独立Bernoulli负收益X1、X2，均值-1/2、方差1/4，
Y_alpha=alpha X1+(1-alpha)X2的方差为[alpha²+(1-alpha)²]/4。
beta>0时同一个H保排序，唯一最优alpha=1/2。随机选一个则始终保留1/4方差。
当前fixture顶点路由最优不推出一般输出线性portfolio必须硬路由。

## P5. 哪些变化会破坏P1–P3

1. 非线性共同成本：若所有分支payoff为0，但额外共同费用C(p)=kappa(p1²+p2²)，kappa>0，则F-C=-C在p=(1/2,1/2)严格大于两纯顶点。共同H仍保这个顺序。这里成本随p变，不是P0固定同事件费用或affine rate。若该成本有真实物理意义，必须把它留在目标并另求解。
2. 非线性响应kernel：a属于[0,1]，让真实成功概率4a(1-a)，成功payoff0、失败-1，成本0。两端a=0、1都F=-1，中点a=1/2为0。它是合法的新controlled kernel，但不是固定成分law的线性权重。按a的两个端点枚举会漏掉严格更优内部点。
3. 不同H/clock：固定Y=-1，而H_p(u)=[1+4p(1-p)]u，则中点Q=-1/2严格大于端点-1。收益来自控制改变operator，而不是固定H下随机路由的风险改善。
4. 共享神经参数改变P_a、Y_a、C_a或W时，(1)不是theta Hessian公式。完整law score、路径、费用及H参数梯度仍须保留，不能只用p偏导便宣称训练全局最优。

一般非线性控制若无法证明凹性/凸性，可在完整控制域上用已证uniform模数做覆盖或分支界；只有固定有限菜单时可直接全枚举。没有模数或覆盖前件，网格最好值不是连续全局上界。

## P6. 已完整读取的R381实际接口

来源为PUBLIC原件4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd，JSON503658 B / SHA256 b8101c170e251e834e8107ca787a178bda88776df7f7c67728e97d84a9d5de22。68个materialized源合计457923 B，二者不是同一个长度口径。下列核心、费用、参考源均已逐字读取；本次没有执行它们。

### P6.1 state和输出

CompositeState=(image_steps,speech_steps,budget,ticks_left)，各0..2，
image_steps+speech_steps+budget=2，
max(image_steps,speech_steps)<=2-ticks_left。
child(mask)把两个prefix分别增加mask位，budget减少两位之和，ticks_left减1。
budget=0或ticks_left=0强制STOP。00是合法continue且消耗一个tick，不能改名STOP。

固定图有11状态、4非终态、14合法continue边。每个状态同时保留image与speech输出，terminal是两个旧terminal的均值，即
-.25-.5 MSE_image-.25 MSE_speech。
这是构造的ordinal组合context，不是从未配对数据识别的自然语义copula。

### P6.2 实际allocation不是FW exposure

JointGate输出两个latent权重w_h及每latent两种sigmoid rate r_hi。
给定allocation alpha1+alpha2=1，成功率为alpha_i r_hi（再乘active标记）。
mask b的未归一概率
q_b(alpha)=sum_h w_h product_i (alpha_i r_hi)^{b_i}(1-alpha_i r_hi)^{1-b_i}。
源码先删除超硬预算/结构零支持mask，再除以合法mask总概率Z；分母留在autograd图内。

所以alpha改变执行mask law，之后是真正的child/advance输出；它没有把两个child value按alpha线性平均。alpha、logits和共享模型参数对归一化law的影响一般非线性，P1不提供其参数域上的凸性或FW gap。

当budget=2、两模态active且四mask全合法时Z=1，
p_11=sum_h w_h alpha1 alpha2 r_h1 r_h2<=alpha1 alpha2<=1/4。
固定alpha=(1/2,1/2)且有限sigmoid logits时p_11<1/4、p_00>1/4。
故自由p单纯形上的顶点“总是11”不在该生成器族内，不能声称已求到神经gate全局最优。
源码另有FixedMask(1,1)这个合法确定执行动作；P2可用它作扩大控制类的比较上界。纯mask可同时推进两个输出，不等于只生成单模态。

### P6.3 成本与算子同一性

当前CostContract声明MAC tariff，不是完整物理发票。
默认单位1/2^22，image一次advance+decode=66560 MAC，speech为278528 MAC；
learned gate每个continue多收费324*6=1944 MAC，包括00。
同mask的deterministic分支不调用gate，省去这项非负费用。
extra_mask_fee若已冻结，仍按同一个mask计入同事件payoff。

因此在同一child continuation、同一clock/rate/H下，learned路由每个事件payoff不高于对应免gate的deterministic动作。P1–P2加共同盒单调性给deterministic上界；不能拿另一套费用悄悄比较。

continue rate固定-1/64，setup rate0，原PROFILE=(delta1,rho.02,lambda.005,beta.1,bound4,rate_bound.02)。
数学命题使用声明的同一原F/H实提升；Python .1、H源系数与机器求根输出的差别由既有严格H/DAG合同单列。

原fixed_policy_value的setup_cost使用实际枚举图的gate/backup计数，改变结构支持或策略图时setup可能随策略变化。
现有evaluate_deterministic_oracle显式接收policy-independent reference_setup_cost；默认共同参考使用同一full-table work、4 gate及5 backup的发票，其完整冻结源路径MAC总量1198688/2^22。
P2全局比较必须使用这个相同参考，或者另外证明两套真实setup成本的有利次序。oracle额外15个数值backup及计算策略的开销没有因此免费；源码明确不是完整物理费用资格。

### P6.4 已有comparator不是新数据

六固定路径基线不覆盖完整state-dependent最优，名单本身没有“始终等待00”。
独立deterministic_bellman_table遍历全部11状态、14continue边与STOP，包含00，闭合这个有限菜单覆盖缺口。
composite_deterministic_oracle用经验target计算terminal，属于回顾性的target oracle，不是可无标签部署的learned gate。
旧80步kernel只给数值估计，本稿不把该数值oracle升级成严格上界。
R383后继严格DAG以已保存word/terminal为目标，重新作严格F/H区间传播；它仍WAIT_INPUT，未执行区间不能当实际成绩。

## P7. 有限DAG的条件全局意义

固定完整Markov state、硬预算、同一事件kernel/费用、有限时域与允许逐状态拼接的策略类。
每层比较的全部continuation payoff盒及连接线段须满足beta*span<=1，H严格递增且所有RHS处于同一声明逆域。STOP合法性及直接终值相同。
前件覆盖完整状态/动作域，不只是一次保存的signed-density点检查。

后向归纳：假设下一层最优确定策略值支配任意随机策略值。
同law替换child后，原F单调；省去非负额外gate费用也不降低值。
再用P2，本层存在纯continue动作至少同样好。直接STOP单列max。
因此无额外p约束的扩大Markov控制类存在确定最优策略。
这不是共享神经参数族必能达到的策略，也不是整个episode扁平leaf law的一次风险评价。

每状态有固定线性K_s时，把本层动作集换成V(K_s)，得到有限全局DAG。其策略每状态可选择一个混合顶点；执行时仍须真的按该混合采样并支付同事件成本。
约束跨时间耦合时，必须扩展state（例如剩余硬预算或明确的约束充分状态）使策略类可拼接；每节点独立选K_s不足以保证原跨时间约束。

## P8. 严格区间与可执行见证接口

同一context、参数代、费用合同和continuation代固定后，每个可行顶点v保留：
1. 完整联合事件索引(a,omega)、精确概率v_a P_a(omega)、next state与同事件cost。
2. 完整child区间L(s'),U(s')、共同盒/单调前件及原F端点包围。
3. 同一个H/r目标的严格continue区间[L_v,U_v]及全部数值误差/源身份。
4. 直接STOP的独立区间[L_G,U_G]。

若lower child来自同一可拼接已构造子策略，upper child包含最优子值，则
L_s=max(L_G,max_v L_v)，U_s=max(U_G,max_v U_v)
同时给出可行策略下界与最优上界。
按固定次序选择达到最大lower的动作并继承对应child策略，可得真实有限策略见证，
regret<=U_root-L_root。区间中点没有这个见证保证。
共同setup独立经H_setup的严格包围，不并入直接STOP。

实现可先对同H的全部continue RHS求max下/上，再调用一次共同H逆区间，因为H递增。这不适用于动作各有不同H，也不能使STOP先进入H。
每次H失败或宽度未达标都保留未决；不能以保存机器值进入预定严格带作为PASS条件。

一般非线性控制域A若有真正统一的
|Q(a;W)-Q(a';W)|<=omega(d(a,a'))
覆盖全部声明continuation盒，有限rho-net的最大严格upper加omega(rho)可作连续动作上界，最大可行lower给部署见证。
缺少该模数时只声明有限菜单最优。所有额外模型forward、风险/H、搜索与planning成本另计；完整离线表不等于在线免费获得全部动作价值。

## P9. 本批最小实现边界

新增参考仅做n<=4有理线性可行域完整顶点枚举、固定成分law展平及已给严格动作区间的最大值/见证选择。它不导入Torch，不求sqrt/H，不采样、不修改参数。
R381自由simplex的顶点本来就是现有合法FixedMask，因此不要求重跑旧模型或scalar菜单。
未来增加线性约束时才需要新混合顶点风险评价，源/输入/预算预先冻结后由Root决定一次执行。

完整枚举完成与合法输入但预算/位宽拒绝分开。接收的严格区间是外部合同，不由普通浮点或旧80步残差自动生成。
完整identity、全DAG拓扑、H域/单调盒和实际算力归属由既有owner及严格后处理负责。

本层R381控制是mask-law，不能借用固定law线性exposure的FW全局凹优化结论。若目标导致随机路由退化为确定动作，应保留结论；不通过改变偏好、伪造配对数据或加入未声明奖励来制造活性。
