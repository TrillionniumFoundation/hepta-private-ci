# 真实 shared W 的四原子联合律与初始 G+：全导数及同目标选步

## 0. 对象与范围

本文采用 `AUTHOR_CONTRACT_SNAPSHOT.md` 中集成作者给出的固定定义：两真实kernel、相关四原子、a=1/2、κ=-1/2、至多两次flow/一次reset、两实际输入及其W相关初始权重。原ordinary paid J记为J_ord，新递归G+目标记为U；它们不是同一个算子，不能互换导数或接受指标。

精确导数命题针对有限图的实数语义：固定输入、目标、费用、节点和可行动作，状态/概率生成函数在邻域内C1，或沿明示可行方向有单侧导数。实际F32/F64点值可以精确提升有理数，但这不证明整个机器映射对W可微，也不自动证明机器VJP等于精确梯度。集成producer尚未被本报告执行或准入。

## 1. 固定联合律的完整切向链

原子顺序(--,-+,+-,++)。令u、v为同一当前parent上T、A kernel返回的probability_plus，

\[
D=u(1-u)v(1-v),\quad c=\kappa D,\qquad
p=((1-u)(1-v)+c,(1-u)v-c,u(1-v)-c,uv+c).                 \tag{1}
\]

四项和为1，第一+事件边际为u，第二+事件边际为v。对两个+事件指标，Cov(I_T,I_A)=c，Pearson相关系数为κ√D；**κ不是Pearson相关系数**。固定κ仍有随W变化的c，不能在反向中把c冻结。

对0<u,v<1，p≥0当且仅当

\[
-\frac{\min\{(1-u)(1-v),uv\}}D\le\kappa\le
\frac{\min\{(1-u)v,u(1-v)\}}D.                         \tag{2}
\]

本profile取κ=-1/2、u,v∈[1/16,15/16]。同号两项为(1-u)(1-v)(1-uv/2)、uv(1-(1-u)(1-v)/2)，均≥1/512；异号项在独立乘积上加D/2，均≥1/256。故p_i≥1/512。这是同一次联合演化的law，不是随机抽取一个kernel的mixture标签。

对可行方向d，

\[
\dot D=(1-2u)v(1-v)\dot u+u(1-u)(1-2v)\dot v,
\quad\dot c=\kappa\dot D+D\dot\kappa,
\]
\[
\dot p=\bigl(-(1-v)\dot u-(1-u)\dot v+\dot c,
-v\dot u+(1-u)\dot v-\dot c,
(1-v)\dot u-u\dot v-\dot c,
v\dot u+u\dot v+\dot c\bigr).                         \tag{3}
\]

其总和严格为0。本版dotκ=0；后继训练κ须增加D dotκ并维持式(2)。dotu、dotv必须经过真实kernel、共同actor.features15、当前state/cache和同一W；共享上游的余切应相加回同一个上游。

给定law余切g，记Δg=g0-g1-g2+g3。固定κ下有g·dotp=ell_u dotu+ell_v dotv，其中

\[
\ell_u=(1-v)(g_2-g_0)+v(g_3-g_1)+\kappa(1-2u)v(1-v)\Delta g,
\]
\[
\ell_v=(1-u)(g_1-g_0)+u(g_3-g_2)+\kappa u(1-u)(1-2v)\Delta g. \tag{4}
\]

末项是相关律的完整链。所有g同时加常数不改变结果。

## 2. 一般G+的全微分与概率边界

固定h>0、β≥0，使用既有概率约束定义

\[
G^+_{p,h,\beta}(v)=\min_{q\ge0,\,\sum q=1,\,q\ll p,\,D_p(q)\le\beta^2h}
\{q\cdot v+h\beta-h\sqrt{\beta^2-D_p(q)/h}\},
\quad D_p(q)=\sum_{p_i>0}(q_i-p_i)^2/p_i.               \tag{5}
\]

若β=0，G+=p·v，以下退化为dG+=p·dotv+v·dotp。h、β不是本版可训练变量。

