# 固定图 NDU 到动态最优输出组合：有限步长、fuel 与可实施训练

状态：SOURCE_ONLY_CONDITIONAL_THEORY，bb65作者稿的独立修订。作者 /root/ndu_theory_resume。本文无新数值、采样、模型、训练、H、云或项目执行；actual=null，root_final_review=null。完整保留旧bb65及更早07d689草稿；本版只创建可审阅文字与 Git blob，不改变任何旧源或 ref。

## 0. 本次增量、已读依据与目标身份

先前固定 main fc44989916a2832869db235845924ad403825b2d 的训练审计保持原字：REPORT_ZH.md blob 91bde69f8fa4b4107b93a39649671eddd688b1c6，完整44件索引 aa33261c19a0aefdc644cae2c38b7552c00e211f。该实际路径固定128经验原子、logits=0、rate=0，已训练 encoder/recurrent body/decoder/context head 的 continuation 路径；底层 implicit backward 已有 value、logit、rate 三项。不能把合法固定 p 目标说成漏了概率梯度。

本次新增已全文读 main ecbec8d2b56780f706d6e0d5b44fc528086f6700 的 law_constrained_ndu_training_v2：
正文 blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e；
独立审阅 blob 59230369ec0fe9c7f09d8d6877f21c69de7022f6。
它们已经区分物理 P、预测 Q、执行策略，给出完整分析信息流下的校准、缺失补全和真实改善门。本文不重复宣称这些是新发现；也未重新核其未读 basis 全包、统计数据或任何新 actual。

本文补上的是控制对象、Stop/Reset/预算和共享训练参数之间的精确连接。选定的新规范模型名为
ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1。
它使用概率约束 G+、单独 flow 折扣和固定外部任务期望。它不是 fc449 的一次 pooled H^{-1} 目标，也不是 main V2 显式 clip/H^{-1} 目标的静默替换。第11节给合法适配边界。

## 1. 请求、完整状态与有限可观察控制

外部请求集合 X 有限，mu_x>=0、sum mu_x=1，在一轮比较之前固定。输入 x 可能是单请求的多模态观测；未配对的图像和语音两个数据集不能仅因合并batch就被称为同一联合请求。

冻结生成参数 vartheta，包括 input encoder、各模态生成动力学、decoder、受控采样协议及所有共享参数。初态为
s0(x)=E_vartheta(x,initial_metadata)。
encoder 是产生请求内初始表示的物理程序，不是自动赋予其 latent Markov 充分性的名称。

一个状态 s 至少包含决定未来合法动作、费用、条件结果与质量所需的：当前四模态 latent、cell记忆、已生成raw/output、已提交且不可撤销的prefix、已发生的可见历史、剩余资源预算 b、实际相关clock/phase、剩余flow数 n及reset fuel k。n属于0..N，k属于0..K。原子label、来源和噪声协议属于转移身份。若某字段被压缩或省略，须有准确同态/充分性证明，或另记其误差；编码器初态不能代替之后的预算、fuel与已提交历史。

严格有限的实现有两种：使用事先封闭的有限状态集，或保留有限初始请求、有限动作、有限结果和有限N/K所生成的完整历史树。后一方法不要求真实latent取值离散化：固定vartheta后，有限树中可能出现的实际张量仍只有有限多个。不能把这个有限展开的事实升级为无限自然输入的有限充分状态。

控制器只使用结果出现前可见的信息 O_t 选择动作。终端目标、未来质量、未来child及未揭示标签不能成为在线actor的输入。离线评价/训练可以使用它们，但必须与部署输入隔离。数据校准使用main V2更强的完整分析信息流 F_t；O_t子集F_t不授权控制器读取隐藏结果。

## 2. 一项动作同时指定物理生成和资源配置

每个可见状态有有限、非空的动作集。Stop始终可行，必要的emit资源须预留；预算不足时不能假装免费完成新生成。动作有三类：

Stop：立即提交当前已有结果，取得真实预声明质量 g(s)，支付一次c_stop(s)，退出；不再给它补零费用虚构flow。

