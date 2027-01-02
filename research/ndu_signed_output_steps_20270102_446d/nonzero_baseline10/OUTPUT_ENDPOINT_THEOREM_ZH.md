# M02 非零基线输出比较与三端点协议

日期：2027-01-02。确定性推导与首次完整前向之前的固定比较扩展；没有运行模型、读取音频/隐藏/权重数值数组或计算新经验收益。原FW、gelsd实际及外部输入协议保持原样。

## 已确认的基线差异

仅比较保存的HIDDEN.train.META.private.json与FROZEN_HEAD_INPUT_BINDINGS.original.json，原speech.pt加载后的末层身份均与零head不同：

| 参数 | 原始F64参数SHA256 | 零head参数SHA256 |
|---|---|---|
| weight | 45799da23980969dbec6c3ca7eb84664bb6bfed2829d35a7bc7813f87455a98f | 5647f05ec18958947d32874eeb788fa396a05d0bab7c1b71f112ceb7e9b31eee |
| bias | 71b63cb3ff3978604770396c3bb125fa0ba9641873e2e77022ab9a343fdbb02b | c35020473aed1b4642cd726cad727b63fff2824ad68cedd7ffb73c7cbd890479 |

原speech.pt为1148085字节，SHA256为3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018。因此已保存的0.7530794%平均MSE改善仍只相对零head。尚不能称为优于原checkpoint，也未识别生产部署基线。

## 任意两个固定输出的矩

在第i条记录的n_i个有效位置上，用<·>表示等权平均。固定目标t、基线p0和候选p1逐坐标位于[-1,1]。定义

d=p1−p0，R=<(t−p0)²>，A=<(t−p0)d>，Q=<d²>，
S=−1/4−R/2。

辅助输出路径p(s)=p0+s d（0≤s≤1）仍有界，其质量精确为

Y(s)=S+s A−s² Q/2。

两端差为A−Q/2。这里0≤R,Q≤4，A²≤RQ，Y(s)∈[-9/4,−1/4]⊂[-4,0]。辅助路径用于比较固定端点，不要求模型的参数直线能实现它。实际输出不满足支持时记录拒绝，不能人为clip后当作原执行。

## 全局目标的二阶下界

取0≤beta≤1/4，K=1+4beta，目标

F(Y)=E[Y]−beta(sqrt(1+Var(Y))−1)。

语音占质量m∈[0,1]，由固定经验组g按任意pi_g混合；其余模态在两端保持同一分布、支持[-4,0]。沿辅助路径记U=Y'、V2=Y''、V=Var(Y)、mu_s=E[Y]。直接求导有

F''=E[a_s V2]−beta Var(U)/sqrt(1+V)
      +beta Cov(Y,U)²/(1+V)^(3/2)，

a_s=1−beta(Y−mu_s)/sqrt(1+V)。

支持界保证0≤a_s≤K。语音上V2=−Q，另一部分为0，故第一项≥−K m sum_g pi_g Q_g。又

|U_i|²=|<(t−p(s))d>|²
       ≤<(t−p(s))²> Q_i≤4Q_i。

Var(U)≤E[U²]≤4m sum_g pi_g Q_g，最后平方项非负，得到

F''(s)≥−(1+8beta)m sum_g pi_g Q_g。

积分余项：
F(Y1)−F(Y0)≥F'(0)−(1+8beta)m sum_g pi_g Q_g/2。

这里不要求p0为零；不作权重拟合、参数路径或原生tanh误差假设。

## 四角点与全部质量混合

令S_g、A_g、J_g为组内S_i、A_i、S_i A_i均值。总基线均值mu∈[-4,0]，方差≤4，故

theta=beta/sqrt(1+Var(Y0))∈[4beta/9,beta]，

F'(0)=m sum_g pi_g[(1+theta mu)A_g−theta J_g]。

括号内分别仿射于theta与mu，矩形最小值取四角。定义

L_g=min_{theta∈{4beta/9,beta},mu∈{−4,0}}
       [(1+theta mu)A_g−theta J_g]
     −(1+8beta)Q_g/2。

于是对全部m、pi及允许的不变另一模态律同时成立：

Delta F_ideal≥m min_g L_g。

可以得到负界；全部分组与最差组应保留。

## 两端实际质量字的误差

实际终端F64质量字记hatY0、hatY1，令

e_i=|hatY0_i−S_i|+|hatY1_i−(S_i+A_i−Q_i/2)|，
E_g=mean_{i in g} e_i。

S/A/Q来自实际输出字和目标的精确有理计算。实际与理想质量端点均须满足[-4,0]支持。F的导数权重绝对值≤K，故同一耦合下有L1转移界K E|deltaY|。逐端相加得到

**Delta F_actual≥m B_s**，

B_s=min_g {min_four_corners[(1+theta mu)A_g−theta J_g]
           −(1+8beta)Q_g/2−K E_g}。

m=0给出零界。若另有完整系统差异D0/D1及真实费用C，需K(D0+D1+C)<mB_s及扣费后的支持条件，才能推出对应严格正净收益。未知误差与费用不填零。

## 半质量比较与既有记录对齐

当m=1/2，允许采用更窄的基线均值范围：
mu∈[(min_g S_g−4)/2,max_g S_g/2]。

为与旧FW口径一致，保留原保守组合：

B_half_separated =
 min_{g,corners}[(1+theta mu)A_g−theta J_g]/2
 −(1+8beta)max_g Q_g/4−K max_g E_g/2。

同时可记录较紧的

B_half_grouped =
 (1/2)min_g {min_corners[(1+theta mu)A_g−theta J_g]
             −(1+8beta)Q_g/2−K E_g}。

二者名称和数值分开。训练64的zero-vs-FW仍对照旧separated下界和双端质量差；original-vs-FW无旧标量结果，必须从首次完整输出重算矩。

## 精确二进制字实现

每个有限F64输出p=u/2^1074，u为精确整数。int16目标t_int经float32除32768再升double对这些值精确，即t_int/2^15。设

v=u1−u0，r=t_int·2^1059−u0。

对n个有效位置，有
R=sum r²/(n·2^2148)，
A=sum r v/(n·2^2148)，
Q=sum v²/(n·2^2148)。

先用任意精度整数求和再构造有理数，不把浮点均值当作精确矩。实际终端质量/MSE字另行完整保存。所有组分母按实际大小：原来源16、外部speaker20、digit8、speaker×digit2。

任意混合只指固定经验组律。外部80的全项目历史接触UNKNOWN，文件有关联，不能将此确定性比较转述为独立总体置信结论。

## 首次完整模型的三端点

在严格加载原模型且22个原参数身份通过后，固定依次执行：

1. original：原speech.pt完整末层保持原值；
2. zero：末层W/b置零，复核原FW构造与实际标量结果；
3. FW：仅复制已冻结同一个F32 W/b，按原模型F64语义精确提升。

三个端点的其余20个参数、eval状态、RNG、输入和mask不变，隐藏特征逐字相同。无训练、外部选头、步长再选择或生产采用。新比较在首次模型前向和外部结果读取之前冻结，原输入选择及预处理协议不覆盖修改。

每端点原64共8批、外部80共10批，总54批/432条完整前向。完整报告zero-vs-FW及original-vs-FW，原64与外部80分开，外部4speaker/10digit/40cell三family分开；不以事后最优family替代完整报告。

每set/endpoint的大输出单独npy，隐藏/质量/MSE可合并小npz；每文件<4MiB、用户artifact≤30，独立总输出预算≤64MiB。依赖、正常CPU600入口、全部源码/输入仍须执行前审阅。本文不启动执行，不授予未知运行环境资格。
