# R381 两模态 allocation 的连续控制：统一误差界与有限候选

状态：SOURCE_ONLY 条件推导提案，等待独立复核；未运行新模型、风险/H、root solver 或 provider。目标是当前 mask-law allocation 的连续控制，不把它替换成线性 exposure，也不把自由概率单纯形的上界写成可实现最优。

## A. 固定真实控制变量与全部同事件数据

固定一个完整状态 s、context、神经参数代、latent weights/rates、同事件费用、continuation W、rate r 和原 profile。唯一控制 x=alpha_1 属于[0,1]，alpha_2=1-x。latent h 的权重 w_h>=0、sum_h w_h=1，两个有效 rate a_h,b_h 属于[0,1]，active=0 的模态将相应 rate 设0。
原始四 mask 的权重是
q_11(x)=sum_h w_h x(1-x)a_h b_h，
q_10(x)=sum_h w_h x a_h[1-(1-x)b_h]，
q_01(x)=sum_h w_h [1-x a_h](1-x)b_h，
q_00(x)=sum_h w_h [1-x a_h][1-(1-x)b_h]。
每个 q_b 都是次数至多2的非负多项式，sum_b q_b=1。

当前非终态硬预算为1或2；非法 active mask 本身概率0。预算2保留全部 mask，Z=1；预算1只再去掉11，Z=1-q_11>=3/4，因为q_11<=x(1-x)<=1/4。
预算0或ticks_left=0走原强制STOP，不套continue公式。
合法 mask 集固定为其整个控制区间上的并集：端点零质量按显式索引保留，不能改变节点或参考setup定义。
条件概率p_b(x)=q_b(x)/Z(x)，Z的严格正下界z0可取预算2的1或预算1的3/4；单active时亦可取1。

Y_b=W(child_b)-c_b固定，mask与真实child、所有相关费用一并保留。若一个mask内部还有固定噪声，可把其条件law展开，并保持相同mask概率因子。下面的有限候选多项式公式先写确定Y_b；模数定理适用于一般有界固定成分law。

当前continue r=-1/64与共同H不随x变；learned gate费按同一合同固定在各mask的c_b中。setup使用同一个已冻结reference，或另证明实际setup函数的模数/分段规则。若按策略支持重算setup，端点发生跳变，则不能直接用本稿的连续界覆盖它。

若把保存binary64数提升为有理目标，应明确正概率的精确归一化和profile目标。不能默认为浮点sum w恰为实数1；归一化造成的law变化须单独计入已有误差界。以下证明的w是已声明精确归一的目标。

## B. 条件law的统一TV模数

