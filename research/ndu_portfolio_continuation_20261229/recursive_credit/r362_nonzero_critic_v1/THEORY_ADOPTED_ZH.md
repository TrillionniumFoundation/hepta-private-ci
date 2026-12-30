# 从真实训练产物取得非零 critic 误差的非循环证书 v1.1（统计桥接采纳版）

状态：SOURCE_ONLY。本批没有训练、抽样、求根、H/provider 或普通 Git ref 执行。局部环境曾离线并丢失 /tmp；本版本先存入 V8 再写持久 workspace，不把失败写入计作已落盘。原 R361 证明及其实际运行另作 saved-data 审核。

## 1. 目标与完整前件

设 EV_k、EK_k、EG_k 分别控制完整声明域上的 |V−Vbar|、||∇zV−Kbar||₂、||∂theta V−Gbar||₂。R361 的 e0 是后继 EV，e1 是后继空间 EK；参数 credit EG 单列。

先从 value residual 得到 EV，再以空间 residual 和稳定性得到 EK，最后得到 EG。系数差乘已知冻结 critic；真实未知导数留在误差传播项。因此无需预填真实 L_v 或 G_*，而在取得证书后反推。

沿用 R360/R361 anchored positive advantage：
R(U)=EU−delta beta(sqrt(1+Var(U)/delta)−1)，H(A)=(1+delta rho)A+delta lambda log cosh A；
V=g+max({0}∪{psi(R(Vnext)−g−c):全部合法继续行动})。
B>0、beta>=0、beta B<1、rho>lambda>=0、delta_i>0，g∈[−B,0]，c>=0。alpha_i=(1+delta_i rho)^−1。固定行动、偏好和时钟不随本组 theta/z 偏导变化。

同一可微条件律、完整有限时域闭图、全部合法行动与全部初态是前件。theta0 下的有限节点仍须有 C1 状态/参数邻域、正确 F_z/F_theta/score 以及微分与积分交换控制。纯离散表不能自行产生空间导数。未覆盖连续后继不能冒充有限完整图。score 必须是同一 law 的概率导数且归一；零概率不能取 log-score。只有 model-law 证据时结论也仅针对该 model-law。

STOP/terminal 单列。STOP-only 的合法集合在局部邻域固定；移动预算边界另证。完整严格行动 gap 和 raw STOP/continue margin 给当前点邻域，不自动给实际外层更新整段。

物理生成/encoder 参数为 theta，critic 训练系数为 w，特征 phi 冻结。资格前冻结实际 wbar、theta0、phi、完整图和局部导数。若采用 AD，Gbar=partial_theta v_wbar 固定 wbar；训练优化器的 dw*/dtheta 属于不同对象。独立 K/G 头也可资格，依据完整方程 residual，不能仅凭 AD 标签。

已知量包括 Vbar 的完整后继值域 [−B,0]、冻结 Kbar/Gbar 范数、Z_i>=||F_z||op、T_i>=||F_theta||op、g/c 导数界及 S_y>=E||score_y||。统计还需每坐标全支持界。终端 g 及其导数差可计算。没有 true K/G 范数前件。数值、law、score、Jacobian 误差分别入账；未知不能填零。样本最大值不能代替支持界，硬 clipping 拐点不能充作 C1 导数。

## 2. 训练与资格的合法顺序

完整有限 outcomes、概率和局部函数已知且可靠包围时，直接枚举总体条件和；训练与资格使用同一完整已知总体是确定性计算，无需虚构独立验证样本，但数值误差仍保留。它只资格该有限模型，不证明现实 law 已校准。

样本近似总体时，训练数据和所有训练选择先纳入历史 H。冻结后在完整接口族取得新的条件 iid 资格样本；n、全支持界和候选族必须先定。看到本批后重拟合不能复用旧事件。预先冻结有限候选族并设置统一事件后，可以在该族内选择。

