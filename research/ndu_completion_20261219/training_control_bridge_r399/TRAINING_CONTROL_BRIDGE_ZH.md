# 固定128终值、真实生成状态与总体NDU的最小桥接

状态：SOURCE_ONLY。基于已逐件核验的完整训练源包 4ce2f1fd0f5f3d2c5869f220bd7497bc6570d93d；没有导入或执行模型、候选、参考求根、旧资格、H或provider。当前短训练继续使用已经审定的同一个旧辅助参数对，本稿的新后处理不改变训练决策。

## 1. 具体问题和本次增量

当前真实入口是固定前向、重放梯度和至多六次参数提案，不是已经实现的多时刻生成策略。一法则含image64条和speech64条，等权1/128。terminal是重建质量，成本记录在旁账。

本次给出三个相接而不混同的结果：

1. 从同次实际保存的old/new终值见证，将同旧pair的改善下界提高一个明确非负量，不重新生成输出、开根或调用H。
2. 对当前128个binary64终值和precision64根见证，非零均值变化时，该增量相对旧根近似间隙至少有256倍关系。这是下一次短训练可逐trial核验的量化预测。
3. 明确把固定训练改成总体NDU多时刻控制必须补的状态、执行、费用和策略类合同。tensor/hash、单个context向量和旁账均不自动满足它们。

一般现金可加性、辅助参数恒等式和Bellman原理是既有数学的源级接合；不另称新的全模型算法。新增具体工作是保存件重居中、源范围量化关系及可拒绝接口。

## 2. 当前源码真正计算的对象

来源逐件pin见SOURCE_MAP.json；全原文在PARENT_ADAPTER_SOURCE.original.json。

- training_data明确same_semantic_multimodal_context=False。64张图像和64条语音不是64对语义对应观测；image后speech拼成一个随机任务混合法则。
- image由uint8经float32 /255后升为float64；speech由int16 /32768后升为float64。target是输入的detached clone。本轮是重建任务。
- terminal在image上计算-1/4-MSE，在speech上计算-1/4-(1/2)有效前缀MSE；实际返回CPU float64，程序要求结果在[-9/4,-1/4]。
- forward_dataset按每模态8个B8批共16批执行；replay_gradient绑定同generation、同128个key和冻结cotangent。
- training_dyadic_gate把128个实际Python binary64终值逐个转为精确Fraction。beta只能是0.0或0.1的真实binary64；非零值b=3602879701896397/2^55，delta=1，不可换成1/10。
- 旧方差的precision64根区间中点是lambda，eta=旧均值；两侧G使用同一pair。lower>0才返回exact_observed_improvement。
- training_updates实际接受仍是原浮点Armijo条件与新exact门的合取；保留原浮点U一致性检查。原80次浮点隐式求逆不是严格根外包围。
- Meter记录真实forward密集MAC、block、decoder字节和失败前缀；terminal没有扣这些量。其特定predictor墙钟也不覆盖整段训练、证据I/O或全部外部成本。
- 原37运行源仍是四组各至多六轮。SHORT_REAL_TRAINING_PLAN是一组context_ndu最多一轮的独立后继计划，不是该原包已经执行过新短菜单。作者另行冻结后继；本稿不替它改scope。

所以第3–5节首先是有限等权观测重建法则的结论，不是已证明的部署law或计入全部费用的净终值。

## 3. 不改变旧gate的重居中定理

固定相同概率p、beta>=0、delta>0，令
\[
J(P)=\mu-\beta\delta(\sqrt{1+v/\delta}-1),\qquad
\psi=\sqrt{1+v/\delta}.
\]
对eta为实数、lambda>0，定义
\[
G_P(\eta,\lambda)=
\mu-\frac{\beta}{2\lambda}\{v+(\mu-\eta)^2\}
+\beta\delta-\frac{\beta\delta}{2}(\lambda+\lambda^{-1}).
\]
直接展开得到
\[
J(P)-G_P(\eta,\lambda)=
\frac{\beta}{2\lambda}
\{(\mu-\eta)^2+\delta(\lambda-\psi)^2\}\ge0.       \tag{1}
\]
只需要合法有限二阶矩；beta D<=1不是这个表示的前件，后文坐标单调性另用该门。