Flow：a包含实际计算份额u、输出exposure alpha、路由/模态mask、当前commit规则和固定物理时长h。alpha与u是不同对象。将alpha写在日志里不会使它成为真实转移；必须进入各生成器的实际输入或共同驱动及其后继状态。零份额是否仍需固定启动费由合同定义；未选模态的旧状态/output如何carry也必须明确。

Reset：z属于有限注册集合，真实执行R_z(s)，fuel严格降至少1；不恢复n、已花预算、已提交prefix或已付费用。R必须说明哪些cell/cache/raw/output保留、哪些重置；不能只写“回初态”而漏掉共同W、时钟和原输出。本文明确允许n=0时继续使用剩余reset，再Stop，形成有限终端包络。若真实profile禁止terminal reset，须删除该动作并登记另一profile，不能混用原结果。

对Flow，完整联合原子i的物理记录是
(p_i, s_i, r_pre, r_post_i, c_pre, c_post_i)。
p_i是当前state/action下的联合结果概率，sum p_i=1；四模态相关性包含在这个联合law内。本规范明确要求全部资源扣减r_setup、r_pre、r_post_i、r_stop、r_reset逐坐标有限且非负；全部效用费用c_setup、c_pre、c_post_i、c_stop、c_reset有限且非负。质量g可正可负，但须有有限界。r为预算扣减向量；c为效用单位费用，可由预声明非负价表乘真实资源构成；这不把资源单位与效用单位混为一谈。已知开始费用c_pre在当前点扣，结果相关结束费用c_post_i属于同一结果。合法动作要求每个正概率结果满足预算和可达Stop条件。预算只减真实未折扣资源，绝不把“剩余预算”再次作为费用扣除。若另研究补贴或signed cost，必须另给相应不变域，不能沿用第6节的非负费用上界。

这里的物理预算是一次请求内的控制约束；训练器评估候选所耗的研究/机器预算另记。拒绝候选也花资源，但是否计入单请求目标必须事先另定义，不能临时重写目标。

## 3. 规范风险算子：概率约束和零概率

固定h>0、beta>=0，p属于有限simplex。定义
d_p(q)=sum_{i:p_i>0}(q_i-p_i)^2/p_i，
并要求p_i=0时q_i=0。令

Gplus_{h,beta}(p,v)
 = min { q dot v + h beta - h tau :
         q>=0, sum q=1, tau>=0,
         d_p(q)+h tau^2<=h beta^2 }.                         (1)

beta=0时唯一可行q=p、tau=0，故Gplus=p dot v。beta>0时可行集紧且非空，最小值存在。最优tau不能为0：将边界q向p混合epsilon，目标线性项只变O(epsilon)，而可增加tau产生严格负O(sqrt(epsilon))改进。因而最优位于球的严格内部（指q的chi-square半径严格小于h beta^2）；消去tau后的惩罚严格凸，最优q唯一。

由(1)对每个概率q的仿射形式直接得到：Gplus对v单调、现金可加、凹，且
|Gplus(p,v)-Gplus(p,w)|<=||v-w||infinity；
min v <= Gplus(p,v) <= p dot v <= max v。           (2)
下界用惩罚h(beta-tau)>=0，上界取q=p、tau=beta。此结论全空间成立，包括零名义概率，不依赖signed moment在盒外的非法保序。

当原moment最优权重
q_i=p_i[1-beta(v_i-m)/sqrt(1+Var_p(v)/h)]
非负时，(1)恰等于
G0=m-h beta(sqrt(1+Var_p(v)/h)-1)。               (3)
若值盒宽D且beta D<=1，则非负性有保证；反之不能把(3)当成全域单调算子。本文采用(1)是显式目标选择，不把不同目标的旧actual改记为此目标已通过。

## 4. 完整 Bellman 定义：费用只付一次

gamma=(1+rho h)^(-1)，rho>0；令kappa=gamma<1。质量有限，费用与资源扣减满足第2节的有限非负假设，资源与动作身份冻结。设S(s)=g(s)-c_stop(s)。

V*_{n,k}(s)=max{
 S(s),
 max_{z in Reset(s,k)}[-c_reset(s,z)+V*_{n,k-1}(R_z(s))],
 max_{a in Flow(s,n)}[-c_pre(s,a)
      +gamma Gplus(p_{s,a},
          (V*_{n-1,k}(s_i)-c_post(s,a,i))_i)]
}.                                                        (4)

