# 随机 Done cohort 与连续图 pullback：加权递推、同 θ 总梯度及边界

状态：独立数学与源码审计，0 H、编译、模型、训练或参考入口。旧585和新201均不重跑。
冻结依据：random-Done V2包75b530a8b420984c642fe59d1308f83e58520e36；continuous graph pullback包492e1c29068e214c251939afa4f0b7a6d05ea1d5。
本稿仅用原Riccati common-clock profile，不套用main中另一固定η entropic CE接口。
两份候选在本稿的读取版本都声明source-only；本稿不把数学接合写成其正常门或端到端模型训练已完成。

## 1. 三种梯度必须分别命名

(A) 固定经验行、固定公共分组、固定计数，求 terminal-net、cost与log-clock的连续坐标偏导。
(B) 固定有限支持和公共信息结构，让同一 θ 同时改变原子概率、终值、时钟，求这一连续模型的总梯度。
(C) 真实量化actor、随机停时/reset、观测划分或模型支持随θ改变时的实际部署目标导数或有限差值。

492e给出的是(A)型图坐标cotangent包围，也保留条件概率ambient cotangent，但没有真实概率Jacobian。75b当前是固定unit-weight完整行。
(A)不自动等于(B)，(B)在结构边界也不能自动等于(C)。尤其不能把Q24/RNE算子的光滑替代或BSDE的Z直接命名为模型参数梯度。

以下先在严格规定的光滑层证明公式，再列离开该层时缺失的项和实际接口。

## 2. 固定公共树与同源原子

先固定一个真实公共起点h0，所有概率均为该起点下的条件law或明确冻结的经验law。
若任务目标位于编码/观察之前，必须接回真实公共前缀；只有另行定义无条件平均目标时，才对H0的真实law再平均并微分。不能抹去非平凡F0或其θ依赖。
固定一组完整原始世界原子i=1,…,N。每条原子只有一个持久sample/evidence身份。
令w_i>0为未归一化质量，M0=Σ_iw_i。归一质量p_i=w_i/M0；原unit-weight情形取w_i=1。
每条原子有完成年龄D_i、真实公共Done标记/next-state/fee，以及终端assessment。隐藏outcome/private join不成为可选公共节点。

在本节的局部参数邻域内，以下结构固定：原子支持、公共历史的等价类、合法菜单、每个公共key绑定的同一完整程序、事件顺序、终止/未完成划分。
允许公共数值坐标平滑变化时，还需一个明确公共历史重标记同构；同一组成员不能一边保持旧key一边产生不同新cost或不同披露。
例如原本同key的两行若cost导数不同，通常立即分组；这不满足固定partition前件。

记\(\mathcal A_k=\{i:D_i>k\}\)为survival集合，\(\mathcal B_{k,b}=\{i:D_i=k+1,\mathrm{publickey}=b\}\)为Done组；下文简写\(\mathcal B_b\)。
它们满足
\[
 \mathcal A_k=\mathcal A_{k+1}\mathbin{\dot\cup}\bigdotcup_b \mathcal B_{k,b}.
\]
不为各年龄重采样、复制独立世界或重fit。所有质量和质量导数均从同一原子集合取得：
\[
 M_k=\sum_{i\in\mathcal A_k}w_i,\quad M_b=\sum_{i\in\mathcal B_b}w_i,\quad
 dM_k=dM_{k+1}+\sum_bdM_b. \tag{1}
\]
只在M_k>0的真实条件化节点求值。零质量叶可作连续延拓；零质量条件核不能用0/0填入，出现新支持须另处理。

终端净值为
\[
 y_i=g_i-C_i,\quad C_i=C_0+c_b
\]
（当前75b没有等待中的额外running fee，post也无新fee）。费用只在该原终端位置扣一次。
Done公开后才可使用其真实c_b与完成时钟；等待分支不能提前看该实现值。post程序仍必须按同一完整公共key共享。

## 3. 可验证的weighted-cohort递推

令u_h=log E_h≥0，F(E,m)=4Em/[4-(E-1)m]，m∈[-4,0]。
对一个Done组b，其固定无新信号、无新fee的post段为
\[
 x_b=\frac{\sum_{i\in\mathcal B_b}w_i y_i}{M_b},\qquad W_b=F(E_b,x_b).
\]
等待tick的正确递推是
\[
 m_k=\frac{M_{k+1}V_{k+1}+\sum_bM_bW_b}{M_k},\qquad
 V_k=F(E_k,m_k). \tag{2}
\]
M_(k+1)=0时直接省略survival项，不构造其条件值。所有下一公共分支先平均，当前等待tick只运输一次。
c_b不同不要求一个虚假的共同fee；W_b已经包含本组自己的terminal-net和真实后续post。
随机完成不能换成mean duration单段；隐藏来源也不能先各自flow再平均。

