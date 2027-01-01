# Gamma 深度二自适应观察控制：最小源码接线方案 V1
状态：SOURCE_ONLY_DESIGN；0候选、模型、reference、AST、测试或provider执行。固定源定位为 private-ci 41c783c2aa3fee85108c9000074717891b89826a；此文不把该快照称为当前全仓。

## 1. 查重与真实接点
原 tools/hcsn/gamma_phase_belief_20270101/model.py（086e29f9…）已有固定cap的完整count×phase未归一联合质量、F64逐项向外界、当前遗漏D、累计首次越界C；并没有NDU控制器。
原 PROTOCOL_V1.md（fef45301…）仅六条外生时间/传感器轨迹；原 oracles.py（068ad794…）有direct-binomial Fraction和近似quad。那些actual不构成本次history-adaptive控制资格。
另读 controlled_belief_20261231/model.py（d3e6761e…）：它是给定binary diffusion law的半解析停止阈值/float brentq，非Gamma count混合或本原moment目标，不能直接改名复用。
原M9 actual数学模块是固定 unit h，而非任意物理dt：interval_fixed 7d7bf149…、elementary 93b1fec5…、Arithmetic 2c01e690…、binary Phi所用 _phi_point 位于 evaluation 9c129fb4…。
必须用该M9 control.Work（2f632714…）；H36同名Work的内部f/e计数绑定M4包，不可替代。原M20 optimizer会自建Work，不调用它。

## 2. 一个预先声明的有限问题
新namespace gamma_history_control_v1；它是模型资格问题，不宣称原自然任务、真实sensor费用或物理decoder已经接入。
count_cap=24始终固定；Gamma shape=2/rate=2秒、初始四相均匀、原477B emission文件不改。该cap是原Model允许的子域，明确不是把旧M256协议/结果改写。
观察动作固定为(s,d)∈{coarse索引0,precise索引2}×{1,4} eighth-second ticks；每次y∈{-1,+1}。
最多两次观察；历史h是已选动作和已见结果的完整序列。未被最终政策访问的动作分支按冻结受控模型定义反事实kernel，不声称真实采到了该分支或在零概率动作事件上做普通条件化。根1、长度一8、长度二64，共73个决策历史，全部生成和保留，不能只保留被选路径。
每个历史有 STOP_PLUS、STOP_MINUS。长度<2另有四观察动作；长度2禁止观察。
STOP的未见真实相位i按当时完整posterior分布结算：PLUS在i∈{0,1}给0，否则−1；MINUS在i∈{2,3}给0，否则−1/4。非对称终值是本新固定问题的一部分，不能运行后改成有利实例。
不先把未见终值平均后再算风险。两个STOP各自以真实二点终值律进入最后一次unit moment backup。
STOP费0；观察费c(s,d)=d/256+1{s=2}/64，故0<c≤1/32；本新问题以原记录RATE=1/32为收费帽，不冒称通过旧完整Problem准入。它是冻结效用tariff，不是实测CPU、GPU或实际sensor价格。
真实观察时长d/8只推进原Gamma预测。NDU仍每个决策转移一次原unit h；不称这是任意dt的HJB离散化。

## 3. 目标与共同盒
Phi_beta(p,v)=sum p_i v_i−beta(sqrt(1+Var_p(v))−1)，h(x)=(1+rho)x+lambda logcosh(x)，g=h^{-1}。
所有rho/lambda/beta/M/rate采用上述原M9 recorded F64 words的精确有理数；M=9、lambda≥0、rho>lambda、9beta<1。
STOP值为g(Phi_beta(当前phase二点score律))；观察Q_h(s,d)=g(Phi_beta(p_h,s,d,(V_h−,V_h+))−c(s,d))，V_h=max合法Q。
此有限递归是新目标完整定义；同一STOP被放置在同一终端stage，不把不同终止深度误称同一物理折扣。
Phi在共同[-9,0]盒上单调、sup范数1-Lipschitz，g为C=(1+rho−lambda)^{-1}收缩。
由Phi≥min(v)、h(x)≤x（x≤0），剩余r次观察的所有真实值在[-1−r/32,0]。所以最宽[-17/16,0]严格位于M9盒内；完整rhs也离h(-9)有余量。
实现须保留原rhs，先过原inverse全域门，不能把坏rhs先裁到可行域。输出外包可与已证明stage盒相交，空交/反序拒绝，原端点仍保存。