对任意β，式(5)的每个q是概率且惩罚非负，取q=p又使惩罚为0，所以min(v)≤G+(v)≤p·v≤max(v)。同一可行集上每个仿射函数都保序且保持常数平移，故G+保序、现金可加、对子值的sup范数1-Lipschitz。这是第3节预算归纳使用的独立全域事实。

### 命题1：正参考支持内，不要求最优q支持不变

设β>0，p的正支持S在邻域固定。唯一最优q严格位于散度球内；记τ=√(β²-D_p(q)/h)>0。对Σdotp=0的支持内扰动，

\[
dG^+=q\cdot\dot v-\sum_{i\in S}\frac{q_i^2}{2p_i^2\tau}\dot p_i. \tag{6}
\]

**证明。** 若最优点在球面，向p混合ε时线性项仅改变O(ε)，根式惩罚改善为正O(√ε)，矛盾。球内惩罚在正参考支持上严格凸，故q唯一。对v作唯一最优点的上下包络比较，得D_vG+=q。最优点到球面有正间距，固定q对p求导时dotD=-Σq_i² dotp_i/p_i²，惩罚对D的导数为1/(2τ)。同一包络比较得式(6)。最优q连续，故一阶导数连续。q_i到0本身不破坏此命题；二阶光滑性和已知Hessian界并未随之得到。证毕。

取截断表示w_i=min(v_i,θ)，μ=Σp_iw_i、s=√(1+Var_p(w)/h)，θ=μ+s/β。则

\[
q_i=p_i[1-\beta(w_i-\mu)/s],\qquad
g_i=w_i-\frac{\beta}{2s}(w_i-\mu)^2.                   \tag{7}
\]

q全正时w=v。由τ=β/s展开可见式(6)的law系数为g_i-μ-s/(2β)，只差共同常数。因此

\[
\boxed{dG^+=q\cdot\dot v+g\cdot\dot p.}              \tag{8}
\]

必须保持Σdotp=0；不能把四个概率作为互不约束的控制，也不能遗漏raw weights的归一化链。式(1)本身已归一化，式(3)直接给出切向。若p=softmax(ell)，law项为Σp_i(g_i-bar_g)dotell_i，bar_g=Σp_i g_i。这里的g不是普通回报v；普通REINFORCE不能原样套入非线性NDU，也不能与已包含dotp的路径重复计入。

### 命题2：零参考概率开启时的可行单侧导数

设β>0、p可在单纯形边界，t↓0时p(t)=p+t d+o(t)、v(t)=v+t z+o(t)，Σd=0，p_j=0时d_j≥0。在S={p_i>0}上求最优q，零位置q_j=0。在S上取得唯一截断最优w_S、μ、s、θ=μ+s/β；对所有坐标定义bar_w_i=min(v_i,θ)、bar_g_i=bar_w_i-β(bar_w_i-μ)²/(2s)。则

\[
\boxed{D^+G^+(p,v)[d,z]=q\cdot z+\bar g\cdot d.}      \tag{9}
\]

**证明。** 使用已证单调包络G+_p(v)=max_{a1≤w≤v}G0_p(w)，选固定a严格小于本点和邻域的全部v下界；降低a不改变截断最优解。写w_i=a+(v_i-a)y_i、0≤y_i≤1，得到固定紧盒。G0对p,v可微，方差根式内≥1。最大值单侧包络定理由紧性和上下比较得到。

在S上G0对去常数方向严格凹，沿常数方向严格现金平移，故最优w_S唯一：不同非平移最优点的中点会严格更好；相差非零常数则不可能同值。零概率坐标在原最优集中自由。v的贡献在q_i>0处有w_i=v_i，在截断处q_i=0，零概率处亦为0，故恰为q·z。对d_j≥0的开启坐标，最大化w-β(w-μ)²/(2s)，其峰值在θ>a，所以选min(v_j,θ)。得到式(9)。证毕。

这是闭单纯形切向锥的单侧命题，不允许从零概率向负概率求导，也不能把式(6)的0/0简单设成0。若支持不开启，它退化为命题1。