空间/参数块共同加入 R361 矩族：
D_z=F_z^T Kbar_next，s_z=∇z log p；
D_theta=Gbar_next+F_theta^T Kbar_next，s_theta=∇theta log p。
同一 outcome 上形成 U、U²、D+Us、2UD+U²s。可用 d_joint=max_i(dim z_i+dim theta) 补零并集 M(2+2d_joint)，或精确按各行维数求和。块间/接口间不要求独立；接口内条件 iid 不能省略。

同严格继续分支下 Btilde_y=g_y+dtilde(Gammatilde_y−g_y−c_y)。统计误差可取
xi_y=alpha_i eGamma_y^(2)+delta_i lambda alpha_i³ eR_i (||g_y||+||c_y||+CGamma_y)，
其中 eGamma^(2) 含 Euclidean 转换，CGamma 可用冻结路径导数范数加 L_B S_y，L_B=B+beta B²/2。实际 residual 区间先包围数值误差，不重复或漏算。以下所有 residual/门可在同一统一事件上使用；相关概率不相乘，其他事件预算另加。



### 2.1 经验 residual 到总体 residual 的必须桥接

严格区分：Btilde_y 是冻结 critic 在真实总体条件律 P 下的 backup；Bhat_y 是同一冻结对象的经验 backup。Gbar/Kbar、完整图、参数、特征、n、全支持范围在抽样前冻结，不能因本批 residual 小再改 critic。

令 rhat_y 是 ||bar_y−Bhat_y|| 的可靠上界，包含实际数值/范数包围。统一矩事件给 ||Bhat_y−Btilde_y||<=xi_y。若另有已经证明而尚未在两项中覆盖的误差 nu_y，则必须设

DeltaK_i := rhat_K,i + xi_z,i + nu_z,i，
DeltaG_i := rhat_G,i + xi_theta,i + nu_theta,i。        (C0)

由三角不等式，DeltaK/DeltaG 分别不小于对总体 Btilde 的真实 residual。因此C3/C4不能将Delta直接填成未经加xi的经验残差。若数值误差已包含在rhat中，不再在nu重复加入；nu不能代替未知law/score/Jacobian前件。

精确完整总体枚举时，计算的是总体Btilde的可靠包围，xi=0；Delta直接取对该总体包围的残差及尚未覆盖的误差。这是本候选使用的确定性路径，不受此补充影响。

终端、已证严格STOP及STOP-only直接比较bar_y与g_y，不虚构统计xi。继续行的同分支门仍用EV_next+eR。xi的斜率部分只有在真实、冻结总体、经验backup处于所需同分支后使用。全部行动与导数块的统一事件允许之后选合法赢家；不能只为赢家事后重新缩小样本族。

C1的DeltaV包含经验value残差、风险backup统计误差及未覆盖数值误差；C5的Delta向量是这个DeltaV和C0的DeltaK/DeltaG。逐节点或逐阶段最大值都必须在完成这些加法后取得。最终概率只使用这个共同事件及另行声明事件的并集预算。

## 3. 值证书与分支先行

由完整总体或 R361 事件取得 DeltaV_k>=sup_s|Vbar_k−(T Vbar)_k|；例如经验 Bellman max residual 加 max_i alpha_i eR_i，数值误差包含于可靠区间。终端 EV_N=||Vbar_N−g_N||。真实 Bellman 收缩给

EV_k <= DeltaV_k+alpha EV_next。                       (C1)

它不需要导数/分支前件。逐节点保留 alpha_i 和完整后继误差可更紧。

用 EV_next 验证真实分支。经验 raw 区间 I_x：
STOP 要所有行动 I_x.hi+EV_next+eR<0；
继续 a 要 I_x,a.lo−EV_next−eR_a>0；
唯一行动 a 要 Qhat_a.lo−Qhat_b.hi >
alpha_a(EV_next+eR_a)+alpha_b(EV_next+eR_b)，对全部 b。
这些门保证真实、冻结总体、经验 backup 的必要同分支。未证时保留值证书、相应梯度 unavailable。平局不自动意味着真实 envelope 不可微。

