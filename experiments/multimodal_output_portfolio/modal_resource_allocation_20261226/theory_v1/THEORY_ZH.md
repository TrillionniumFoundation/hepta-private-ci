# 四模态物理资源 allocation 与递归 NDU 的有限实现桥

状态：新纯证明/源码合同，不运行求解器、模型、银行、资格或外部数学服务，不修改既有profile。已重新读取缓存的finite-policy/LP18、可见promise递推和实际natural400 quality源码；复用其结论而不重做19/243或LP资格。

## 1. 控制的对象必须是实际工作

π是对合法完整动作的离散路由分布。α=(α_text,α_image,α_audio,α_video)是每模态的工作量/服务率；它们不等同。抽到一个α之后，执行所有选中的模态工作，并产生四个完整payload；不能只随机输出一个模态，再把其余缺失称为allocation。平均随机α一般也不等价于真正执行这个平均工作量。

可见状态取s=(输入/遮罩、完整Hepta carry、四个工作区、已生成字节、可见事件历史、剩余work预算w、固定clock)。如果目标或环境有隐藏变量，还须用同一已知联合law的可见posterior/完整历史；四个独立marginal不足以计算joint consistency或风险。真实quality、目标bytes及未来评分不作为执行状态输入。当前内部innovation不提供新的target信息。

控制库为每模态注册一串有界、可中断前缀的完整微块。每块有固定source/ABI、可见输入、允许修改的missing区域、实际算子、价格、持久化规则和状态更新。执行n_m块即真正完成前n_m块；不能把一次全修复乘一个系数就按该系数折算算力。原q.rollout/first-passage/reset等若被调用，完整carry和调用费保持；若未调用，不声称Hepta物理产生了收益。

整体静态S15旁路单独保留。收费router选择零块仍是收费router的停止，不是免费S15。work预算逐路径满足已发生费+新块/物理步费+足额Emit资源≤硬上限；只有期望费用可行不能保证实际终止。π只在这些逐项合法动作上分配概率。

## 2. 有界连续α与实际离散work

连续模型是一个明确的fluid relaxation：在固定决策区间内，α_m∈[0,ᾱ_m]，受固定非负系数的线性资源上界限制；累计服务量更新工作区和受控Hepta状态。必须另给真实响应T(s,α,e)、真实事件law、固定ψ以及实际block对该响应的近似合同。没有这个合同，连续α只是提案坐标，不是已实现的分数算子调用。

设物理量子δ_m>0，最多K_m个块。固定active集合内要求α_m=0或α_m≥δ_m，避免把启动费在0附近伪装成光滑成本。编译
n_m=floor(α_m/δ_m)，a_m=n_mδ_m。
活动集合不变，0≤α_m−a_m<δ_m。若原fluid费用是相同启动费加非负线性work费，向下编译不增加物理预算。每个mode单独检查固定启动费；不同active集合的并集一般不凸。此处向下编译只保持非负系数的资源上界，不保证最低服务量、等式配额或其它非单调约束；有这些约束须另给合法投影。网格定理比较的是已声明的各active-mode域，不能悄悄覆盖被排除的0<α_m<δ_m。

最多四模态、总块数K的完整integer-grid至多binom(K+4,4)个向量，但不是自动承诺全部求值。有限候选上限和实际树大小必须预注册；若只用一个稀疏候选子集，不声称它是连续域的δ-net。每个新proposal/失败/反事实生成都计成本。

初片只注册现有video完整repair为一个真实块，其他三模态未注册即拒绝。它给{不修,完整修}，不是已经实现连续Merton模型。后续只有新增真实模块和微块误差合同后才扩维、缩量子。π可以在已注册动作间随机化；deterministic round-robin/time-sharing也必须真实执行和收费，不能用期望工作量替代实际结果。

## 3. 真正的joint reward，以及不能省略的评分身份

现行natural400源码的精确质量为
G0(q)=Σ_m q_m/8 + (1/2)min_m q_m，q_m∈[0,1]。
这已经有min瓶颈的跨模态耦合，但没有语义一致性评分。不能把四个独立高分或这个min本身改称跨模态语义一致。