定义TV(P,Q)=sup_A|P(A)-Q(A)|，有限支持时等于半L1。
用同一latent、同一对Uniform耦合两个独立Bernoulli，给定h时两个x的不同mask概率至多
(a_h+b_h)|x-x'|。
混合后
TV(q(x),q(x'))<=L0|x-x'|，
L0=sum_h w_h(a_h+b_h)<=2。                                      (A1)

对同一个合法集合A，设u=P(A)>0、v=Q(A)>0，条件law满足
TV(P(.|A),Q(.|A))<=TV(P,Q)/max(u,v)。                            (A2)
证明不妨u>=v。A内归一差的L1至多
[sum_A|P_i-Q_i|+(u-v)]/u；
A外L1至少u-v，因此总L1上界2TV(P,Q)/u。除2即得。
一般测度用总变差测度作同一步估计，不能把此式套到两个不同的合法集合。

故整个[0,1]上
TV(p(x),p(x'))<=min(1,L0|x-x'|/z0)。                            (A3)
这是完整连续域的界，不依赖只看访问点的gradient或旧finite menu。

## C. 原NDU及真实allocation的全局模数

使用原F_delta(P,Y)=E_PY-beta delta(sqrt(1+Var_P(Y)/delta)-1)，delta>0。
若所有同事件payoff位于宽度D的同一盒，则
|F_delta(P,Y)-F_delta(Q,Y)|
 <=[D+beta D^2/2] TV(P,Q)。                                    (A4)
均值项由区间长度控制。方差写成inf_c E(Y-c)^2，两个最小化均值都在同一payoff区间，平方函数振幅至多D^2；所以方差差至多D^2 TV。v映射的导数beta/[2sqrt(1+v/delta)]<=beta/2，得到(A4)。这里没有将delta错误地放入TV系数。

共同H在完整相关根域H'>=m>0，全部x的RHS都在声明逆域像内。则Q(x)=H^{-1}(r+F_delta(p(x),Y))满足
|Q(x)-Q(x')|<=L_Q|x-x'|，
L_Q=(D+beta D^2/2)L0/(m z0)。                                 (A5)
若另有已证r的Lipschitz常数L_r，将L_r/m加到L_Q。改变H、kernel、payoff、费用或参数时，必须分别给其误差，不能只沿用(A5)。

D必须覆盖完整待比较continuation盒；若还用于动态后向保序，另要求beta D<=1。这个条件不自动证明H逆域；应先核完整盒的两端RHS和固定根域。
所有费用/规划成本是否已包含仍按真实合同处理，模数不是免费调用全动作价值的许可。

## D. 可停止的连续全局搜索

取有理网格x_i=i/N，i=0,...,N，N>=1。它对[0,1]的覆盖半径为1/(2N)。
对每个点取得同一真实目标的严格带l_i<=Q(x_i)<=u_i，选择达到max_i l_i的实际网格动作x_hat。
则
Q(x_hat)>=L=max_i l_i，
sup_[0,1]Q <= U=max_i u_i+L_Q/(2N)，
sup Q-Q(x_hat)<=U-L。                                         (A6)
在同一层直接STOP的合法严格带[l_G,u_G]独立加入：
L=max(l_G,max_i l_i)，U=max(u_G,max_i u_i+L_Q/(2N))。
按最大lower选择见证，不能先把STOP经continue H。

可用不均匀区间cover代替全网格：每个区间I有已评价锚点x_I，rho_I=sup_(x属于I)|x-x_I|，upper_I=u(x_I)+L_Q rho_I。
取所有cover的max upper为全局上界，保留最佳合法lower。细分upper仍可能胜过当前lower的区间；若其严格upper已<=lower+eta，可保留为已覆盖叶而停止细分，不能丢掉其覆盖记录。
只要cover完整、所有带有效，预算耗尽时仍返回当前gap。模数有限、最大覆盖半径和数值带宽都趋0时，gap趋0。

这个搜索在固定原mask law下给任意指定精度的连续allocation控制保证，前提是风险/H入口实际达到所需严格精度，整个输入域及计算资源合同成立。它不求神经参数的全局最优。

## E. 固定有理continuation时的驻点多项式

进一步假设w_h、a_h、b_h、Y_b、beta、delta为已声明的精确有理数，beta>=0、delta>0。这里Y_b是固定点目标；若真实child包含超越数，只给普通机器值不能取得这个前件。严格child区间仍走C–D或下节动态包围。

定义次数至多2的多项式
Z=sum_legal q_b，M=sum_legal q_b Y_b，N2=sum_legal q_b Y_b^2。
于是mu=M/Z，nu=N2/Z，v=(N2 Z-M^2)/Z^2。
S=delta Z^2+N2 Z-M^2，S>=delta Z^2>0。
除去常数r+beta delta，原RHS为
B(x)=M/Z-beta sqrt(delta) sqrt(S)/Z。                          (A7)
共同H严格递增，所以最大化B与最大化Q等价，不需要宣称H逆复合后凸。

令
A=M'Z-MZ'，
C=S'Z-2SZ'。
由于最高次项精确抵消，deg A<=2、deg C<=4，deg S<=4。
B'=[2A sqrt(S)-beta sqrt(delta) C]/[2Z^2 sqrt(S)]。             (A8)

beta>0时，内点驻点必须满足
P=4A^2 S-beta^2 delta C^2=0，deg P<=8，
并保留原符号条件A C>=0。                                     (A9)
因S、delta严格正，平方方程加符号条件亦充分；A=0时平方方程强制C=0，故零点情形没有遗漏。
预算2有Z=1，A=M'次数<=1、C=S'次数<=3，所以deg P<=6。
beta=0单独解A=0，不能用风险项含beta的符号规则。

若P不是零多项式，全部驻点是其有限实根中的合法子集。端点0、1和全部满足原方程的内点组成完备候选集；原B在紧区间光滑，最大值必在其中。
用完整实根隔离和严格符号/目标包围才能作实际全局资格。有限随机采样、局部优化返回值或仅找到部分根均不足。执行点若将代数根舍入，部署误差至多L_Q乘实际舍入距离，另加数值评价带宽。

若P恒为0，不能将“无限多根”当空候选：A不恒为0时，保留端点及A的全部区间内根。每个无A零点的开分段中，(A9)恒等式迫使B'连续地等于0或2A/Z^2；其值不是严格单调就是常数，段最大值由闭端点达到。A恒为0时，由P恒零与beta>0推出C恒零，B全区间为常数。
beta=0且A恒零同样常数。此退化分支保证不遗漏平坦或共享因子情形。

该结果提供当前一维allocation的有限代数候选路线。它没有把整个神经权重训练化为八次方程；改变w/rates/child就改变了多项式问题。

## F. 接回完整有限DAG与可执行策略

固定全state、所有合法mask、同事件费用、参考setup与完整context，允许控制器按状态选择x。每个非终态的lower child来自同一已构造可拼接子策略，upper child包含该控制类的最优child。
在共同payoff盒的原F保序、全部RHS逆域以及统一(A5)前件下：
- 网格点lower由lower child评价，选择最大lower的合法动作并继承相应子策略；
- 网格点upper由upper child评价，再加本节点覆盖误差L_Q rho；
- 直接STOP单独比较，得到本节点可行lower与连续控制类optimal upper。

有限DAG反向归纳给root区间[L_root,U_root]和实际可执行的网格动作表，部署regret<=U_root-L_root。共同setup层按原独立H处理；它不与逐状态STOP混合。
若上界超过预先已证的不变上界，可以取两有效上界的min；必须保留两者的独立依据。若L>U则拒绝，不把矛盾剪裁成PASS。
计算过程中全部64条件分别执行条件风险后再聚合，不能将它们混成一次扁平leaf风险。

这给“当前mask law中优化allocation”的连续域路线，但动作表是否能由单一共享神经参数实现是另一个问题。
若原实验固定allocation=(1/2,1/2)，本稿提出的新控制类须在新的输入与执行合同中明确启用；既有实验身份、已保存负结果与原上传任务均不因此改变。
目标oracle用真实target计算各child终值，不能直接作为无标签部署的encoder/controller；部署还需critic、状态充分性、encoder/条件law误差及训练泛化证据。

## G. 实现与资源边界

优先实现可独立核对的三个小接口：固定mask二次多项式和合法Z；基于精确有理区间cover的全局upper聚合；保留全部已覆盖叶及最大lower的有限预算细分队列。数值风险/H调用继续使用原严格接口，不降低其原子、位宽或总调用预算。
P非零的实根路线可以作为后继加速，但需独立完整根隔离与退化分支验证；这里没有运行或提供未经验证的根。
HIA可执行固定维度polynomial/interval/cover内核、动作表及独立checker。现有native标量资格只支持其已测接口，不代表这个新控制器已native实现。

当前结果：在固定实际latent gate与完整数学前件下，补出了原mask allocation的一维全局控制误差界及有限驻点候选；0新模型成绩、0普通grid假装连续最优、0重新上传原任务。
引用接合：R381原完整68源包4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd；law审查包41b18dddf5a096d93907ed5c53516b045ddffa15；encoder定理原profile TV界与独立W1界保留。所有源码路径/精确byte pins由相邻source map定义，本稿不新增全仓语义审计覆盖。