**解析负例。** p=(1,0)、v=(0,R)、R>1/β。对p(t)=(1-t,t)，充分小t下高值atom仍有q_high=0，却有

\[
G^+_{p(t)}(v)=h\beta-h\sqrt{\beta^2-\frac{t}{h(1-t)}}
=\frac{t}{2\beta}+O(t^2).
\]

导数为1/(2β)，不是0。另取正概率p=(a,1-a)、v=(0,R)，若τ=√(β²-(1/a-1)/h)>0且R>1/(aτ)，最优支持仅低值atom。高值logit导数为(1-a)/(2aτ)>0，尽管q_high=0。q是对子值的余切，不是生成law余切。这两个负例不声称处于下节本profile的严格全支持盒；它们检验通用梯度接口在更宽参数域的错误。

## 3. 预算给出值盒，值盒给出本版严格全支持

令B=1/16，b为当前尚可支付的真实现金，且0≤b≤B。以下是执行前必须逐节点核对的条件，不把“预算合法”当作只检查根现金：

- 原hard_joint H处于[0,1]，所有费用为事先绑定的非负精确值。
- 非终端本节点controller费用C=P，终端C=0。Stop可用要求b≥C+emit。
- flow的外折扣entry费用e∈{0,P}，折扣内费用f=refine+2P；各child剩余现金是b′=b−C−e−f，并须预留该child可达的Stop。
- reset的child剩余现金是b′=b−C−P；reset不返还以前支付的费用，也不恢复entry标记、t或depth。
- 根前置费用c_root≥0，根内图使用现金B−c_root。若c_root>B则本次profile不可入场。

P=1/2000是本profile固定controller/reset规则；emit、refine提升原F64费用词。原F64乘法结果不必等于实数9P、18P。已静读原 `mm4_fees.policy/per_row`：emit/refine经F.from_float取得，而static_total在Fraction中由6P+emit+common+各选中modal的P构成。因此 **c_root=static_total[15]−emit=10P+common是原源码的精确有理恒等**，不是F64相减或未经核实的名义近似；common还包含原extra-root词和visible-count项。新实现必须消费这些原Fraction与来源，不先转float再相减。以下证明使用绑定费用非负性和上述现金递推。

### 命题3：每个可行策略均有F∈[−b,1]

本图flow使t减1，reset使k减1，因此整数秩2t+k严格下降；t=0禁止reset。对这个有限秩作归纳。记α=5/4。

Stop值H−emit−C≥−b且≤1。reset值F_reset−P−C≥−b且≤1。flow时G+位于child值的最小值和最大值之间，故

\[
F_{\rm flow}=\frac{G^+(F_{\rm children})-f}{\alpha}-e-C
\ge-\frac{b-C-e}{\alpha}-e-C\ge-b,                   \tag{10}
\]

最后一步使用α≥1与b−C−e≥0。其上界由G+≤1和费用非负得F_flow≤1。选择任一可行动作保持区间，包括后述max-lower选择的策略。根V=F−c_root使用b=B−c_root，得到V∈[−B,1]。证毕。

此结论覆盖本图所有可行策略，不依赖所选策略恰为最优。若实现允许预算外flow、漏收controller、reset返现、终端无费或跨endpoint复用cash，不能沿用此证明。

值盒宽度M=17/16。对未截断算子G0，

\[
q_i^0=p_i\left[1-\beta(v_i-\mu)/\sqrt{1+\operatorname{Var}(v)/h}\right]
\ge p_i(1-\beta M).                                \tag{11}
\]

flow的β=1/2，故βM=17/32，结合式(1)得

\[
q_i\ge\frac{15}{32}p_i\ge\frac{15}{16384}>0.        \tag{12}
\]

初始权重ν_i≥3/8，β0=1/4给出

\[
q_i^{\rm init}\ge\frac{47}{64}\nu_i\ge\frac{141}{512}>0. \tag{13}
\]

因此，只要完整预算和值盒准入成立，本版flow和initial的G+都等于G0，且最优q支持不会切换。可直接用未截断μ、方差、s计算式(7)；不需要用G+的一般支持变化掩饰旧G0的负q。通用命题1、2仍说明后继扩大风险/值域时所需的正确接口。

