# 有限完整历史 variance-F / affine-H 参考核

状态：SOURCE_ONLY。没有导入、AST、候选/参考/模型/H/provider执行。本包构造一个可拒绝的有限历史数学子类，不修改原R381冻结源码，不把人工例命名为真实生成结果。

## T0. 目标、单位与原R381的区别

固定
\[
 F_{\beta,\delta,p}(Y)=\mu-\beta\delta
 \bigl(\sqrt{1+\operatorname{Var}_p(Y)/\delta}-1\bigr),
 \quad \beta\ge0,\quad\delta>0.
\]
本核只实现 \(H(v)=s v,\ s>0\)。continue算子为
\[
 T^{a,M}W(h)=
 \frac{F_{\beta,\delta,p^{M}_{h,a}}
       ((\gamma_i^M W(h_i)-c_i^M)_i)
       +\delta r_{h,a}^M}{s}. \tag{T1}
\]
STOP是直接终值，不额外除s、不经过selector tick。终端历史的终值对两策略相同。

实际R381的H为 \(a v+b\log\cosh v\)，不是本线性H；本核始终输出actual_R381_nonlinear_H_supported=false。固定例beta=1/4、delta=1或4、s=2是有意构造，不沿用实际训练binary64参数作为相同数值目标；也不继承原Profile的delta下界、Tensor/log/support/rate等机器准入。未来非线性H需独立逆包围和统一斜率，而非把80步机器残差当本核证明。

每个M是同一冻结真实条件模型：给出所有完整可观察历史上的联合事件概率、折扣、费用、率和终值。每个事件已解析全部相关随机性；给定M和事件i，c_i、gamma_i及其后继身份是确定的。cost Band表示跨模型/数值不确定性，不能把原子内未解析的随机费用当作常数。尤其单原子shortcut只适用于真实law确为单原子。

时钟、tariff、epoch、objective标识在输入中固定，但字符串一致本身不证明物理来源或可观察性。输入模型必须覆盖候选能到达的所有历史，含基准概率为0的分支。一个模型M可跨节点耦合；本核不假设局部不确定集合独立可实现，也不宣称矩形鲁棒问题的精确解。

## T1. 可验证的全域闭包

每个历史h声明闭区间I_h。每个continue action的全child-domain净payoff盒
\[
 [\gamma_i]\,I_{h_i}-[c_i]\subseteq[A,B],\quad D=B-A,\quad\beta D\le1 \tag{T2}
\]
用四端点乘法检查；gamma∈[0,1]，cost≥0。该门覆盖基准、候选及其连接段，不能只检查保存incumbent或最终选择动作。

固定p时
\[
 \frac{\partial F}{\partial y_i}
 =p_i\left[1-\frac{\beta(y_i-\mu)}{\sqrt{1+v/\delta}}\right].
\]
(T2)给每个密度因子 \(q_i\ge1-\beta D\ge0\)，且Σp_iq_i=1。因此F在该盒保序且平移等变；在逐点min/max常量之间，
\[
 \min_i y_i\le F_p(y)\le\max_i y_i. \tag{T3}
\]
允许p_i=0；不需要正下界。beta D=1允许非严格保序，不能强行声称正传播系数。

admission用(T3)与rate区间检查每个continue的粗像
\[
 [(\min_i\underline Y_i+\delta\underline r)/s,\,
   (\max_i\overline Y_i+\delta\overline r)/s]\subseteq I_h.
\]
所有STOP/terminal Band也须落在I_h。按有限深度归纳，所有可行策略的值同时落在这些域；故后续比较的整个连接段受(T2)控制。粗像可能拒绝实际合法但较紧的域，拒绝只表示当前充分前件未成立。

完整history prefix按(action,observation)追加；每个非root节点恰有一个父边，所有后继必须存在，预算与spending/reservation逐边匹配。没有把隐藏历史合并成相同信息状态。若实际只观察压缩state，须另证明共同条件law或全cell一致包围；单个FULL_OBSERVABLE_HISTORY声明不完成该桥。

## T2. 不确定概率与折扣的安全数值包围

概率集合为各p_i区间与Σp_i=1的交。每个true M的联合坐标必须落入它；相关性可令真实集合更小。对给定线性系数，先装lower mass、再按系数排序分配剩余mass，是该盒/simplex交的精确LP极值。零宽坐标、零概率、并列系数均允许。交换论证：若较优系数尚有余量而较劣坐标仍有可移质量，转移同量不会恶化目标；迭代得到排序填充解。