fuel一次下降多于1时用实际k'；空动作集不参加max。n=0删除Flow，k=0删除Reset。因此V*_{0,k}是从k=0向上求得的terminal reset包络。Reset即时、不乘flow折扣；它仍支付真实点费用。

开始费用、结束费用、Stop费用、Reset费用各出现一次。随机结束费用不能用E[c_post]在风险外替代：
Gplus(p,Vchild-c_post)一般不等于Gplus(p,Vchild)-E_p c_post。
若结束费对全部原子相同，现金可加才允许从Gplus移出，但仍保留gamma。相同费用放在flow折扣内或外是不同模型。

初始setup费用也只支付一次：
J*(vartheta)=sum_x mu_x[
 V*_{N,K}(s0(x),b0-r_setup(x))-c_setup(x)]。            (5)
本稿外部是固定mu的期望。若业务希望初始风险层Gplus(mu,Vroots)，必须另登记目标和初始q种子，不能只改反向权重。未知费用为null，不能按0进入(4)。

固定完整策略pi的值V^pi把(4)的max换成pi所选项；所选Flow的全部child必须来自同一pi的own值。最佳动作的候选upper不能冒充这个policy自己的upper，反之own upper不能冒充全动作最优upper。

## 5. 有限展开的存在、验证与任意历史策略

rank(n,k)=n(K+1)+k。每Flow使n下降，每Reset使k下降，所有边严格降rank。有限请求、动作、原子与rank使完整历史图有限。

定理1：在上述有限合同下，(4)唯一决定全部最优值，有限动作argmax可取得；固定并列次序给出一个可执行的非预见反馈表。它支配每个允许的历史依赖策略，并有一个反馈策略逐状态达到这些值。

证明：rank最低处只有Stop。归纳假设所有更低rank的最佳值支配相应策略值。任何历史策略在当前可见历史选一个合法动作；其每个child值不超过已归纳的最佳值，(2)和gamma>=0保证该动作值不超过(4)。选择(4)的argmax并在所有更低rank继续同样选择，实现等号。这里可见状态若是完整历史，历史依赖策略已包含；压缩state时必须先有合法Markov/信息充分性条件，不能用隐藏真状态的最优表代替可观察actor。

对于(1)，也可将同一有限树解释为：控制者先选a，价值对手随后在该行选(q,tau)，再进入后继；对手逐历史选择且惩罚h(beta-tau)保留。这是valuation的矩形鲁棒表示，不宣称q是物理抽样law。若共享不确定参数限制对手行与行不能独立选择，逐行最小化是一个放宽后的保守模型，不能再称原耦合参数对手精确值。

有限路径已防止Reset Zeno；所有费用和Stop时点可逐路径核。证明不要求reset先于所有flow，也不允许reset清空已发生工作。

## 6. 同层循环扩展：加权收缩命题的完整条件

以下扩展覆盖固定h、有限state/action、同层允许循环的情形；它不自动证明真实无限状态系统满足条件。设D为有限维空间中的同一非空闭长方体（也允许D=R^d），每个状态i的每个合法action都将D映入对应的坐标区间D_i，因此全部完整策略Tpi和max Bellman T都在D上自映射；每个Flow只读取本fuel或更低fuel，单调，sup范数Lipschitz<=kappa，且0<=kappa<1；空Flow集合可以取kappa=0。每个Reset以单位系数读取严格较低fuel的值；Stop为固定标量。动作集/合法mask不依赖正在求解的值数组。这里D是值数组域，K始终表示reset fuel上限。

c=1/(1-kappa)，w_i=fuel_i+c，C=K+c，
||v||w=max_i |v_i|/w_i，alpha=1-1/C。

定理2：T和每个Tpi在该加权范数中均为alpha收缩，故各自有唯一固定点。
证明：同fuelFlow的输入差不超过w_i||v-v'||w，其输出除w_i后<=kappa||v-v'||w；更低fuel亦不增加该界。Reset至j有w_j<=w_i-1，故比率<=1-1/w_i<=1-1/C。Stop差为0。kappa<=alpha，因为C>=c。有限max的差不超过各动作差的最大值。D闭保证完备，收缩迭代给存在和唯一性。

