# 同时多输出的完整联合矩：定义域、反例与 NDU 误差桥

状态：SOURCE_ONLY。本文没有运行候选、模型、H、provider、AST、求解器或新的数值资格；没有修改原 R395/R397/R398 模块及普通 Git ref。本地只读在环境断连时失败，以下源码定位来自已经完整取回的不可变原件。

## 1. 原定理的确切定义域

已完整读取的原件来自独立源审包 2f81ceb515744da05352e2850ef742f28cc9247a：

- R395 主文 MOMENT_SUFFICIENT_STATE_AND_CALIBRATION_ZH.md：11326 B，SHA256 9ffe1cb844d41bbfebad8e555856f7322bc1df5378dfdcdde47fee3e15e8b6d2。
- 原 joint_moment_state.py：11423 B，SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db。
- R395 FIXED8_SPEC.md：3108 B，SHA256 fa5744771113ebe67c79b3eef04655d4ff6b1a87a3515112cb9bbf7e7cb346c5。
- R397 THEORY_ZH.md：18120 B，SHA256 57b066bb05141705d23bf400a155fc456e5d2f7eedd44a9e6db23c78711ded6c。

R395 §2 的 payoff 是 Y_v=γv_Z−C，X=γe_Z。每个事件只有一个 next-state 坐标非零，因此 X_iX_j=0（i≠j）。原证明明确用这条恒等式消去交叉项，且已经说明 Z 可以是完整联合后继状态，不是各模态边缘的相加。原代码 Atom 只有一个 next_state；evaluate 使用对角二次式。

因此，原 3d+2 充分坐标与其误差证明没有错误。需要扩展的是另一种表示：同一事件中多个暴露坐标同时非零，却仍想以低维 component continuation 向量进行线性求值。不能把它悄悄塞进原 Atom 或原 Moments.a。

本文新增范围是该表示的完整矩、其坐标误差接口，以及与旧单调传播和在线校准的精确衔接。固定 law 的均值—方差代数、范数凹性及已有有限历史误差递推不另称新的一般定理。

## 2. 完整矩表示与充分性

固定公开历史、动作合同、参数版本、时钟、单位和联合 law P。令 X∈R^d、费用 C 有界，改变 continuation v 时 P 不变。定义

\[
Y_v=X^\top v-C,\qquad
m=EX,\quad A=E[XX^\top],\quad b=E[XC],\quad c=EC,\quad d_0=EC^2.
\]

A 为对称矩阵。于是

\[
\mu(v)=m^\top v-c,\qquad
q(v)=v^\top Av-2b^\top v+d_0,\qquad
\sigma^2(v)=q(v)-\mu(v)^2.
\]

证明只需展开平方后逐项取期望。完整对称上三角 A 需 d(d+1)/2 个坐标，所以总充分坐标数为

\[
p_{\mathrm{all}}=d(d+1)/2+2d+2.
\]

d=2 时为9，d=8时为54；原 one-hot 的 off-diagonal 恒零后恢复3d+2，d=8为26。这里是一般充分坐标数，不宣称在 simplex、低维子空间、额外代数约束或某个单一风险偏好下都最小。

同一 β≥0、δ>0 下，这些矩确定

\[
F(Y_v)=\mu(v)-\beta\delta\{\sqrt{1+\sigma^2(v)/\delta}-1\}.
\]

再加同一源项 s、同一严格递增 H，且所需逆根存在，就确定 Q(v)=H^{-1}(F(Y_v)+s)。这依旧只是声明 law 的数值充分性，不证明历史已被 encoder 充分编码、物理 law 已校准、费用已结清或策略可部署。

若需系数识别，原“开放盒＋固定β=0和另一个固定β>0”的论证可沿用：先识别 μ，再识别 q；多项式系数给出全部对称 A，其中交叉系数为2A_ij。不能把有限测点或 simplex 上相等升级为全部矩必要相等。

## 3. 最小反例：同边际、同对角矩，风险不同

取两个非负暴露坐标，共同满足 X_1+X_2≤1，C=0：

| law | 第一事件（概率1/2） | 第二事件（概率1/2） |
|---|---|---|
| P_plus | X=(0,0) | X=(1/2,1/2) |
| P_minus | X=(1/2,0) | X=(0,1/2) |

每个坐标的整个边缘分布都相同：0与1/2各半。两者