令q_b=Σ_(i∈𝓑_b)w_i y_i，T_E(n,s)=nF(E,s/n)，T_E(0,0)=0。
定义质量值U_b=M_bW_b、U_k=M_kV_k，则(2)等价于
\[
 U_b=T_{E_b}(M_b,q_b),\qquad
 U_k=T_{E_k}(M_k,U_{k+1}+\sum_bU_b),\qquad J=U_0/M_0. \tag{3}
\]
证明：post直接代入定义；waiting的分子恰为所有child质量值之和，再用U=nV。由末年龄向根归纳即可。
w_i=1时，M等于原count，q等于原terminal sums，故(3)正是75b未舍入实数延拓；并未改变其公共算序。

每个内部节点质量是全部后代原子质量的和，所有内节点的质量不是独立旋钮。
只改变某个age的count而不改变祖先/后代同源质量，会违反(1)，不能视为合法模型方向。

## 4. 条件均值形式的adjoint

令D=4-(E-1)m，定义
\[
 A=F_m=\frac{16E}{D^2}>0,\qquad
 B=F_u=EF_E=\frac{4Em(4+m)}{D^2}\le0. \tag{4}
\]
这些是对实数m和u的偏导，不是对Q32/整数clock舍入程序的导数。

以λ_0=1开始，对每个waiting节点k写π_(k,j)=M_j/M_k，v_j为其child值：
\[
 \mu_k=\lambda_k A_k,\quad \nu_k=\lambda_k B_k,\quad
 \lambda_j\mathrel{+}=\mu_k\pi_{k,j},\quad
 \gamma_{k,j}=\mu_kv_j. \tag{5}
\]
共享child的所有incoming必须累加。对Done post节点b同样写
\[
 \alpha_b=\lambda_bA_b,\quad\beta_b=\lambda_bB_b,\quad
 \tau_i=\alpha_b\,w_i/M_b,\quad
 \zeta_{b,i}=\alpha_b y_i.
\]
于是合法方向的微分为
\[
 dJ=\sum_i\tau_i\,dy_i
 +\sum_k\nu_k\,du_k+\sum_b\beta_b\,du_b
 +\sum_{k,j}\gamma_{k,j}\,d\pi_{k,j}
 +\sum_{b,i}\zeta_{b,i}\,d(w_i/M_b). \tag{6}
\]
证明就是对(2)应用乘积/商/链式法则并按拓扑收集每个共享变量；不对已评估的cotangent再做一次导数。

归一化概率的实际方向必须满足Σ_jdπ_(k,j)=0。
由(1)，
\[
 d\pi_{k,j}=(dM_j-\pi_{k,j}dM_k)/M_k.
\]
因此行law项也可写为
\[
 \frac{\mu_k}{M_k}\sum_j(v_j-m_k)dM_j, \tag{7}
\]
post同理为 \(\alpha_b/M_b\sum_i(y_i-x_b)dw_i\)。
若使用联合量q_j=π_jv_j，则dm=Σdq_j；若使用独立(π,v)，则dm=Σ(vdπ+πdv)。两套坐标不能混加。
反例：同时加入完整dq和vdπ，便把同一个law变化计了两次。

## 5. 固定unit-weight行时，可以反传什么

固定w_i=1、公共memberships不变、固定公共程序，则所有dπ=0；(6)留下
\[
 dJ=\sum_i\tau_i(dg_i-dC_i)+\sum_hg_{u,h}\,du_h. \tag{8}
\]
共同初始成本的系数为−Σ_iτ_i；公共Done费c_b的系数为−Σ_(i∈𝓑_b)τ_i。
这与把费用在每个祖先再扣一次不同，也与在root值之后直接减c不同。

原canonical连续延拓为
\[
 u_h=(4-P_L-P_R)d_h/64,\quad
 du_h=(4-P_L-P_R)\,dd_h/64-d_h(dP_L+dP_R)/64.
\]
当训练任务固定评价偏好时取dP=0；不能因有该偏导就擅自改变评价目标。
75b等待duration固定为整数1，post duration为u8，当前实际离散接口没有非零无穷小dd。logE坐标输出只标连续延拓；实际时钟改动须作为新有限合法候选或经另证的连续模型进入。

