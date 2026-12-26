# 多输出 paused-clock NDU：含付费 Emit、共享噪声和 reset 的 HJB/QVI 桥接
版本：source-only revision 02；回应 paid-head 终端/误差独审。本文未运行模型、候选、H、宿主或HIA；没有修改旧32项科学实验、已发表理论或生产默认路径。

## 0. 本次结论与尚未成立的结论

本稿给出一个明确的scalar、固定参数、有限期限、有限标记跳跃profile：
1. 对完整过滤上的停止BSDE，证明比较、稳定和tower；
2. 对可中断联合状态，推导含付费Emit、强制reset、failure/deadline的QVI，并给完整classical verification证明；
3. 给与现有有限条件回归兼容的离散backup，逐坐标证明单调条件，而不是以Lipschitz代替比较性；
4. 给从真实局部缺陷到根值的可计算误差递推，明确非局部一致性、资源裕量和菜单损失；
5. 固定外部效用锚点，说明same-μ根承诺及critic训练/部署边界。

当前PEN的真实固定F32 point算子没有已实现的Brownian驱动，每point工作也不随某个h→0自动变小。因此本文不是“现有PEN已求解连续QVI”的证明。当前合成count-table的40状态精确DP不认证真实任务utility。没有证明任意fully-coupled FBSDE、向量偏序控制、无限活跃跳或非凸神经参数全局最优。

## 1. 真实定义和实现对应

[NF] 固定内部稿Definition NDU_def的forward是du=hθ(u,c)dt+σθ(u,c)dM，u0=φ(c0)；backward是dV=−[fθ(c,u,V)−λL(u,θ)]dt+dM^V，VT=0。该定义的driver没有z自变量。其附录fully-coupled forward另依赖V/Z，本文不覆盖。
[S] 仓内规范另声明终值G、fφ(...,U,Z)、联合噪声/表示、条件协方差及显式下一值离散。本文的z-dependent profile接这一明确扩展，不把它回写成NF原定义。
[UPA] 当前内部稿主目标为additive integral；DPP、充分状态及数值一致性属于明列的近似合同，不是一般非线性recursive driver的无条件收敛定理。
[Q32] recursive.rs是外供一条路径的project(instant+discount×next)反折，不是条件law求解器。
[F] 已有finite recursive核支持有限law、z/z_F/正交残差、全盒比较门；[B]支持条件资源分配；[P]联合PEN管理器支持实际paused child和付费Emit，三者范围不同。

下文固定模型/encoder/decoder/driver/价格/数值/目标epoch。控制a可在事先允许的目录里分配计算；若把preference参数作为在线控制，也须把其菜单、状态变换和费用加入同一个固定外部合同。离线改变网络权重是下一epoch的新模型，不是本定理内的免费控制。

## 2. 状态、时钟、过滤与资源

### 2.1 联合状态

令
s=(x_1,...,x_m,ℓ_1,...,ℓ_m,k_1,...,k_m,d,o,b,c,π,r,n;epoch)。
x_i保留实际数值continuation，ℓ_i为局部时钟，k_i为point/phase，d为paid/closed mask，o只保存已付费输出。b为逐路径剩余资源向量；c为条件评价承诺，不能和b混淆。π为必要的公开belief/信息状态，r保留累计收益或风险状态，n为剩余强制边界/干预次数。全局时间t另列。

当前PEN x_i包含24维voltage/filter/sum/last，固定完整16字节输入已知。未选择的child完全冻结，不是在后台继续漏电的物理神经元。Refine只能在point边界切换，不能因trace显示内部hit便在cell中途控制。[P]

若采用连续allocation α，必须固定局部时钟dℓ_i=α_i dt及联合系数Σ^α。串行选择的α为one-hot；并行分配是另一个profile。常见形式a_i b_i、√a_i σ_i只是可选模型，不能由“local clock”名称推得。真实公共时间deadline继续走，不能随某child暂停而重置。

### 2.2 完整信息条件

控制可用过滤为F^vis。公开状态必须使未来受控**filtered segment law**、可行动作、driver输入、终止、费用及reset只依赖(t,s,a)。需要保留信息揭示时序，而非仅端点/时长/费用联合law。[O]
若有隐藏标签/环境，π须是真实条件分布或经证明充分的统计量。一个encoder向量、同一mask或同一point数本身都不提供这个结论。

真实评估若依赖隐藏标签L，在线控制不读L。可把最终评分作为无后续控制的独立assessment option，其条件评价算子必须由完整观察/评分合同给出。只有声明了线性即时评估时，才可写成E[g(o,L)|s]。否则保留相应停止算子；不能把训练标签填进当前G(s)而声称在线可见。本文Markov定理要求这个末端条件评价已经因子化到状态；未取得时G保持未绑定。

### 2.3 path预算和强制结束