关键域条件：D=[0,1]、Stop=0、Flow(v)=v/2-1时，max Bellman在D上恒为0，但始终Flow的固定点是-2，不在D。这是精确纸面反例，没有运行。只有“最优max结果留在D”不够；任意固定次优policy可能跌出D。若用signed G0，必须证明每个相关Tpi也留在其合法保序域。不能借Stop托住最优值后把次优policy也宣称在盒内。本文规范Gplus在全R^d单调，可直接取D=R^d；若实现有clip，clip必须是目标的一部分，且也需要检查同一完整映射的自映射条件。

更紧残差界无需尝试v±epsilon w越出D。令V=TV、v在D、||Tv-v||infinity<=epsilon；按fuel层记e_k为该层最大|V-v|，e_<k为较低层最大误差。由动作Lipschitz，
e_k<=epsilon+max{kappa e_k,e_<k}。
若e_k同时大于c epsilon和epsilon+e_<k，两项都严格小于e_k，矛盾。故
e_0<=c epsilon，
e_k<=max{c epsilon,epsilon+e_<k}<=(k+c)epsilon，
因此 ||V-v||infinity<=C epsilon。                (6)
同理适用于Tpi。这一证明不需要域对上下平移封闭。

若policy满足0<=Tv-Tpi v<=sigma逐状态，则
||Tpi v-v||infinity<=epsilon+sigma，
从而
0<=V*-Vpi<=C(2epsilon+sigma)逐坐标。             (7)
第二个不等式是误差界，不是宣称每个近似greedy步骤都实际改善。

唯一方程解还须连接明确的无限期目标。对于本稿有限state、有限非负费用的Gplus-gamma规范，设S_min/S_max为全部Stop值的界，cF=max_{s,a,i}(c_pre(s,a)+gamma c_post(s,a,i))，cR=max_{s,z}c_reset(s,z)；空费用集合取0。这些量有限且非负，令
L0=min{0,S_min,-cF/(1-gamma)}，L_k=L0-k cR，U=max{0,S_max}。
则每个完整policy在各fuel的盒[L_k,U]内自映射：Flow下界为gamma L_k-cF>=L_k；由c_pre,c_post_i>=0，上界不超过gamma U<=U。Reset下界由L_(k-1)-cR=L_k控制，上界由c_reset>=0保证不超过U；Stop亦在盒内。这是全policy不变盒的实际证明，未借最优Stop替次优policy托底。若一次Reset下降多级，L_child-cR>=L_parent仍成立。所有层强行共用[-M,0]通常不能容纳付费Reset；本稿使用分层下界，不删除费用。非负费用不是可省略的行文：若gamma=1/2、Stop=0、c_pre=-1、c_post=0，始终Flow的固定点为2，不在按上述形式得到的[0,0]中。该反例保留为旧bb65只写“有限费用”的修订依据。

定义无限期own NDU为m次决策截断、任取该盒内终端数组的嵌套极限。任何未停止路径的m次决策中至少有max(m-K,0)次Flow，所以两个截断终端的影响最多为gamma^max(m-K,0)乘共同盒宽，均匀趋零；极限与截断终端无关。有限前缀的max支配任意非预见历史策略，统一尾界允许取极限并与有限前缀sup比较。argmax反馈满足Tpi V*=V*，其own极限由唯一性等于V*。因此在这些Markov/信息/有界费用假设下，T的固定点确实是所定义无限期控制值；单独Banach定理没有替代这一步。无Stop的无限Flow路径以此极限计值，并非强行声称有限时退出。

固定Stop的Bellman映射一般不现金可加；gamma<1也改变共同平移系数。max_a也一般不凹。这里只使用各动作的单调和Lipschitz，不把Gplus的现金/凹性错传给整个Bellman。

## 7. 精确策略改进、并列和神经可表示性

在定理2条件下，令Vpi为精确own固定点；选piplus使T_piplus(Vpi)=T(Vpi)。因为T(Vpi)>=Vpi，单调迭代T_piplus从Vpi开始递增并收敛到V_piplus，故V_piplus>=Vpi。若某处Bellman余量严格正，新值在该处严格增大。