新profile若要加入一致性，必须冻结实际可计算评分C∈[0,1]及同一joint target law。例如事先确认四种模态表述同一个r维属性，注册固定提取器χ_m(payload,target_schema)∈[-1,1]^r及非负pair权重ω_mn，则可用
C=1−[Σ_{m<n}ω_mn ||χ_m−χ_n||²]/[4r Σ_{m<n}ω_mn]。
源包给出这一纯有理组合器；它不提供或假装已有语义提取器。提取器source、属性含义、target schema、pair权重都必须在看到新评分前绑定。没有这些条件，当前银行不能从四份任意数据自动获得语义共同性。若只是对q的差异评分，应明确称质量均衡而非语义一致。

新总分可固定Gλ=(1−λ)G0+λC，0≤λ≤1。λ和C不能随候选自调。λ=0逐字保留旧质量；λ>0是新评分合同，所有强对照及baseline都须在同一新评分下重新合法评价。旧B的数值不能直接搬为新指标的baseline；可以另保留旧G0/B硬门，但要分列两个目标。C只在真实四payload全部生成且target授权后计算，不能把C或target提取结果回传当前生成。

**硬生成误差引理。** 对相同joint target，若每模态质量误差≤e_m，则
|G0−G0'|≤Σe_m/8 + (1/2)max_m e_m。
由min是sup范数1-Lipschitz及三角不等式即得。若另有|C−C'|≤e_C，则
|Gλ−Gλ'|≤(1−λ)[Σe_m/8+(1/2)max e_m]+λe_C。
上式不要求最小模态保持不变。

实际numeric质量是1−SSE/(n S²)，图像/视频S=255，音频S=65535（target可到−32768，输出到−32767，两者仍落共同跨度65535）。整数code差给
|q−q'|≤min(1, 2Σ_j|c_j−c'_j|/(n S))。
单个合法整数加一的精确最坏jump为(2S−1)/(nS²)。文本是原UTF8 bytes的Levenshtein，若仅K个合法missing ASCII字节被替换、输出长度不变，则两个输出互相编辑距≤K，所以|q_text−q'_text|≤K/max(1,|output|,|target|)。不能把Unicode字符数当bytes长度。

若χ的逐坐标误差分别≤d_m，则平方差恒等式给
|C−C'|≤min(1, Σω_mn(d_m+d_n)/Σω_mn)。
这是评分器误差的条件式，不是未知神经提取器的既成保证。

连续latent误差不自动给硬code的O(δ)误差：argmax和round有跳。足够margin条件是每文本胜者logit间隔>2ε、每numeric量化阈值距离>ε，且真实浮点实现误差也在ε内；此时payload完全相同。否则须数实际改变的code/bytes、给粗界，或直接重新硬生成验收。普通F64余量不冒充完整IEEE/BLAS outward证明。

## 4. 何时有concavity/KKT，何时没有Merton闭式

先固定同一个噪声空间ω、同一真实joint law，以及可微净回报R(α,ω)。在可交换微分和二阶可积支配条件下，Cη(α)=−log E[e^{−ηR(α)}]/η满足
∇Cη=E_tilt[∇R]，
∇²Cη=E_tilt[∇²R]−η Cov_tilt(∇R)。
证明直接对归一化倾斜权重求导；必须包括权重本身的导数。若逐ω的R凹，则Cη凹；若在整个凸域每一点、任意非零可行切向上期望曲率严格负或该方向的梯度倾斜方差严格正，则严格凹。线性同时组合R=α·R_vec−c(α)才简化为−ηCov_tilt(R_vec)−∇²c。随机选一个完整动作则moment=Σπ_a M_a，不是这个同时组合的Hessian。

真实compute allocation改变生成器输出、状态甚至事件law，通常没有R=α·R_vec。若law随α变化，必须在共同可微重参数化中计全部状态链，或另计真实likelihood score；不能冻结事件概率求导，也不能对改变diffusion的参数套用仅漂移变换的Girsanov公式。当前hard codec、min与startup费用一般不可二阶微分。若每个q_m(α,ω)真的凹，则min_m q_m也凹（hypograph交集），但真实head响应没有由此获得凹性；新增C通常也不凹。