连续支出c^a≥0，边界/跳支出κ≥0，余额按
db=−c^a dt，b_after=b_before−κ
更新。encoder初值、共享prefix、controller、decoder/readout、切换、加载、失败和日志按实际位置计费；同一费用不得重复扣，未知不得填0。
每个允许正支都须有可实施安全路径，包含最后必要的Emit储备；预算不足在规定动作前拒绝或进入已定义failure。现PEN的15槽操作预留尚不等于完整物理价格/墙钟界。[P]

给定有限T；所有paid Emit最多m次，其他显式强制reset由有限计数截断。令N为全部显式边界/option-terminal J应用的预先次数上限，包括零时Emit、正或随机时长head成功结束以及forced reset；次数有界不表示各停止时刻必可预测。截断有明确failure值。内部自然Poisson reset随机次数不以N约束，但有限总强度保证有限期内几乎必然有限；其后果通过下面完整变换BSDE处理。不能仅写“non-Zeno”就忽略无限零时干预。

同一时刻deadline、failure、hit/reset和Emit可能竞争，优先级必须固定。本文简单合同规定：强制终止优先；t=T不得新启动Emit；非终止reset完成后才重新决策。另一优先级产生另一边界方程。

## 3. 一个足够明确的连续NDU profile

### 3.1 噪声与forward

固定有限维标准Brownian W及有限个独立Poisson计数N_r，强度λ_r>0，W与N独立。过滤为它们、初始公开信息及已绑定终端评估过程的完备过滤，满足所需表示。任何遗漏的正交鞅必须另列；本文不把它设成0。
在两次可预测边界/干预之间：
dS=b^a(t,S_−)dt+Σ^a(t,S_−)dW+Σ_r(R_r^a(t,S_−)−S_−)dN_r。
这里采用**未补偿**forward跳跃约定；drift b不含隐去的跳补偿。

系数在每个mode的声明域上有使受控过程存在、非爆炸并保持公开Markov性质的条件。可局部化到有界域，但退出域须有真实终值及误差。forward不依赖正在求解的Y/Z；fully-coupled模型另行处理。

对任意光滑v，共享扩散项是
(1/2)tr(Σ^aΣ^{a⊤}D²v)
=(1/2)Σ_{i,j}〈Σ_i^aΣ_j^{a⊤},D²_{x_i x_j}v〉_F，       (1)
z_v=Σ^{a⊤}Dv。
只有已证零交叉协方差时才可删i≠j项。即使局部输出noise维数相同，也不能各自重命名为独立Brownian。串行one-hot且暂停其余state时，瞬时交叉块可为0；这是那个具体Σ的结果。

### 3.2 scalar driver和自然reset

先取自然reset仅改变state、utility连续运输，即J_r(w)=w。在停止段[σ,τ]：
Y_t=ξ+∫_t^τ f(s,S_s,a_s,Y_s,Z_s,U_s)ds
      −∫_t^τ Z_s dW_s−Σ_r∫_t^τ U_{s,r}dṄ_{s,r}，       (2)
其中Ṅ=N−λt，U_r为价值跳增量，ξ∈L∞(F_τ)。f在y,z,u全局Lipschitz（或已证明解不离开的整盒上带合法扩展），f(t,0,0,0)一致有界。

额外跳比较条件为：对任意两个u，存在可预测γ_r∈[−1,Γ_r]、有限Γ_r≥−1，使
f(y,z,u')−f(y,z,u)=Σ_r λ_r γ_r(u'_r−u_r)。           (3)
C1情形可用整盒∂_{u_r}f/λ_r∈[−1,Γ_r]证明；有限ReLU需所有相邻段斜率满足。仅有Lipschitz常数不足以推出(3)。

自然reset若还规定保序、有界Lipschitz续值变换J_r(t,s,w)，不能把它悄悄塞进普通state跳。
令q_r为真实值的跳增量，定义
u_r=J_r(t,s,y+q_r)−y，
F̃(t,s,a,y,z,q)=f(t,s,a,y,z,u)+Σ_r λ_r(u_r−q_r)。    (4)
以F̃作为标准BSDE driver、q作为其跳integrand。这等价于每次实际Poisson事件另计J_r(Y_after)−Y_after的效用kick；物理κ仍由state账独立承担。
设0≤J'_r≤L_{J,r}、|J_r(0)|统一有界（折点用斜率区间）。则
∂_{q_r}F̃=(∂_{u_r}f+λ_r)J'_r−λ_r≥−λ_r。          (5)
因此该扩展也满足非负比较条件。J=identity时F̃=f。重复random reset的utility作用不丢失，也不被错算成每次独立的免费现金平移。

### 3.3 引理A：存在、比较、稳定及停止tower

假设上述完整表示和全局Lipschitz/有界原点条件成立。固定admissible forward/control，在有界停止段上(2)（或(4)）有唯一平方可积解；有界terminal与比较条件给有界Y。该结论不提供现成数值oracle。

