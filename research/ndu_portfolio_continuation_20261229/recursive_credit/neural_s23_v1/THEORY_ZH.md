# 一般 neural encoder 与完整 NDU 的局部单步 S23：证明 v1.1（显式非负 beta 采纳版）

状态：PROOF_AND_IMPLEMENTATION_CONTRACT_ONLY。本文没有运行 encoder、critic、候选、采样、求根、provider 或参数更新。R363 固定菜单、源码和已提交的正常运行请求均保持不变。本文讨论非密码学随机控制；内容校验值仅用于原件身份。

## 1. 结论与所能复用的实际证据

一般可微 neural encoder 可以接入已证明的非零 critic 误差框架，但“可微”本身不够关闭实际单步增益。需要三个独立证据：

1. 在本次真实初态、完整参数身份和条件 law 下，当前点的完整参数梯度误差球；
2. 从全部真实输入及全部需要比较的合法行动出发，覆盖整个实际更新线段的可达域、分支与可行性证据；
3. 同一真实目标在这条线段上的梯度 Lipschitz / 二阶余项上界。

在这些前件成立时，对实际实施的增量 d，若
    L_step := ghat^T d − e_g ||d|| − (L_J/2)||d||² > 0,
则 J(theta0+d)−J(theta0) >= L_step > 0。e_g 是当前点误差，不是整段误差；L_J 是真目标的整段界，不是 critic AD 的点 Hessian。证书对局部一步成立，不证明非凸训练全局最优、Merton 闭式解或全模态大模型已完成。

R362 已实际资格的是其固定有限 C2 模型、指定初态和冻结 critic 的 EV/EK/EG；并已观察到优化 normal residual 很小而真实 credit 误差非零。它不能直接赋给另一 HCSN/encoder 模型。若新 encoder 在 theta0 逐输入精确落入那些已资格状态，且其物理参数映射、law、状态语义和目标完全相同，可以按第 7 节搬运这些点证书。否则必须为实际新初态重新做完整 residual 资格；不得将新对象的未知项写成零。R363 的完整 B 输入证书在本文件写作时仍属已审固定候选，不能伪装成已取得的运行结果。

本文的推导直接展开复合、期望和隐函数二阶导数，所有前件明列。引用的项目原件及实际状态见 SOURCE_EVIDENCE_ZH.md 和 SOURCE_PINS.json；不借未读文献补假设。

## 2. 同一目标、参数身份与完整状态

令 theta∈R^p 是本次可更新的全部物理参数。它包括被更新的 encoder、transition、条件 law、边界效用、成本及 decoder/reward 的参数；critic 拟合系数 wbar 固定。参数共享必须以唯一全局坐标和明确 alias map 表达，不能把同一权重算成两个独立参数，也不能漏掉跨层的同一参数。

对固定原始输入 x，完整初态为 z0=E_theta(x)。E 必须输出本模型需要的全部初值：特征、隐藏态、可学习边界、时钟、预算、reset/refractory age/law state 等。固定预处理可以并入输入定义；可训练预处理必须并入 E。离散文本 token、固定像素、采样音频本身不必对 x 可微，要求是声明输入下 theta 的正确导数。序列长度、视频帧数和合法预处理域属于输入合同。

有限时域完整图的一个行动满足
    U_a(z,theta,xi)=V_next(F_a(z,theta,xi),theta),
    xi ~ p_a(xi | z,theta) dmu_a(xi).
基准测度 mu_a 在所证区域固定；第 4 节说明零概率和移动支持。每一个后继 V 使用同一物理 theta。对于最优 Bellman envelope，资格域要包含全部合法行动的比较及其后继闭包，而不是只包含本次选择/访问的路径。

沿用 R360–R363 风险和 positive-advantage 目标，固定偏好时：
    m=E[U], q=E[U²], v=q−m² >= 0,
    r=sqrt(1+v/delta), R=m−delta beta(r−1),
    H(A)=(1+delta rho)A+delta lambda log cosh(A),
    Q=R−g−c, A=H^{-1}(Q),
    V=g+max(0, A_a : 全部合法继续行动 a).
终端和 STOP-only 直接 V=g。分支不同可有不同偏好/时钟，但每行身份固定。真实和冻结值域、beta B<1、rho>lambda>=0、delta>0 等前提依 R362；本文的二阶推导还显式要求相关下界在整段域内成立。

主目标是固定外层输入分布 pi 下
    J(theta)=E_x[V0(E_theta(x),theta)].
这是一组 conditional NDU 的外层均值。它一般不等于把所有输入/outcome 混成一个 joint NDU 后再取风险；后者有额外的输入间均值方差。若 pi、输入选择或其权重随 theta 改变，必须加第 8 节外层 law 项。其他直接效用项 d(x,theta) 可加进 J，必须同时计入梯度误差和曲率界。计算成本、输出效用、decoder 参数不能在定义目标时消失。

## 3. transition 的完整一阶与二阶复合

以下对一个行动省略下标。令 y=(z,theta)，T(y,xi)=(F(z,theta,xi),theta)。在固定 xi 下：
    D_y U = (D_y T)^T D V_next,
    D_y² U = (D_y T)^T (D² V_next) (D_y T)
             + sum_j (partial_{T_j} V_next) D_y² T_j.             (N1)

