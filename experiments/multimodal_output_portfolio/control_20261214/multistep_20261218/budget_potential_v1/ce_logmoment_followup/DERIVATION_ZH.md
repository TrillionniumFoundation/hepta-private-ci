# 直接 CE 与 logmoment 的全局 NDU 递推与数值合同

本稿是预算势2892协议之外的新阶段。预算势既定运行已完成并独立保全；本阶段的源和协议仍须冻结后才可执行，不改已有源、策略、偏好、数据或接受阈值。只讨论全路径指数（entropic）NDU子类，一般递归NDU aggregator须另外核对。目的：区分价值递推的稳定性、浮点表示的信息损失、条件law估计误差和参数拟合条件数。

## 1. 闭合状态和完整联合 law

扩展状态写为z=(s,B,eta)，s须保留决定后继条件分布的可观察历史，B是真实物理剩余额度，eta为当前有效风险。剩余决策数h有限。合法动作集非空，采用有限集合；更一般集合须另外给可测选择和上确界达到条件。

一个动作产生同一联合原子(r,D,C,s',B')，0<=D<=1、C>=0、0<=B'<=B-C。r、D、C与后继质量可以任意相关，不能拆边际。有限h内必须完成真实交付，包含FINISH费用。终端质量q可以由已实现终端状态确定；若终端仍含随机质量，则将其条件law保留在准确终端值V_0中。

所有被讨论的真实回报和候选续值有共同有限界，eta属于[0,eta_max]，域对(s',B',eta D)闭合。预算势原profile的r∈[-lambda C,0]、q∈[-L,Q]是一个充分有界子类；下面关于直接CE的值函数Lipschitz性质并不依赖r的符号。