证明存在唯一：在S²×H²×H²_λ中，固定候选(y,z,u)，用其driver积分的条件期望与完整martingale representation构造下一解。对差值用Itô的e^{βt}|ΔY|²及Young不等式吸收Z/U项，β足够大或先分短区间使映射收缩，再反向拼接。终端平方可积及f(0)有界给有限范数；相同估计给唯一性。此处没有漏掉总噪声或用仅B/dt替代协方差。

两解之差driver可逐坐标线性化为
a ΔY+b·ΔZ+Σλ_rγ_rΔU_r+d，|a|,|b|有界，γ_r≥−1。
取Γ_σ=1，
dΓ=Γ_−[a dt+b·dW+Σγ_r dṄ_r]。
每次跳乘1+γ_r≥0，故Γ≥0；有界系数及有限λ使随机指数二次矩在有限T内有界，停止局部鞅可去局部化为真鞅。Itô乘积中Brownian和Poisson协变差分别抵消b/γ项，得到
ΔY_σ=E[Γ_τ Δξ+∫_σ^τ Γ_s d_s ds|F_σ]。           (6)
于是Δξ,d≥0给比较。γ=−1可能令Γ归0，所以只保证非严格比较。
若线性化y系数上界为L且τ−σ≤d0，则E[Γ_τ|Fσ]≤e^{Ld0}，
||ΔY_σ||∞≤e^{Ld0}||Δξ||∞
（相同driver），driver缺陷还加e^{Ld0}d0||d||∞。用常数上下ODE barrier得到有界Y。固定同一driver/过滤/forward，分段限制解再唯一拼接即停止tower。□

对非identity自然J，(4)的y方向上界可取
L_eff=L_y^+ +Σ_r λ_r(1+Γ_r)(L_{J,r}−1)_+。       (7)
这是共同常数误差的上界；存在定理所需完整Lipschitz常数仍须单独提供。NF y-only是z/u不出现的子类，不需要假装其内部噪声是Brownian。

## 4. 付费Emit与显式reset算子

在无额外失败分支的确定瞬时计算时钟profile下，合法Emit i把state变为Ψ_i(s)：执行真实head，保存输出、扣κ_i、关闭i且保留其他children。效用边界为
(M_i v)(t,s)=J_i^E(t,s,v(t,Ψ_i(s)))。              (8)
J_i^E保序、|J_i^E(0)|有界、Lipschitz≤L_E。κ是正资源，不要求J自动等于v−κ。mandatory输出完成后转真实G。

“瞬时”仅指声明的模型时钟。PEN head有480FMA+24division等真实操作；物理用时不由(8)变成0。存在错误/失败可能时，即使模型耗时为0，也须采用下述互斥终端合同。
设σ_i≤T为head完成或先遇强制结束的绝对停止时刻；E_i为“按优先级成功完成且无强制终止”，F_i/D_i/O_i分别为failure/deadline/其他强制终态，四事件在F_{σ_i}中两两互斥并完备。同刻deadline先于成功；t=T不能新启Emit。
Ξ_i^v = 1_{E_i} J_i^E(σ_i,S_{σ_i},v(σ_i,Ψ_i(S_{σ_i})))
      +1_{F_i}G_F(σ_i,S_{σ_i})+1_{D_i}G_D(σ_i,S_{σ_i})
      +1_{O_i}G_O(σ_i,S_{σ_i})，
(M_i v)(t,s)=B_{t,σ_i}^{head}[Ξ_i^v]。           (9)
仅成功分支应用J_i^E；failure/deadline直接取原G，不再套成功J，也不按成功条件化。全部已花费用和partial state仍保存。内部非终止reset在B_head内处理，不冒充成功结束。J(0)/G有界保证Ξ有界。
head期间观察、冻结/并行动态、支出及边界优先级均属于该固定B；也可增加head-running mode。不能用(8)近似(9)却不给误差。
固定同一分支law时，终端continuation误差在成功分支先乘L_E，再经B_head的正误差运输；失败分支只运输G误差。总Lipschitz不能仅写head时长因子而漏L_E。事件分类或停止规则本身有误差时须另给整盒界β_head，不能置0。

内生first-passage强制reset边界Γ_H用
v(t,s)=J_H(t,s,v(t,R_H(s)))。                     (10)
J_H保序有界Lipschitz；state保留t、余额、累计risk和根承诺，仅清允许重置的cell/cache。每次这类边界降低n。reset耗时则使用停止算子而非(10)。机器remainder、连续ODE hit与物理时刻是不同profile。

## 5. QVI与完整verification定理

令D为“未强制终止、至少一个合法选择”的mode内域。共同terminal为G(t,s)，包括全部paid、failure、deadline、不可继续的每种终态；函数有界。政策不能通过删除failure支提高条件成功值。