\[
m=(1/4,1/4),\quad A_{11}=A_{22}=1/8,\quad b=0,\ c=d_0=0.
\]

但 P_plus 的 A_12=1/8，P_minus 的 A_12=0。取 v=(-1,-1)：

\[
\mu_+=\mu_-=-1/2,\qquad q_+=1/2,\ q_-=1/4,\qquad
\sigma_+^2=1/4,\ \sigma_-^2=0.
\]

两个 payoff 都在[-1,0]。选择 β=1、δ=1/12，则 βD=1，且两个风险值完全有理：

\[
F_+=-7/12,\qquad F_-=-1/2,\qquad F_--F_+=1/12.
\]

若另选专门的 affine H(u)=2u、s=0，则 Q_+=−7/24、Q_-=−1/4，差为1/24。这只是可容许 affine 子类的手算实例，不冒充实际 R381 source-coefficient H 或其80步浮点求逆。

这个例子甚至保留了总暴露≤1，因此不是因为总折扣变大才发生差异。d=1没有 off-diagonal，所以在要求同一维度的这一类遗漏中，d=2已足够。P_minus 本身是 one-hot；P_plus 不属于原 one-hot 表示。将 P_plus 错用原对角接口，相当于改变模型，而非发现原定理矛盾。

## 4. 联合状态扩展与低维暴露扩展不是同一种放松

一种完全合法的方案是让原 Z 枚举完整联合 outcome，并令 V(Z) 为真实 joint continuation。此时仍只有一个联合后继，原 one-hot 定理无需修改。多个模态不意味着物理系统同时跳到几个互不关联的 Markov 状态。

若联合 outcome 有限且其值可写成 V_j(v)=T_jv，则把原对角式代入该受约束表，得到有效矩

\[
A_{\mathrm{eff}}=T^\top\operatorname{diag}(a)T,
\]

其中自然出现 component 交叉项。不能将 V_j(v) 的共享参数约束删除，改为各 joint cell 自由优化。

也不能用各模态边缘的乘积分布替代未知 joint law；第3节已给反例。枚举 latent joint outcome 是计算表示，不授权 actor 观察这些 latent 值。合法动作仍只能依赖真实允许的信息滤过。

连续的折扣、费用或输出可能使“全部事件枚举成有限 Z”不可用；完整矩压缩可以仍然有效，但其联合来源及支持必须另行成立。

## 5. 可利用的块稀疏结构

若有 L 个输出组，每组内部一个后继 Z_l，且

\[
X_{l,j}=w_l\gamma_l1_{\{Z_l=j\}},
\]

则同组不同 j 的交叉项恒零；不同组的

\[
E[\gamma_l\gamma_r1_{\{Z_l=j,Z_r=k\}}]
\]

一般不能省略。w 已冻结时可直接吸收入 X。若要优化 w，应先保留不随 w 变化的原联合特征，再用其确定系数求值，不能把某个 w 的矩当作所有 w 的共同矩。

设 d=sum_l d_l，按已证明的块 one-hot 结构存储，充分坐标数可写为

\[
3d+2+\sum_{l<r}d_ld_r.
\]

省略的是源合同保证恒零的同组交叉项；观察样本中恰为零，不是将跨组坐标声明恒零的依据。维数、稀疏结构和索引映射必须随版本冻结。

## 6. 联合可实现性与费用

令 W=(X,C)，u=EW=(m,c)。则

\[
S=\begin{pmatrix}A&b\\b^\top&d_0\end{pmatrix},\qquad
\Sigma=S-uu^\top=E[(W-u)(W-u)^\top]\succeq0.
\]

因此 σ²(v)=(v,−1)Σ(v,−1)ᵀ≥0。由完整合法 joint atoms、非负归一权重直接 reduce，可保留这一构造。自由预测矩只通过 PSD 或某个 v 上非负方差，不提供带支持的联合可实现性。

例如 X_i∈[0,Γ_i] 时必须有 A_ii≤Γ_i m_i，以及
0≤A_ij≤min(Γ_i m_j,Γ_j m_i)；这些也仅为必要条件。此前单变量 PSD 但违反二阶支持的反例仍适用。无合法 witness 时，不能将负方差直接夹零后接受。

费用 C 是一次共同事件的实际总费用。若 C=sum_l C_l，则 d_0 包含全部 E[C_lC_r]，b_i包含全部 E[X_iC_l]。只补输出的 A 而仍把费用方差拆成独立边缘，也会改变模型。共同一次 setup 不能因输出数增加而重复扣除；selector、观察、重规划、验证和失败责任则不能凭压缩矩免除。