## 4. 系数扰动引理

同律后继真/冻结值均在 [−B,0]，差至多 v，同严格继续分支。R360/R361 给
eomega(v)=2 beta v(1+B²/delta_i)，
eA(v)=v(1+3 beta B+beta B³/delta_i)，
ed(v)=delta_i lambda alpha_i³ v。
并有 omega>=0、E omega=1、|A(U)|<=L_B；它们是总体同律身份，不能附加给任意经验权重。

固定导数总项 Zbar_z=F_z^T Kbar_next，
Zbar_theta=Gbar_next+F_theta^T Kbar_next。
其已知范数界 barZ_z=Z_i barL_K,next，
barZ_theta=barL_G,next+T_i barL_K,next。

固定 Zbar_y，只改变 value 系数的 backup 差不超过

zeta_y,i(v)=ed(v)[Gg_y+Gc_y+barZ_y+L_B S_y]
           +alpha_i[eomega(v)barZ_y+eA(v)S_y]。        (C2)

证明：在 B_y=g_y+d(E[omega Zbar_y+A s_y]−g_y−c_y) 中先分离 d−dbar，再分离 omega/A。E||omega Zbar_y||<=barZ_y E omega=barZ_y，|A|<=L_B、E||s_y||<=S_y，余项 dbar<=alpha_i。右侧没有 true K/G。归一化未经证明不能使用此收紧。

## 5. 空间误差闭合

Btilde_z=(1−dtilde)g_z−dtilde c_z+
dtilde E[omegatilde F_z^T Kbar_next+Atilde s_z]。
按C0取 DeltaK_i=rhat_K,i+xi_z,i+nu_z,i，可靠控制 ||Kbar_k−Btilde_z||；总体精确枚举时xi_z=0。

插入真实 value 系数但冻结 Kbar 的 backup，传播项由
||d E[omega F_z^T(K−Kbar)]||<=alpha_i Z_i EK_next
控制，系数差由 C2 控制。故继续行

EK_k <= DeltaK_i+zeta_z,i(EV_next)+alpha_i Z_i EK_next。(C3)

终端/严格 STOP/STOP-only 直接比较 Kbar 和 g_z，后继系数零。统一阶段对所有实际行取非负最大值。有限时域允许 alpha_i Z_i>1，但误差可能随深度放大；不能把它改成 value 的 alpha。

## 6. 参数 credit 闭合

Btilde_theta=(1−dtilde)g_theta−dtilde c_theta+
dtilde E[omegatilde(Gbar_next+F_theta^T Kbar_next)+Atilde s_theta]。
按C0取 DeltaG_i=rhat_G,i+xi_theta,i+nu_theta,i，可靠控制 ||Gbar_k−Btilde_theta||；总体精确枚举时xi_theta=0。

真实系数下依次替换 G_next、K_next，再改变作用于冻结字段的 value 系数，得到

EG_k <= DeltaG_i+zeta_theta,i(EV_next)
        +alpha_i T_i EK_next+alpha_i EG_next。          (C4)

终端/STOP 直接比较 Gbar 与 g_theta。共同物理参数在所有层的 g/c/F/score 均在内。少 G_next、少 F_theta^T K_next、只对已抽离散路径 AD 或用旧 theta，都不满足该 residual。

Gbar 可来自 AD 或独立头。独立头不必是同一标量场的可积导数；此时训练叫导数方程 residual 拟合，不能冒称标量残差的精确 Sobolev 范数。资格仍由 C3/C4 给出。

## 7. 非循环三角递推及 R361 接口

C2 对 v 线性，记其非负系数 q_z、q_theta。统一阶段取充分上界：
e_k<=Delta_k+M_k e_next，e=(EV,EK,EG)^T，
M_k 的三行为 (alpha,0,0)、(q_z,alpha Z,0)、(q_theta,alpha T,alpha)。
于是
e0<=M0...M_(N−1)eN+sum_k(M0...M_(k−1))Delta_k，空乘积为 I。 (C5)