### 4.1 受控扩散的条件Hamiltonian

另立光滑、固定clock的连续模型，不能直接替代旧16tick FIFO。令可见充分状态为X，资源余额w，状态动力学b^α、Σ^α，dw=−c_work(α)dt，固定效用
f=r^α−c_money(α)−ρ(X)V−κ(X)V³−A(X)Ψ(Z)。
其候选Hamiltonian是
H(α)=b^α·V_x+(1/2)tr(Σ^αΣ^{αT}V_xx)−c_work(α)V_w+r^α−c_money(α)−ρV−κV³−AΨ(Σ^{αT}V_x)。
ψ=(ρ,κ,A,Ψ)是外生冻结映射；模型可以使真实state改变，但不能通过重新训练ψ降低尺上的惩罚后称为同目标改进。reset、first-passage、隐藏belief和promise-budget的额外状态/边界项只有已另证合法时才能接入。点态最大值不自行证明HJB有解、可实施或CE可行。

精确Merton型特例需要额外假设。设
dS=(α·μ−αᵀKα/2)dt+αᵀσdW，
dX=b dt+Σ_x dW，
采用共同固定quadratic risk −A|Z|²，V=V(t,S,X,w)为有界光滑候选。S可以是模型中的收益累计状态，但不能把未见真实target质量当作可见S；终端质量须保持有界。所有α相关二次项为
H_α=l·α−(1/2)αᵀDα−V_w c_work(α)−c_money(α)，
l=V_s μ+σΣ_xᵀ(V_xs−2A V_s V_x)，
D=(2A V_s²−V_ss)σσᵀ+V_s K。
σ为4×d，Σ_x为n×d，所以l∈R⁴、D∈R^{4×4}。该式由V_ss、V_sx的Itô项和|Σ_xᵀV_x+V_sσᵀα|²展开得到。若还有α相关b、Σ_x、r，它们的项必须另保留。

本稿采用的充分profile是V_s>0、D严格正定、资源可行集凸紧且有效费用V_w c_work+c_money凸（例如V_w≥0且两费用凸）；在此profile中这是严格凹最大化。无额外费用时无约束解D^{-1}l；有线性费用时须先从l减其梯度；有约束时是D度量投影QP而非直接矩阵逆。D不正定、边界或非线性费用时只能解相应真实问题。κ通常破坏V=S+v的平移假设，不能删掉cubic后引用该假设。当前饱和H_h的极限是−A tanh²(Z)，不是quadratic；其二阶导2(1−tanh²z)(1−3tanh²z)可负，因此没有相同Merton矩阵闭式。

一般凸集l≤α≤u、Cα≤d上的KKT写为
∇H−Cᵀλ+μ_lower−μ_upper=0，
λ,μ≥0及各自互补。
在凹H上，直接用一阶凹性不等式与可行性可证明这些条件充分；严格凹时最优唯一。非凹时仅是候选必要条件（还需适当约束资格），不能写成全局最优。数值QP/梯度失败也不是allocation可行域为空的证明。

## 5. 同一finite-tree控制合同、外部风险promise与强对照

每个历史h有有限合法完整资源动作a，真实转移p(e|h,a)，实际child carry和四payload生成。在原二元C0 profile中
Q(h,a)=H_{ψ(s_h),p}(V(h,a,−),V(h,a,+))−c(h,a)，
V(h)=−log[Σ_a π(a|h)e^{−ηQ(h,a)}]/η。
Emit项使用真实terminal conditional质量/CE并扣其Emit费；root setup/copy/init费只扣一次。若动作耗时不同，不把它们直接混入这一同clock公式：必须补到相同终点或冻结明确的半Markov时间/效用合同。实际ρ/κ非平移，不能把中间费用任意挪到root。

外部CE始终另算真实path净收益：Z=E[e^{−η(G−C_total)}]，CE=−logZ/η。C0的NDU不等于这个Z。沿已有promise结论，余下外部矩满足
Z(h)=Σ_a π_a e^{ηc(h,a)} Σ_e p_e Z(h,a,e)，
叶使用同一joint target law的E[e^{−ηgross}|visible h]。
若费用依赖隐藏目标或将来事件，必须保留正确联合费用矩/增广state，不能按可见常数提出。资源hard budget与风险promise是两个不同约束。