矩中的费用必须与风险内/风险外放置、源项 s、直接 STOP 及既有账本一致。效用矩从不替代原资源账本、预算可行性或 UNKNOWN 责任。

## 7. 完整矩的中心化误差

两个合法 joint laws P、P_hat 对同一 v∈[-B_v,B_v]^d 求值；全部被比较 payoff 共用[A_0,B_0]。记 D=B_0−A_0、h=(A_0+B_0)/2，Δ为两矩之差。

中心化二阶矩是

\[
E[(Y_v-h)^2]
=v^\top Av-2v^\top(b+hm)+d_0+2hc+h^2.
\]

定义

\[
\epsilon_\mu=B_v\|\Delta m\|_1+|\Delta c|,
\]
\[
\epsilon_2=B_v^2\sum_{i,j}|\Delta A_{ij}|
 +2B_v\|\Delta b+h\Delta m\|_1
 +|\Delta d_0+2h\Delta c|.
\]

此处 Σ_ij 是全有序矩阵求和。若仅存上三角，必须使用
Σ_i|ΔA_ii|+2Σ_{i<j}|ΔA_ij|。

于是

\[
|\Delta\mu|\le\epsilon_\mu,\qquad
|\Delta\sigma^2|\le\epsilon_2+D\epsilon_\mu,
\]
\[
|\Delta F|\le(1+\beta D/2)\epsilon_\mu+(\beta/2)\epsilon_2.
\]

证明：逐项界中心化二阶式；两中心化均值都在[-D/2,D/2]，平方差至多Dεμ。方差惩罚的导数为 β/[2sqrt(1+variance/δ)]≤β/2。该误差不等式本身不需要βD≤1；后续保序和continuation传播才需要该门或别的有效单调性条件。

若只有各坐标绝对误差上界而非已知有号差，对 |v_i|≤B_i 可用

\[
\epsilon_\mu=\sum_i B_iE_{m_i}+E_c,
\]
\[
\epsilon_2=\sum_iB_i^2E_{A_{ii}}
 +2\sum_{i<j}B_iB_jE_{A_{ij}}
 +2\sum_iB_i(E_{b_i}+|h|E_{m_i})
 +E_{d_0}+2|h|E_c.
\]

这是可直接消费同时校准坐标界的各向异性接口。已知相关有号差可以保留原式的抵消；只有独立误差半径时不得伪造这种抵消。

第3节两law只有两个对称 off-diagonal 差为1/8，因此 εµ=0、ε2=1/4，正确界为|ΔF|≤1/8，而真实差为1/12。若上三角漏乘2，会给错误的1/16界，已经小于真实差。

## 8. 单调性不因换矩表示而改变，但总暴露常数会改变

固定同一事件空间与 law，令 Y_t=Y_0+tD_Y。有限支持情形直接微分，有界一般情形在声明条件下可用支配收敛：

\[
\frac{d}{dt}F(Y_t)
=E\left[D_Y\left\{1-\frac{\beta(Y_t-EY_t)}
 {\sqrt{1+\operatorname{Var}(Y_t)/\delta}}\right\}\right].
\]

若全部连接段都在共同宽D的盒内，βD≤1，则花括号非负、期望为1。因此F保序，且沿同一盒内连接段对L∞为1-Lipschitz。常数平移等变也直接成立：F(Y+a)=F(Y)+a。

对于 X≥0 且 sum_i X_i≤Γ_sum，

\[
|X^\top(v-w)|\le\Gamma_{\mathrm{sum}}\|v-w\|_\infty.
\]

同H且其连接根域 H'≥m_H>0，就有continuation常数
L=Γ_sum/m_H。若只知每个X_i≤Γ_i，安全替代是Γ_sum=sum_iΓ_i，除非另有更紧共同支持证明。

不能把max_iΓ_i直接沿用成Γ_sum。反例：确定X=(1,1)，C=0、β=0、H=2u，从v=(0,0)到w=(1/4,1/4)，continuation无穷范数差1/4，Q差1/4；错误的单分量Γ=1会给1/8上界。

允许负暴露时，|Xᵀ(v−w)|仍可用sup||X||_1，但v方向的保序一般失效。例如X=−1、β=0时，提高v反而降低payoff。使用保序Bellman论证的接口应显式拒绝未覆盖的signed-exposure profile。