## 4. cap不可恢复问题
原count递推杀死n>cap的路径；扩大数组不会恢复其旧相位/观测权重。本版拒绝改变cap或把旧state迁到另一model_id。
若将来扩cap，只能从完整原观测历史重算，付全部原调用与保留费用，并绑定新版本；本版没有该路径。
每条固定可见历史的C≤U(t_h)仍来自冻结该实现设计后的路径证明，不能把它当作随机自适应T条件下的尾概率。
本完整73历史逐条构造有效外包；不对不同历史的C做未经证明的加总，也不称自然calibration已验证。
具体条件化核验不能只看U(t)：参考逐历史保存完整E_h、真实D_h、D_h/E_h、候选D_U/(S_L+D_U)，以及每个动作实际使用的概率半宽tau和传递后的值区间。
本固定权重每相位likelihood≥e_min=9395240/2^27>1/16。首观测E=1/2；两个观测的E_h≥e_min/2>1/32。总ticks≤8，U(8)=53/3^26；故每条两观测历史的真实条件尾D_h/E_h<1696/3^26<2^-30。
这只是固定cap的数学截断上界，不包含候选F64舍入；候选D_U、S_L与概率区间仍须逐条对精确参考核验。每个观察备份采用它自己的C*K9*tau，沿实际子树传播，不把该先验尾直接填进所有Q。
初始及首观测的更强界分别为0与2U(d)；预测state的likelihood前缀不同，参考按其真实前缀单独归一化。误差表保留全部91状态和182动作，不从单个根摘要推称已覆盖所有历史。

## 5. 最少候选调用与新二叉桥
Model只构造一次并initial一次。9个非末历史各对两时长predict一次，共18正时长预测；每个预测对两sensor×两结果调用observe(delta=0)，共72observe；其内部另有72次predict(0)，不能漏算。
73决策state各summarize一次。另保留18个无观测predicted state：共91份真实State原字。
总182个Q备份=73×2 STOP+9×4观察。每个完整rhs调用原e.inverse一次，并保留原Arithmetic的200000 reservation与输出BOX交域合同；最多182个public inverse/364个内部端点inverse。新捕获薄层见§9；不调用原optimize或另造Work。
原summarize给出的S下上界与State的D下上界构成E_h=[S_L+D_L,S_U+D_U]。所有F64字按位精确解为Fraction。
对观察分支同时算两结果evidence比值，并用p_++p_-=1交叉相交：
p_+下界=max(0,E_+,L/E_h,U,1−E_−,U/E_h,L)；
p_+上界=min(1,E_+,U/E_h,L,1−E_−,L/E_h,U)。
E_h,L≤0、空交、非有限字或超位宽一律拒绝，不能归一化坏输入。预测保持完整evidence，分母是同一h尺度，不是某条保留域的S。
取q=(lo+hi)/2、tau=(hi−lo)/2，二点归一律(q,1−q)。STOP使用原p_plus_interval，同样固定顺序映射终值。
原_phi_point对孩子lower向量和upper向量分别计算名义Phi；同一Arith/Work给完整名义rhs inverse。再向外加减C*K9*tau，K9=9+beta*81/2，取得真实律Q外包。
不得把F64概率点当精确完整律；S、D、C、F64舍入和新增P256舍入分别留字段。新二点Fraction桥不放宽M20旧32-bit公共admit。
固定输入evidence的非负F64数≤2时，公共dyadic分母2^1074；相加至多1082bit。比值、两个端点的中点/半宽和C*K9相乘可用3072bit准入帽包住；P256 rational原4096bit不改。最终源码需逐个中间量复核，不默默截断。

## 6. 选择及完整策略证据
每个h以最大已证lower选动作，固定目录顺序断平局；保存L_h=该动作lower，U_h=max全部动作upper。
每个观察动作lower使用它两个结果下各自已经选定的完整子政策；upper使用对应孩子的全目录upper。因此lower可取得，不能将不同政策的值/费用混拼。
有限树逆归纳给J^{pi_selected}_h≥L_h、V*_h≤U_h；根regret≤U_root−L_root。完整73行政策和所有合法动作保留，只有实际可见h决定下一动作。
这是真正有限历史策略类的证书；不扩成一般连续belief空间或训练网络全局最优。
若另报告2E+xi，E必须是同一目标所有相关完整政策的统一递归误差，xi是完整名义政策的优化差；不能拿每层局部gap直接充当xi。
是否观察、是否不同历史选择不同sensor/时长，以及相对立即STOP的严格收益均由本次结果记录；本方案不预设PASS结论。