给定各事件payoff区间，分别对事件lower/upper做LP得均值带[\mu_L,\mu_U]；对区间平方做LP得二阶矩带[m2_L,m2_U]。设[\ell_\mu,u_\mu]是整个均值带的平方像，则
\[
 v_L=\max(0,m2_L-u_\mu),\qquad
 v_U=\min(D^2/4,m2_U-\ell_\mu). \tag{T4}
\]
每个true law满足m2−mu²=Var。由(Y−A)(B−Y)≥0得Var≤(mu−A)(B−mu)≤D²/4，故(T4)有效。分别取极值可能无法在同一M达到，因此通常保守；本核不声称精确优化非线性F。若v_L>v_U则拒绝不一致。

对 \(z\ge0\) 和整数b，令
\[
 k=\operatorname{isqrt}\left(\left\lfloor
 z_{\rm num}2^{2b}/z_{\rm den}\right\rfloor\right).
\]
核验
\(k^2z_{\rm den}\le z_{\rm num}2^{2b}<(k+1)^2z_{\rm den}\)，
得到向外带[k/2^b,(k+1)/2^b]；平方恰等时上端取下端。保存scaled integer、quotient、k和两平方关系。候选使用stdlib isqrt；独立固定资格参考用整数二分，不调用候选root helper。

取psi的向外带后，
\[
 F\in[\mu_L-\beta\delta(\psi_U-1),
       \mu_U-\beta\delta(\psi_L-1)]. \tag{T5}
\]
再与(T3)相交，加入delta*rate并除正s。若beta=0，直接均值；若真实law只有一个事件，概率约束强制p=1，F恒等于该事件payoff，成本参数的跨模型区间不会产生额外随机原子。未解析随机性不得使用此分支。

不确定gamma与负continuation先用四端点乘法。只有后面的child gain已证明非负时，才可在传播lower中用gamma.lo；这两个阶段不能混用。

## T3. 相同核下的基准与严格切换

固定基准πF在所有历史有定义。对其从叶到根传播(T5)，得L_F≤V_F^M≤U_F。所有动作以同一组基准child带计算Q带。仅当某动作
\[
 \delta_h=L(Q_a,V_F)-U(Q_{\pi_F},V_F)>0 \tag{T6}
\]
时切换。选最大已证margin；正margin并列按输入动作顺序。否则保持同一基准动作并置delta=0，不能从两个重叠数值带相减推零。

这里“同一”包括真实条件law、费用、时钟、信息和epoch。若新增selector/观察/验证开销未计入，fallback并非原operator，不能继承delta=0。本核输出unmodeled_selector_cost_supported=false；它不执行策略，也不替未知开销作零假设。

对同一M，先由(T6)、固定核的保序性和后继归纳证明 \(V_+^M\ge V_F^M\)。设d_i是真实非负后继提升。沿连接段积分导数：
\[
 T^a(V_F+d)-T^a(V_F)
 \ge \frac{1-\beta D}{s}\sum_i p_i\gamma_i d_i. \tag{T7}
\]
设k=(1−beta D)/s，terminal的G=0，STOP没有后继项；其余定义
\[
 G_h=\delta_h+k\min_{p\in\mathcal P_{h,\pi_+}}
                         \sum_i p_i\underline\gamma_i G_{h_i}. \tag{T8}
\]
则对每个true M，\(V_+^M(h)-V_F^M(h)\ge G_h\ge0\)。本核使用(T8)，不借用affine NDU的原p*gamma传播。s可以小于1；这是有限深度结论，不要求或声称无限期收缩。

各节点LP见证可不兼容；(T8)仍对每个M逐点保守成立，但不能把下界称为某一矩形对手的精确最坏值。候选策略的数值带另作一次固定策略包围，用来核对下界未超出可能差额；不把其宽度当已知真实值。

## T4. 共同setup与新增费用

Setup是历史递推之外单独声明的同一单原子零rate变换：
\[
 S_F=(V_F-C)/s,\qquad S_+=(V_+-C-E)/s. \tag{T9}
\]
同一M内C是两策略共同的已声明费用；E是候选额外费用，0≤E≤E_U。因此
\[
 S_+-S_F\ge(G_{\rm root}-E_U)/s. \tag{T10}
\]
本核也给安全差额upper=(U_+−L_F−E_L)/s。只有(T10)>0才报告条件净改进；若upper<0，明确报告该额外费使候选更差。

C可以跨模型不确定，但在每个模型内必须共同。该层的F是确切单原子identity，不是把随机setup费用区间当作已经解析的概率law；它没有借用(T2)来处理宽费用带。全局[A,B]门覆盖每个历史continue的风险payoff盒；单原子setup另外使用全实数的代数恒等式。若setup具有未解析随机性，必须先扩联合事件并重新证明其净盒，当前Setup接口拒绝这种语义的适用声称。