每个component自己的payoff盒不足以认证组合盒。若分别在[-1,0]却直接相加，组合可能在[-2,0]；原βD门必须按真实净组合payoff重新核验。

## 9. H与有限历史接合

在同一公开历史和动作合同上，先替换continuation，再比较两law在同一continuation上的完整矩。若两段比较及全部连接域有效，可取

\[
|Q-\widehat Q|
\le (\Gamma_{\mathrm{sum}}/m_H)E_{\mathrm{next}}
+\frac{(1+\beta D/2)\epsilon_\mu+(\beta/2)\epsilon_2
       +\epsilon_s+\epsilon_H+\epsilon_{\mathrm{num}}}{m_H}.
\]

其中H差异、源项和数值误差只有在各自已有对应单位的严格界时才可填入。若相同误差已经进入联合费用矩，不能再作为独立费用误差重复计算。

有限历史仍需完整终端/STOP递推：

\[
E_T=\epsilon_T,\qquad
E_k=\max\{\epsilon_{\mathrm{STOP},k},\eta_k+L_kE_{k+1}\}.
\]

相同策略类、完整共同菜单、每个可达历史统一前件和冻结估计器快照成立时，原2E+epsilon_opt部署界继续适用；epsilon_opt是该可执行策略在冻结抽象模型中的全局价值差。部分观测没有被矩坐标数增加自动解决；所有控制必须对原合法信息滤过可测。

一般joint continuation未必等于几个单独NDU值之和。风险、共享预算和后续反馈都会耦合这些值。完整矩接口只能在真实备份确实具有Y=Xᵀv−C的声明表示时使用；否则应保留完整联合状态值，不借此假设动态可分离性。

## 10. 固定law、仿射随机费用下的portfolio凹性

令u在凸可行集内，固定共同联合law，且每事件的净payoff为

\[
Y_u=a(\omega)+R(\omega)^\top u.
\]

随机费用可与输出任意相关，只要其仿射系数包含在同一个固定R和截距a中。设中心化算子P_cY=Y−EY，则

\[
F(Y_u)=EY_u-\beta\sqrt\delta
 \left\|\bigl(\sqrt\delta,\ P_cY_u\bigr)\right\|_{\mathbb R\oplus L^2(P)}
 +\beta\delta.
\]

范数的自变量对u仿射，所以范数凸、F凹。这一仿射情形不需要βD≤1；若用非线性逐事件凹payoff与F的保序复合，则仍需共同单调盒等额外条件。

有限二阶矩时，记Σ_R=Cov(R)、g=Cov(R,Y_u)、ψ=sqrt(1+Var(Y_u)/δ)，有

\[
\nabla^2F=-\beta\left(\frac{\Sigma_R}{\psi}
-\frac{gg^\top}{\delta\psi^3}\right)\preceq0.
\]

因为任意z有(zᵀg)^2≤(zᵀΣ_Rz)Var(Y_u)，括号的二次式至少为zᵀΣ_Rz/ψ³。也有光滑性上界βλ_max(Σ_R)≤βtr(Σ_R)。这些是固定law内层性质，不是整个共享NN训练问题的全局凹性。

若源项s(u)仿射，F(Y_u)+s(u)仍凹。共同H与u无关且严格递增时，
argmax H^{-1}(F(Y_u)+s(u))=argmax[F(Y_u)+s(u)]。
一般递增H仅保证此排序，不保证复合后的Q凹。若另有H凸，则其逆递增凹，可进一步保Q凹；对于声明的H=a_Hu+b_Hlogcosh(u)、a_H>|b_H|且b_H≥0，这个额外条件成立。这不验证原80步float实现。

若C(u)是确定共同凸费用，F(Y_u−C(u))=F(Y_u)−C(u)，凹性仍成立。一般事件依赖凸费用需用pointwise凹payoff＋F在完整连接盒内保序来证明，不能仅靠“费用凸”一句话。

## 11. 随allocation变化的费用、law与参数不能隐藏在冻结矩中

对于固定v的模型Y_v=Xᵀv−C，m,A,b,c,d0足够。但若C(ω,u)=C0(ω)+c_vec(ω)ᵀu，沿u求解时不能冻结单个u的b,c,d0。应采取以下之一：