第二项是 transition 的曲率，不能用一次 VJP 或 frozen linearization 替掉。由于 T 的最后 theta 坐标是 identity，其二阶导数为零；F 坐标的二阶导数不能删除。明确的块式为
    U_z = F_z^T V_z,
    U_theta = V_theta + F_theta^T V_z,
    U_zz = F_z^T V_zz F_z + sum_i V_{z_i} F_{i,zz},
    U_ztheta = F_z^T V_zz F_theta + F_z^T V_ztheta
               + sum_i V_{z_i} F_{i,ztheta},
    U_thetatheta = V_thetatheta + F_theta^T V_zz F_theta
                  + F_theta^T V_ztheta + V_thetaz F_theta
                  + sum_i V_{z_i} F_{i,thetatheta}.              (N2)
所有后继项均在 (F(z,theta,xi),theta) 取值。两个混合项通常不同形状、互为转置，不能丢掉其中一个。

若直接沿本次线段 theta(t)=theta0+t d 传播状态，点表示 d/dt，则
    dot z_next = F_z dot z + F_theta d,
    ddot z_next = F_z ddot z
                 + F_zz[dot z,dot z]
                 + 2 F_ztheta[dot z,d]
                 + F_thetatheta[d,d].                          (N3)
实际初值 dot z0=J_E d，ddot z0=D²E[d,d]。这条 directional jet 保留完整交叉项，能避免存整个参数 Hessian；它不是删除 Hessian 的近似。若 theta 路径不是直线，还需 F_theta ddot theta 及相应项。

条件 law 也经过同一 encoder/state 复合。例如 ell(z,theta,xi)=log p(xi|z,theta)，在 z=E_theta(x)：
    D_theta ell = ell_theta + J_E^T ell_z,
    D_theta² ell = ell_thetatheta + J_E^T ell_zz J_E
                  + J_E^T ell_ztheta + ell_thetaz J_E
                  + sum_i ell_{z_i} D_theta² E_i.              (N4)
对每个 F_i 应用同一式得到 F(E_theta(x),theta,xi) 的完整二阶导数。共享参数会出现在这些混合项中；不能以“encoder 与 body 是不同模块”为由当作独立变量。

## 4. 条件 law 的二阶项：score、概率 Hessian 与固定支持

设 p>0，s=D_y log p，L=D_y² log p，C=L+s s^T。要求 U、DU、D²U 和 p 的导数可在所证域内交换微分与积分，例如存在对每个需要的项一致可积的支配函数。固定有限 outcomes 且各概率、U 在邻域 C2 时可逐项求导，无需独立性假设。

精确总体式是
    D m = E[DU + U s],
    D²m = E[D²U + DU s^T + s DU^T + U C],
    D q = E[2U DU + U² s],
    D²q = E[2 DU DU^T + 2U D²U
             + 2U(DU s^T+s DU^T) + U² C].                    (N5)
其中 C 的 s s^T 不能省掉。仅对固定采样路径做 AD 会漏掉 score 和 law Hessian；仅加一阶 score 也没有资格二阶曲率。U 与 score 可以强相关，式中没有把乘积的期望错误分解成期望乘积。

对固定有限 outcome 宇宙，可不使用 log：
    D m = sum_j [p_j DU_j + U_j Dp_j],
    D²m = sum_j [p_j D²U_j + DU_j Dp_j^T
                + Dp_j DU_j^T + U_j D²p_j].                  (N6)
q 的式子将 U 换成 U²。这容许零概率，但完整 outcome 宇宙、U_j 的定义、p_j>=0 及其导数都须在同一区域合法。不可把当前 p_j=0 的未来可能出现项删掉后仍声称完整 law；也不可对零概率取 log。归一化身份 sum p=1、sum Dp=0、sum D²p=0 要与同一 law 一致。

可用固定 base-noise 重参数化把 law 全部放入 F，此时 base score 为零。若选择参数化 density 表示，则要保留其 score。两种表示必须各自完整；不能既用一个不完整 pathwise 导数又省 score，也不能把同一次 law 变化算两遍。

移动积分支持不能借固定支持公式蒙混。例如 Uniform(0,theta) 的 f(x)=x 有 E f=theta/2；只在内部用 score −1/theta 得到 −1/2，漏掉端点通量 +1。应改用固定 u∈[0,1]、x=theta u 的完整重参数化，或显式计入边界项。Brownian first-passage 的随机时间也不能直接当平滑 deterministic event time；见第 12 节。

## 5. 风险、隐式 advantage 及可学习偏好的所有项

由 v=q−m²：
    Dv=Dq−2m Dm,
    D²v=D²q−2 Dm Dm^T−2m D²m.                              (N7)
固定 beta、delta 时，沿用本项目的 r=sqrt(1+v/delta)：
    DR=Dm−beta/(2r) Dv,
    D²R=D²m−beta/(2r) D²v
         + beta/(4 delta r³) Dv Dv^T.                       (N8)
这里的 delta 因子不可替换成另一个风险定义；风险定义和概率律变动属于目标变动。

固定 H 时：
    DA=DQ/H_A,
    D²A=D²Q/H_A−H_AA(DQ)(DQ)^T/H_A³.                     (N9)