本函数仅做值比较，不执行activation，也不把已经发生的费用撤回。若selector费用在fallback之前已经付出，必须按实际两个operator的费用差建模，不能把“拒绝切换”解释成退款。逐事件开销应进入对应cost而非事后随意移到共同setup。实际R381规划次数可能随策略不同，不能只凭同一CostContract称C共同。

## T5. 必需反例与固定20菜单

P01重现已发表主稿反例：两child的基准为(-1/2,-1/2)，左child直接STOP可升至-1/4，右不变。root各1/2，beta=1/4,delta=1,H=2u。真实root提升
\[
 (12-\sqrt{65})/64\in(15/256,1/16).
\]
本核(T8)给15/256；直接套p*gamma得到1/8错误，仅除H得到1/16仍过高。该例不是实际训练H系数。

|ID|用途|预声明root G|root动作|
|---|---|---:|---|
|P01|上述非线性父节点|15/256|CONT|
|P02|beta=4，beta D=1|0|CONT|
|P03|beta=0的精确极限|1/16|CONT|
|P04|单原子负payoff，gamma∈[1/2,1]|0|F|
|P05|p∈[1/4,3/4]，gamma∈[1/2,1]的后继改进|29/2048|CONT|
|P06|终值(-3/4,0)与同事件费用(1/4,0)，概率盒重叠|0|F|
|P07|P01加共同setup C∈[2,3]|15/256|CONT|
|P08|P01再加候选额外费1/16|15/256|CONT|
|P09|delta=4，保留原beta*delta参数化|15/256|CONT|
|P10|STOP=-1；同终值WAIT经H给-1/2|1/2|WAIT|

P02真实提升仍正，但统一传播因子为0，因此不保证根strict positive；这不是执行失败。P05的D=3/8、k=29/64，左后继G=1/4，最小p=1/4和gamma=1/2给k*(1/32)=29/2048；独立参考保存8个p/gamma角点的基准与候选直接中央矩。P07 setup后的净lower为15/512。P08为-1/512，且差额upper<0，拒绝净改进。P09真实提升为(18−sqrt257)/32。P10只有不同clock/operator导致的负值递推变化，没有输出质量改善。

10个精确拒绝：R01 beta D>1；R02 delta=0；R03 s=0；R04 beta<0；R05概率盒无单位质量；R06全child-domain payoff越界；R07父域不闭合；R08完整history身份错；R09基准动作缺失；R10 bool精度。菜单及exact message在cases和资格器固化，不靠失败后删例通过。

静态预声明：20 candidate entered、10 returned、10 expected refusals；正常分支58 backup记录、28 gain记录、8 candidate isqrt。独立参考28次直接逐事件中央矩计算、18次100-bit整数二分root；每root≤112轮。资格器按精确整数平方复核候选root，不使用候选区间函数作为自己的参考。三个概率样本只作为有限交叉检查，连续概率盒的有效性来自T2–T4证明。

## T6. 资源、拒绝和保全边界

候选每次≤128历史、每历史≤8动作、每continue≤8事件、深度≤6；各输入有理数≤256bit，工作整数≤8192bit，checked arithmetic≤200000。id≤64个可打印ASCII字符，预算≤10^6，sqrt精度整数0..128。位数门后的中间乘法至多由有界操作数形成，可能先分配一个有限较宽整数再拒绝，不宣称零临时分配。

这些是算法拒绝界，不是所有结构合法输入都必在物理时间/内存内完成的保证。资格菜单是小型固定子集。报告逐backup/LP/root保留已完成字段和当前STARTED行；故障后保留primary exception、当前history及caller-owned journal。不声称每次Fraction内部gcd都有逐指令trace，也不承诺无外部owner时的磁盘崩溃保全。固定资格器的case input、candidate attempted/returned、异常和参考前缀在caller-owned report中先挂载；文件/进程生命周期由后续独立owner负责。

本SOURCE_ONLY交付没有提供可直接派发的模型/云请求。必须由Root审完源码后另冻实际owner及源身份，再执行唯一有限资格。若未来数据需要超过帽或更换H、信息、epoch、费用、支持集，必须新合同，不放宽本门或借旧PASS。

## T7. 范围与后继

本轮增量是可检查的全历史闭包、variance-F安全区间、非affine gain因子、共同费用净界与精确拒绝菜单。占用恒等式、原canonical桥及单调传播定理已在先前完整主稿中，不重新算作新理论发现。

缺真实score/kernel/信息/机器桥时，本核最多为DECLARED_MODEL；它不能接受真实生成器、证明全NN全局最优或把宽界重叠命名为正收益。真实R381非线性H的后继可以从同一实数lift的全局斜率a±|b|构造保守逆包围，再单独资格；当前源码没有实现或运行这一后继。