记旧、新法则为o,n，旧pair欠估的上界为
\[
A_o\ge J_o-G_o(\eta_o,\lambda_o).
\]
新pair可以独立选择或只近似最优。任何合法pair都满足
\[
J_n-J_o\ge G_n(\eta_n,\lambda_n)-G_o(\eta_o,\lambda_o)-A_o. \tag{2}
\]
这是J_n>=G_n和J_o<=G_o+A_o相减。新pair不够准会降低下界，不破坏正确性；证明下界不必再扣一个新gap。

当前旧门eta_o=mu_o，lambda_o为旧根中点，delta=1。只把新侧eta从mu_o换成mu_n，lambda仍为lambda_o，则
\[
G_n(\mu_n,\lambda_o)-G_n(\mu_o,\lambda_o)
=B:=\frac{\beta}{2\lambda_o}(\mu_n-\mu_o)^2.      \tag{3}
\]
令原lower_old=G_n(mu_o,lambda_o)-G_o(mu_o,lambda_o)-A_o，则
\[
L_{\rm recenter}=lower_{\rm old}+B.             \tag{4}
\]
B>=0；beta>0且均值不同则B>0。只用同一保存新法则，不求新根。该下界可能修复保守拒绝，但不保证每个真实trial都会发生。

短训练继续按原lower_old决策。式(4)只作独立保存件分析；不据此重做已拒绝trial、重放训练、改变CURRENT或补称原gate已接受。

### 3.1 两侧评价误差和旧间隙分开

若各自pair上的真实G与所报Ghat分别相差至多E_n,E_o，
\[
J_n-J_o\ge \widehat G_n-\widehat G_o-A_o-E_n-E_o. \tag{5}
\]
A_o约束旧law对旧pair的欠估，E_o/E_n约束两个G评价，不能漏任一项。若eta_o也近似，A_o还须包含beta/(2lambda_o)*(mu_o-eta_o)^2。

对保存binary64字串的精确有理重算，有限观测法则上的两个评价误差为0。理想网络、未来总体law、费用和实际FP混合的桥并没有因此等于0。

### 3.2 lambda独立改变

外层常数
\[
c(\lambda)=\beta\delta-\frac{\beta\delta}{2}(\lambda+\lambda^{-1})
\]
在lambda_n不同后不再抵消，必须使用完整G_n-G_o。只比较两个二次terminal expectation不正确。

若要保证独立lambda方案不弱于式(4)，预先声明候选集合包含lambda_o，精确比较完整G_n(mu_n,lambda)并选最好者；有近似评价时改为共同有效的保守选择界。仅说“lambda_n更接近新根”不证明所用数值比较。这个算法是后继候选，不改当前固定pair门。

## 4. 由当前128点源码得到256倍关系

引理：每个binary64数y∈[-9/4,-1/4]都在2^-54 Z中。其绝对值是正常数并在[2^-2,9/4]；各binade spacing均是2^-54的整数倍，端点也成立，没有subnormal或零。

128=2^7个此类数的等权均值在2^-61 Z中，故
\[
\mu_n\ne\mu_o\ \Longrightarrow\ |\mu_n-\mu_o|\ge2^{-61}. \tag{6}
\]
risk_interval的precision64根见证使用k/2^64与(k+1)/2^64，精确平方时两端相同。半宽r_o是0或2^-65。因此原源码给出的
\[
A_o=\frac{\beta}{2\lambda_o}r_o^2,\qquad
B=\frac{\beta}{2\lambda_o}(\mu_n-\mu_o)^2          \tag{7}
\]
满足：beta>0、均值不同且A_o>0时
\[
B/A_o=(\mu_n-\mu_o)^2/r_o^2\ge256.              \tag{8}
\]
r_o=0时A_o=0而B>0，记录精确旧根，不除零。beta=0时B=A_o=0；均值相同则B=0。这里比较的是gate的保守上界A_o，不是观察到的精确J_o-G_o，更不表示质量、费用或参数误差都改进256倍。