在正 advantage 继续域，H_A=1+delta rho+delta lambda tanh A，
H_AA=delta lambda sech² A，H_A>=1+delta rho>0。若跨到负 A，不能继续使用只对 A>=0 的收紧下界；可以另证全域正下界或保留分支拒绝。

若 beta、delta、rho、lambda 也随 y 更新，R362 的“固定偏好”一阶残差式必须扩充；不能原样复用。完整二阶表达可用 eta=(m,v,beta,delta) 和外函数 R=risk(eta)：
    D²R=(Deta)^T risk_{eta eta} Deta
         + sum_j risk_{eta_j} D² eta_j.                    (N10)
令 f(v,delta)=delta(sqrt(1+v/delta)−1)，则
    f_v=1/(2r),
    f_delta=(r−1)²/(2r),
    f_vv=−1/(4 delta r³),
    f_vdelta=v/(4 delta² r³),
    f_deltadelta=−v²/(4 delta³ r³).
risk=m−beta f，故 risk_v=−beta f_v、risk_beta=−f、
risk_delta=−beta f_delta；
risk_vv=−beta f_vv、risk_vbeta=−f_v、risk_vdelta=−beta f_vdelta、
risk_betadelta=−f_delta、risk_deltadelta=−beta f_deltadelta、
risk_betabeta=0；m 的二阶交叉为零。这列出了偏好和时钟的交叉项。

对 H(A,y)=Q(y)，H_y 表示固定 A 的偏导，隐函数式为
    DA=(DQ−H_y)/H_A,
    D²A=[D²Q−H_yy−H_Ay(DA)^T−(DA)H_Ay^T
          −H_AA DA DA^T]/H_A.                              (N11)
令 b(y)=delta rho，l(y)=delta lambda，则
    H_y=A Db+logcosh(A) Dl,
    H_Ay=Db+tanh(A) Dl,
    H_yy=A D²b+logcosh(A) D²l,
    D²b=rho D²delta+delta D²rho
          +Ddelta Drho^T+Drho Ddelta^T,
l 同理。所有 g、c 的一二阶导数进入 Q=R−g−c；最终 V=g+A 仍加回 g 的完整导数。

这些式子同时给一般光滑 driver 的实现合同：必须提供 H_A 的严格正下界以及 H_y、H_Ay、H_yy、H_AA 的可靠界。只知道某点求根收敛和 H_A 非零，不给整段非退化性。

## 6. 不借 critic Hessian 的非循环真曲率上界

这是可执行数学路线，而不是把未知真梯度常数预填进证明。对每个声明可达区域、完整行动及 outcome，独立提供 primitive bounds；从真终端 g 的 jet 开始后向归约。以下所有范数为 Euclidean / induced operator norm，向量值二阶项取 bilinear operator norm。

假设下层真 value 已有
    |V_next|<=M0, ||DV_next||<=M1, ||D²V_next||<=M2,
并有 T=(F,theta) 的 ||DT||<=T1、||D²T||<=T2。则由 N1：
    U0=M0, U1=M1 T1, U2=M2 T1²+M1 T2.                        (N12)
T1/T2 必须包括所有 z/theta 坐标和参数 alias，不能只用 F_z。

固定有限概率表示可取
    P1 >= sum_j ||Dp_j||, P2 >= sum_j ||D²p_j||；
正 density 表示可取
    P1 >= E||s||, P2 >= E||D²log p+s s^T||.
这些上界在整个区域一致有效，且所有相乘的 Uj 界覆盖完整支持。由 N5/N6：
    m1=U1+U0 P1,
    m2=U2+2U1 P1+U0 P2,
    q1=2U0 U1+U0² P1,
    q2=2U1²+2U0 U2+4U0 U1 P1+U0² P2,
    v1=q1+2U0 m1,
    v2=q2+2m1²+2U0 m2.                                    (N13)
这些是非负充分上界，可能很松；相关性没有被假设成独立性。

固定偏好、delta>=delta_min>0、0<=beta<=beta_max：
    R1=m1+(beta_max/2)v1,
    R2=m2+(beta_max/2)v2+beta_max v1²/(4delta_min).
令 Q1=R1+g1+c1、Q2=R2+g2+c2。若整段 H_A>=h>0、
|H_AA|<=hAA，则
    A1=Q1/h,
    A2=Q2/h+hAA Q1²/h³,
    M1_current=g1+A1,
    M2_current=g2+A2.                                     (N14)
|V| 界必须来自已证值域/可靠区间，不能以样本最大值代替全域界。终端、严格 STOP 和 STOP-only 直接取 gj；全部行动和状态区域的上界按真实图归约。

可学习偏好使用 N10 的 outer Hessian 和 N11。若另有
||H_y||<=hy、||H_yy||<=hyy、||H_Ay||<=hAy，则
    A1=(Q1+hy)/h,
    A2=(Q2+hyy+2hAy A1+hAA A1²)/h.                        (N15)
固定偏好就是 hy=hyy=hAy=0。未知的 H_y 等不允许用零代替。

证明为逐层 N1、N5、N7、N8、N9 的三角不等式和 operator norm 次乘性；有限无环图后向归纳，不使用无穷时域收缩或未知真 Hessian 启动。真 M1/M2 来自终端与 primitive 证据，和 critic 拟合独立。可以用已经在整个区域资格的 ||Kbar||+EK 等收紧 M1；R362 的单个基点 EK 不能当整个区域 M1。