1. 以固定净系数R_i=output_i−c_vec_i及截距−C0构造完整联合一二阶矩；
2. 扩展固定随机特征向量，包含全部输出和费用系数，再用u的仿射系数求值。

最小反例：B为公平Bernoulli，gross output=uB，真实费用C(u)=uB，则净Y_u恒0。如果拿u=0处的费用矩0去评价u=1，便错误地得到Y=B和正均值1/2。完整净系数R=B−B=0消除这种假提升。

若law本身依赖u，即使βD≤1也不能外推上述凹性。取Y∈{0,1}、P_u(Y=1)=u，β=1、δ=1/12。F(0)=0、F(1)=1，但F(1/2)=5/12<1/2，违反凹性。这是改变概率law，与固定law下改变同事件暴露不同。

同时把u和continuation/模型参数v当自由变量也不保持仿射：确定Y=uv、β=0、H恒等，在(0,0)与(1,1)中点只有1/4，小于端点均值1/2。因此单一内层凹性不能证明权重/策略双层或全NN训练全局凹。

线性混合已评分的utility，与真实混合decoder输出后重新按固定negative-MSE评分，也不是同一个目标。后者一般是u的二次函数；须用其真实payoff推导、适当特征提升或已有pointwise凹性证明，不能通过调整评分权重冒充物理控制改进。

## 12. 在线校准扩展：新增的是特征，不是新的独立样本

对非负X及C，完整特征可按固定顺序保存：

\[
\psi(X,C)=\bigl(X_i,\ X_iX_j\ (i\le j),\ X_iC,\ C,\ C^2\bigr).
\]

若X_i≤Γ_i、C≤Cmax，坐标上界依次Γ_i、Γ_iΓ_j、Γ_iCmax、Cmax、Cmax²。另有sumX≤Γ_sum时，off-diagonal可用更紧上界min(Γ_iΓ_j,Γ_sum²/4)。所有上界、索引和恒零结构须在采样之前冻结。

R397的n分配或R398的tilt分配证明都按任意有界坐标成立，故可使用新的正支持坐标数p。但旧p=3d+2的预算不自动覆盖新增cross坐标；应新建可预测冻结版本/完整特征合同，或事先另分配有效联合预算。不能事后把旧置信半径免费复制给新增坐标。

一次物理尝试必须提供同一joint outcome中的完整X/C或其有效未决约束。分别在不同情景获得各输出边缘样本，再任意配对形成X_iX_j，并不估计真实交叉矩；只有明确证明的条件独立或有效耦合合同才能这样处理。

每个未决行应选一个共同合法完整anchor (X_tilde,C_tilde)，全部矩由同一行得到。区间宽度仍逐路径加入，采样和部署bias分别保留。UNKNOWN anchor费用0依旧不是结算0。版本更新、隐藏并行干预、因返回快慢筛样本等原边界不变。

一般带signed特征的扩展可通过已证明的坐标支持区间平移后校准；当前R397/R398具体接口使用非负特征，不能未经新schema直接接负上界或不同range公式。

## 13. 可实施接口与拒绝条件

建议独立版本FullMoments，不更改原Moments.a语义。最小数据合同应包含：

- 同一任务、参数/encoder版本、history key、联合事件解释和允许信息滤过；
- physical_control与utility_scalarization的明确语义，以及固定时钟、β/δ/H/s；
- dimension、upper-triangle顺序、可证明的块零结构、Γ_i与Γ_sum；
- 全部合法joint atoms或独立联合可实现性证据；总费用一次计入；
- m/A/b/c/d0及对应坐标误差、共同样本前缀、正支持p、预算谱系和两个bias；
- 对全部被比较continuation/control及连接段的payoff盒和H根域；
- 对完整真实预算、失败/UNKNOWN与额外selector费用的外部准入状态。

应明确拒绝：维数/矩阵对称编码不一致、漏交叉项、没有共同事件含义、负概率、零总质量、支持越界、自由矩缺joint witness却声称已准入、负方差矛盾、βD门失败但仍请求单调传播、缺总暴露界却复用旧L、未经预算覆盖的新cross坐标、或费用/law随控制变化而被错误冻结。

数学核心可以返回conditional_value_bound，但physical_law_admitted、statistical_calibration_admitted、ledger_complete、policy_activation和global_neural_optimum_claimed均不能由纯矩算术自行置true。实际实现、独立有限资格及真实样本接合是后续工作，本稿没有执行它们。