## 4. 有限图的全链与反向伴随

### 4.1 信息状态和实际转移

图节点必须至少保留：该row当前400维physical state、由该state重建的cache、四模态完整raw/output、原输入与其W相关embedding、现金b、t、k、depth、entry已付标记，以及已提交前缀或不可撤销动作的记录。只保存latent而丢弃cash、carry output或entry标记会把不同后续问题错误合并。

两kernel的概率来自同一当前parent的features15。每个atom的两个带符号drive按a=1/2同时进入同一physical轨迹；随后实际ActiveStep更新T+A。可以枚举四种未来结果来计算值，但当前节点动作只能使用当前可见信息，不得按未来atom先选动作。概率定义不能从“同一seed”推断，也不能改成先随机抽T或A的一条kernel。

对每个固定symbolic policy π，原图有限展开后只向较低秩连接。设θ表示实际可训练W的实数语义坐标，hard质量表H固定时，记条件值为F^π_cond。若所有被用到的state/kernel/cache路径在参数邻域C1且其VJP与该语义匹配，固定π的有限复合链C1。若physical step本身含阈值、clamp、事件或非光滑分支，也必须核定稳定分支或正确单侧/跳跃导数；“固定hard质量”不自动消除其它不可微性。

### 命题4：固定策略全微分

在固定费用、固定节点连接与固定可行mask下，

\[
\dot F_n=\begin{cases}
\dot H_n,&\pi(n)=\mathrm{Stop},\\[2pt]
\alpha^{-1}\{\sum_iq_{n,i}\dot F_{n,i}+g_n\cdot\dot p_n\},
 &\pi(n)=\mathrm{Flow},\\[2pt]
\dot F_{R(n)},&\pi(n)=\mathrm{Reset}.
\end{cases}                                      \tag{14}
\]

对于条件质量表，Stop行dotH=0；对于真实可微quality，必须保留dotH。若未来允许训练费用，flow另加−dotf/α−dote−dotC，Stop另加−dotemit−dotC，reset另加−dotP−dotC；本版这些导数为0。

**证明。** 终端Stop直接微分。按秩归纳对子节点应用链式法则，flow使用式(8)，reset是所指同一child函数的复合。每条边严格降低秩，有限步完成，无需无限时域固定点或收敛假设。证毕。

式(14)的dotF_child是该child的**总导数**，包含它自己的新state、cache、carried output与后续law的参数路径。若实现选择局部state接口，应等价写成

\[
\dot F_{n,i}=\partial_\theta F_{n,i}|_{z}\,\dot\theta
       +D_zF_{n,i}\,\dot z_{n,i}.                  \tag{15}
\]

不能先取总导数又重复添加state项；也不能只传播kernel概率而遗漏joint drive、16 ticks、重compose、ActiveStep和carry通路。

### 4.2 reset的W相关origin不是常量

reset目的地中的latent是本endpoint、同一row、同一当前W首次prepare得到的z_origin(W)。cache由此重建，但raw/output从reset前当前节点carry。故其导数有两条不同来源：origin latent的W链和当前carried raw/output的W链。执行reset不重新运行prepare，不代表可以将z_origin detach；改变latent也不代表carried output自动被清零。

若R(z_n,z_origin(W))为此reset映射，局部余切需计算

\[
D_{z_n}R^\top\bar z_{R(n)},\qquad
D_{z_{\rm origin}}R^\top\bar z_{R(n)},               \tag{16}
\]

后者连同其它共享origin路径一起回传到该row首次prepare。reset边的系数是1，不是1/α。把reset当普通折扣flow，或从另一个W、另一个row、另一个endpoint复用origin，会改变式(14)。

### 4.3 伴随一次逆拓扑累计

给节点输出余切λ_n，选中flow向每个child加λ_n q_ni/α，并向概率law接口传λ_n g_n/α；选中reset向其child加λ_n，再经式(16)分流；Stop向hard质量接口传λ_n。若本次声明held-hard条件逆向，则显式在最后这一接口停止，不把缺失的H导数记为已计算。