### 4.1 下一短训练可核的量化预测

对至多六份完整DYADIC见证，核128原字、旧/新矩、旧根平方包围与旧pair；逐份保存lower_old、B、L_recenter与均值lattice；适用时核B>=256A_o，并分列精确根和均值不变。

报告保留原接受决定，只增加后处理下界符号。若无完整trial，报告NO_ELIGIBLE_TRIAL；若全部均值相同，报告非零变化分支未触发。不得加步长、换种子或重跑求正例。

## 5. 防错反例：漏掉新lambda常数会翻转符号

这是合法128等权终值接口的反例，不声称真实checkpoint已经产生它。

取当前b=3602879701896397/2^55、delta=1。旧128点全部为-9/8；新128点中64个为-237/128，64个为-45/128。均在[-9/4,-1/4]且可由binary64精确表示。

旧mu=-9/8、v=0、psi=1；新mu=-141/128、v=9/16、psi=5/4。两侧pair都精确最优，旧A_o=0，均值变化3/128。
\[
\Delta J=3/128-b/4<0,\qquad
\Delta E[u_{\eta,\lambda}]=3/128-9b/40>0,
\]
因为3/32<b<5/48。遗漏的常数变化是-b/40。两侧pair已精确最优仍会误判；“新pair更准”不能代替完整常数。

另一个必要的费用反例：观测质量确定提高d>0而新增选择、二次生成或保全费用e>d，则现金可加性使净改善d-e<0。只比较质量或只计模型MAC不足以声称净改善。

## 6. 实际输出组合的另一项可核增益

固定同一样本、模态、target、mask、有效分母d_i。两个已生成输出满足
\[
y_i(w)=(1-w)y_i^0+wy_i^1+A_iw(1-w),\quad
A_i=(c_i/d_i)\|M_i(r_i^1-r_i^0)\|^2\ge0.         \tag{9}
\]
image c=1,d=784；speech c=1/2,d=valid_length。式(9)针对保存数值的精确实数解释；旧FP terminal、实际混合和评分的残差另外保留。

固定law且相关向量、连接段在共同[L,U]^n内，D=U-L，beta D<=1。令Abar=sum p_i A_i。坐标导数下界p_i(1-beta D)给
\[
J(y(w))-J((1-w)y^0+wy^1)\ge(1-\beta D)w(1-w)\bar A.
\]
又令C=diag(p)-pp^T。由精确Hessian与v<=D²/4，
\[
-\nabla^2J\succeq\kappa C,\qquad
\kappa=\beta\delta^{3/2}/(\delta+D^2/4)^{3/2}.
\]
故标量插值的超弦余量至少为
\[
(\kappa/2)w(1-w)\operatorname{Var}_p(y^1-y^0).
\]
二者相加，B_out=(1-beta D)Abar+(kappa/2)Var_p(y1-y0)，则
\[
J(y(w))\ge(1-w)J(y^0)+wJ(y^1)+w(1-w)B_{\rm out}. \tag{10}
\]
midpoint相对较佳质量端点的下界为
\[
B_{\rm out}/4-|J(y^1)-J(y^0)|/2.                \tag{11}
\]
超端点平均不等于超最佳端点。当前D=2、delta=1给kappa=b/(2sqrt2)>=b/3，可以用全有理较保守B_rat=(1-2b)Abar+(b/6)Var_p(y1-y0)，无需为kappa开根。

两个纯动作确定总费为c0,c1，混合动作确定总费为cmix时，令N_i=J_i-c_i，e(w)=cmix-[(1-w)c0+w c1]。净值下界为
\[
N_{\rm mix}\ge(1-w)N_0+wN_1+w(1-w)B_{\rm out}-e(w).
\]
midpoint则减|N1-N0|/2+e(1/2)。随机相关费用不适用这个确定平移式，必须重新计算joint net law并重验支持。