有限策略类中，若当前动作仍为max则保留它；否则以固定次序选严格更优动作。只在存在严格余量时继续。每次至少一个状态严格改善，不能重访已出现的policy；至多经过有限多个完整策略后停在TVpi=Vpi，因而全状态最优。任意换tie可以造成policy标签循环；预算耗尽必须HOLD，不承诺这个有限但可能巨大的界适合现实算量。

该结论针对每个状态可独立选合法动作的矩形policy类。若policy必须由一个共享actor实现，Bellman表仅提供该类的上界，除非给出可表示性证据。对于以(phi(s),合法mask(s))为实际可见输入的查表actor，全状态最优的精确条件是：每个同phi且同合法mask的类，存在一个共同最优动作；选择该动作即可，必要性来自同一输入只能输出同一动作。若mask已是phi的函数，这也就是phi输入的条件。

严格phi-only、不能读取也不由phi确定mask的actor则必须按phi本身分组，并要求公共动作在类内全部mask中合法且最优。反例：同phi的两状态分别只有{Stop,a}和{Stop,b}可选，各自a/b值为1、Stop值为0。按(phi,mask)分组的查表可同时最优，严格phi-only却只能共同选择Stop，不能同时最优。本反例仅纸面，没有执行。真实共享masked logits仍须其完整有限不等式门，不能把任意pair-input查表的可表示性直接转给它。

仅初始最优的要求可弱于全状态最优，未访问状态不能按全状态标准强行算gap；在风险权重为0的分支上也不能无条件反推严格必要性。

不同feature并不保证线性可分。例如feature(1,x), x=-1,0,1，目标动作A,B,A；两个线性score的差在0等于两端平均，不能两端严格为正而中点为负。必须检查真实共享score的完整有限可行不等式，而非只检查feature字符串不同。

一个合法的最小信息修复是保留可观察的budget/fuel/已提交标记，而不是把最优标签塞进特征。若两个同初始encoder状态仅因可见标记b=0/1而需相反动作，score_A=1-2b、score_B=2b-1可以实现该有限分离；这不证明该标记足以覆盖其余全部状态。

## 8. 不完整展开、模型误差与同目标改善门

对固定theta、同一费用和外部mu，完整动作Bellman给最优upper；执行policy的own lower给真实可行lower。未展开动作不得直接删掉后仍宣称全动作最优。必须给未展开后继合法包络，保留所有可行Stop/Reset/Flow，或只称受限子图最优。shared actor下的lower还须证明该policy实际可执行。

在有限N/K图，若每节点完整Bellman残差绝对值<=epsilon，则递归误差不超过
C_NK epsilon，其中 C_NK=K+sum_{j=0}^N gamma^j。   (8)
证明：一条影响路径至多K个单位reset、N个gamma flow及末端Stop误差；将reset放在折扣前只能增大非负误差权重，得到(8)。也可按n/k逐项归纳。对于不同误差，保留节点递归
E_nk<=epsilon_nk+max{gamma E_(n-1,k),E_(n,k-1),0}，
不把所有实际早Stop节点填成固定深度。若Stop终端精确，可删除对应末端误差项。

条件law来自预测器时，采用main V2已经证明的行集合及共同事件；Q落在置信集合内不意味着TV误差只有一个epsilon。缺失质量alpha和距离d(Q,C)必须保留，通用界是min(1,epsilon+alpha+d)，仅有Q属于epsilon邻域时为min(1,2epsilon+alpha)。同一capture多读数不自动增加独立样本数；候选生成版本变化也不自动继承旧条件law证据。

本模型可以直接用不确定性集合求每个Flow的inf/sup，从而传播own与全动作上下界；无需将统计不确定性行间独立当作前提。若使用点预测和统一局部算子差delta，必须将后置费用也纳入：law误差的值域约束针对实际risk输入(Vhat_child-c_post)_i，而不只是Vhat数组本身。费用误差另按真实内/外位置计入delta。在这些全部动作行条件下，(6)的参考数组论证给两个模型最优值差<=C delta。对预测模型精确最优policy，真实own对同一参考数组的残差也<=delta；同law连接使用Gplus的全域1-Lipschitz，所以无需再假设真实次优own留在该参考盒，得到真实policy regret<=2C delta。预测sigma-greedy时为C(2delta+sigma)。这些delta是全部使用动作行上的有效界，不是训练平均loss。