若统一支持界不存在，可以以显式可积包络直接控制 N5 每项，但需要另一完整的积分界实现合同；未经证明的有限截尾不能当全支持。有尾部概率而无导数/曲率尾部控制也不够。实现 v1 对未覆盖项返回 unavailable。

## 7. 将非零实际 critic 证书接到 neural encoder 基点

先固定 theta0、真实输入总体、完整图、law 和实际 wbar。R362 的 EV/EK/EG 递推在这些对象的当前点/声明域给出
    |V−Vbar|<=EV, ||V_z−Kbar||<=EK, ||V_theta−Gbar||<=EG.
其中经验 residual 已加 xi 和未覆盖的数值项 nu，形成总体 residual；优化 normal residual 仅控制拟合问题，不是 EG。critic AD 可以提供候选 Kbar/Gbar，资格来自完整方程 residual 和稳定性，不由 AD 名字赋予正确性。

### 7.1 同一真实初态

当前初态 z=E_theta0(x) 精确对齐，Jbar_E 的误差
epsilon_J>=||J_E−Jbar_E||，则
    ghat_x=Gbar_x+Jbar_E^T Kbar_x,
    e_x=EG_x+||Jbar_E|| EK_x
               +epsilon_J(||Kbar_x||+EK_x).                  (N16)
由 G−Gbar、Jbar^T(K−Kbar)、(J−Jbar)^T K 三项相加即证。
固定完整输入总体时
    ghat=sum_x pi_x ghat_x,
    e_g<=sum_x pi_x e_x+e_direct+e_outer.                    (N17)
共享参数、共享 w、同批或跨输入相关性不会产生额外一阶交叉项，因为 pi 固定且目标是线性外层均值；也不能据此把条件内部风险改成联合风险。每个输入先取得其自己的总体 residual 证书，再加权。只看训练中访问过的输入不满足 N17。

### 7.2 局部物理参数映射

若已有 critic 针对 phi∈R^r，而全局神经参数为 theta、phi=P(theta)，则 f=V(E_theta(x),P(theta))，
    Df=B^T V_phi+J_E^T V_z,  B=DP(theta).
对 Bbar、Jbar 及其误差 epsilon_B、epsilon_J：
    e_x<=||Bbar|| EG_phi+epsilon_B(||Gbar_phi||+EG_phi)
          +||Jbar|| EK+epsilon_J(||Kbar||+EK).               (N18)
这允许把原 C2 的 scalar physical parameter 嵌入较大 encoder 参数向量，但只在 phi0、z0、law、状态语义与原资格对象完全相同的点。它不能把原 C2 critic 变成 HCSN critic。

若 P 是非线性，整段 Hessian 还含
    B^T V_phiphi B + J^T V_zz J
    +J^T V_zphi B+B^T V_phiz J
    +sum_i V_{z_i} D²E_i+sum_j V_{phi_j} D²P_j.             (N19)
跨参数共享已由 B/J 同坐标表达。原来 E=x+2theta 的合成 e_theta 不能直接给新 J；要从原 EK/EG 重算 N16/N18。

### 7.3 初态近似与数值误差

若估计在 zbar，真初态在 z，||zbar−z||<=epsilon_z，则需连接段上的真实
||D_z V_theta||<=L_Gz、||D_z V_z||<=L_Kz。N16 另加
    (L_Gz+||Jbar_E||L_Kz)epsilon_z,
并将 epsilon_J 的乘数改为
    ||Kbar(zbar)||+EK(zbar)+L_Kz epsilon_z.                  (N20)
Jbar 与真 J 的比较仍绑定真实 encoder/同一 theta0。若还有物理 phi 对齐误差，应用完整 augmented state (z,phi) 的 jet 界增加对应项。未知连接段、chart 或 law 对齐时不输出梯度资格。

所有 residual、Jacobian、score 和范数计算应使用可靠区间或显式误差包围；每项只能记一次，不得既在 residual 又在 nu 重复扣减。已经证明的模型误差与数值误差也不能代替未知真实 law 偏差。

## 8. encoder、输入 law 与真目标的整段 Hessian

对固定输入 x、同一目标 f_x(theta)=V0(E_theta(x),theta)：
    Df_x=V_theta+J_E^T V_z,
    D²f_x=V_thetatheta+J_E^T V_zz J_E
            +J_E^T V_ztheta+V_thetaz J_E
            +sum_i V_{z_i} D²E_i.                         (N21)
后面的 encoder 曲率乘真 V_z 是关键项；只给 J_E 的上界不够。若某层参数同时出现在 E 与 V 中，两个 mixed 项负责其交叉依赖。

在整个可达域有
||V_thetatheta||<=Ltt、||V_ztheta||<=Lzt、||V_zz||<=Lzz，
||J_E||<=Jmax、||D²E||bilinear<=E2、||V_z||<=Kmax，
则
    L_x<=Ltt+2Jmax Lzt+Jmax² Lzz+Kmax E2.                  (N22)