在完整可见历史、合法pasting、紧策略和单调连续backup下，可用状态(s,w,b)的风险约束Bellman，选择π、a及child promise b_ae，使上式用b_ae替换后≤b。已有finite-policy/LP18定理可复用；当前shared神经policy没有历史自由拼接性质，不自动获得Bellman等价。内部非线性C0的behavior mixture不能借用t0完整policy菜单的线性LP；同样，四模态physical α不是该LP的π换名。

新类显式为旧S15旁路与付费资源控制的并集。全局预先固定mode flag可选S15而不调用router；输入相关route必须只读真实可见特征并付实际route费。给定固定mode候选表，S15保留保证相对于它有baseline fallback；若对每个输入事后挑target评分较好的臂，只是训练表oracle，不是可部署router。

**可证明的全局局部改进条件。** 同一ψ、law、费用时序、合法比较盒下，对旧V定义δ_h=T_new,h(V_old children)−V_old,h。若所有实际后继支持上的δ_h≥0，则逆拓扑归纳得新V≥旧V。均值定理更给Δ_h=δ_h+Σ_j a_hj Δ_j，a_hj≥0；root改善是δ的非负path-credit和，只有正credit处的严格δ才能保证严格改善。改变root额外费用必须另减。此结论复用已完成USEFUL_CONTINUATION证明，不给已被静态支配的旧terminal表创造新收益。

因此训练必须使真实terminal生成或后继state产生足够收益来覆盖C0残差与费用，不能仅去掉floor或增加paid计算。对当前video直接修复，必须同时比较同信息直接repair和付费router；若Hepta版本的state没有改变payload，它被相同决策的更便宜direct版本支配。未来四模态版本逐块记录state→payload因果消费；没有消费链就不宣称该物理计算有价值。

## 6. 有限动作网格到全局目标的条件误差界

### 6.1 不用错误的全状态TV