最后的真实改进门为
L_new^own > U_old^own。                            (9)
如果候选只评了冻结hard payoff的surrogate，必须减去已证明的hard漂移界再用(9)，或实际重评分。候选方向、模型拟合loss、FD吻合、q/psi恒等式都不替代(9)。没有严格间隔就是HOLD。

## 9. law 与 value 的全导数：固定图只固定结构

这里固定可微policy分支、原子label、合法mask及有限图结构，参数vartheta仍可同时改变encoder初态、真实中间state、子值和条件概率。若hard decoder/argmax/topology/动作切换，以下是条件导数；完整硬目标须另有局部稳定或实际候选门。

beta>0时可将(1)写成标量对偶。存在唯一tau>0与a，使
d_i=(1-tau(v_i-a))_+，
q_i=p_i d_i，sum_i p_i d_i=1，
sum_i p_i(d_i-1)^2+h tau^2=h beta^2。              (10)
令psi_tau(x)=x-tau x^2/2，当tau x<=1；
psi_tau(x)=1/(2tau)，当tau x>=1。
于是
Gplus=h beta+a-(h/2)(tau+beta^2/tau)
                 +sum_i p_i psi_tau(v_i-a)。       (11)
式(11)来自对q>=0的逐坐标二次极小化和tau方向的配方；原约束有严格可行点q=p、0<tau<beta，故对偶达到原值。

value导数是q；概率simplex切向导数为
d_p Gplus=sum_i psi_tau(v_i-a) dp_i，sum dp_i=0。   (12)
这是中心化可稳定代表；有限logits时
dG/dell_i=p_i[psi_i-sum_jp_jpsi_j]。
beta=0直接q=p、psi=v（可任意加共同常数），不计算1/tau。p_i=0时不读q_i/p_i；可行单侧方向使用(10)的正部密度延拓。有限softmax logits只覆盖内点，不能冒充零概率边界输入。

边界方向的依据不是假定密度连续除以p。设值宽D；最优a在[min v,max v]，且
beta/sqrt(1+D^2/(4h))<=tau<=beta。
由截断w_i=min(v_i,a+1/tau)、a=E_p w及tau^2(1+Var_p(w)/h)=beta^2可得该界。对固定beta>0，(a,tau)因此落在共同紧集，唯一优化点和(11)对p的线性依赖给出双向夹逼，推出任意可行单侧方向(12)。正部阈值允许q_i=0；它不意味着law导数为0。二阶光滑性未由这些一阶关系保证。

例：h=1,beta=2,p=(1/2,1/2),v=(-3,0)。最优q=(1,0)、tau=sqrt(3)，且高值原子的logit导数为1/(2sqrt(3))>0，而其value导数q_high=0。用q代替law cotangent会漏掉真实路径。这是纸面例，没有运行。

(11)也给law稳定性。因a在[min v,max v]、tau<=beta，最小x=v_min-a<=0处psi=x-tau x^2/2，而psi(x)<=x对全部x成立；psi单调，故其振幅<=D+tau(v_min-a)^2/2<=D+beta D^2/2。把(11)写成同一紧(a,tau)域上关于p的仿射函数的sup，再对正规化p差使用振幅×TV界，得到
|Gplus(p,v)-Gplus(p',v)|<=(D+beta D^2/2) TV(p,p')。
这里TV=1/2 sum|p-p'|，无p_min和h下界损失；该常数及稳定cotangent为已审父理论的结果，在此只给本契约所需推导，不称首次发现。

## 10. 全局伴随、encoder 与真实物理图

对规范Flow，局部child系数A_nm=gamma sum_{i:child(i)=m}q_ni；Reset child系数1；Stop无child。相同child的不同原子、同一shared node的不同父都必须累加。固定外部期望给root seed nu_x=mu_x；setup费用另减一次。