可用 sum_i |V_{z_i}| ||D²E_i|| 取代最后项以按坐标收紧。这里 E2 是向量值 bilinear operator norm，使
||D²E[u,v]||<=E2||u||||v||；不是随便取各坐标最大值而遗漏维数。

固定 pi 给
    L_J<=sum_x pi_x L_x                                   (N23)
或有可积主导函数时取其期望上界。共享参数不产生跨输入的 Hessian 乘积，因为 J 仍为线性和。若把输入 risk 聚合在同一个非线性 NDU，必须重新按 N5–N10 计算，N23 不再直接描述那个目标。

若外层 q_theta(x) 也变，设 s_o=Dtheta log q，C_o=D²log q+s_o s_o^T：
    DJ=E_q[Df_x+f_x s_o],
    D²J=E_q[D²f_x+Df_x s_o^T+s_o Df_x^T+f_x C_o].        (N24)
需要固定支持/完整 boundary 项及支配微分条件。若 |f_x|<=M_f、
||Df_x||<=G_f，E||s_o||<=S_o、E||C_o||<=C_o_bound，则额外曲率可取
    2G_f S_o+M_f C_o_bound.
当前点 gradient 证书也必须资格 f s_o 的 value/score/统计误差；N16 自身不含它。
外层有限 p 的直接概率导数版本与 N6 相同，可处理结构零概率。

## 9. neural encoder 的可计算 jet 与非光滑激活

“neural”不会破坏链式法则，但其参数化和 activation 必须真实进入 jet。对层
    a_l=W_l(theta) h_{l−1}+b_l(theta), h_l=sigma_l(a_l),
