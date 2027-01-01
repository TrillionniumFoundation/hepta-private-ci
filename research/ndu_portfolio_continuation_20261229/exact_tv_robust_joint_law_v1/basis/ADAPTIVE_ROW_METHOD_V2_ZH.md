# 自适应联合行采样与时间一致 NDU 校准界 V1

状态：新推导与实现接口设计；尚未取得真实输入的联合条件律校准结果。本文补齐固定样本证明不能直接覆盖在线采样与数据依赖停止的缺口。

## 1. 固定对象与观察顺序

一个 calibration epoch 开始时冻结有限行目录 r=1,...,R、每行完整联合情景支持 E_r（大小 L_r）、encoder/HCSN/decoder 版本和情景映射。行可以包含观察状态、动作、支付支持及模型版本；不能只保留模态边际而丢掉配对情景。

在滤过 F_t 下，第 t 次观察前选择行 C_t；指标 I_t^r=1{C_t=r} 必须是 F_{t-1} 可测的。随后取得该行支持内的完整结果 Y_t。令
p_{t,r}(j)=P(Y_t=j | F_{t-1}, C_t=r).
仅在 I_t^r=1 时使用此条件律。允许采样策略依赖全部已观察历史，不要求各次结果独立同分布，也不要求不同行彼此独立。

完整结果的观察选择须在结果出现前决定。不能按输出好坏、运行成功或奖励大小删去已发生结果后仍使用本样本数。若失败是实际结果之一，应事前纳入完整情景轴；未观察到的反事实不能填入经验计数。

记 N_r(t)=sum_{s<=t} I_s^r。对 N=N_r(t)>0，经验行与已访问时刻的平均条件律分别为

hat p_{r,N}(j)=N^{-1} sum_{s<=t} I_s^r 1{Y_s=j},
bar p_{r,N}(j)=N^{-1} sum_{s<=t} I_s^r p_{s,r}(j).

后者一般随机，也不必等于未来一次使用时的条件律。它是本节可在自适应采样下直接控制的统计对象。

## 2. 可预测选择下的指数超鞅

固定行 r 和任意子集 B⊆E_r，令 X_t=1{Y_t∈B}，P_t=sum_{j∈B}p_{t,r}(j)。定义
S_t=sum_{s<=t} I_s^r (X_s-P_s),
Z_t(lambda)=exp(lambda S_t - lambda^2 N_r(t)/8).

条件于过去，I_t^r 已确定；若为0，Z不变；若为1，X_t∈[0,1]且条件均值为P_t。条件 Hoeffding 引理给
E[exp(lambda(X_t-P_t)) | F_{t-1}, C_t=r] <= exp(lambda^2/8).
因此对每个固定实数lambda，Z_t是初值1的非负超鞅。

引理可直接由倾斜分布证明：K(lambda)=log E[e^{lambda X}]，K''是仍支持于[0,1]的倾斜方差，故K''<=1/4；对K(lambda)-lambda E[X]作两次积分即得lambda^2/8。这里不使用跨时独立性。

令tau_{r,N}为第N次访问行r的时刻。对tau∧T应用有界停止，再以非负Fatou令T趋于无穷，有
E[Z_tau 1{tau<infinity}]<=1。
对确定epsilon>0取lambda=4epsilon，得到

P(tau_{r,N}<infinity,
  hat p_{r,N}(B)-bar p_{r,N}(B)>=epsilon)
<= exp(-2N epsilon^2).

访问时刻可以依赖过去；没有把随机访问样本当成无条件固定独立样本。

## 3. 整张联合行的时间一致 TV 界

对于同一有限支持上的概率向量，
TV(p,q)=max_{B⊆E_r} [p(B)-q(B)].
对全部至多2^{L_r}个子集作单侧并合，固定N有

P(TV(hat p_{r,N},bar p_{r,N})>epsilon,
  tau_{r,N}<infinity)
<= 2^{L_r} exp(-2N epsilon^2).

