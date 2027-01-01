# 从解析权重验证到真实 NDU：终值 law 误差的传递界

**性质：新数学推导，零模型、零样本、零实验。** 本文认证 F，不将其改称 U。原候选的质量拒绝、12 项门与失败执行都不改变。

## 1. 设定与总变差约定

固定 beta>=0、Delta>0、M>0。对取值于 [-M,0] 的终值收益 Y，定义

F(P)=m_P-beta Delta (sqrt(1+v_P/Delta)-1)，
m_P=E_P Y，v_P=Var_P(Y)。

总变差 TV(P,Q)=sup_A |P(A)-Q(A)|，取值于 [0,1]。若采用直接把 L1 范数称作 TV 的另一约定，须换算本文常数。

对范围长度至多 L 的可测 f，有 |E_P f-E_Q f|<=L TV(P,Q)。证明：减去 f 的下界并除以 L，再用层蛋糕表示积分各水平集的概率差。

P、Q 均指同一实际策略的完整终值 law，不是局部价值、缓存终端读出或样本均值。凡把 delta 用作 TV 的有效上界，先要求 delta>=0，再截断为 min(1,delta)；以下所有 TV 上界符号均表示此已截断值。

## 2. 方差的总变差界

对任意 P，

v_P=min_{b in [-M,0]} E_P (Y-b)^2，

最小点为 b=m_P。固定 b 时，平方损失在 [-M,0] 上的范围长度至多 M^2，所以期望关于 TV 是 M^2-Lipschitz。函数族的一致差界传递给下确界，故

|v_P-v_Q|<=M^2 TV(P,Q)。

又因 Y(Y+M)<=0，有 E Y^2<=-M m，从而 v<=-M m-m^2<=M^2/4。因此

|v_P-v_Q|<=M^2 min(TV(P,Q),1/4)。

min-b 表示避免分别估计二阶矩和均值平方引入更松的三倍常数。该上界不声称均值界和方差界可同时达到。

## 3. F 连续性与一个局部尖锐常数

令 delta=TV(P,Q)，定义

Omega_TV(delta)
=M delta+beta Delta [sqrt(1+M^2 min(delta,1/4)/Delta)-1]。

对非负 x,y，

|sqrt(1+x)-sqrt(1+y)|<=sqrt(1+|x-y|)-1<=|x-y|/2。

第一步固定 d=|x-y|，根号差随较小自变量增加而减小；第二步由根号凹性成立。结合均值、方差界，

|F(P)-F(Q)|<=Omega_TV(delta)
<=(M+beta M^2/2) delta。

Delta 在最后线性常数中抵消，不表示原 F 不依赖 Delta。

线性常数在 delta 趋于 0 时不能普遍减小。取 P 集中于 0，Q_delta 以概率 delta 取 -M、其余取 0。TV=delta，且

F(P)-F(Q_delta)
=M delta+beta Delta [sqrt(1+M^2 delta(1-delta)/Delta)-1]。

除以 delta 后令其趋于 0，极限为 M+beta M^2/2。此反例纯代数，不调用模型。

## 4. 小幅收益扰动的 Wasserstein 界

不同点质量之间的 TV=1，即使两点很接近。因此浮点收益小误差不能直接冒充小 TV。

若某耦合满足 E|Y-Y'|<=epsilon，则均值差至多 epsilon。固定 b in [-M,0]，