同一子图、同一physical origin、同一kernel参数或同一W可能收到多条路径，余切必须相加，不能覆盖。相加是数学共享语义；若运行时使用多个复制对象，仍须用owner/row/endpoint身份正确合并。所有概率余切可以减去任意共同常数作为切向基线，但不得只删掉非零g项。

## 5. 初始两输入G+的完整双路径

记e_r为该row实际新W projection后text unit的第0词，s(e)=e/(1+e²)。由2|e|≤1+e²可得|s(e)|≤1/2，故ν_i∈[3/8,5/8]。其精确导数为

\[
s'(e)=\frac{1-e^2}{(1+e^2)^2},\qquad
\dot\nu_0=\frac{s'(e_0)\dot e_0-s'(e_1)\dot e_1}{8},
\quad\dot\nu_1=-\dot\nu_0.                         \tag{17}
\]

在初始G+使用h0=1/2、β0=1/4、值(V0,V1)。令q0、g0为该聚合器本次实际值和ν导出的式(7)。则

\[
\boxed{\dot U=q_{0,0}\dot V_0+q_{0,1}\dot V_1
 +\frac{g_{0,0}-g_{0,1}}8
  [s'(e_0)\dot e_0-s'(e_1)\dot e_1].}               \tag{18}
\]

前两项为根值路径，最后为直接初始law路径。反向首先分别以q0两个分量作为两row根值种子，然后在两row text unit坐标0增加式(18)的直接余切。根值已有的input/initial-state路径不能被这个直接项替换；直接项也不能再经过整个value图一次。

使用ν作为根种子一般错误，那是外层线性期望J=ν·V的接口；只保留q0而遗漏g0·dotν也一般错误。两者恰好相等的退化点不能证明错误接口普遍正确。ν对W的依赖还意味着U增加可能来自两输入的重新加权，而非每个输入输出质量改善。

本版U明确把这两个实际输入的参考随机性放在初始G+内部。若真实部署输入已经确定为某一z0，其条件值应为V(z0)；若另有外层固定数据分布，应明确其外层聚合。不能将本版ν称作已识别的世界分布、固定语义锚或任意encoder的信息充分性证明。

## 6. Stop / reset 并列：固定策略导数不等于最优值梯度

先讨论**精确**Bellman选择，而不是有限精度区间选择。对有限图、固定可行动作集合，若每条分支有连续方向导数，则

\[
V_n=\max_a Q_{n,a},\qquad
D^+V_n[d]=\max_{a\in A^*_n}D^+Q_{n,a}[d],
\quad A^*_n=\{a:Q_{n,a}=V_n\}.                    \tag{19}
\]

**证明。** 固定点的非活跃动作具有严格负gap；有限个动作中它们在充分小邻域内不会取最大。对活跃动作作一阶展开，有限max的一阶项正是各方向导数的max。子值出现并列时，按有限秩向上应用相同结论；G+对子值的非负q允许在保持当前信息结构的前提下作单调递推。证毕。

固定任意一个并列策略做VJP，只得到该固定策略的导数。例Q_stop(θ)=θ、Q_flow(θ)=−θ，在θ=0时最大值为|θ|；向负方向的方向导数为1，但若tie选择Stop，其固定策略方向导数为−1。不能将tie规则输出的一个梯度宣称为全方向上的最优值梯度。

对当前有限矩形策略类——每个历史可见节点可独立选合法动作——存在一份逐状态同时最优的确定策略。因此单调initial G+满足

\[
U^*(\theta)=\max_{\pi}G^+_{\nu(\theta)}
 (V_0^\pi(\theta),V_1^\pi(\theta)),
\quad D^+U^*[d]=\max_{\pi\in\Pi^*(\theta)}D^+U^\pi[d]. \tag{20}
\]

这里π包含两row每个可见节点的选择，不能让策略先知道未来atom。如果要求所有节点必须由同一个受限neural actor实现，则策略类可能不矩形，逐状态拼接不必落在该类内；精确Bellman值只能作这个受限类的上界或训练oracle，直到证明共享actor可实现性。