有限图的全局bar满足
omega=nu+A^T omega，
dJ=sum_n omega_n b_n - sum_x mu_x d c_setup(x)。   (13)
A沿rank严格三角，故(13)是有限反向传播。循环版本的收缩条件给(I-A)可逆，但本文新有限实验不借此冒称循环已执行。

对于Flow，在固定child scalar值的局部偏导下，
b_n= -d c_pre
 +gamma sum_i q_i(-d c_post_i)
 +gamma sum_i psi_i dp_i
 +其它显式primitive参数项。                     (14)
child值导数沿A传播；物理state/encoder/共享W的依赖通过它们真正的primitive计算图接入。若local b已反传完整child网络，又沿A加一次，就会双计。Reset的R(s)和同W origin也有真实物理导数，不能只留下scalar系数1而detach其状态路径。

可重放的一阶surrogate使用冻结value、logit、费用等种子，对同代fresh operands做点积；不能再对这些种子求导。相同数值不证明Jacobian相同，必须保持源码、weights、buffers、状态、mask、噪声、模式和原子顺序的实际身份。keep_live=False的旧结果不能被追认为仍持有可消费tape。

若基础随机数law与vartheta无关，并用真实可微重参数化产生outcome，可能仅需pathwise项；若条件概率显式依赖vartheta则还需(12)。同一分布的两种表示必须选定一致微分路径，不能重复加score和已经包含相同密度变化的pathwise项。只采一条名义路径时，未知的非线性递归cotangent不自动有无偏估计；本文合同先完整枚举有限atoms。预测Q_phi的utility梯度只提高规划模型目标，除非Q就是实际受控sampler law，不能当真实P_vartheta梯度。

本稿h/beta/gamma固定。若actor另控制它们，则profile必须另扩：signed合法域中
partial_h G0=-beta(S-1)^2/(2S)，partial_beta G0=-h(S-1)；
一般Gplus应对完整对偶/已证明profile导数求导，并加d gamma及费用时钟项。不能拿上述G0式跨非法支持域使用。

## 11. 与 main 两种已有目标的准确接口

fc449实际：一个固定128经验终端law，H^{-1} moment，logits和rate冻结。它已训练真实生成网络的value路径，尚无本稿逐状态控制图。

ecbec V2理论：F=clip_[-M,0] H^{-1}(Phi-c)，要求beta M<=1，预测叶先投影到同盒，统计law和费用有完整来源。它的条件校准及真实改善门可供本稿使用；数值算子和成本位置不能互换。

如实施main V2作为Flow adapter，必须使用其原h=1规范：Phi=m-beta(sqrt(1+Var)-1)，H(u)=(1+rho)u+lambda logcosh(u)，rho>lambda>=0。其局部child系数是chi_clip q/H'(u)，law项是chi_clip psi/H'(u)，费用项为-chi_clip dc/H'(u)；在clip内部chi_clip=1，饱和区为0，边界需方向导数约定。该原profile的kappa可取(1+rho-lambda)^(-1)，不能直接插入本文任意h。若另定义H_h(u)=(1+h rho)u+h lambda logcosh(u)，相应界才是[1+h(rho-lambda)]^(-1)，且还须另定义与之配对的风险算子、费用时钟和目标身份；这不是已读main V2原式。停止/重置另按实际规范登记，不能自动给Reset同样折扣或clip。本稿Reset未clip，child导数为1；若后继另选clipped Reset，饱和区导数是0、边界须单侧/方向导数，不能再无条件复用unit-Reset adjoint。固定Stop使整个Bellman不现金可加。

因此新训练必须绑定operator_id、cost_clock、root_aggregation和profile。对同一次比较不能baseline用pooled H、candidate用固定mu期望或Gplus-gamma，却称同目标提升。旧common U与逐模态内容作为独立保留指标，不覆盖或删去原speech不利结果。

## 12. Merton式类比的有效边界