一个fee位置反例：J(c)=F_2(−c)在c=1的导数为−32/25；错误的F_2(0)−c给−1。
这证明仅输出“cost gradient = −1”或事后扣费会漏掉非线性运输。该例是符号推导，未执行数值入口。

若θ只改变当前有限样本上的hard actor权重，而实际选择、模型law、终值和clock全保持，则这块部署J局部常数；(8)没有凭空产生非零actor梯度。
已有terminal cotangent非零，只说明若这些terminal坐标真的变化会影响J，不等于存在已实现的参数VJP。

## 6. 全局公共叶perspective及其一致性

将有限公共事件树展开到完整公共历史；叶ℓ是公共终止cell，隐藏assessment仍只进入其联合terminal矩。
在归一law下令
\[
 p_\ell=\sum_{i\in\ell}p_i,\qquad q_\ell=\sum_{i\in\ell}p_i y_i,\qquad
 n_h=\sum_{\ell\in\mathrm{desc}(h)}p_\ell.
\]
desc(h)表示h的全部后代公共叶。叶U_ℓ=q_ℓ，内部U_h=T_(E_h)(n_h,Σ_cU_c)，根质量1时J=U_root。
私人原子可细分terminal线性和，不能因此新增有独立flow或动作的公共节点。

对m=s/n，perspective的偏导为
\[
 T_s=A,\quad T_n=F-mA=-4E(E-1)m^2/D^2,\quad T_u=nB. \tag{9}
\]
根反向权重η_root=1，向每个child累加η_child+=η_hA_h。
每个后代公共叶的p坐标累加η_hT_n，叶q的权重为b_ℓ=η_ℓ，记全部p系数为a_ℓ。
因此
\[
 dJ=\sum_\ell(a_\ell\,dp_\ell+b_\ell\,dq_\ell)
       +\sum_h\eta_hn_hB_h\,du_h. \tag{10}
\]
把dq_ℓ=Σ_(i∈ℓ)(y_i dp_i+p_i dy_i)代入，
\[
 dJ=\sum_i(a_{\ell(i)}+b_{\ell(i)}y_i)dp_i
       +\sum_i b_{\ell(i)}p_i\,dy_i
       +\sum_h\eta_hn_hB_h\,du_h. \tag{11}
\]
(3)的代数恒等式在所声明邻域成立，故其导数(6)和(10)/(11)必一致；也可用(7)逐层消去归一分母直接验证。

固定u时，U_root在(p,q)上正一次齐次；Euler给
\[
 \sum_i p_i(a_{\ell(i)}+b_{\ell(i)}y_i)=J.
\]
故未归一w的等价形式是
\[
 dJ=\sum_i\frac{a_{\ell(i)}+b_{\ell(i)}y_i-J}{M_0}dw_i
 +\sum_i b_{\ell(i)}\frac{w_i}{M_0}dy_i
 +\sum_h\eta_hn_hB_hdu_h. \tag{12}
\]
这里a,b,η,n均按归一p计算。若直接对raw质量图反向，则根η=1/M0，且还须加−J·dM0/M0；不能再把(12)的normalizer项重复加一次。

global leaf式与DAG实现一致，还需：每个局部条件kernel来自同一完整公共law，或明确声明由这些kernel构成的另一个目标law；相同child在邻域内有相同的未来条件函数/Jacobian；所有incoming发生质量逐路径保留。
仅有若干独立经验查询表，不证明它们保持真实跨时相关；仅有某θ点child值相同，不证明导数可以合并。
例如两个可见历史的child为−2+θ和−2−θ，θ=0时相同；各半的真实E1值恒−2，但错误复用第一child得到导数1。
因此若不能证明上述邻域一致性，应先在公共history tree保留两次occurrence；不能用私有source标签偷改可见过滤。

## 7. 同一个 θ 的完整梯度与 score 表示

令θ在开邻域内改变同一完整原子的p_i(θ)、终端y_i(θ)和公共服务u_h(θ)，仍满足§2的结构前件。
若各函数可微，则(11)直接给
\[
 \nabla_\theta J=
 \sum_i c_i\nabla_\theta p_i+
 \sum_i b_{\ell(i)}p_i\nabla_\theta y_i+
 \sum_h\eta_hn_hB_h\nabla_\theta u_h,\quad
 c_i=a_{\ell(i)}+b_{\ell(i)}y_i. \tag{13}
\]
所有cotangent在同一θ处求得；这是链式法则的一次反传，不再对已使用的c、b、η自动求导。
同θ引起的相关改变必须共同进入这一个式子，不能把各年龄、概率、gross与费用当可独立选择的训练目标。