作者本版算法是：用各动作下游**自己已选policy**的值区间，按最大lower选动作，同值Stop→Flow→Reset。它得到可行策略π_sel；只要区间有宽度，它可能未选中精确argmax。即便区间全都正确，也不能把max-lower规则当成式(19)的精确最优选择。

因此，当前梯度合同应显式冻结本次symbolic π_sel，计算U_cond^π_sel；candidate可重新选择一份新策略并用它自己的值接受。不能对区间lower的分支程序求导，再把该结果称为真实Bellman最优梯度。需要固定策略改进声明时，应在candidate也评估同一旧策略；需要控制最优改善声明时，应采用后文更强的old-optimal-upper门。

最后，可行动作mask若随W改变，式(19)不能忽略其定义域变化。本版固定费用/固定初始现金可使mask由t、k、entry和现金纯账目确定，但仍须源码逐项核定。处于预算边界时只可比较共同可行方向，或将动作集改变作为明确的新单侧控制问题。

## 7. 什么才是实际hard-J梯度

当前冻结W源中的 `source/ow_codec.py::provider` 返回五列 `derivatives=(None,)*5`、`kinds=('retained_hard_constant',)*5` 和 `hard_gradient=False`。`ow_endpoint.run` 的前向仍是真实生成、emit、hard score和原paid目标；它在每个candidate重新计算硬值，并保留 `hard_codec_gradient_claimed=False`。这些原字段不是“已实现硬质量导数”的证据。

记H(W)为相关完整节点的hard质量表；原ordinary目标可写为

\[
J_{\rm ord}(W)=\mathcal J(W,H(W)),\qquad
J_{\rm cond}(W;\bar H)=\mathcal J(W,\bar H),\quad
\bar H=H(W_0).                                    \tag{21}
\]

固定的是hard质量值，不是原目标中仍依赖state的偏好函数或其它W路径。若它们本来参与原coupled-J reverse，必须继续参与，不能擅自把某个偏好函数的当前取值冻结。

当两层映射均可微时，

\[
DJ_{\rm ord}=\partial_W\mathcal J
             +\partial_H\mathcal J\,DH.           \tag{22}
\]

held-quality VJP只给第一项。它在以下情形可以等于真实局部导数：所有相关hard输出/质量在一个开邻域内严格不变，且其它链全部正确；或本次特定方向恰有遗漏项为0。对hard argmax/量化codec，严格margin内局部常值是有可能的，因此不能反过来一概声称条件导数“永远不是”真实局部导数。

但在质量仍连续变化而DH未计入时，它就是条件代理。一个局部反例为H(W)=1/2−2W、J(W,H)=W+H，|W|<1/4：H∈[0,1]，条件导数为+1，真实导数为−1。对跳跃H(W)=1_{W≥0}，跨越边界的有限改进与两侧的零局部导数不能互相替代；边界普通导数根本不存在。

6144个输入unit词的漂移≤1/1024不等于所有decoder/logit/量化/physical分支的margin界。要据此证明hard表不变，还必须有完整链的统一敏感度和每个决定边界的正margin。不能用少量已见端点、单点梯度或两点割线填补该界。

字面F32/F64程序的输入集合离散，round-to-nearest映射也不是理想实数程序的C1映射。把当前词精确提升Fraction只定义该**点值**，不会自动让整个程序可微。理想实数adjoint、机器VJP、实际F32位移、真实hard端点是四个不同对象；未核定舍入/数值/分支误差时，正确报告是条件proposal及后验实际端点改善，不能宣称机器全图精确梯度。

新U的同一边界也适用：固定当前π_sel和H表的U_cond具有式(14)–(18)；它不自动是重新选动作、重新hard decode后的U程序导数。每个candidate须重新生成它自己的全图hard表，旧H只可供当前条件reverse，不能充当candidate真实质量。

## 8. 从正确变量到一个共享W proposal

### 8.1 自由变量与共享所有权