## 7. 独立严格概率参考：不需要数值积分
保持原初相位均匀，这是首版参考简化的必要前提。Q=P−I是原四phase单位rate生成元；按列向量约定P[i,j]=1当i=(j+1) mod 4，0/1为正类。起点u=(1/4,1/4,1/4,1/4)，目标相位索引不改变。
物理r的Gamma密度是4*r*exp(-2*r)。令x=r/8（每tick跳率），其密度为256*x*exp(-16*x)，因此tick单位shape/rate为(2,16)；4和16不是可拟合新参数。
原emission按三个sensor分别为false-sign/true-sign互补F32：coarse为12750684/2^25与10401874/2^24；medium为14763952/2^26与13086228/2^24；precise为9395240/2^27与15602811/2^24。各对精确和为1、都在(1/16,15/16)，phase同号两项相等、异号交换。
这些固定字只由sensor、已见y及phase索引选取，不含r；原Model.observe 173–178行也无额外rate likelihood。以上是逐原sensor的源字条件，实际reader还须独立u32解码逐字核对。
对每个固定r，exp(r*dQ/8)保持均匀分布。
故首观测后，r仍为原Gamma(2,2)，phase联合向量为u1=diag(ell_s1(y1))*(1/4,...,1/4)，与首时长无关。
本目标没有绝对时钟奖励、累计count终值或物理deadline可行集。因此同一(s1,y1)、d1=1或4的真实剩余目录、条件概率、最优续行值完全相同；独立参考必须核此等式。count轴、截断数组和遗漏量不相同，不要求它们逐字相等。
首观察同一sensor下的两时长Q只差收费：长时长多3/256，严格劣于短时长；其单位h变换仍完整计入。保留全部73标签和全部目录，不把截断区间的首时长差异解释为真实信息收益或新控制优势。
第二观察前完整相位转移为R_d=256*(16I−dQ)^{-2}，其第j位循环质量（j=0..3）精确为：
t_j=p² q^j*((j+1)+(3−j)q⁴)/(1−q⁴)²，p=16/(16+d),q=d/(16+d)。
它直接来自sum_{m≥0}(4m+j+1)p²q^{4m+j}，是有限Fraction算术；可核t_j≥0、sum t_j=1。
于是完整第二观测joint为u2=diag(ell_s2(y2))*R_d2*u1；所有91状态的完整evidence、73个当前phase概率及36观察rows可精确计算。二观测后的r一般已非单一Gamma；本公式不允许再向第三观察偷用原先验。
参考F32 emission由u32字独立解码，不调用候选Model、nb_kernel、sum_bounds或summarize；无需SciPy expm/quad，更不能把原quad estimate当严格界。

## 8. 独立count原字与完整NDU参考
完整phase参考之外，逐count参考采用两段Gamma积分直接式。n=k1+k2≤24时，每初相位贡献
(1/4)*256*(n+1)*binom(n,k1)*d1^k1*d2^k2/(16+d1+d2)^(n+2)*ell1*ell2。
省略不存在的段/likelihood即可得到初始、首段、第二预测与观测state。用此核全部raw lower≤exact w≤raw upper；D_true=完整E−sum retained w。
C亦可独立精确取得：首预测/首观测C=U(d1)；第二预测/第二观测C=U(d1)+(U(d1+d2)−U(d1))/2。原因是首次二元观测证据在给定任意两段count后仍为1/2，新增首次越界事件按该前缀加权；此式不用于D在第二观测后的值。
两段最多4*sum_{n=0}^{24}(n+1)=1300项/state，全部64末历史+16第二预测及8首历史+2首预测，合计≤105004项（包括初始4项）；没有参考候选递推。
独立NDU参考必须从自己的完整精确概率和同一冻结目标开始逆序DP，不接受候选Q、误差或候选孩子数值作为计算输入。再给定候选已封存的纯动作ID政策，可独立重估其完整续行；仅政策选择本身可作为被核对象，不借用候选值。
原始最优目录182个Q独立求值；另计算36个以候选纯动作ID定义的完整子政策为续行的观察Q（146个STOP参考结果复用），固定218个reference backup。由此同时核最优目录上界与每个已保存lower对应的完整可行政策。
每个inverse两端各最多128个二分中点，总≤55,808次h点包围；不调用原P256 h/inverse或候选Arithmetic。128为本新参考的预注册次数，不是修改原候选ROOT160或增加候选调用。
参考采用P512整数有向运算：cosh正项n=0..64及首遗漏项几何尾，log用2atanh((x−1)/(x+1))的256项及正尾；sqrt为整数isqrt与平方检查。h自变量域[-2,0]，已由本有限问题的stage盒证明覆盖。
cosh首遗漏项≤2^130/130!<2^-360：仅33..130的98个因子已>2^490；尾比<2^-12，故完整正尾可向上用2^-359。另cosh2≤11/3+(4/45)/(1−1/14)<4。
atanh变量≤3/5，(3/5)^7<2^-5；2*sum[j≥256]z^(2j+1)/(2j+1)≤2*(3/5)^513/(513*(1−9/25))<2^-373。因此可直接加这两个固定正尾外包。全部P512舍入仍实际向外记，不把解析尾当总数值误差。
若h(mid)=[a,b]含目标y，用h'≥A=1+rho−lambda给[mid−(b−y)/A,mid+(y−a)/A]的向外根包络，再与现bracket相交；不判等为精确根。其余情形按有证明的符号二分。固定128步上限后保存原完整interval，绝不提高精度或追加步骤。
完整reference自身的Q、最优V、选定政策V均先封存。独立reader再检查它们与候选外包、目录、lower取得性和root gap关系；只重叠不记为严格包含通过。无法判定必要关系则INCONCLUSIVE，不能调整cap/参数/精度后重跑同版本。
count参考以共同整数分母(16+t)^26*2^56累加，缺失发射按1表示；t≤8，故保留质量规范分子/分母<2^176。两段发射分母均为≤2^27，初相位分母4已计入；预存有限Pascal系数和幂避免每项重建大分母。逐项规范化后的比较/加法原交叉积<2^353。
完整phase闭式的(a^4−d^4)^2<2^36，再乘2^56后<2^92；D=E−S及D/E的规范端点可保守置于512bit。F64原字比较时2^1074仍保留，交叉比较单独用4096bit门。
参考h自变量在[-2,0]；cosh与log中间除数可达5，不能把所有中间数误限制为值盒。有限原语端点绝对值保守<16*2^512；转换512bit Fraction的未约分n*2^512≤1024bit，端点乘法/除法分子与isqrt输入≤1032bit。迭代每步向外回到P512，不构造越来越长的Fraction Taylor分母；全域4096bit拒绝门保持。