这是证明中的有限并合；实现不枚举子集。它控制整张联合行，避免先逐坐标控制再乘L_r/2造成更大的维数损失。

取事前固定alpha∈(0,1)，定义整数
k_N=min{k>=0: 2^k >= R N(N+1)/alpha},
m_{r,N}=L_r+k_N.

选择任何b_{r,N}∈[0,1]，若b<1则满足2N b^2>=m_{r,N}。由于e>2，
2^{L_r} exp(-2N b^2)
<= 2^{L_r-m_{r,N}}
<= alpha/[R N(N+1)].

若b=1，则TV>1不可能，不需用尾界。再用sum_{N>=1}1/[N(N+1)]=1，并合全部R行，得到同一事件

P(for every r and every N>=1 with tau_{r,N}<infinity:
  TV(hat p_{r,N},bar p_{r,N})<=b_{r,N}) >= 1-alpha.    (T)

因此在任意数据依赖停止时刻、任意访问数以及随后基于这些数据选择的有限目录策略上，(T)仍同时成立。任意停止是同一事件的选取，不是重新计算一次固定样本置信度。

N=0时没有经验行，接口保留center=None、statistical_radius=None；单列的范围界1不能改名成已获得的经验校准。

## 4. 无浮点 log/exp/sqrt 的可实现边界

固定D=2^24。令
A=R N(N+1) alpha.denominator,
B=alpha.numerator,
k=min{k>=0: B*2^k>=A},
m=L_r+k,
J=ceil(m D^2/(2N)),
q=ceil(sqrt(J)),
b=min(1,q/D).

k通过整数位长和一次比较取得；q通过整数isqrt和一次平方比较取得。由q^2>=J>=mD^2/(2N)可知2N(q/D)^2>=m。所有返回半径都是向外的精确有理数，未调用host log、exp或浮点sqrt。

这是上述具体保守边界的精确实现，不是对所有统计误差作数值认证。原始计数、完整支持、可预测观察规则和未来条件律关系仍须有实际证据。

建议首版实现帽：R<=4096，2<=L_r<=256，0<=N<=2^40，alpha分子分母各<=64bit。A至多159bit；k和m是有界整数，mD^2至多58bit。循环只遍历声明行轴与本行计数，绝不枚举2^L个子集。真实CPU时间与持久化容量由执行入口另记。 时间一致概率结论覆盖任意有限N；当前整数实现只接受N<=2^40，超过即拒绝，不能将理论时间范围解释成无限执行资源。

## 5. 从访问平均律到下一次真实使用

若在同一epoch内，同一行确实满足p_{t,r}=p_r，则bar p_{r,N}=p_r。(T)便成为该真实固定行的时间一致校准。

一般情形必须另提供未来目标律p_r^target与访问平均律的有效差界
TV(p_r^target,bar p_{r,N})<=d_r.
于是同一事件上
TV(p_r^target,hat p_{r,N})<=min(1,b_{r,N}+d_r).       (D)

d_r可包含模型版本变化、条件状态不充分、连续状态分箱误差、外部环境漂移及动作别名误差。未知d_r必须保留None；不能由经验频率稳定、同一encoder文件或足够大的N推导d_r=0。

如果使用分箱的确定性上界d_r，需证明它同时覆盖所有用于访问平均和下一次使用的条件律；仅给相邻两次漂移量而不控制跨期累积不够。

若encoder/头权重更新改变行含义，原样本不可自动挪到新epoch。可为第v个新epoch分配alpha_v=alpha/[v(v+1)]，在新目录冻结后用未来样本作条件分析。条件覆盖后再跨epoch并合仍至少1-alpha；不要求epoch独立。这不允许将同一已经看过的结果重新定义行并重复当作新校准样本。

## 6. 接入 NDU 的共同事件

使用已独审的单位步闭盒模型：
h(u)=(1+rho)u+lambda logcosh(u)，
F_p(y)=E_p[y]-beta(sqrt(1+Var_p(y))-1)，U=h^{-1}(F_p(y)-c)。