沿实际直线的方向导数为
    dot a=dot W h+W dot h+dot b,
    ddot a=ddot W h+2 dot W dot h+W ddot h+ddot b,
    dot h=diag(sigma'(a))dot a,
    ddot h=diag(sigma'(a))ddot a
            +sigma''(a) elementwise (dot a)².                (N25)
W/b 是全局 theta 的直接坐标时 ddot W=ddot b=0，但 2 dot W dot h 通常不为零。可学习 scale、weight tying、低秩参数化或 P(theta) 要保留对应二阶项。attention 的 softmax、归一化、门控、时间步和 residual join 也是 primitive；它们不是默认常数。

在有界参数/激活区域，若 ||W||、|sigma'|、|sigma''| 等有可靠上界，可由 N25 或 augmented 参数的完整链式法则传播 Jmax/E2。Layer/RMS norm 的分母必须有全域严格下界；softmax/exp、sigmoid/softplus 的数值分支还要与所证实数函数的误差合同对应。一次 AD/HVP 或有限差分一致只是点实现检查，不能当 sup 曲率证据。

C2 是充分条件，不是必要条件。若目标 C1，沿线段的梯度绝对连续且几乎处处 Hessian 有相同可积/统一界，积分版 S23 仍成立。有限个 piecewise C2 chart 若值和一阶导数在界面准确接合、各段二阶界一致，并保证该绝对连续条件，可用 C1,1 版本。

ReLU 在折点不 C1；除非整条相关可达路径有 activation pattern margin，或另证最终复合目标恰好一阶接合，不套这里的 C1/C2 定理。单个算子含 if、floor、clamp 也不自动判定整体非 C2：例如完整 cardinal cubic B3 向量精确地在 knot 二阶接合，见源码核验。反之，只有 forward 有限或 PyTorch 能调用 double backward 并不能证明 C2/C1,1。

## 10. 从真实可达域到分支和可行性整段资格

令 Theta_seg={theta0+t d:0<=t<=1}。先构造包含它的参数区域，再从完整输入支持 X 推前：
    R0 ⊇ {E_theta(x):x∈X,theta∈Theta_seg},
    R_next ⊇ {F_a(z,theta,xi):
              (z,theta)∈R_current×Theta_seg,
              a为全部需比较合法行动, xi为完整支持}.          (N26)
可保留 z/theta 相关性来收紧，也可用更大的 box；更大的 box 失败只说明该包围太松，不允许缩成未证明的 visited 子集。每个区域内还须验证概率合法、物理状态约束、成本/预算、归一化、solver denominator、domain 和完整 horizon 的闭合。

严格 STOP 要所有行动 Q_a<=−m_stop<0；严格继续 a 要 A_a>=m_cont>0 且
A_a−A_b>=m_ab>0 对全部其他行动，并且可行集合在所需邻域不变。margin 可用真区间或有 EV/xi/nu 的冻结 critic 区间证明，不必先解真 value oracle。STOP-only 的后继集合为空，直接边界；不制造采样或继续导数。

由终端 C2 后向归纳：每个行动 backup 由 N1–N11 为 C2；严格 margin 使 envelope 在局部选择唯一同一分支，故 V=C2。紧致线段及统一 jet 上界给 N22。输入不同可以选择不同分支，不能在同一输入的参数线段无证切换。并列行动若最终 value/gradient 恰好匹配可另证 C1,1，但 tie 本身不提供该证据。

有限网格的最小 margin 或最大 Hessian 不是整段证书。可用 interval arithmetic、解析界、带已证明 Lipschitz 延拓的覆盖、或完整可达分析；每一种必须给覆盖/舍入证据。以点 Hessian 推导同一区间 Hessian 上界存在循环时应拒绝；可先从 primitives 得到粗界，再据此收紧覆盖。长序列的界可能爆炸；有效但无用的上界必须保留，不能冒称 S23 已通过。

## 11. 单步定理、方向版本、统计事件与实际实施

假设第 2–10 节前件成立；在 theta0 有 ||DJ−ghat||<=e_g；
J 在 Theta_seg 邻域 C1，且沿线段梯度绝对连续，几乎处处
|d^T D²J(theta0+t d)d|<=L_J||d||²。
由一维积分，令 j(t)=J(theta0+t d)：
    J(theta0+d)−J(theta0)
       =DJ(theta0)^T d+integral_0^1(1−t) j''(t)dt
       >=ghat^T d−e_g||d||−L_J||d||²/2.                   (N27)
因此 N27 正数是同一目标的局部单步增益保证。若能直接证明
|j''(t)|<=M_d，无需全参数 operator norm，余项可用 M_d/2；若有可积方向界 B_d(t)，用 integral(1−t) B_d(t)dt。它们仍必须覆盖全部 t 和真实 law。

Adam、预条件、clip、projection、参数合并或 checkpoint 舍入后的实际增量才是 d。先对请求的 d 检查、后实际走另一个 d，不构成证明。d=0 给下界 0，不能宣布正增益。用一个 point certificate 接连多步是过期证据；下一步至少要重新对齐参数/状态及 requalify 当前梯度，除非预先已证明相应全域证书。

若资格依赖统计事件，N27 是该共同事件上的结论：
- R362/R361 的 conditional-iid、冻结候选、完整 interface/导数族和 xi 仍需成立。
- d 可以依赖本轮已取得的梯度证书，只要所用曲率/分支资格可靠覆盖选择后的实际整段，或者事前统一事件覆盖全部可能选择。
- 若曲率/branch 也用样本估计，应给同一事件的完整联合覆盖，或先冻结 d 再取新的条件资格数据；不能把同批选择后的小 residual 当无偏或免费置信界。
- 自适应轮次 t 需要条件失败预算 delta_t，任意多轮同时声明使用 sum_t delta_t<=delta_total。依赖事件不相乘；可用并集界。不知道总轮数时应预先用可求和预算或真正 anytime 证书。
- 本文没有新增任何二阶统计采样方案的实际证据；其经验上界缺少统一覆盖时返回 unavailable。

实际值验证另分账：若 before/after objective 区间分别为 I0/I1，
observed_gain_lower=I1.lo−I0.hi。它用于独立比较 N27，不作为训练标签、不反向补小 e_g。若要声称量化/数值部署目标 J_deploy 的提高，而已证明
|J_deploy(theta)−J(theta)|<=eta(theta) 在两端成立，则
    J_deploy(theta1)−J_deploy(theta0)
        >=N27_lower−eta(theta0)−eta(theta1).                (N28)
这不要求对硬量化作虚假的光滑导数，但 eta 必须真实资格。Q24 接口的范围/身份检查本身不给 eta，更不给 encoder Jacobian。

## 12. HCSN event/reset 与 first-passage：允许什么、缺什么

### 12.1 确定性 hybrid event 的充分条件及全部时间项

对一个事件，事件前流 X^−(t,theta) 满足 dot X=f^−(t,X,theta)，guard 为 h(t,x,theta)=0。固定端点时间、不发生同时事件，并令
    G(t,theta)=h(t,X^−(t,theta),theta),
    G(tau(theta),theta)=0, |G_t|>=nu>0.
要求在整个参数线段和事件邻域：flow/guard/reset 为 C2；事件数、顺序、mode 固定；相邻事件和端点有严格时间分离；无漏掉的先发生 guard。完整 Markov 状态含 mode、age、reset 内态；只存一个 boundary 标量不自动满足。

隐式事件时间：
    tau_i=−G_i/G_t,
    tau_ij=−(G_ij+G_ti tau_j+G_tj tau_i
                      +G_tt tau_i tau_j)/G_t.              (N29)
这里 X_i、X_ij 是固定 t 的参数导数；完整项为
    G_i=h_x X_i+h_i,
    G_ij=h_x X_ij+h_xx[X_i,X_j]
             +h_xi X_j+h_xj X_i+h_ij,
    G_ti=h_ti+h_tx X_i+h_xi f^−+h_xx[X_i,f^−]
                   +h_x(f_i^−+f_x^− X_i),
    G_tt=h_tt+2h_tx f^−+h_xx[f^−,f^−]
                   +h_x(f_t^−+f_x^− f^−).
所有量在同一事件前侧；不能把 guard 对参数的显式偏导和 state 引起的偏导混为一项。

事件前落点 e(theta)=X^−(tau(theta),theta) 满足
    e_i=X_i+f^− tau_i,
    e_ij=X_ij+(f_x^−X_i+f_i^−)tau_j
              +(f_x^−X_j+f_j^−)tau_i
              +(f_t^−+f_x^−f^−)tau_i tau_j+f^− tau_ij.
若 reset 为 R(t,x,theta)，则 post-event state b=R(tau,e,theta)：
    b_ij=R_x e_ij+R_t tau_ij
         +R_xx[e_i,e_j]+R_xt(e_i tau_j+e_j tau_i)
         +R_xi e_j+R_xj e_i+R_ti tau_j+R_tj tau_i
         +R_tt tau_i tau_j+R_ij.                            (N30)
随后到固定终点 T 的 flow Phi^+(T,tau,b,theta) 还须作完整 N1 二阶复合。只对 reset R_x 求导会漏掉 tau 变化以及事件后可流动时间的改变。

一阶固定物理时间的 saltation 作为核对：
    S=R_x+(f^+−R_x f^−−R_t)h_x/(h_t+h_x f^−),
    X_theta^+=S X_theta^−+R_theta
          +(f^+−R_x f^−−R_t)h_theta/(h_t+h_x f^−).          (N31)
它不替代 N29/N30 的二阶时间项。若 ||G_theta||<=g1，
||G_thetatheta||<=g2、||G_ttheta||<=gt1、|G_tt|<=gtt，则
    ||Dtau||<=g1/nu,
    ||D²tau||<=(g2+2gt1 g1/nu+gtt g1²/nu²)/nu.
这解释了 grazing 时曲率界为何可能爆炸。nu 未证、事件合并、count/order 变化或 guard tie 时，标准 C2 路线返回 EVENT_TOPOLOGY_UNPROVED。不能从有限轨迹未撞到 guard 推出整段通过。

一个复合 readout 可能让 reset 的不连续项准确抵消，因此“存在 reset”并不证明最终标量目标必定不可微。若要利用这种抵消，必须对同一完整 readout 证明值/一阶接合及全段界，而不是只对 reset 前后状态作默认 AD。PD01 的 filtered+phase 恰有可能出现这种结构，本文不把 spike-count 的跳变直接等同 logits 的跳变。

### 12.2 Brownian first-passage 必须走完整 law 合同

Brownian 路径不满足上面的经典时间可微 flow 前件；不能把 N29 的 deterministic transversality 直接搬给其首次到达时间。可以通过完整 Markov transition law、可微密度/概率及 N5/N6，或者另有证明的 pathwise 表示来处理；reset/refractory age、剩余质量等是 law 状态的一部分。移动边界、吸收通量、初态依赖和 parameterized reset 的导数都需要真实定义。

已读 first_passage_reset_20261229_r2/model.py 是固定范围内、从 fresh active 初态出发的单日期计数 law；它返回 3×7 Jacobian，文件明确不是任意移动边界或 restartable scalar-state 求解器。它没有给本文所需全域 Hessian 或完整多步 Markov kernel。floor(date/dead) 用于有限求和长度；不能仅凭 floor 判定实数 law 不可微，也不能仅凭返回一阶导数宣布可微到二阶。eta=0、剩余时间阈值、数值裁剪/underflow 与真实 law 需分别证明极限接合及误差。

### 12.3 四个实际代码 profile 不能混用

1. HCSNPD01：固定 8 点、24 cell、10 logits 的 f32 推理；每次调用 zero state。它包含 hit/reset、piecewise-linear table、clamp/数值分支及 argmax。源码没有全 NDU/encoder parameter jet 资格。须先说明训练目标是否包含 integer spike_count 或 argmax，以及对表格 knot、shape 分支和 reset 复合是否有覆盖/接合证明。不能用 R363 的 L_J=25/512 给它赋值。
2. HCSNQ001：显式 Euler/FIFO 的完整离散 law-state，8 cell 每个含 boundary、40 active、8 age、escape，总计 400 个实状态，固定 166 参数。完整 cardinal B3 deposition 在有效槽域内为 C2；sigmoid/softplus 的实数表达也不能因 if/abs 就判非光滑。它是较适合构建 real-valued primitive jet 的具体目标，但还缺整段实际参数/输入域、NDU 目标接合、误差传播及数值模型误差资格。它不是连续 Brownian law 的精确求解。
3. direct_stem 的 input-frozen Erlang affine specialization：率依赖层输入，明确不依赖本层 previous boundary，因而可作 affine scan。这是模型限制，不能当任意 HCSN recurrence。hit 在 x=0 左/右二阶为 −3/2、1/2，一阶都 −3/4；put 左/右二阶为 0、−9，一阶都 0，故这些 primitive C1 非 C2。可以单独证明 C1,1 并使用第 9/11 节，但 near-series/exact-tail 的数值切换还要误差/接合合同。
4. linear_work_scan 的 first-order custom backward 标注 once_differentiable；second_order.py 是另一个支持继续构建导数图的 profile。二阶实现接口可用不等于已取得真实全域 Hessian，也不能清除 upstream channels/series 的分段边界。共享 encoder 的 Q24 runtime contract 仅绑定一次 forward、参数 generation、输入和特征身份；它没有 encoder Jacobian/Hessian 或训练状态合同。

对 QVI 可做一个纯代数的 primitive 可行性观察：边界 b、target∈[−0.45,−0.05] 时，v=1.5(target−b)∈[−0.6,0.6]；DT=0.0125，使新边界是 b 与 target 的凸组合。diffusion=1/32、SPACING=1/20 给 right∈[1.5,13.5]、left∈[11.5,23.5]、kill=25；最大 outgoing<=48.5，故 stay>=0.39375。这只证明所列精确实数条件下的系数非负，不是运行结果或完整 NDU 曲率证书。observations 的 denominator 也可由 0<=psi_reset<=1、delta=e^(−0.05)<1 得到 1−delta psi_reset>=1−delta>0；实际浮点误差和整个 primitive jet 仍须单列资格。

## 13. 固定反例与拒绝结论

下面全部是纸面构造/源码代数；没有执行新科学实验。

- 缺 encoder 曲率：V(z)=z、E_theta=theta−M theta²。在 0 的梯度都是 1，J_E(0)=1；若只看 V 的零 Hessian 会预测任意小正步无二阶损失，真实损失含 −M d²。未知 D²E 不能填零。
- 可微不等于可用统一二阶界：E_theta=theta−|theta|^(3/2) 是 C1，但其梯度在 0 附近不 Lipschitz；没有有限 L 支持这里的二次余项合同。可另证不同阶余项，但不能宣称本 C1,1/C2 门已过。
- 小的 value/gradient 误差不控制真曲率：V(theta)=−1/2+(epsilon/omega)sin(omega theta)、Vbar=−1/2，有 EV<=epsilon/omega、EG<=epsilon，但真二阶导数幅值为 epsilon omega。只给 R362 一阶误差球不能推出整段 Hessian。
- 缺混合项：V(z,theta)=z theta、E_theta=theta。V_zz=V_thetatheta=0，但 J=theta²、J''=2。两个混合项给出全部曲率。
- 缺 transition 曲率：V_next(u)=u、F(theta)=theta²；V_next''=0 但 U''=2。
- 漏 law 项：固定 outcome value U_1=1、U_0=0，p_1(theta)=theta² 在 theta∈(0,1)。所有路径 U 的导数为零，m''=2；score/probability Hessian 是全部二阶来源。
- 漏 law 的 s s^T：同例 p_1''=2，单用 p_1(log p_1)''=−2，方向和数值都错误；完整 p(ell''+s²)=2。
- 移动支持：第 4 节 Uniform(0,theta) 例给反号的一阶结果；路径与边界不可省。
- 点曲率不控制段：j(t)=t−M t³，j''(0)=0，取 d>0 且 M d²>1 则真实 gain 为负。
- finite visited 不控制全域：给任何有限访问集构造在各点函数值为零但点间非零的多项式/局部光滑 bump，可保留访问损失却破坏区间 margin 或梯度界。
- reset/grazing：guard G(t,theta)=t²−theta 的正事件时间 sqrt(theta)，theta→0+ 导数/二阶导数无一致有限界；不能只看每个正 theta 处可导。
- 带硬事件的 readout：X(T)=T、guard x=theta、reset x=0、输出是否发生事件，在 theta=T 有跳变。若该 readout 进入 J，平滑 flow 也不提供平滑 J；这是一般反例，不声称 PD01 logits 必然等于此 readout。
- state 不完整：同一个 boundary、不同 active/age 质量分布可有不同下一步 flux 和 observations；把它们合成一个 scalar state 会失去 Markov 合同。QVI 源码实际保留完整向量。
- 旧 critic 证书跨更新：barv(z,theta)=V(z,theta0)+M(theta−theta0) 在当前值准确，参数导数可任意错。冻结 w 不代表固定真实 credit 误差，theta 改后必须重新对齐。
- 几乎零优化 normal residual 与非零真实 EG 可同时存在；R362 的实际 ridge 结果已经提供此类证据。延长优化步数不关闭固定 feature/ridge 偏差地板。
- 外层目标偷换：两个输入各自条件均值不同，即使条件方差为零，联合方差仍可正。外层均值 NDU 与 joint NDU 不可混称同一个目标。
- 非凸全局最优：J(theta)=−(theta²−1)² 的局部一步正增益不证明全局参数最优，更不证明有限 toy 已覆盖全部原始多模态输入。

## 14. 本批关闭范围与剩余可执行工作

已关闭的是：一般 neural encoder 接到非零 critic point certificate 的完整参数链式法则；由真实 primitives 构造非循环二阶界的充分条件；全段 branch/reachability 与 local S23 的逻辑闭合；可学习 law/encoder/transition 的全部二阶交叉项；真实 HCSN profiles 应分开的可微性边界。

仍未关闭的是任何新 neural/HCSN 模型的数值实例资格。缺项不能因为本证明存在而标成完成：
- 实际神经参数、完整输入/状态图和独立 source profile 的 immutable identity；
- 同一全初态上的新总体 critic residual（或严格符合 N18 的旧证书搬运）；
- actual theta0+d 整段的 neural/transition/law jet 上界、分支和事件域；
- 数值微分、实数目标与部署量化/离散 law 模型之间的误差；
- 有限/连续完整输入、可变时长/预算以及更大生成 action 空间的覆盖；
- 所需真实全局 NDU/reward/输出 portfolio 与现有 logits/局部数值核之间的定义接合。

下一步不需要新 oracle 训练标签。最小实施是在已经可逐字审查的固定模型 profile 上，保存真实 theta0、wbar、完整输入身份和实际 d，以独立 reliable-jet/interval 证据完成 IMPLEMENTATION_CONTRACT_ZH.md 的 payload，再通过正常已授权 runtime 资格。本文不另造 toy 菜单、不改 R363，也不新增 provider 请求。R363 一旦形成可收集科学原件，继续 saved-only 独立审核。