|(Y-b)^2-(Y'-b)^2|
=|Y-Y'| |Y+Y'-2b|
<=2M |Y-Y'|。

再对 min-b 方差表示使用一致差界，得到 |v_P-v_Q|<=2M epsilon。故

|F(P)-F(Q)|
<=Omega_W(epsilon)
:=epsilon+beta Delta [sqrt(1+min(2M epsilon,M^2/4)/Delta)-1]
<=(1+beta M) epsilon。

epsilon 可取 W1(P,Q)；若最优耦合未显式取得，取逼近下确界的耦合序列即可。也可直接使用某个已构造耦合的有效 epsilon。

TV 与 W1 是不同资格前提，不能未经推导互换所测或估计的距离。

## 5. 逐步环境核误差到终值 law

考虑有限时域、相同信息结构和同一固定策略 pi。真实与解析模型共用动作标签和奖励函数。初始联合状态 law 的 TV 至多 delta_0；每步、每个可达联合状态与可行动作的下一联合状态/观测核 TV 至多 delta_t。使未来核闭合的累计收益或相关 belief 必须包含于状态；仅给不充分状态标签的核误差不够。

以上每个 delta_0、delta_t 都在 [0,1]，这是乘积界的必要前提。两条历史相同时，固定确定性策略选相同动作；若策略含随机化，则对相同信息历史的动作分布使用共同耦合抽样，使两边动作相同。逐步核耦合使整个历史一直相同的概率至少为

(1-delta_0) product_t(1-delta_t)。

因而完整路径及其共同终值映射的 pushforward 满足

TV(P_pi,Q_pi)<=1-(1-delta_0) product_t(1-delta_t)
<=delta_0+sum_t delta_t，

和式可截断为 1。离散有限模型可用最大耦合直接构造；一般状态空间须另给可测核及所需耦合条件。

pi 是同一可测历史策略。它即使由 Q 规划得到，也可固定后同时放入 P、Q 比较。若实际编译改变动作规则，或两边奖励函数不同，就不是同一策略/同一终值映射，必须另计编译或奖励误差，不能借此公式把它们设为零。

## 6. 新旧权重接受门

令新旧**实际编译后**策略为 pi_1、pi_0，其真实 law 是 P_i，解析 law 是 Q_i。分别证明 TV(P_i,Q_i)<=delta_i，并令保存的估值满足 |F(Q_i)-Fhat_i|<=epsilon_i。则

F(P_1)-F(P_0)
>=Fhat_1-Fhat_0
-epsilon_1-epsilon_0
-Omega_TV(delta_1)-Omega_TV(delta_0)。

右侧严格为正时，才能由这些前提推出真实 F 严格改进。可将对应项换成各自经证明的 Omega_W。仅做这一对候选接受比较，不需要把误差前提扩张到全策略类。

此式可与固定锚效用的解析 F 下界串接，然后扣除真实 law、实际编译及估值的不确定性。同一误差不能重复扣除，未量化项也不能设为零。全局 F 接受不解除 12 项逐族质量门、旧 F32/L1 约束、数值门或同目标写入/恢复义务。

## 7. 全局最优性传递须统一前提

若同一可行策略类 Pi 的每个 pi 都同时满足 TV(P_pi,Q_pi)<=delta，并且 pihat 属于 Pi 且

sup_{pi in Pi} F(Q_pi)-F(Q_pihat)<=epsilon_opt，

则两端各应用一次 law 界，得到

sup_{pi in Pi} F(P_pi)-F(P_pihat)
<=epsilon_opt+2 Omega_TV(delta)。

不要求 supremum 必须取得；对任意候选先写不等式，再取 supremum 即可。完整观察树的最优性不能直接替代固定共享网络/F32/L1 头族的最优性，编译可行性与误差必须另证。只核过几个候选的 law 误差，也不构成全类统一界。

## 8. 当前工作的范围

有限 HMM 实验采用已声明 kernel 和完整有限 law，能核验矩递推、F32 序列化、实际读出与该解析模型下的全局选择；它不提供真实 HeptaTrader/Hepta Neuron 的环境 law 误差。

解析算子正确、参考 posterior 数值误差小、缓存终端读出一致，都不自动给出本文需要的 delta 或 epsilon。把内部模型改进认证为真实收益改进，需要独立环境/状态充分性证据及适用策略范围。现有缓存尚未提供这种统一证书；本文是诊断和接受接口，不是已修复真实模型根因的结论。

若另有严格递增 h 且 U=h^{-1}(F)，可条件性继承改进符号。若 h 在所涉 U 区间可微，且 L>0、h'<=L，则严格正的 F 改进下界 b 给出 U 改进下界 b/L；若要 |Delta U| 的上界，则另外需要 h'>=l>0，从 |Delta F|<=e 才能推出 |Delta U|<=e/l。不能把本文 F 差直接改标为 U 差。