此组合使用同一样本的两个真实重建，不允许跨模态相加像素与波形，也不允许把image64/speech64擅自配成语义对。端点只调用一个生成器而内部点调用两个时，费用具有离散调用集合，不是免费连续插值。

同次初/终validation/test输出、targets、mask若都保存，可以无新forward计算A_i。若初始输出未保存则不能补跑原训练回填。组合选择与评价集合须事先区分；现有validation/test已是开发留出集，不是新总体泛化证据。完整几何稿V1/V2及独审另附。

## 7. 现有真实plant与控制状态缺口

### 7.1 已存在的执行端口

ContextStream提供encode_once、advance_one、decode和reset_fast_preserving_context。encode_once用原input_projection和context head把完整输入变成C∈R32，两层各有boundary/ready32向量，初值1/2。advance_one调用原两层block，speech无效slot保留快态；decode消费四快态调用原decoder。reset真正复位四态和slot，保留C。

当前Predictor.forward却固定encode_once后执行image28/speech64个advance，再decode一次。没有逐状态action selector、learned STOP/reset，也不能把一次optimizer update算成一次生成tick。

### 7.2 最小可审核状态合同

一个闭环后继至少须明确：

- 参数/checkpoint epoch与算子版本、模态及合法输入形状；
- C、四快态、slot、valid frame/sample length；若后继动作消费输出，还包括实际输出和其generation；
- 可观察输入memory，或隐藏input/target/环境的适当条件belief。保全身份与actor特征分别列出；
- 剩余生成次数、明定物理/经济clock或预算、已付与未决费用；
- 剩余reset次数n及reset映射，n=0禁止reset；
- in-flight/poisoned状态及未知效果；UNKNOWN不可当成免费可重试步骤；
- 如果episode内改变theta，还需optimizer/RNG/训练数据选择/版本切换状态与费用；否则整episode固定theta。

充分性的定义是：给定可观测历史h和动作a，合法动作集与未来(下一状态、费用、持续时间、终值信息)的条件联合律只通过S(h)决定。完整可观测历史可作为有限历史模型状态；隐藏结果影响未来时仍需belief或明确假设。hash相等只绑定对象，不证明条件律等价。

Fence.generation绑定输入及target等保全数据；其hash、账单或target-integrity元数据不能自动成为actor特征。当前self-reconstruction输入本来可观测；隐藏label任务没有同等许可。

### 7.3 当前压缩状态的结构限制

固定实数提升模型中，image input_projection逐行affine28→32，context head.linear为896→32，再tanh，故pre-tanh总映射是R784→R32的affine A，rank<=32。

对输入开立方体内部x0，ker A有非零v，足够小t使x0+t v合法而C相同。相同四态初值和固定调用使后继状态/输出相同，但self-reconstruction loss
\[
\|r(C)-x_0-tv\|^2
\]
有严格正二次项t²||v||²，不能整条线恒定。因此C+四态不足以对所有输入确定target-conditioned reward。

这是理想实数结构反例，不是已观察到机器字节碰撞，也不声称64张固定图像必然碰撞。保存原输入memory或适当belief可改变这个状态问题；不能仅由维数估计实际误差。

## 8. 总体NDU与固定pair Bellman的正确接口

对完整episode的Y=累计净增量+STOP质量，固定总体初始input law nu。同一外层pair必须位于总体期望外：
\[
\sup_\pi J(Y^\pi)=\sup_{\eta,\lambda>0}
\{\sup_\pi E_\nu[u_{\eta,\lambda}(Y^\pi)]+c(\lambda)\}.
\]
两个sup可交换，因为在同一个pair/策略的笛卡尔积取上确界；这不会自动产生可执行Bellman策略。

若第7节状态充分、可测选择、适当预算/有限horizon和策略历史拼接封闭成立，固定pair的内层才可用普通期望终值Bellman。状态要包含累计净增量r；STOP评价u(r+g(s)-c_stop)。CONTINUE按真实joint kernel更新s,r,b,n；RESET扣实际费用并降低n。eta/lambda在总体nu下共同选择，不能逐输入优化再平均。