在共同正支持下，s_i=∇log p_i，第一项为E[c_i s_i]。
因为Σp_i s_i=0，可减去任何对i恒定的已固定baseline，但不能任意减去依赖同一原子的baseline而不作修正。
完整路径law如可按真实初始核、转移、观察、停时、公开随机动作因子分解，其score是这些真实条件因子的log导数之和。
同一survival行只是同源后验视图，不能在每个age再加一次完整原子score。
一套完整joint law的hazard分解仍可沿每次真实Still/Done transition各计该条件因子的score；禁止的是把完整p_i的score重复计到每个age。
§2的单个固定post程序小闭环没有可变动作概率；若另扩为固定菜单的随机actor，必须先把实际公开的action随机化及其零/实际clock纳入公共树，再应用(13)。不能给原单程序receipt附一个动作score冒充已实现。

对于连续支持，(13)的积分版还须有共同支配测度、合法可微密度与足以交换微分/积分的控制条件。
若采用θ无关base noise的重参数化，应证明整个公共事件/模型映射的路径导数与边界项；不能再对同一分布变化同时无条件加一套完整likelihood-ratio项。
两种估计方式可以在严格分解的不同随机结点组合，但每个条件核的变化只能按其声明方式计一次。
proposal采样则按原物理law作精确importance修正，不把proposal改成新的目标law。

一个漏law项的严格反例：固定E=2、y_bad=−4、y_good=0，p_bad(θ)=θ，θ∈(0,1)。
\[
 J(\theta)=F_2(-4\theta)=\frac{-8\theta}{1+\theta},\qquad
 J'(1/2)=-32/9.
\]
所有terminal/clock坐标固定；只运行unit-count坐标反传会得0，漏掉全部导数。
另取固定m=−2，则J(u)=−4e^u/(1+e^u)，J_u=−4e^u/(1+e^u)^2；仅改变clock也产生非零项。
这两例均为解析恒等式，不是本轮新执行结果。

## 8. 隐藏来源、联合核与后验的导数

保留两个层次：先冻结原始联合law（duration、mark、cost、next-state、assessment及必要观测）；再按真实公共历史H条件化。
source/evidence ID只是私有join，不能把它变成新的公开观测。

有限隐藏S的先验π_s(θ)、公共历史likelihood L_s(θ;h)给
\[
 w_s(h)=\frac{\pi_s L_s}{\sum_r\pi_rL_r},\quad
 dw_s=w_s\!\left(d\log\pi_s+d\log L_s-\sum_rw_r(d\log\pi_r+d\log L_r)\right). \tag{14}
\]
公式只在正分母与所写正分量上使用；零分量可用原商式处理，但支持打开或不可微点不继承log式。
若下一公共信号的条件概率为ℓ_s(o)，则
\[
 p(o\mid h)=\sum_sw_s(h)\ell_s(o),\quad
 dp(o\mid h)=\sum_s\bigl(\ell_s\,dw_s+w_s\,d\ell_s\bigr). \tag{15}
\]
隐藏状态转移的过滤更新同样须对联合分子与物理观测分母都求导。漏分母会破坏Σdw=0，并产生伪law梯度。

条件于同一公共h与已知动作a时，若actor只见h，其动作因子πθ(a|h)对所有隐藏S相同，故在该posterior中抵消。
这不意味着全局策略梯度中没有动作score：h、a在完整路径law下的发生概率仍可能随θ变化。
同理，固定h的条件导数不包含h本身的概率变化；从conditional值回到root必须加入它的真实占据/law项。
若观测坐标本身随θ移动，必须明确是在固定observation坐标下求密度导数，还是作路径重参数化；不能混用两种坐标来删去项。

例：先验各半，某公共观察的likelihood为ℓ_0=θ、ℓ_1=1/2，则posterior
\[
 w_0=\theta/(\theta+1/2),\qquad w'_0=\frac{1/2}{(\theta+1/2)^2}.
\]
hidden terminal分别−4、0时，该公共观察后的F_E(−4w_0)有非零导数。冻结posterior会漏掉它。
这是条件节点的例子；完整root还须使用该观察及其补事件的实际概率，不能把条件值冒作无条件root。