两个不同的确定性400维state是不同Dirac，TV可能恒为1，不能把state距离O(δ)误写成state-law TV=O(δ)。正确合同在共同的(context,隐藏Y,有限事件labels)空间上比较两条策略；物理state分别由真实转移重建。若转移满足
d(T(s,a,e),T(s',a',e))≤L_T d(s,s')+L_a||a−a'||+ε_step，
且反馈α(s)在相同mode内L_π-Lipschitz，编译误差≤δ，则逐支
d_{n+1}≤(L_T+L_a L_π)d_n+L_aδ+ε_step。
有限深度解这个非负标量递推即可。任意hard router跨mode不满足该假设；需另外有decision margin，或只比较固定历史表策略。

概率误差必须是完整隐藏/可见联合history条件核的误差，不仅观测边缘。共同label耦合下每步TV≤ε_n，至多T步则整个joint label/target law的TV≤Σ ε_n（再截到1）；初始joint prior差另加。state、ψ、费用和硬评分误差则由同label路径上的确定性界处理。Bayes稀有分支可能放大条件误差；平均posterior TV不能替代每个NDU后继的统一界。

### 6.2 真实C0的backup误差

对原h=1 driver，共同ContinuationBox宽R，ρ≥ρ0≥0，κ≥0，A≤Amax，2Amax R<1；所有两套实际child值、插值比较点和root inverse值都须在已验证共同域。令所有inverse root的绝对值≤M_y（若共同盒含0且保持上述单调性，可用盒端点绝对值最大值）。设L=1/(1+ρ0)。隐函数微分与均值定理给
ε_H≤L ε_child+
 L[(R+Amax R²)ε_p+M_y ε_ρ+M_y³ ε_κ+ε_A]+ε_solve。
这里ε_child是两child误差的max；∂H/∂p在p=0/1用连续延拓，部署仍必须有合法的共同后继，不因数学端点而伪造不存在的branch。ε_solve是实际反解的已证误差，不是仅报告一条F64残差。

新h-profile使用L_h=1/(1+hρ0)，ρ/κ/A项再乘h，保守的概率系数R+AmaxR²仍可用；两profile的h必须相同。本片不把旧driver替换成新h。

同一action值区间宽R_Q上，π、π'的TV≤δ_π，则action CE之差≤
ω_η(R_Q,δ_π)=log[1+(exp(ηR_Q)−1)δ_π]/η。
证明对e^{−ηQ}用range×TV界，再除其共同正下界；取log。另有action值误差ε_Q时再加ε_Q，因为CE对sup范数1-Lipschitz。

由此可逆深度计算：
E_h≤max{ε_emit,h, max_a[L_h E_child,max+ε_local,h,a+ε_fee,h,a]}+ω_actor,h。
每个实际history按自己的剩余深度计算；提前停止不能盲用等深L^T公式。root再加setup/copy/init费用误差，固定context prior下pooling CE最多取各context root误差max。若系数由state决定，ε_ρ、ε_κ、ε_A必须含同一固定ψ对state误差的响应，不能在新owner上重新拟合ψ。

### 6.3 独立硬CE误差

设同joint label/target空间上的两净收益范围在[r_min,r_max]，逐路径评分/费用误差≤ε_R，两个joint law TV≤δ。则
|CE−CE'|≤ε_R+log[1+(exp(η(r_max−r_min))−1)δ]/η。
证明先在同一law用sup-Lipschitz替换收益，再对有界正指数变量用上一range×TV论证。若只有坏集概率ζ上的评分误差不可控，可以把这部分作为联合耦合失败并入δ+ζ；该平均处理只给外部CE，不能无条件代替逐branch的C0误差。

这些是实数law和真实硬评分的条件界。原保存F64 path质量若未精确归一，必须说明采用哪一个归一化real law；不能直接将其IEEE求和当作概率。普通libm、BLAS和求根还需另给outward误差，否则结果只能是数值候选，不能成为严格排除证明。

### 6.4 有slack的近最优桥，以及无slack时的正确出口

假设网格覆盖及上述误差确立：每个连续合法策略π有一个可实施网格策略Qπ，|U(Qπ)−U(π)|≤E_U，|CE(Qπ)−CE(π)|≤E_C，预算和合法性保持。若连续比较策略CE≥B+E_C，则Qπ真实CE≥B；精确网格最大化的NDU至少为该比较策略U−E_U。加优化误差ε_opt后再减ε_opt。

若实际只掌握数值报告Û、Ĉ且误差≤e_U、e_C，候选用保守门Ĉ−e_C≥B，按Û最大选，原连续比较对象必须有CE≥B+E_C+2e_C，才能保证其映射进入这个门。所选真实U≥U(π)−E_U−2e_U−ε_opt。证明依次用覆盖、保守准入和两次数值目标误差。没有风险slack时，网格可把边界最优点全部丢掉，不能声称对完整连续可行域的近最优。

若没有网格覆盖、hard margin或机器误差合同，采用更窄且可执行的出口：只对有限已完整生成、原mode门通过且硬CE≥固定B的候选选择；有严格区间时用区间下界比较。保留原static候选、当前checkpoint、所有失败成本。这只保证该已验证有限菜单的性质，不保证连续α全局最优、未见输入泛化或硬目标梯度无偏。

### 6.5 明确分列Bellman残差

在一个已经冻结的有限增广state/action表上，令T_h是完整合法动作集合的真实单调backup（risk promise与work合法性先固定），V*为其逆序精确值。若候选表v的真实Bellman残差满足|v_h−T_h(v_children)|≤r_h，且每层child-Lipschitz上界L_h，则
|v_root−V*_root|≤max_path Σ_{n on path}(Π_{j before n}L_j)r_n。
这是直接用|v−V*|≤r+L max_child_error递推，不依赖训练收敛或神经参数凸性。若r由不同来源分解为
r≤r_Bellman_numeric+r_grid_model+r_codec+r_probability/psi+r_fee，
各项可独立代入同一非负path预算。初始费用单列；root/context CE再用sup-Lipschitz。这样codec跨阈值项不会被一个很小的求根残差遮蔽。

若由v选择策略π，且真实T_hv−T_{π,h}v≤s_h，则Vπ的表残差≤r_h+s_h；三角不等式给有限表策略的最优损失≤2R+S，其中R/S是相应path加权和上界。这只比较同一个完整合法表上的策略。仅枚举一个候选子集不能声称其r上界覆盖未看动作；KKT也只有在§4凹性/精确可行条件成立时才提供全动作最优gap。风险准入集合本身若被近似改变，须先使用§6.4的slack/保守门；不能用这条残差界直接跨越不一致的可行域。


## 7. 可直接指导下一段代码的最小闭包

本包只有三个不调用模型的纯模块：allocation_contract编译实际block计划；joint_reward_contract计算已合法取得的精确质量/一致性；allocation_error_bounds装配外部提供的严格误差。它们不运行任何优化器，不认证任意调用者自报的owner/source，也不将模块SHA格式检查当成真实注册批准。实际执行前由root冻结完整算子/数据/费用/clock/retainer闭包。

建议第一段实现只接既有video完整repair：
1. 固定S15不修、固定直接repair、收费input-only router三个可执行对照；需要C0的版本另立同clock动作，不把它隐藏到direct对照。
2. 原生成结果作为合法四模态anchor。repair只改变允许的missing video bytes，其他三个模态和所有visible bytes逐字保持。一个完整repair才计一个已注册work块；参数为混合幅度时仍按真实全修复工作收费。
3. caller生成paid计划并检查预算/Emit reserve，然后实际执行计划；每个原输入、返回、异常、部分prefix和最终字节均持久保全。只有完整四payload生成后才能向bank申请相应target。任何中途失败继续记实际已付成本，不能把fallback说成免费完成。
4. 在同一cohort、同一joint law、同一ψ与费用时序下，先保存真实hard评分与全部C0/路径费用，再做固定B、同owner static、当前checkpoint等既有硬门。此步骤与proposal预测完全分开。
5. 只在预注册有限可见route/资源动作内选择。若要部署输入router，所见输入、route运算和真实价格在合同内；完整训练表的逐roworacle只能作为可达上界或训练目标，不是部署实现。
6. 若新Hepta continuation没有实际改变终端payload或后续可见信息，而更便宜direct能得到同样结果，保持其被支配结论。不能靠降低h、删除C0惩罚、改ψ、忽略router或重写菜单制造收益。

后续扩四模态时，每次只增加一个真实、可终止的注册work模块与强同信息直接对照。小规模训练可把连续α/光滑代理作为proposal，使用已证明的全链VJP或边界估计；最后只按完整硬生成的全局NDU及独立CE接受。由于hard min/quantization与finite-MC plug-in，一般没有每次proposal都是hard目标梯度的保证。训练探索π_train与部署π_deploy分开时，真实全支持轨迹可用已知joint likelihood ratio作外部moment校正；缺支持则不能无偏校正。C0非线性backup不能只给最终轨迹一个importance weight就称为正确的递归off-policy NDU，必须重建合法节点条件量、目标policy备份和完整状态/score链。有限网格全枚举真实child则不需要把未执行动作假装已观测。

数值来源边界：本包只引用已保存源码/证明，没有新读bank/eval/目标或算出新候选质量。纯模块未import、未AST、未执行；其维数/位长/返回上限是源码合同，不是资格PASS。尚待补齐的实施项是：真实work模块注册、实际操作价格和截止、共同属性提取器（若λ>0）、每个新profile的精确输入/返回准入，以及有限资格/一次真实比较的独立冻结。当前不新增实验矩阵，不改变已发布任何profile。

## 8. 下一片：两个真正竞争的生成块，而不是重复单视频路由

当前视频首片仍由repo_audit的V2复用同一video_residual.py，本文不另写decoder。其原ABI为geometry(ObservedPacket)、repair_block(geometry,previous_video_F64,index=0..15)、validate_completed及verify_hard_video；16块实际共写6144 missing samples。原价格是完整16块修复1单位，并不是每块已测1/16单位。本文此前写出的整数video参考草稿未执行且不进入active源码闭包。

本包新增的image_horizontal_repair是一个真实可运行的纯生成块：对原32×32 RGB8中心16×16洞，每行读取可见x=7和x=24边界，输出
c(y,x,k)=floor(((24−x)L+(x−7)R+8)/17)，x=8..23。
这是分母17的最近整数；分母为奇数，整数分子不遇half tie。它真正写768个missing samples，返回新image工作区，下一次原整数序列化必须消费这份工作区。其他模态和全部visible bytes不变。观察边界不足以保证真实target呈线性；质量是否改善留给post-generation实际评分。

**独立待冻资源合同（不改视频V2）。** 用新收费单位ν=P/8=1/16000，并明确它是声明的逻辑work价格，不是已测CPU时间。image完整块收费startup1+write-work1=2ν；video原完整16块收费startup1+write-work8=9ν。每个work单位对应768次missing赋值的额度，完整实际算术、验证、分配、codec和wall另外完整记录，不声称这些成本都等价于写次数。固定direct模式不读router；收费可见router另1ν。S15仍120ν。新video多出的startup1ν是新合同，不能回写原V2完整修复1P的结果。

repair总预算9单位，故{不修,I,V}合法，而I+V=11非法；router及Emit reserve另外先扣/预留。这产生实际跨模态竞争。α_I、α_V分别表示执行完整I/V的work量，π只描述在这些合法完整work向量上的选择概率。当前只有0/1宏动作，不宣称分数block已经可执行。若以后用原16微块做部分video allocation，必须新冻prefix验收和每块价格；不能执行全部16再crop输出并按一半计费。

### 8.1 一个小而完整的声明law算例

这只是预注册合成算例定义，不读取自然银行、不给新natural收益结论。两种可见上下文A/B各半；text/audio正确，初始missing image/video代码均0。A的可见image边界和真实missing image均255，而video可见端点/真实中帧均0；B相反：image均0，video端点/中帧均255。输入洞仍为原128 filler，所有控制只读可见边界；目标只在生成后评分。

因此由原SSE分母，A初始(q_image,q_video)=(3/4,1)，B=(1,1/2)。旧joint质量是A=27/32、B=11/16。I把A修到1且不改变B；V把B修到1且不改变A。两个workspace块确实修改不同硬payload，且不能因费用预算同时执行。

收费input-only router只检查已声明可见边界：A给I、B给V。完整净收益（去掉各臂共同的相同setup/copy费）为：
- 固定不修：(27/32−120ν, 11/16−120ν)；
- 固定I：(1−122ν, 11/16−122ν)；
- 固定V：(27/32−129ν, 1−129ν)；
- 收费router：(1−123ν, 1−130ν)。

对任意η>0，router CE≥其最小净值=31740/32000；三种固定模式的CE分别≤其算术均值，最大是固定V的29242/32000。因此router严格胜这三个整体mode，差至少1249/16000。这个证明不计算exp/log，也不依赖偶然浮点排序。每context内选择I/V还是在收费类中逐row最大，故单叶CE严格单调说明它是这个冻结两状态、三动作付费类的最优；不是全网权重、未知law或自然输入上的全局最优。

此例没有运行旧Hepta ticks或非平凡C0；它是同一递归合同的单叶特例，用来验证真正work分配与硬评分。相同信息的直接conditional allocator可以实现完全同一决策和费用，因而与该router等价；不能把这条结果归功于Hepta。要证明Hepta continuation更优，必须有实际state消费带来新terminal收益，并通过§5的固定ψ残差和强direct对照。

### 8.2 下一次真实比较的边界

后续一次有限真实比较可固定同一新cohort/owner/score/预算，在完整payload上评价S15、固定I、固定V、一个预冻结input-only allocator；allocator不能由这次target事后逐row选择。复用V2视频块及其生成后target-release合同；image块另作最小掩码/整数输出资格。所有源、价格、目标授权、失败前缀及实际执行预算先冻结，当前不执行、不另开资格。新评分若λ>0必须同时绑定C及新baseline；首片继续λ=0。无离散化/codec误差证明时只按硬验收，不把fluid或合成算例作为实际收益。