定义自然reset的u^v_r=J_r(t,s,v(t,R_r^a(s)))−v(t,s)，
H^a[v]=∂_t v+b^a·Dv+(1/2)tr(Σ^aΣ^{a⊤}D²v)
       +Σ_r λ_r u^v_r+f(t,s,a,v,Σ^{a⊤}Dv,u^v)。    (11)
J_r=identity时即标准非局部generator加f。跳补偿约定已在§3固定。

对继续Refine分配及合法paid Emit，QVI为
max{ sup_{a∈A_safe(t,s,c)} H^a[v],
     max_{i∈E_safe(t,s,c)}(M_i v−v) }=0，s∈D。     (12)
空Emit菜单不给0候选；继续菜单也空则进入指定forced terminal。
强制reset用(10)；deadline/failure/全输出完成用v=G。
本文禁止在T新Emit，所以terminal不是擅自加入max(G,MG)；业务若允许terminal干预，须改为有限paid closure并重新计费。

**定理B（可检验的classical verification）。**
假定§2–4合同、完整状态/过滤与可实施拼接成立。设v在每个连续mode为有界C^{1,2}，在规定边界有正确极限；z_v等可积，使Itô/停止期望合法。若对每个合法a有H^a[v]≤0，对每个合法Emit有v≥M_i v，强制reset有相应上界，且所有终态v≥G，则v上界任一该合同策略的真实NDU。
若存在一个实际admissible反馈/停止选择，使其每个继续区间H=0、每次选择的Emit/强制reset边界相等、所达terminal v=G，且未违背预算/期限/观察约束，则其真实值等于v，因而相对**这个固定控制合同**最优。

证明：固定合法policy，先在下一干预或forced boundary前停止。Itô(v(t,S_t))与(4)的跳关系给
dv=−F̃(v,z_v,q_v)dt−k_tdt+z_vdW+Σq_vdṄ，k=−H≥0。
因此v是比真实driver多了非负k的backward解；成功option-terminal按v≥J(v_after)比较，failure/deadline按v≥G比较，不混用。引理A给本段上界。按显式J/强制终态的预先有限rank反向归纳，完整保序J和停止tower把上界接回根；head的实际停止时刻可随机，自然Poisson事件已在本段方程处理。所有项可积，没有遗漏的可选停止余项。
若指定policy逐处相等，k=0且全部boundary equality；每段唯一性使v等于该policy值。上界全部policy与达到者相接即最优。□

该定理没有证明存在这样的光滑v或达到者。一般值不光滑时只能讨论相应viscosity QVI；比较/边界正则性/可测选择和state-constraint条件需另证。有限动作、有限词的原PEN目录有最大值，不意味着连续可适应控制也自动取得sup。
若要从紧性推出存在，必须实际补齐紧控制/weak-law紧性、目标上半连续、闭合可行集及可测选择；否则保留sup与ε策略，不报告argmax。fully-coupled forward不由此解决。

## 6. 真实状态与count商状态

只有同一encoder fiber内的动作/forced边界、filtered segment law、完整B在整continuation盒的值、支付/预算、terminal/assessment全都相同，才可将完整state替换为z。[O]
对z-dependent driver还须保留指定noise坐标关系：投影diffusion矩阵及z换基，单独相同ΣΣ⊤不保证任意f(z)相同。例如f(z)=z_1不对旋转换基不变。

当前固定输入下每个point前缀确定，PEN count-table合成profile可把(k0,k1,paid,remaining_points)作为商状态。但跨不同输入，或G依赖真实logits/交互/物理时间时，同count不足。已有count DP参数表未训练或验证这种任务critic。标签不能通过“state扩维”绕过可见性。
有交互G或shared budget、共同driver不可分时，各输出独立贪心即使局部critic精确也可能错；原portfolio反例保留。本稿新增(1)要求处理共同noise的交叉二阶项。

## 7. 可执行离散backup及单调性

固定一次继续动作，h>0。扩散atoms p_j>0、Σp=1；m_j满足E_p[m]=0，
C=Σ_j p_j m_jm_j⊤>0，z=C^{-1}Σp_jm_j y_j，ȳ=Σp_jy_j。
实际实现解线性系统；无噪声时维数0并省去回归，不伪造可逆矩阵。
y_j是下一时间扩散后state的continuation，w_r是reset后下一时间state的continuation，均由非负权重插值获得。
取u_r=J_r(w_r)−ȳ，定义
T_h(y,w)=ȳ+hΣ_j p_j f(t,s,a,y_j,z,u)+hΣ_r λ_r u_r。 (13)
它是显式profile，不声称等于真实停止B。无自然跳时退化为[F]未投影单步。
原finite核尚未实现任意u-hook；(13)需要明示的薄扩展或等价已审profile，不能声称旧二十例已覆盖它。
Brownian回归正交残差与Euler项z_F仍按[F]保存；z不是自动精确表示整个非线性增量。