本版唯一可训练owner为原 `language_model.embedding_projection.weight`，形状768×512、F32。原tower、generator、drive owner、critic、kernel参数、downstream bias head、a、κ、β、费用保持冻结。u、v、ν是当前W及当前state的函数，不是三个可独立修改的控制旋钮。

正确的每row新U反向接口返回全部四模态embedding的余切，其中包括式(14)的law项、joint-state项、reset-origin项及式(18)的直接initial项。两个row共8个unit、6144个坐标应按既有projection的同一顺序接回同一W。普通J_cond另提供其原图的余切；不得把新U种子塞入旧J-only票据而仍称原ABI未变。

### 8.2 混合方向只产生候选

设g_J、g_U为上述两个条件目标对W的梯度，作者拟议λ=1、d=g_J+g_U。在理想实数、相同W和相同projection线性化下，先将embedding余切相加再做一次VJP，等于两次VJP之和。这是可复用同一projection图的一种正确数学接口。

实际F64种子求和→F32种子转换→一次F32 VJP的顺序必须注册并保存；不能声称逐字等于先分别执行浮点VJP再相加。至少应保留两组原余切、λ、合并余切、dtype/shape/row/unit顺序、实际projection owner与tape身份、唯一VJP回执以及输出gradient完整词。共享部分只能消费一次可线性复用的真实tape，不得拿两个不同W或不同endpoint的种子混成同点VJP。

即便g_J、g_U都是真梯度，其和也不保证分别改善。标量例g_J=1、g_U=−2，d=−1，立即损害J。若未来设计共同上升方向，可在两梯度的约束锥内另解方向问题；本版仍保持已声明的λ=1和两个步长，不擅自换搜索规则。

两步τ=1/512、1/8192都须在任何trial评分前从同一当前W及同一当前bar生成。实际位移是

\[
\Delta W=\operatorname{RN32}(\text{proposal}(W_0,\widehat d,\tau))-W_0,
\]

逐词精确提升后作差；不能把它替换为τ\widehat d。原preconditioner、归一化、字变化、漂移和失败分支也须显式继承或明确新增source合同。

### 命题5：有额外真误差界时的可行位移保证

若沿完整可行线段W0+sΔW、0≤s≤1，某一真实目标J的梯度是L-Lipschitz，且||g_hat−∇J(W0)||≤ε_g，则

\[
J(W_0+\Delta W)-J(W_0)
\ge\widehat g^\top\Delta W-\epsilon_g\|\Delta W\|
      -\frac L2\|\Delta W\|^2.                    \tag{23}
\]

证明为梯度积分余项加Cauchy–Schwarz。对J和U分别有此界时，可以逐目标检验各自正下界。若没有已核实的L、ε_g或hard分支稳定条件，式(23)不提供当前真实保证；仅有混合方向内积正也不能替代两目标检查。下一节的实际值接受门则不要求proposal来自真梯度。

## 9. 精确同目标验收与收益归因

### 命题6：双门只证明被接受有限端点的改善

在输入/目标/费用/owner/来源全准入，固定注册候选集合，当前与candidate均完成真实forward、hard codec和自身策略值计算的条件下，若同时满足

\[
J_{\rm ord}^{\rm machine}(W_c)>J_{\rm ord}^{\rm machine}(W_0),
\qquad L_U(W_c,\pi_c)>U_U(W_0,\pi_0),               \tag{24}
\]

其中[L_U,U_U]是各端点**自己实际部署策略**的新U合法包含区间，则新U的实数语义值严格改善，原paidJ的指定机器返回值严格改善。证明直接由包含关系和严格词值次序得到，不依赖proposal如何构造。

原J门应沿当前原F64返回词的严格比较；它不是未经舍入误差界证明的理想实数J定理。新U可对真实机器输出词提升后的有限law和值图给出严格区间，但不能再扩成理想连续神经程序或世界law的误差保证。