可借用的数学形状是固定state、固定critic和同一联合噪声下的真实simultaneous exposure。先给不依赖signed支持合法性的结论：固定有限p、h>0、beta>=0；每个原子Y_i(alpha)=a_i+b_i dot alpha仿射；A为非空紧凸份额域，c:A->R为有限、凸、下半连续费用。则
F(alpha)=Gplus(p,(Y_i(alpha))_i)-h c(alpha)
在整个A上凹、上半连续，并取得最大值。证明：对每个可行(q,tau)，q dot Y(alpha)+h(beta-tau)是alpha的仿射函数，故(1)的逐点下确界凹；减去凸费用仍凹。由(2)，Gplus复合仿射Y是连续函数；-h c上半连续，故F上半连续，紧性给最大值。全A凹性来自固定p与仿射原子，并非来自把非法signed权重逐点删掉。此证明允许名义概率为0。

作为闭式特例，取固定有限噪声xi_i及其同一个p，E_p xi=0、Cov_p xi=I，
Y_alpha=w+h alpha dot m+sqrt(h)(sum_m alpha_m sigma_m)xi，
且原signed(3)的q在整个A上一致合法，则Gplus=G0并有
[Gplus(Y_alpha)-h c(alpha)-w]/h
=alpha dot m-c(alpha)-beta(sqrt(1+alpha^T Q alpha)-1)，
Q_mn=sigma_m dot sigma_n为PSD。                  (15)
右侧风险项也是凹函数，因为sqrt(1+alpha^T Q alpha)是(1,Q^(1/2)alpha)的欧氏范数。若只在逐点合法的alpha子集上使用(15)，该过滤集合并不因此自动成为凸集，不能把“目标凹”当作“约束凸”；多个离散mask的可行面之并也不自动凸。没有全A一致合法性时，应使用上述全域Gplus结论，不能把(15)当成全A的实际目标。强凹、唯一性、可微KKT与边界法锥条件仍须分别核实。sqrt二次近似的精确损失为
s/2-(sqrt(1+s)-1)=s^2/[2(sqrt(1+s)+1)^2]<=s^2/8，s>=0。

真实模态不因命名为T/I/A/V就能像财富增量自由相加：raw结构、decoder、跨模态依赖、硬终端质量、缓存和commit不可撤销性都进入实际state与joint transition。用四个分别打分的标量做加权平均，或随机挑一条kernel，不等于(15)的同时exposure。若critic非线性，均值生成元还含Hess V项；若law也随alpha变、固定启动费或hard动作边界存在，(15)的凹性和闭式解不自动保留。这个类比不调用金融定理作为本系统的证明。

## 13. 本文不提供的升级与接下来的有限验证

有限Bellman表证明的是已定义模型中的最优值；共享神经参数非凸训练没有全局最优保证。部署actor必须有可见输入、可表示性和真实执行证据。经验loss下降不提供自然总体law正确性；内部最优upper不提供own policy的实际lower；值残差不独自控制梯度误差；固定h与gamma不自动给连续时间HJB/PDE/BSDE极限。

下一有限验证的精确输入、接口、资源上界和非no-op拒绝例见IMPLEMENTATION_CONTRACT_ZH.md。它尚未实现或执行。本稿允许有条件定理，不填未来PASS，不修改旧失败/HOLD或源身份。

## 来源与阅读边界

A. 固定fc449训练审计全文blob91bde69f8fa4b4107b93a39649671eddd688b1c6；44件原Git封套索引aa33261c19a0aefdc644cae2c38b7552c00e211f。本次在runtime替换后已完整重新取回该报告。
B. global_law_gradient_v1/theory/THEORY_SOURCE_ONLY_V1_ZH.md，blob f5f94e6d42fb472644063e0b5d850631b1f8fa40；本次全文读取，其固定law/两遍/同Jacobian/梯度误差边界保持。
C. ecbec8d2下LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md，blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e，及独立review59230369ec0fe9c7f09d8d6877f21c69de7022f6，本次全文读；未将review未覆盖的basis或统计actual视为已审。
D. 本线程已审概率G+、finite-DAG/global-adjoint与law-stability结论在本稿使用处给出了所需代数/条件；本次没有重新运行其producer/reader。root提出的w=fuel+c加权收缩命题由第6节独立完整证明。
所有外部经济学表述仅为本稿明示的数学类比；没有新增未联网核实的外部实证事实或文献定理引用。