记f̄_z=Σp_i f_{i,z}，f̄_{u_r}=Σp_i f_{i,u_r}。直接求导：
∂_{y_j}T_h=p_j[1+h f_{j,y}+h f̄_z⊤C^{-1}m_j
                       −hΣ_r(λ_r+f̄_{u_r})]，
∂_{w_r}T_h=h(λ_r+f̄_{u_r})J'_r。                (14)
同一grid变量若同时出现于多个y/w位置，其非负partial相加，仍保序。

**定理C（有限、可查的充分门）。** 整个continuation盒满足
f_y≥−L_y^-，||f_z||≤L_z，f_{u_r}/λ_r∈[−1,Γ_r]，
0≤J'_r≤L_{J,r}，λ_r≥0，h≥0，以及
h[L_y^-+L_z max_j||C^{-1}m_j||
           +Σ_r λ_r(1+Γ_r)]≤1，                 (15)
则(13)逐坐标非减。λ=0的mark移除，不用0除法；本继续backup取h>0，零时边界单列为M，不从退化C反推z。有限ReLU逐分段/相邻斜率验证，不只采样critic点。

证明：(15)使(14)各项非负；对任意有序两向量沿连接线积分。分段线性折点以连续性拼接。正插值、动作max、保序Emit/forced map不破坏此性质。□
固定clip也保序，但只有已证有效盒内不触clip时才保持目标(11)；否则可能对应另一obstacle/projection问题。