必须同时保留：原两候选预声明、6144 unit真实漂移门、当前完整旧五词回归、完整target/fee隔离、每个candidate新hard端点，以及所有预算和关闭门。任一实质门不成立则不接受该候选。两个候选均未通过时HOLD；执行失败另记FAILED，不用HOLD掩盖缺档或未完成。原四个H值仍需报告，未另加四H floor。作者合同规定两个双门通过的候选按原ΔJ最大选择，相等按原步长顺序；不得事后改按U挑选或混合两个endpoint的值。

此结论不把π_sel称作全局最优，不把两候选称作W全域最优。如果要证明新控制最优值超过旧控制最优值，充分门是“新可行策略lower > 旧**optimal** upper”；把旧所选策略upper换称old optimal upper无效。

### 9.1 ν变化与生成law变化必须拆开

固定初始h0、β0，有精确望远镜分解

\[
G^+_{\nu_c}(V_c)-G^+_{\nu_0}(V_0)
=[G^+_{\nu_0}(V_c)-G^+_{\nu_0}(V_0)]
 +[G^+_{\nu_c}(V_c)-G^+_{\nu_0}(V_c)].              \tag{25}
\]

第一项冻结旧ν，考察新下游值；第二项在同一新V上看初态重分配。两项可以为负，不能删除HOLD或只展示有利项。G+非线性，第二项不能冒充(ν_c−ν_0)·V_c。

即便第一项为正，也可能来自重新控制选择、hard输出或条件law之一；它不是纯law训练效果。若要再区分这些因素，需要明确哪些state/quality/policy保持同一端点语义，不能把不同端点的片段拼成未经定义的混合“真实J”。式(25)所需的额外初始聚合必须另计数、另定预算，不借旧c886/d2be执行额度。

## 10. 可直接实施的下一有限闭合目标

本次提供的是数学与接口合同，不是可派发producer。下一版最小实现应有两个独立阶段：完整固定端点的forward / 条件adjoint配对；随后同一当前W的两个真实candidate及式(24)。完整保存reader不能导入producer数学函数来“重演通过”。

作者新增的目标时序已对齐：joint图全部无target正文生成和payload先完成封存，再进入原ordinary `ow_endpoint.run`；新JointTargetFence在转发原Targets.release前额外核同endpoint的joint seal。旧目标cache只按原次数release，同一已授权目标供两图各自评分。这个fence是待实现的新接口，不是原源已经提供的资格。原development target已暴露历史保留，不因新seal宣称统计盲测。

重点保存关系和拒绝控制见 `IMPLEMENTATION_CONTRACT_ZH.md`。关键可检验项包括：四原子和与两边际、dotp切向、相关项dotc、每节点现金及全支持下界、非预见policy、自己的child值、reset origin/carry双链、初始q种子/direct项、J/U两图源身份、唯一mixed VJP和完整candidate词、全部真实quality及双门。

`NUMERICAL_SEED_INTERFACE_ZH.md` 进一步给出精确child值区间宽度到q/g种子误差的有限界，以及固定方向的逆拓扑传播关系。它不以区间宽度自动替代physical/kernel/projection VJP误差；未资格部分继续单列。

有限结构有上界：若完整展开所有Stop/flow/reset选项，N(0,k)=1，N(t,0)=1+4N(t−1,0)，N(t,1)=1+4N(t−1,1)+N(t,0)，故N(2,1)=62个节点/row/endpoint；两row、当前加两trial最多372个节点。预算剪枝只能减少此数。它不是原语调用数或秒数估计；node内部的16 ticks、ActiveStep、codec、reverse、原J图、来源准入与完整保存都须独立计数。旧 W / d2be 的资源上限不能直接移用。

HIA的合适工作是已定义且限定域的概率/区间/伴随算子、owner和资源协议。现有support2的实际资格不能自动覆盖四原子、reset、initial G+、新mixed VJP或真实head/codec。新的HIA接口若采用截断、定点、近似开方，必须给与本合同一致的误差界与独立保存检验。

本文得到的可关闭目标是：一个固定有限图中，全部W依赖链、目标定义、代理边界和真实接受门可以精确写明并实现；仍未证明全模态foundation训练、真实世界law识别、encoder语义充分性、目标不可见部署或任意神经网络全局最优。