令剩余路径回报为r+D R'。当前策略固定时，其矩满足
\[
 M_h^\pi(s,B,\eta)=E_a[e^{-\eta r}
 M_{h-1}^{\pi'}(s',B',\eta D)].
\]
这是条件期望的塔式，D为随机量时仍逐原子保留eta D。若s不是充分状态，遗漏的信息不能由这条公式补回，须改用完整历史或后验状态。

## 2. 直接 CE Bellman 公式

对eta>0，设
\[
 V^\pi_h(s,B,\eta)=-\eta^{-1}\log M^\pi_h(s,B,\eta).
\]
以准确条件终端CE作为V_0；eta=0另取相同条件law的期望。对有界候选续值W定义
\[
 Q_h^a[W](s,B,\eta)=
 -\frac1\eta\log E_a\exp\{-\eta[r+D W(s',B',\eta D)]\},
 \qquad
 (T_hW)(s,B,\eta)=\max_{a\in A_h(s,B)}Q_h^a[W].
\]
eta=0的定义为
\[
 Q_h^a[W](s,B,0)=E_a[r+D W(s',B',0)].
\]

对eta>0，由exp[-eta D V_(h-1)(eta D)]=M_(h-1)(eta D)和矩的塔式得到精确递推。子策略在真实后继状态和风险处优化；物理可行域已包含所有交付义务和后续预算。

当eta>0而D=0时，续值系数为0，不需访问无用子值；这不免除真实费用或完成交付。eta=0不可把M_0=1直接当成无信息最优化，必须使用上式的期望分支。对于真实有界回报，CE在eta趋零时连续；任意近似函数族若在eta处不连续，不能自动继承此延拓。

此式中的child W是对应eta D的CE值，不是使用根eta重置风险的CE，也不是直接用未经过风险变换的平均质量。

## 3. 同一联合 law 下的 supnorm 界

假设全部含未知续值的原子满足D<=beta<=1。令e=||V-W||_infinity。逐原子有
\[
 r+D W-\beta e\le r+D V\le r+D W+\beta e.
\]
entropic CE对回报单调，且对确定常数平移保持同样平移，因此
\[
 |Q_h^a[V]-Q_h^a[W]|\le\beta e,\qquad
 \|T_hV-T_hW\|_\infty\le\beta\|V-W\|_\infty .
\]
eta0的期望分支有同一个界。动作max不要求可微；两个算子必须使用相同合法动作集合和同一个联合law。值函数比较不是对转移参数、概率、D或动作动力学的完整梯度。

对于有限原子和eta>0，局部偏导更直接：
\[
 \frac{\partial Q^a}{\partial v_i}
 =\frac{p_i e^{-\eta(r_i+D_iv_i)}}{\sum_jp_j e^{-\eta(r_j+D_jv_j)}}D_i
 =\widehat p_iD_i\ge0,\quad
 \sum_i\frac{\partial Q^a}{\partial v_i}\le\beta .
\]
这里D与law固定，只对原子续值v_i扰动；不能忽略参数依赖law的额外导数。max在动作并列处可不光滑，但全局Lipschitz界不受影响。

beta<1给严格收缩的有限层误差传播。D=e^{-kappa C}、kappa>0且每个含未知续值的动作C>=delta>0时可取beta=e^{-kappa delta}。若D能等于1，则只主张非扩张。本稿的有限层结论不自动给出连续首达或无限时域的存在唯一性。

## 4. 有限层近似值和动作误差

设终端误差E_0=||Vhat_0-V_0||，每层额外Bellman残差统一满足
\[
 \|\widehat V_h-T_h\widehat V_{h-1}\|_\infty\le\delta_h .
\]
则
\[
 E_h\le\delta_h+\beta E_{h-1},\qquad
 E_H\le\sum_{j=0}^{H-1}\beta^j\delta_{H-j}+\beta^H E_0 .
\]
这里误差单位已经是CE，不需先把U误差乘指数导数再转换。它不说明获得小delta在统计上容易。

若各层动作head相对真实最优Q_h^a[V*_(h-1)]有统一误差epsilon_h，按head严格argmax选择且保留合法动作集，则当前误选损失<=2epsilon_h，后续损失最多传播beta倍：
\[
 0\le V_H^*-V_H^{\widehat\pi}
 \le2\sum_{j=0}^{H-1}\beta^j\epsilon_{H-j}.
\]
这些epsilon必须已经包括任何终端近似影响，不能只取训练点残差。

另一等价的可用合同是：Vhat_h=max_a Qhat_h^a，且每个动作
|Qhat_h^a-Q_h^a[Vhat_(h-1)]|<=delta_h。
最优值与Vhat的误差、实际greedy策略值与Vhat的误差分别都不超过同一个递推S_h=delta_h+beta S_(h-1)、S_0=E_0。因此真实策略损失<=2S_H。这需要动作head和传播的近似值一致，不能以估计旧子策略的root head替代另一个新子策略的值。

有限样本点、一次线性拟合的法方程残差、浮点读者通过次数和神经网络训练loss，都不是上述全可达域统一delta/epsilon的证明。若动作选择器额外引入量化或接口误差，须再传播相应局部选择损失；既有有序整数接口只保证保持同一次实际有限float分数的顺序。

## 5. 为什么不等于消除了law估计条件数

固定候选V和动作，令X=r+D V(s',B',eta D)属于[L_X,H_X]。两条概率law若在同一合法联合原子空间上的总变差（sup事件定义）<=tau（0<=tau<=1），则
\[
 |M-\widehat M|\le
 (e^{-\eta L_X}-e^{-\eta H_X})\tau,\qquad
 \min(M,\widehat M)\ge e^{-\eta H_X}.
\]
因此eta>0时
\[
 |\mathrm{CE}_\eta(X)-\widehat{\mathrm{CE}}_\eta(X)|
 \le\frac{\log1p[(e^{\eta(H_X-L_X)}-1)\tau]}{\eta}.
\]
eta0的连续界为(H_X-L_X)tau。这里仍可有指数级的回报跨度因子。改变坐标或计算logsumexp不会使缺失的罕见低回报原子自动被数据覆盖。

原子经验law和连续真实law通常不能在TV上逼近；须使用适配任务函数类的误差、可靠的条件law模型或其他已证明的估计控制。改变可行域、漏掉实际成本或非法终端并不属于可用这条误差界容忍的正常估计误差。

若用有限iid样本的指数矩平均构造CE，-log的凸性还会产生有限样本向上偏差；这需要另行分析。当前旧8/新8的固定seed与复用内容只定义其经验评价，不自动满足总体条件law估计所需的iid和覆盖条件。

## 6. 浮点表示：logmoment与eta0邻域分开处理

有限离散law可写
\[
 \ell_i=\log p_i-\eta(r_i+D_iv_i),\qquad
 Q=-\frac{\operatorname{logsumexp}(\ell_i)}{\eta}.
\]
以最大logit平移后，各exp项不超过1，可避免直接指数矩的上溢。p_i=0的数值项可跳过，但真实物理准入仍须按原合同验证，不能借零权重放行非法成本。

eta非常小时，普通logsumexp再除eta可能放大舍入。设已注册中心a，且概率在数学上准确归一，则
\[
 Q=a-\frac{\log1p\{\sum_i p_i\operatorname{expm1}[-\eta(X_i-a)]\}}{\eta},
 \quad X_i=r_i+D_iv_i.
\]
eta=0直接使用sum p_i X_i。本阶段的具体分支与准确概率求和合同见第8节；分支及输入边界全部先于本阶段数值执行冻结。不能在大跨度时盲目使用可能上溢的expm1分支，也不能把任一数值式自动称作全binary64域误差保证。

一个精确的表示损失构造如下：lambda=1、L=1、B=64，故P(B)=65。两个确定性完整交付动作均有C=1、B'=63、r=-1、D=1，质量分别为q1=1/4和q2=1/4+2^-20。真实原CE分别为-3/4与-3/4+2^-20；变换后CE为64+1/4与64+1/4+2^-20，排序和差值不变。

当eta=1时，两条真实变换U=1-exp(-R_tilde)的binary64最近舍入都为1，因为exp(-64.25)远小于1下方浮点间隔的一半。于是从该U再算1-eta U已为0，log1p反演失效，动作分数也失去严格差异。与此同时真实M=exp(-64.25)仍远大于binary64最小正数，logmoment和上述两个CE数本身并没有不可表示问题。这是数学构造，不是声称本稿已执行过某个libm实现。

该例在一般budget-potential backend的几何域内，但明确不属于已经冻结的2892小profile；原profile维持eta(P+Q)<=6.5。后续新profile须独立冻结协议、源、精度、所有大/小风险和异常边界，保留全部失败后再执行。

## 7. 预算势在CE中只是平移

准确终端修正下
\[
 \widetilde V(s,B,\eta)=V(s,B,\eta)+P(B).
\]
因为r_tilde+D(W+P(B'))=P(B)+r+DW，直接CE Bellman与预算势Bellman严格共轭。相同状态的动作排序不变。跨不同初始B比较原CE仍须减各自P(B)。

对原U的固定线性函数类phi^T theta，严格等价的变换类为
\[
 \widetilde U_\theta=g_\eta(P)+a\phi^\top\theta,\qquad
 a=e^{-\eta P}.
\]
若目标也准确变换为y_tilde=g_eta(P)+a y，则平方残差为
\[
 (\widetilde U_\theta-\widetilde y)^2
 =e^{-2\eta P}(\phi^\top\theta-y)^2.
\]
因此新坐标的least squares相当于旧坐标的状态加权least squares。保留同一个未缩放ridge还会改变数据损失相对正则项的权重；不能直接宣称训练条件数改善。

精确反例：两个one-hot特征的设计矩阵Phi=I_2，原Gram=I_2、条件数1。若a1=1、a2=exp(-t)，新Gram=diag(1,exp(-2t))，条件数exp(2t)。函数空间的Bellman非扩张可以与参数拟合更病态同时发生。

原U误差的相应范数为sup exp(-eta P)|Delta U|；只有在有界域且权重有正下界时才与普通supnorm等价。直接CE head又是另一函数类/损失选择，不能当成已经求解了原LLM或Hepta neuron全部权重。固定特征线性头可用一次QR/SVD/ridge求解；可观察状态是否充分、条件law是否可信、标签是否独立和骨干如何学习仍须另证。

## 8. 此次有限实现的浮点合同

direct_ce.py 的 scalar law 接受1至64个原子；p必须是准确int/Fraction，分子分母最多128 bit，非负且准确总和为1。即使p=0也先校验该原子的标量有限性和物理费用。风险为eta=0或1e-30<=eta<=32，payoff属于[-512,512]；backup中阶段reward属于[-128,128]、child CE属于[-256,256]、预算属于[0,64]。正的eta D如果低于数值风险域或下溢成0，明确拒绝，不冒称eta=0。

这些数值边界是有限backend的准入范围，不替代理论上的闭合状态域假设。当前登记的64个两层law及所有合法边界案例在有效风险域内闭合；任意新增law必须检查每次可达eta D。D=0跳过数值child读取，但不是跳过逐路径交付。完整有限树在计算前逐动作逐原子验证，而不能靠只走非零折扣路径来验证全部费用。

对已验证的有限float payoff X_i，准确计算 a_exact=sum p_i Fraction(X_i)，再一次round到binary64中心a。eta=0直接返回该均值；单点支持直接返回该payoff。剩余情况下，先以准确Fraction比较 eta*(max X-min X)<=1/2：

- 成立时计算每个binary64 expm1(-eta*(X_i-a))，与准确p_i相乘后用Fraction准确求和，仅在最终和上做一次round，得到s，再返回 a-log1p(s)/eta。
- 不成立时用m=min X作指数枢轴，计算exp(-eta*(X_i-m))，以相同准确p、Fraction求和和一次round构造S，返回m-log(S)/eta。至少一个正p原子的指数项为1，S>0；128 bit概率分母限制也使其下界远高于最小正常binary64数。
- logmoment分别以fsum(-eta*a,log1p(s))或fsum(-eta*m,log(S))返回。它不通过已饱和的U反演。
- p=0不访问child，全部物理原子仍先验证；D=0也不访问child。每步eta D采用登记的binary64乘法，独立全路径oracle按输入float的准确有理含义展开，因此该乘法及local payoff舍入的差异会出现在真实误差记录中。

近零分支的数学基数1来自准确概率质量，不是先把float p相加得到近似的1。因此没有将概率归一舍入误差除以极小eta的额外错误项。这里的“准确”只修饰已舍入libm项的有理加权与求和：expm1、exp、log、log1p、中心坐标、风险乘法和payoff生成仍是有限精度。没有声称库函数全域正确舍入或整个backend的统一误差保证。

独立参考分别使用冻结的70位全路径枚举器和不导入backend的70位scalar矩计算。计数和2e-12绝对容差先固定；成功也仅说明有限登记点，不能证明无界law、全可达状态学习误差或高维模型训练已经解决。近并列时不改变实际argmax，保留所选完整策略并用独立原目标评价regret。

本阶段不使用新8结果挑选参数，不新增拟合，不运行模型。源码/协议冻结与root实际执行授权仍是新profile运行的前提。