设f_y≤L_y^+。把(14)相加，E_p[m]=0消去z项，得row sum
1+hΣp_i f_{i,y}+hΣ_r(λ_r+f̄_{u_r})(J'_r−1)
≤1+hL_eff。                                    (16)
因此同一盒内T_h的sup-Lipschitz常数≤1+hL_eff。若m未中心化则另有h f̄_z⊤C^{-1}E_p[m]，不能沿用(16)。
这里先证明保序再用共同常数方向消去z项；没有把每步z敏感度粗加成1+O(√h)后误称时间稳定。

若C=hI、m_j=√h ζ_j，(15)为
h[L_y^-+Σλ(1+Γ)]+√h L_z max||ζ_j||≤1。
跳强度项是实质CFL项。整数有理profile可精确检查；含库函数的生产界必须向外包围。

**新跳反例。** 无扩散，λ=1，J=identity，f(u)=−2u，h=1/4：
T(v,w)=v+(1/4)[(w−v)−2(w−v)]=(5/4)v−(1/4)w。
(0,0)≤(0,1)却T由0降到−1/4。全局Lipschitz与有限数值仍不保证可逐child最大化。

## 8. 一致性与真正的h→0要求

在没有命中边界的光滑局部域，令φ∈C^{1,2}，m=√h ζ，Eζ=0、Eζζ⊤=I、ζ有统一有界支持。state节点取s+b h+Σm，正插值误差e_I(h)=o(h)，reset节点正确。
Taylor与中心化给
ȳ=φ+h(φ_t+b·Dφ+(1/2)trΣΣ⊤D²φ)+o(h)，
z_h=Σ⊤Dφ+o(1)，u_h,r=J_r(φ(t,R_r s))−φ(t,s)+o(1)。
于是(T_hφ−φ)/h→H^a[φ]。z项的Taylor余项乘m并除h后为o(1)；插值贡献≤const·e_I/√h→0。f的连续/Lipschitz性完成driver极限。

局部一致性不覆盖forced first passage、state约束、deadline或paid duration。它们需要正确的stopped boundary interpolation/hitting-law近似及误差。擦边命中或错误优先级可产生O(1)终值差；不能从内部步长小推出边界误差小。
正插值的一组易查充分尺度为有界二阶导数下Δs²=o(h)；恰好落格的Markovchain可用真实矩一致性而不强套该充分尺度。

非局部Emit只检验光滑φ的M_hφ→Mφ仍不够。viscosity收敛需要对任意一致有界序列w_h的上下半松弛极限满足非局部一致性，并有极限QVI的正确比较原理。[ABL] Theorem4明确区别这点与只向M代入局部测试函数；不能将其加性特殊例的假设授予本稿任意非线性f和资源边界。
若逐项具备这些条件、稳定性、离散解存在、全部边界一致性与比较原理，可用上/下半松弛极限：单调式在测试函数接触处产生viscosity sub/supersolution，非局部项保持真实序列；极限比较把两者夹成同一值。这是条件性收敛，没有统一数值rate。[BS,ABL]

**当前代码没有的缩放条件。**
PEN每point固定工作p不是h c+o(h)，F32误差也没有已知o(h)全域界。把同一point硬称时长h却不改费用时，固定预算最多K次，只能推进总局部时间Kh→0；完成固定时间则约需1/h次，费用发散。它不收敛到有限费用率的同一个QVI。
要构造连续近似族，须同时绑定forward、真实停止规则、动作hold时间、费用c_h、roundoff e_h和decoder边界族。每步误差e_h固定时最坏累积约T e_h/h，不能因单步ULP小而设0。原固定.2f32且只允许point边界决策的PEN应先作为精确semi-Markov目录使用，不必冒充连续控制极限。

## 9. 可验证误差范围与近似策略界

不预设未知smoothness rate。真实停止backup B_a与数值backup Bhat_a必须是同一动作、同一可行菜单与合法state lift；对整continuation盒提供局部差，不要求最优v等于每个次优动作的值。连续v相对离散Bellman还须另给动作hold/干预时机的defect，不能由内部PDE截断项替代。
把每个有限DAG动作分解为：时间推进B、显式J边界、强制terminal。正时长paid head包含“时间推进后成功J或forced G”的分支，不因耗时非零就删除其J节点；这是误差分析分解，不新增在线决策或免费运算。
记η_e为同一动作算术/停止backup误差，δ_e为显式J近似误差，ε_terminal为真实G误差。β_e是另外已证的整盒边界/事件分类/运输缺陷，在所在节点输出值单位计量；若已含于η/δ就不重复计，不知则不能填0。令数值时间算子sup稳定因子κ_e≥0，显式J因子L_e≥0。反向定义的误差上界为
E(node) = max{
  η_e+β_e+κ_e max_child E                    (时间节点),
  δ_e+β_e+L_e max_child E                    (显式J节点),
  ε_terminal+β_terminal                     (强制terminal) }。 (17)
外层max按同一节点的合法完整动作及其组成取值；单个式子的右端是需要计算的上界，不是预先假设真实误差递推成立。固定Euler步可用η_e=h ε_e、κ_e≤1+hL_eff。β_e在每类节点显列。
对未展开的head，等价的安全一段界是
E_head ≤ η_B+β_head+κ_B max{
  δ_E+L_E max_success E_child,
  max_{F/D/O} ε_G }，                         (17a)
其中η_B只含head时间算子缺陷，β_head含其余分支/边界缺陷，δ_E在head terminal单位计。固定时长d可取κ_B≤exp(L_eff d)；未知/随机head只用实际可证κ_B，不能免费省掉该因子或L_E。其余terminal β若未并入β_head仍须相加。各max只取可达的正质量分支；无成功分支时没有δ_E/L_E项。
N统一计所有有预先有限次数上限的显式J应用，包括正/随机时长head成功结束；内部自然Poisson J不计入N，其效应已在F̃/Leff中。每次Emit/rank必须推进，不能引入未解代数环。

**定理D（有限DAG误差）。** 在共同合法目录和上述整盒缺陷/稳定条件下，反向计算(17)支配各节点真实误差。若每条分析路径上的时间因子满足κ_e≤exp(L_eff d_e)、Σd_e≤T，Ση_e≤Tε；显式J数≤N、L_e≤L_J、Σδ_e≤Nδ；所有β沿路径总和≤β，terminal误差≤ε_T，且L_eff≥0，则
E_root≤exp(L_eff T) max(1,L_J)^N
             [ε_T+Tε+Nδ+β]。                    (18)
证明：(同一动作)插入真实子值，三角不等式与sup稳定性分别给(17)三类右端；有限max的差不超过各动作差的max。按DAG反向归纳得到根界。展开任一分析路径，时间/边界系数乘积≤exp(L_effΣd_e)max(1,L_J)^N，局部非负缺陷总和被括号包围；取最大路径即得。success-only J的倍率只在对应分支出现，forced G不乘该成功J。□

随机head不得只用各自最坏duration相乘后仍把它们的和当实际T。若只有标量κ_B与η_B，则保留(17a)及沿路径实际κ乘积的界；不能直接套(18)的exp(L_eff T)或Tε。
随机段的另一充分条件必须是**联合**正误差运输：对于同一对算子及终端ξ/ξhat，要求
|Bξ−Bhatξhat|≤sup_Γ E[Γ_{σ_i}|ξ−ξhat|+∫_t^{σ_i}Γ_s ε ds|F_t]。 (18a)
同一Γ同时运输child误差与本段driver误差；不能拆成两个独立sup再声称Tε。该条件由同一BSDE的线性化、逐时driver扰动≤ε及其原伴随表示推出；任意数值backup不自动满足。
证明时间部分：令Γtilde_s=Γ_s exp(−L_eff(s−t))，则a≤L_eff使其非负supermartingale。对Γtilde_s(T−s)分部积分并取条件期望：
E[Γtilde_{σ_i}(T−σ_i)+∫_t^{σ_i}Γtilde_s ds|F_t]≤T−t；
且E[Γtilde_{σ_i}|F_t]≤1。因此在(18a)中代入child包络exp(L_eff(T−σ_i))[C+(T−σ_i)ε]，同一Γ下两项之和≤exp(L_eff(T−t))[C+(T−t)ε]；对Γ取sup仍成立。按停止tower归纳，显式J的倍率与缺陷由总数N控制，得到(18)。未取得联合(18a)者只用一般(17a)；分别成立的局部误差sup与child稳定性sup不足。

实际优先用(17)/(17a)而非较松(18)。exp须认证数值或保留符号，不能用F64近似冒精确界。

该误差假设不由训练loss或若干sample残差自动成立。离散动作backup误差η须真实加入(17)；若连续控制能在point内部改动作而目录禁止，遗漏的菜单/控制时机差另记Δ_menu，不吞进已测算术误差。

给定可执行actorπ，若完整菜单argmax缺口α_node、critic Bellman残差ρ_node及boundary误差均有有效界，沿[A]分别计算最优值误差E_*与该policy误差E_π，再加actor缺口的同样传播：
V*_{同一已核目录}−U^π≤E_*+E_π+E_actor。
比较连续全部策略还须加非负Δ_menu。宣称相对旧policy改进必须两边误差都扣除，并要求下界严格正。一次模型内greedy改善不等于真实改善。
这是数值/模型条件，不是全局NN训练收敛结论。

## 10. 原根same-μ四门进入联合问题

保留原n个固定根输入、原ε。baseline差d_i^j中，j为η5 moment、negative-quality、pixel、cost：
g_jk=Σ_i[(1−ε)/n+ε1_{i=k}]d_i^j≤0，k=1..n。    (19)
new和baseline在每行用同一μ。一般递归目标U与这里作为资源之一的η5 moment不同，除非另证entropic特例。

以真实根抽样ρ运输[B]标记
Z_jk=1_{I∈C}(w_I^k/ρ_I)(Z_j−baseline_I^j)。
每个公开history分配条件承诺c_e，保留真实kernel：
Σ_e p_e(c_e^instant+T_e c_child,e)≤c_parent，T_e≥0；
path余额b则每条正支独立检查。未公开hidden atom不能各选不同child承诺。
continuation目标用同一B；比较性与塔性质使已核分配可拼接。[B,O]
若资源/系数有误差ζ，只能按其向内margin收紧菜单并逐正支保留Emit储备。near-budget边界可能丢失最优动作，所以效用误差小不证明可行，也不证明收紧目录等于全目录。

不能在(12)每时刻独立加入inf_{μ∈Wε}。Wε是根权重集合，不具条件矩形性；原511/1024与511/1026反例不变。合法连续扩展须保留根标记的条件分布/承诺，或另外构造保持跨分支耦合的状态。若使用连续随机目标法，预算鞅的扩散/跳控制、terminal可行域、state-constraint比较和可实现性都需新证明；仅把c加为一个实数坐标再写普通HJB不够。

## 11. 外部utility锚定：critic增长不能代替质量增长

### 11.1 两个精确不可识别例

固定任意生成器与策略，driver f=0、terminal为外部G。若把自由参数b加入terminal G_b=G+b并直接最大化它，Y_b=Y+b。输出/law/真实质量不变，b→∞却让目标无界。
若terminal固定0而driver可自由选常数b，则Y_0=bT，同样无需改善生成。
固定clip虽能使数值有界，却只把套利变为饱和值，不使其变成质量收益。允许自由缩放也会改变utility与未同比缩放的物理cost之间的取舍；固定几条排序观测不能自动识别尺度。

另一个与critic直接相关的例子：f=0、终端G=0、确定一段延续。critic在全部非终端和自举目标上共同加c，内部TD差仍为0；若终端锚点也随critic移动，报告值增加c没有任何外部收益。固定真实G后terminal误差恰为|c|，必须进入(17)，因此不能通过该检查。
这解释为何只追踪critic自报均值或同一个可移动网络产生的target loss不足。

### 11.2 固定目标合同

定义外部目标J0=(G0,f0,J_reset,单位,费用换算,权重/交互,过滤,评分边界,根μ)。一次训练/部署epoch中J0固定：
- generator θ决定forward和输出，critic ω近似J0下的条件value/必要Z/U，actor ψ决定合法控制；
- ω不改terminal/driver，loss必须锚到真实终端、同driver和完整边界；teacher/bootstrapped critic不能自己签发终端；
- 若拟合preference/utility参数，先用独立偏好或外部任务校准固定artifact，再冻结，随后才比较policy；
- 偏好数据的可辨识性、覆盖范围和规范化必须明列。两个数值锚点只能消除相应平移/尺度自由度，不能识别任意神经函数在未观察域的形状；
- 改动utility参数形成新任务epoch。两份policy仍须回到同一J0评估才有跨epoch质量比较；各用自己的目标得分无比较意义。

足够的统计识别合同可以是：声明的函数类内，所有合法state/action/continuation的外部观测law确定唯一(J0或固定规范下的等价类)；独立校准给整域误差外包。只给有限样本拟合残差，没有覆盖/结构条件，就只得样本描述，不能假称这个合同已满足。
如果外部用户偏好只识别某类变换等价，成本单位及risk参数也须按同一固定规范处理；否则“偏好相同”的尺度仍可改变资源分配。

### 11.3 改进推出外部NDU改进的充分界

在同一forward/policy/状态及同一可行菜单上，若校准profile与J0之间整域terminal误差≤ε_G、完整变换driver F̃误差≤ε_f、总数≤N的显式J应用（含正/随机时长paid-head成功结束）每次误差≤ε_J，比较与第9节时间加权/稳定条件成立，则引理A和(18)给
|U^{policy}_{calibrated}−U^{policy}_{J0}|
≤exp(L_eff T)max(1,L_J)^N[ε_G+T ε_f+N ε_J]。       (20)
自然Poisson reset误差不按确定N次计数：同λ/R且原f误差≤ε_raw、各自然J误差≤ε_r时，可把ε_raw+Σ_r λ_r(1+Γ_r)ε_r计入完整F̃误差。λ/R、forward或generator改变另记stopped-operator/lift误差；未知漂移不置0。

设完整数值评价报告新旧policy差D̂，外部根误差分别E_new/E_old；则
U_{J0}^{new}−U_{J0}^{old}≥D̂−E_new−E_old。         (21)
严格正且所有真实资源门已证，才接受“外部NDU改进”。非正只是不获保证，不伪装退步必然。
若根另用一个monotone L_root-Lipschitz聚合，按其实际定义把context误差传至root；不能默认为逐context CE平均。原same-μ四门仍逐门独立。
这个条件可计算，但真实PEN任务的J0、校准整域界及物理误差目前未取得；本文不填成0。

## 12. 训练/推理接点与最小下一实验

具体字段、接受/失败门及固定实验proposal见TRAIN_INFER_CONTRACT.json和NEXT_PEN_EXPERIMENT_ZH.md。
固定generator后，critic拟合只提出候选；接受仍完整重算可行菜单backup、ρ/α、条件分配与path门。在线actor只读合法state和已付费输出，不读label或离线oracle的未来head。参数变化后旧law/费用/critic误差不自动保留；按已有two-scale合同重新lift/计漂移，拒绝时保留旧策略。
真实utility、全物理价、完整表示或h-family未绑定，分别返回缺项；不以合成count最优填补。
新实验优先用真实paid-prefix区分count状态与task critic，固定数据/预算/分割，不选择有利结果；不是一般Brownian/跳QVI的实证认证。

## 13. 主要来源与适用范围

[NF] hepta-papers固定内部ECTA稿blob93e6a870384a0bad9b57ea091810ed4142ea1675，NDU_def及fully-coupled附录；不是已取得的SSRN初版或期刊发表结论。
[UPA] 内部修订blobd8ee80c6ddb25d64d4d7edeb3ed6f13d159665b8，Joint Control定义及declared approximation contract。
[S] NDU_FBSDE_SPEC blobd7ecc62df03eb1cf9456787b5cc7d916c414b258。
[Q32] recursive.rs blobe471d92e69c160f9f5c82727e1ce6b7a1be0ed2d。
[O] stopped proof cadfdbdbff148ae84c26b043cfb9eb3f1efcfb54；[F] finite proof97445b8e5bf430b83ab6fe966c68ff7f89651e66；[B] conditional proof1ae6f0c09df6af5d8196b511666b96aefee5d2fd。
[P] joint proof42b52f33bba985b3be1a6f1c8798de263a776e1a、point proofd10d59cbdf217693f335be79ee103a490681ed30。
[A] approx proof1feb5b41d093161c56342078df817dc962b15a2b；two-scale proofe5f20a0fb99006a8e8e2efed5bc2493d12e44390。
[BS] Barles–Souganidis, Asymptotic Analysis4(1991),271–283, DOI10.3233/ASY-1991-4305。此次只核官方书目信息与摘要；未取得付费全文，不以摘要证明新定理。
[ABL] Azimzadeh–Bayraktar–Labahn, SIAM J. Control Optim.56(6)(2018),3994–4016, DOI10.1137/18M1171965，作者公开全文§3/Theorem4及§4假设；用于非局部一致性边界，不自动覆盖本稿任意资源/非线性driver。https://cs.uwaterloo.ca/~glabahn/Papers/HJB-Inequalities.pdf
[SE] Seydel, arXiv:1101.0172，作者公开全文§2/§4，jump-diffusion impulse QVI；其additive payoff和边界条件不能代替本文recursive验证条件。https://arxiv.org/pdf/1101.0172
[KH] Kharroubi, Comparison Theorem for Brownian Multidimensional BSDEs via Jump Processes (2011)，作者公开稿§3给jump比较额外条件；本文以有限标记线性化自行证明scalar版本。https://www.ceremade.dauphine.fr/~idris/Publications/K10-CRM.pdf