例如两个等权input各自Y恒为-1/4和-9/4，平均per-input J=-5/4；总体J=-5/4-beta*(sqrt2-1)。当前任务拼接必须保留这种input-mixture方差，不能自动分模态各自优化。

### 8.1 共享参数使Bellman可能只是放松

若原类为共享网络Pi_theta，逐历史自由选择的策略未必属于该类。只有证明类包含所用可测选择并对历史拼接封闭，才可称Bellman对原类精确。

反例：两个等权可见状态z=0,1，类只允许共用一个常数动作a∈{0,1}，质量1[a=z]。每个共享常数值1/2，逐状态a=z的放松值1。它针对特定受限类，不声称所有NN都不能表示a=z。

当前训练只修改固定predictor的共享参数，没有证明该类实现任意history controller。自由DP的epsilon_inner不能覆盖原类，除非另证可实现性或投影误差。两参数表示对原策略类仍成立；不成立的是把自由DP与原类混同。

## 9. 费用、时间与隐式H的独立单位

learned block dt∈[.05,1]是HCSN内部状态流参数；image28/speech64是生成次数；Meter墙钟是执行观测；profile.delta=1是风险/隐式价值参数。当前源码没有建立四者相等或比例关系。不能靠改delta把更多读取折为相同经济过程。

确定共同成本c满足J(Y-c)=J(Y)-c，两个策略确实共享同一c才可抵消。新增selector/encoder/双decoder/重试/保全不是共同项。随机费用满足Var(Y-C)=Var(Y)+Var(C)-2Cov(Y,C)，只减平均费用漏掉交叉项。

若再要求U=H^{-1}(J+共同源项)，共同H的系数、根域和源项须按一个明确目标冻结。H严格增才保持argmax；若0<m<=H'<=M覆盖两根和整连接，正J差下界L给U差>=L/M，负下界用L/m。原training_implicit_ndu的80次浮点二分与residual检查不是精确inverse enclosure，本后处理不补造该FP桥。

尤其，Python中计算1+delta*rho得到的binary64系数提升，与先把各字面量提升为有理数再精确相加是两个可不同目标。部署H桥必须选择并绑定实际目标，不能只写“原H”忽略系数来源。

## 10. 最小可执行后继与拒绝边界

后继recenter_saved_trial.py的接口设计是独立无I/O的保存件纯有理后处理；代码另包冻结，不在本七件理论包中。读取一份完整成功DYADIC JSON原bytes，核调用者声明SHA及label/generation，独立解码128+128个正常binary64十六进制字串并重算矩；仅核保存根整数平方见证，不调用isqrt、H、模型或旧candidate。核原完整G及接受字段后，返回式(3)(4)(8)全量有理值及scope=false。

这些标签不能替代外层真实训练的source/input/输出/generation/退出/保全接合。缺外层来源时只能提供给定bytes的条件算术。未完整的gate见证拒绝并保留首错、当前步骤与已完成前缀。

源码尚未import/AST/调用；不附物理owner或实际运行请求。未来root另冻结输入和一次性owner。不得重算模型或补写缺失旧证据，也不得把后处理可能改善变成原训练已接受。

## 11. 已缩短的距离与仍未闭合的前件

本次具体可实施的是：同一真实重建运行的128观测法则和完整来源，允许独立核一个比同pair门更紧的质量改善下界，并量化中心位移相对根近似的影响。完整原输出若保留，还能验证真实输出portfolio的超弦增益，而不是只混合scalar评分。

到真实多模态NDU控制学习仍需同context联合law/目标、actor可观察信息与充分状态、真实成本和时间单位、STOP/reset控制器、共享参数策略可实现性，以及有限观测到未来law和理想/机器执行误差。本文提供逐项进入条件；未知项保持未知，数学恒等式与旁账不代替实际准入。