条件为M>0，rho>lambda>=0，beta>=0，beta M<=1，子值和真实/声明根均在[-M,0]，两个实际费用各在[0,(rho-lambda)M]。记
a=1/(1+rho-lambda), C_M=M+beta M^2/2.

对节点v，用完整目标律与经验律的TV界r_v（由D或其他有效来源提供）、真实费用差界f_v及叶误差，逐拓扑传播
e_leaf = declared leaf error,
e_v=min(M, a[max_{j∈children(v)} e_j + C_M r_v + f_v]).    (N)

叶误差、费用差f_v及未来漂移差d_r须为路径上成立的有效界；在此前提下所有r_v在事件(T)同时成立，故(N)也在同一事件成立。如果这些外部界仅在另一个共同事件E上成立，且P(E^c)<=alpha_E，则改在(T)∩E上传播，联合覆盖至少1-alpha-alpha_E；不要求E与(T)独立，相关置信预算必须一并记入。

共享DAG仍用同一子节点的已证明误差；无需独立性，不将共享路径费用或误差重复相加。量化叶误差、有限算术区间及统计律误差分别沿各自来源进入，不重复加同一数值区间宽度。

完整有限策略目录已有声明模型下的有效区间[L_x,U_x]，且实际采用的是x_hat，则
V_target^* - V_target(x_hat)
<= min(M, max_x(U_x+e_x) - (L_xhat-e_xhat)).          (R)

同一事件已经覆盖全部目录行，后续选择x_hat无需再按已选策略另付置信度。目录不完整、动作连续而无有效覆盖、任一关键d_r或费用差未知时，不输出该真实regret数值；保留条件范围和未知来源。

## 7. 对当前 HCSN 输出组合路线的实现含义

训练先取得冻结版本的自然输入特征、目标标签与候选完整预测；直接NDU头更新的forward/reverse核给声明目标下的改善。校准层再维护与实际观察时序相符的联合行计数。推理控制器使用(N)(R)及真实资源账选择可采用的组合。

teacher forcing下的外部目标分布与闭环生成后用户/环境的反馈分布是不同目标律。文本next-token验证不能自动覆盖图像、音频、视频质量与多轮交互。联合情景设计应从实际任务评分和反馈定义；它需要可观察的配对结果，而不只是四个encoder输出向量。

Hepta cell可持有row/epoch/version身份、计数与未知漂移状态；HCSN负责状态演化和候选分布；NDU控制器消费有边界的law/fee记录。HIA可承载整数计数、位长、isqrt和误差递推，但原生等价与性能还需实际编译/执行验证。语言不会替代可预测采样和状态充分性假设。

本实现不会触发生成、调用模型、读取权重或修改策略。它为在线实验提供一个可执行的统计接口，并使仍需实证的漂移、状态和费用问题明确进入最终选择界。

## 8. 依据与既有证明的关系

- 本仓库共同闭盒和law/fee传播方法：4da5a7e69274026bc977ce28d7eb73a9ea58af93；代码0557ccf4826a62e2411b46ab902c27b2d44d1568；独立审阅176b8ff9095dc8ddc3169d84e06bd396e90669a3。
- Howard, S. R., Ramdas, A., McAuliffe, J., and Sekhon, J. (2021). Time-uniform, nonparametric, nonasymptotic confidence sequences. The Annals of Statistics 49(2), 1055–1080. DOI:10.1214/20-AOS1991. 出版原件：https://www.imstat.org/publications/aos/aos_49_2/aos_49_2.pdf
- Howard, S. R., Ramdas, A., McAuliffe, J., and Sekhon, J. (2020). Time-uniform Chernoff bounds via nonnegative supermartingales. Probability Surveys 17, 257–317. DOI:10.1214/18-PS321.

时间一致推断采用这些既有概率工具的思想；本文完整推导特定有限联合行、精确有理边界与NDU传播的接线。这里选择可直接审计的保守边界，没有将其声称为最紧的置信序列或新的通用浓缩不等式。