隐藏分支先flow会改变目标而非只是改变梯度算法：
同一公共history下Y取−4、0各半时，F_2(EY)=−8/3，但E[F_2(Y)]=−2。
因此“先在各source算价值/梯度，再平均”一般不等于同一公开NDU。global leaf中的私人细分只允许在terminal联合线性矩内，不能私自增加flow或控制点。

## 9. 随机停时、reset及selection边界

### 9.1 离散停时的law变化

令未公开U均匀于[0,1]，Dθ=1当U≤θ，否则Dθ=2；terminal固定y∈(−4,0)，每tickE=e>1。
只有实际Done/StillPending在tick末公开。正确树值为
\[
 J_\theta=F_e\!\left(\theta y+(1-\theta)F_e(y)\right),\qquad
 J'_\theta=F'_e(m)\,[y-F_e(y)]>0. \tag{16}
\]
每条固定U路径的Dθ在除阈值外的局部导数为0，却不能据此得到root导数0。
移动阈值改变了完成law；(16)正是该概率/边界项。不能用mean duration替换这棵树，也不能让actor看到U。

### 9.2 光滑ODE的横穿事件仅是有条件的局部工具

对于明确声明的光滑ODE，guard g(x^-,θ,t)=0，事件前向量场f^-，固定时刻敏感度X^-，若
g_xf^-+g_t≠0，则隐函数定理给
\[
 \tau'=-\frac{g_xX^-+g_\theta}{g_xf^-+g_t}.
\]
reset x^+=R(x^-,θ,\tau)且事件后向量场f^+时，同一固定时刻的敏感度为
\[
 X^+=R_xX^-+R_\theta+(R_xf^-+R_t-f^+)\tau'. \tag{17}
\]
证明是先把事件前状态推进τ′、微分reset，再把事件后轨道退回共同时间。
跨越状态、完成费用及后续held变量的导数须按其真实reset一并进入终端/clock/law，不能只传播R_xX^-。
该推导还要求事件次序/拓扑局部固定且无Zeno累积；横穿失效、碰撞事件换序或grazing不适用(17)；Brownian hitting不具该光滑轨道前件，不能直接套它。真实随机过程须另有可微law、得分或耦合定理。

### 9.3 点态严格胜者不自动给期望梯度

若有限固定原子支持上全部实际可达公共菜单有严格gap，score连续且公共拓扑、支持、费用/clock规则稳定，则有限个邻域的交给共同邻域，选择不变。
在该邻域内可以对同一个固定策略值用(13)。没有score/model的定量连续性界，就不能把一个Q32间隔gap换成允许任意θ步长。

连续世界仅有“几乎处处严格胜者”还不够：公开U均匀[0,1]，actor选择a=1{U≤θ}，终端a=1给−1、a=0给−2，E=1。
则J(θ)=−2+θ，J′=1；逐固定U的action导数却是0 a.e.。
每一点的局部稳定半径可以趋于0；selection界面移动有非零总体贡献，不能交换导数与期望后丢掉它。
这里U确为公共信号；与9.1隐藏随机种子的角色不同，二者都不可偷换。

在有限最优控制问题，V*(θ)=max(−2+θ,−2−θ)=−2+|θ|于0无唯一导数。
任选tie分支的梯度不是“完整梯度”；严格winner门的拒绝有实质数学原因。
此外，逐公共节点的Bellman最优拼接不一定属于一个共享神经参数θ类；只有可实现性/矩形性已另证，才可把该max解释为真实共享actor最优值。
量化RNE、clip、整数deadline、拒绝门、public key分裂以及支持开闭也需各自边界处理；不能用未声明的straight-through导数代替实际部署导数。

## 10. 独立风险与 BSDE Z 的边界

真实输出风险r_j仍按物理law：
\[
 r_j(\theta)=\sum_i p_i(\theta)I_{ij}(\theta).
\]
在同一合法可微层，
\[
 dr_j=\sum_i I_{ij}\,dp_i+\sum_i p_i\,dI_{ij}. \tag{18}
\]
硬assessment的第二项通常只是固定分区内为0；跨风险阈值或连续支持时仍可能有界面贡献，不能据“indicator a.e.导数0”断言风险不变。
风险不能用Riccati的A或非线性价值权重替换其物理概率。NDU方向改善不证明任何r_j仍合格；实际候选仍需原独立风险验收。

已读492e的covariance原件以utility和原innovation/driver做回归，求ZΣ=B（对应rate profile另有dt缩放），并保留DENY_ALL。
该Z的坐标是随机驱动维度，不是模型参数维度。两个反例足以排除一般相等：