有限分层图无环，不需无穷时域谱半径假设。stationary 扩展须另证稳定性或可靠 resolvent。各阶段不同接口的最大值可变松但仍正确；逐节点会更紧。

空阶段最大值为零，STOP-only 的直接 residual 纳入 Delta；全 M=0 在统计入口前结束。未证严格分支的行不套继续公式。

随后原 R361 可取
e0=EV_next，e1=EK_next，
L_v=barL_K,next+EK_next，G_*=barL_G,next+EG_next。         (C6)
右侧先由 C1/C3/C4 得到，再供 S20/S21 核对，非循环；两条已证界可取较小值。不能假设 EG 已知来启动递推。

局部 F/score/g/c 或 law 偏差应成为明确 backup 差项。value law 校准不自动校准 score/Jacobian。证书可计算不保证小到通过 S23。


## 8. 最小真实训练法

冻结 C1 特征 phi_k，v_k,w=w_k^T phi_k；Kbar=(D_z phi)^T w，Gbar=(D_theta phi)^T w。没有显式 theta 特征时固定 w 的 Gbar 可能恒零，而真 G 未必零。

从 terminal 后向训练。每层先冻结下层，以
y_k=(T Vbar_next，B_z(Vbar_next,Kbar_next)，B_theta(Vbar_next,Kbar_next,Gbar_next))
为标签；未知真 V/K/G 不作训练标签。标签必须包含完整路径/score/共同参数。

在完整有限节点堆叠 phi、gamma_z D_z phi、gamma_theta D_theta phi，采用固定节点权重 W 和固定 gamma，求

L_k(w)=1/2||W^(1/2)(A_kw−y_k)||²+kappa/2||w−w_ref||²。 (C7)

下层冻结后标签固定，因而是线性最小二乘/岭回归。可精确解或固定次数梯度法，但资格用实际保存 w，不用理想 w*。修改或 clipping 创建新冻结身份。真实 V 不必在特征类内；本地拟合误差和下层误差随后传播。样本插件 teacher 可作为优化启发，资格不假设它无偏。

## 9. 优化证书不等于真 critic 误差

H=A^TWA+kappa I，b=A^TWy+kappa w_ref。若 H>=mu I、mu>0，实际 h=Hw−b 给

||w−w*||₂<=||h||₂/mu，
L(w)−L(w*)<=||h||₂²/(2mu)。                           (C8)

证明为 h=H(w−w*)、gap=h^TH^−1h/2。kappa>0 可取 mu=kappa，更紧下界须可靠计算；设计退化且没有正下界时不填 mu>0。

C8 只关闭该拟合问题的 optimization gap。岭偏差、特征近似误差、错误 teacher、下层误差仍存在。完整总体标签且 pi_min>0 时，max_s||r_y(s)||<=sqrt(2L_data/(pi_min gamma_y²))，它只给方程 residual，须经稳定性递推才是真导数误差。直接逐节点通常更紧。visited nodes 的遗漏使 pi_min=0；训练样本损失不是总体残差。

固定特征的 value-only 逆估计要控制真实导数，另需真实误差属于同一已知特征空间等假设。这里不作 realizability 假设。

## 10. encoder 全部实际初值

输入 law 固定且与 theta 无关，s0(x)=(h0,E_theta(x))。有限输入总体必须列全每个输入及完整后继。真梯度=sum_x pi_x[G0(s0)+J_E(x)^T K0(s0)]；估计用同一实际初态的 Gbar/Kbar/Jbar_E。

若 epsilon_J(x)>=||Jbar_E−J_E||，可用 LK0=||Kbar0||+EK0，得到

Etheta<=sum_x pi_x[
 EG0(x)+||Jbar_E(x)||EK0(x)+epsilon_J(x)LK0(x)]
 +e_direct+e_outer。                                 (C9)