## 9. 预算、失败与源码最小划分
唯一候选caller Work≤100M、原绝对deadline≤300s；构造、predict、observe、summarize、概率桥、P256备份、记录均在同一Work中，不内部new Work。numpy外部调用须预留并在返回后复查，先存真实返回state再末检查。
原Work.atomic的finally可能在原inverse返回后抛deadline。新薄层用同一atomic/原200000 reservation包捕获函数：原e.inverse的返回先存raw字段，再让原counter观察/末检查发生；不虚构旧Arithmetic已向调用者返回，也不重置f/e计数。
设计预算槽：construct+initial≤1M；18 predict各≤1M；72 observe各≤100k；73 summarize各≤100k；182 inverse各原200000。此组件小计69.9M，另有逐原语/概率转换/原件保留余量，最终源码必须给真实调用账，不先宣称已完成100M证明。
这是逻辑reservation，非物理CPU收费或5秒保证。原NumPy/F64平台要求、依赖版本、原字身份由Runtime绑定；任意中途失败保留原异常、输入、已返回states/rows/Q、实际计数，不能补零。
状态原字采用单个顺序文件或有界分片，91×(8 tick bytes+204个F64字×8)=149240B；history/模型identity/shape另有结构索引。不要重复按所有对象落盘制造文件帽失败。
最小生产组：profile+typed接口；Gamma tree与证据桥；binary M9值备份；完整政策归纳/记录。参考独立组：exact phase/count；P512独立inverse/DP；只读关系reader。每逻辑组<500行。
先写这些可审模块，不先复制大型通用runner。独立reference在候选原件封存之后才调用；它有预先绑定的独立参考计量/期限，不能以新Work续跑候选。两个phase与总外层期限需另行明确。唯一完整树及真正有意义的错误profile/预算/晚返回资格在首次执行前固定，输入/数量/上界与保留名单必须闭合后再交Runtime。
参考预算设计槽为55,808次h×1536、218备份外层×4096、105,004 count项×32、1MiB其余准入/控制、8MiB参考记录，合计99,411,328 logical reservation。这些是待逐源码兑现的组件上限，不是已有程序费用证明；任何实现若不能闭合该账须在首次执行前修订设计，不能提高原候选100M。
参考自己的caller预算≤100M/≤300s，在候选封存后才开始；参考不得构造新预算继续失败候选。一次完整工作的外层需容纳两phase与有限收取，尚无实际RUN授权或运行时保证。
引用ROOT两观测原文3f22adcb56e1ac50eaf72f50adc98d68e2ac9f95；随本设计附全文数学窄审。其有理概率结论不代替本独立非线性DP实现。
本方案仍不提供真实sensor采集、prior真实性、自然输入校准、物理动作/owner事务或网络训练完成声明。