- 非退化零均值driver独立于确定性terminal yθ=−2+θ，E=1。回归Z=0，但dJ/dθ=1。
- driver ξ取±1各半，terminal=−2+ξ，而θ根本不参与law或terminal。回归Z=1，但dJ/dθ=0。

即使另一个连续模型已证明Z=σᵀ∇_xV，也仍需σ的实际含义/秩、状态Jacobian、参数对law/clock的导数与encoder VJP。
σ可能降秩，Z未必可逆推出∇_xV；即使可逆，也不能省去∂x/∂θ或直接变化项。
当前源没有这样的完整模型微分接口，因此本稿不把BSDE回归、图cotangent或HIA前向算子等同于端到端训练。

## 11. 区间数值、坐标单位与受限域

(4)中D≥4，所以0<A≤E。令t=−m/4∈[0,1]，则
\[
 |B|=\frac{4Et(1-t)}{(1-t+Et)^2}\le1,
\]
末步由(a+b)²≥4ab直接得出。沿固定路径的terminal乘子b不超过该路径的∏E；若累计Σu受限，其指数界可用于先验资源/位数分析。
这不是把所有共享DAG的实际区间宽度、输出长度或200m结构账户自动判为合格。
75b路径若仍满足总service duration≤9、两held偏好在[-1,1]，则Σu≤27/32；扩duration、running fee或改变profile必须另准入，不继承此界。

492e以原mean区间和Q48 exp区间包围这些连续偏导，包含signed Euclidean floor/ceil及原幅度拒绝门。
75b也保留原mean/Q48/terminal sums，因此可设计使用同一纯数值helper的cohort专用反向遍历。
但其整数前向实现含outward舍入；该包围针对合法实数Riccati延拓，不是对round/floor/ceil这一离散程序的普通导数。
若要指导真实更新，仍需forward误差、参数步长和最终候选实际验收，不能把区间midpoint当已验证梯度。

坐标单位必须随接口保存。若输出cotangent实值为g而储存raw/Q32：

- terminal-net物理值y=Y_raw/Q32，对一个raw tick的导数为g/Q32；
- canonical u=U_raw/2^38，对一个exponent numerator tick的导数为g_u/2^38；
- held preference或真实duration的梯度还要乘§5明确的Jacobian。

不能把raw cotangent当每个Q24参数tick的导数；Q24 actor到terminal/law的链尚未提供。
unit-weight路径可继续用原count/total精确比率向外缩放；任意weighted law必须另定义受限有理质量及其normalizer，不能把实数权重塞进u32 sample_count。
分母为0、质量支持变化、bit cap超限或cotangent超幅度时须保留失败前缀并拒绝，不能加ridge、夹正或截断后声称同一梯度。
在y=-4/0、u=0或其他合法域边界，光滑表达式只对保持域的方向提供单侧/可行方向结论；它不授予越界更新。

## 12. 本轮可实现边界及证明适用范围

最小下一代码增量应是：在拥有已完成75b私有valuation的同一个EpisodeCohortV2上，新增固定unit-weight连续坐标pullback；复用原terminal/Done/age算序和原数值包围，继续同一个私有WorkMeter。
这能闭合(A)的实现接口，不需要把V2随机fee伪装为V1共同fee，也不需要构造一个假GraphProgress。

(B)还需要独立的正权重joint law准入、后验分母导数、合法概率方向、源/程序/model版本和真实参数JVP/VJP。
(C)还需要实际quantized actor/随机停止/公开事件的边界定理或诚实有限候选验收。
本稿给出的weighted recurrence与global leaf公式是这些接口的数学规范，不表示当前unit-count源已经提供它们。
等式的精确性针对所声明的完整有限law；未知现实law的采样/估计误差及其score来源必须另准入，不能因列出了有限行就当作已知真实population。

全部证明都基于真实公共过滤：相同action并不证明相同信息，source标签不是公共信号。
每个公用actor只能依据原本公开的信息；相同state quotient还须保持未来联合law、assessment、cost/clock/held状态，并在求导邻域内保持其条件函数与导数。
仅在一个θ点碰巧数值相同，或单条固定数据上通过选择器，不能替代这些条件。

本轮只完成源码与符号推导。没有运行75b的27测试、492e的7测试、旧585或已由Root唯一完成的201；没有新H/native/模型/拟合或新的自然数据资格。