G 固定当前状态，encoder 项不能漏或重复。完整精确有限输入总体且数值误差可靠包围时，才允许相应 e_outer=0；外层采样要另给事件。输入 law 依赖 theta 另有概率导数项，J_E 不包含它。编码/decoder/资源费用均属于同一目标，已计费用不重复。

## 11. encoder 状态也近似

如果估计在 zbar，目标在 z，距离 epsilon_z，C9 同初态前件不成立。若同一离散 chart 和完整连接段有 true G/K 对 z 的 Lipschitz 界 L_G,z、L_K,z，另加
(L_G,z+||Jbar_E||L_K,z)epsilon_z。
epsilon_J 的乘数可取 ||Kbar(zbar)||+EK(zbar)+L_K,z epsilon_z。

这些二阶稳定性常数不能从一阶误差猜出。离散 chart/可行边界变化须另证，未知时阻止全初态梯度声明。

## 12. 连续输入域扩展及范围

对声明的有界输入域可做可靠区间覆盖：包围 encoder 全部像，逐层验证所有后继区域闭合，在区域上包围 residual、局部导数、特征、值域和严格 margin；全域 residual 随后接同一递推。有限网格本身不是覆盖，网格加 Lipschitz 延拓必须提供梯度 residual 的二阶控制。

长度、音频时长、图像/视频分辨率、预算和合法预处理域必须属于真实输入合同。任意无限制输入和未知 law 不由小实验闭合。HIA 能承载固定特征、VJP、矩、残差、区间归约与工作账户，不能自动补齐 law/域/二阶常数。

本报告关闭的是可计算 critic 误差的理论来源。当前点一阶证书不等于整段 S23，不证明非凸参数全局最优。

## 13. 固定反例与拒绝范围

1. barv(theta,z)=V(theta0,z)+M(theta−theta0)：当前所有值准确、参数导数任意错误。
2. −1/2+epsilon sin(omega z)：小值误差与任意大空间误差；有限节点可用 product_j(z−z_j) 的值零、导数非零特征。
3. e_h=h^(3/4)psi((z−z*)/h)：梯度 sup 按 h^−1/4 发散，梯度平方积分按 h^(d−1/2)趋零。平均 Sobolev 损失不能直接给 uniform 梯度。
4. alpha=1/2、F_z=3：空间传播为3/2，错用1/2可低估。
5. 两层 F=3z+theta、terminal −1/2+z/8+theta/16：K1=3/16、G1=3/32、G0=9/64，两个后继项均不可少。
6. Bernoulli terminal −1/0、p_theta(−1)=theta：各固定路径 AD 为0，真 G=−1/2。
7. 本批后改 critic 失去固定函数事件，除非抽样前已覆盖整个候选族。
8. 非零 beta 图 cost=1/2 可使真 STOP、冻结 continue，未证 margin 不套 slope 界。
9. 输入±1/64、E=x+2theta，根误差 q(z)=16(z+1/64)²：左根值/导数差0，右根 q=1/64、q'=1，漏右根使完整 encoder 平均梯度错1。
10. ridge normal residual=0仍有真梯度偏差，例如 G*=-8/17 相对真 -1/2 的误差1/34。
11. 未知局部/encoder/初态对齐常数不能填零。
12. STOP-only/M=0直接边界，不制造样本。

大误差但有效、前件缺失 unavailable、实际程序失败三种状态分别保留。

## 父件身份

R361 原完整包 ddfe0835adcc716ac46f061564a77aaab7b5a821 / SHA256 0b77a5b4bd4d065c0d6c1f06d8ce472e77cc20cb493637a7d38bc3265c945763；其 R360 adopted successor SHA256 e3aa49367143d52f4d2ca2f5d08e40eee647ada93612148b8bf3f38499885803。
独立 R361 补充包 720355c1264a4b1164318d0d3eddbe623d2a3e08 / d702cd95a33fe845b725a404df800940bf7bd28030c332f79c8670cadc36827a。
以上原件不改。本文新公式从其风险系数、同分支逆斜率与残差恒等式直接推导，没有引用未读取的新外部定理。

