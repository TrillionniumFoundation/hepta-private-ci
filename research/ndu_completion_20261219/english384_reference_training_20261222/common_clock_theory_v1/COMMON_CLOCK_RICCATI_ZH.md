# 原子递归与共同 clock：有界 Riccati flow 和可执行 NDU 控制

版本 common-clock-v1。独立后继；不改当前 Phi、200 步 fit、费用、策略或原结果，不读取 CAL/TEST，不运行资格或模型。q 表示联合 law，w 表示动作/资源配置或另行声明的策略混合，P 是主体 preference，C 是风险资本，X,H 是 task/encoder/neuron 状态；output 或 history 节点不是独立 NDU 主体。沿当前 NDU_FBSDE_SPEC.md（blob d7ecc62df03eb1cf9456787b5cc7d916c414b258）区分 forward P、backward U、固定 J 与表示前件。

## 1. 精确 flow 及半群

令 I=[-4,0]，f_a(y)=ay(y+4)，0≤a≤a_bar。a 的单位是每个注册 clock 单位；当前每 Refine 一次的离散系数不自动成为每 CPU 秒的率。反向经过时间 s 的 ODE 为 ∂s F_s=f_a(F_s)，F_0(y)=y。写 E=exp(4as)、d_E(y)=4+(1−E)y，则

F_s(y)=F_E(y)=4Ey/d_E(y)。                                    (C1)

对 y∈I、E≥1，d_E∈[4,4E]，所以没有极点。直接代入给 ∂sF=aF(F+4)；f 在 I 上 Lipschitz，故该解唯一。两端点固定，且

F'_E(y)=16E/d_E(y)^2∈[E^(-1),E]，
F''_E(y)=32E(E−1)/d_E(y)^3≥0，
F_E(x)−F_E(y)=16E(x−y)/(d_E(x)d_E(y))。                       (C2)

所以 flow 保序、闭盒、a,s>0 时内部严格凸；不是 CRRA 或自动风险厌恶。分式直接复合得到 F_E1∘F_E2=F_(E1E2)，即 F_s∘F_t=F_(s+t)。若 y−k 也在 I，

F_E(y−k)−F_E(y)=−16Ek/[d_E(y−k)d_E(y)]，                     (C3)

通常不等于 −k。非零递归费用不能随意平移。

## 2. 变 P、时间顺序与信息

若整段 P(t) 在起点已知且无新的相关信息，a_t=a(P_t) 仍是同一向量场 y(y+4) 的标量倍数。因此 A_(s,t)=∫_s^t a_r dr、E_(s,t)=exp(4A_(s,t)) 给同一 F_E；A 可加，flow 交换。

一般 Riccati f_t(y)=A_t y²+B_t y+C_t 则不同。令 y=u/v，反向时间 r 的线性系统矩阵为
[[B_(t-r),C_(t-r)],[-A_(t-r),0]]。
求导 u/v 即得原方程；只在无极点/闭盒条件成立时使用。分段时先作用最后一段，再作用前一段；非交换矩阵不能以各系数积分替代时间有序乘积。手算例：F_2 与 y/2 均保持 I，但 F_2((-2)/2)=−8/5，而 F_2(-2)/2=−4/3。此为解析例，未执行，也不用于重评原实验。

即使标量 flow 交换，未来 P 或终值尚未揭示时，先按未来轨迹解 flow 再求条件均值也可能前瞻。半群是确定的 flow 恒等式，不是任意随机信息下的端点 law 识别定理。

## 3. 有界 y-only BSDE：存在、比较、停止塔

固定 usual filtration F（完备、右连续），采用 càdlàg regular versions。σ≤τ≤T 为停止时刻，T有限；a_t progressive，0≤a_t≤a_bar；ξ∈L∞(F_τ)，ξ∈I。以 c(y)=clip(y,-4,0) 定义全局延拓 fbar_t(y)=a_t c(y)(c(y)+4)，它有界 4a_bar、Lipschitz 常数 L=4a_bar。考虑

Y_t=E[ξ+∫_t^τ fbar_s(Y_s)ds|F_t]。                          (C4)

定理：存在唯一有界适应 càdlàg 解；Y∈I。M_t=Y_t+∫_σ^(t∧τ)fbar_s(Y_s)ds 是平方可积真鞅。

证明：用停止 driver 1_{s≤τ} 扩到确定 T。在末段长度 Δ、LΔ<1 上，对有界 progressive 过程 V 定义 TV=E_t[ξ+∫_t^τ fbar_s(V_s)ds]。上确界范数下为压缩映射，得唯一固定点。映射为有界 Doob 鞅减连续积分，取其 càdlàg 版本。有限次向前拼接给全区间解与唯一性。M 有界所以平方可积。下面的比较式与端点常数解 -4、0 给 -4≤Y≤0，因此延拓不改变实际 driver。证毕。

对两解，令 ΔY=Y1−Y2，取有界 secant β 和剩余 driver 差 δ，使
dΔY=−(βΔY+δ)dt+dΔM。
令 Γ_(σ,t)=exp(∫_σ^t β_rdr)，则分部积分、真鞅 optional sampling 给

ΔY_σ=E_σ[Γ_(σ,τ)Δξ+∫_σ^τ Γ_(σ,s)δ_sds]。                  (C5)

Γ 有界正且为连续有限变差，ΔM 平方可积，故随机积分均值为0；这证明了停止比较。不得只写 adapted/class-D 而省掉版本/可积条件。同 a_t 的 Riccati 两解有 β=a_t(Y1+Y2+4)，|β|≤4a_bar。误差的终值项与 driver 项共用同一个 Γ，不能分别取不同 worst-transport 再假定总时长仍是 T。

同 law、同 F、同 driver 的停止塔为
E^f_(σ,τ)(E^f_(τ,υ)(ξ))=E^f_(σ,υ)(ξ)。
证明：后段在τ的值作为前段终值，拼接就是整个区间解；唯一性给相等。它不授权改变μ或加入免费信息/动作。

同一过滤下该 profile 的终值评价是凸的：对 Y1、Y2，Ybar=lambda Y1+(1−lambda)Y2 的 driver 为 lambda f(Y1)+(1−lambda)f(Y2)≥f(Ybar)。由(C5)比较终值相同的过程，得 E^f(lambda ξ1+(1−lambda)ξ2)≤lambda E^f(ξ1)+(1−lambda)E^f(ξ2)。这是 continuation 凸性，不能推出逐输出风险改善。

不需要先假设 Brownian 表示。只有另有表示前件时才能写 M=∫Z dW+跳积分；否则须保留正交鞅。数学上的动态 P、参数反向传播和随机 Z 仍是不同对象。

## 4. 端点 law 不够：一个精确信息时序反例

固定 a>0，取 h 使 exp(4ah)=2，ξ等概率为 -4、0，F0平凡，总时长2h，费用相同。Early 在h揭示ξ；后半段端点固定，h前均值为-2，所以根值 F_2(-2)=−8/3。Late 到2h才揭示ξ；此前无新信息，根值 F_4(-2)=−16/5。差8/15。两者终值/时长/费用联合律相同，过滤不同。

这两过滤可取usual版本，揭示处有鞅跳；不把它冒充连续Brownian例。并且 E F_4(ξ)=−2，与两者都不同。逐路径 flow 后均值不是自动的 BSDE 解。

一段父P固定、无段内信息、仅末端揭示child时，正确 stopped backup 为

B_late(v)=F_E(E[v_child|F_start])。                           (C6)

若child在段初立即揭示、随后无信息，则段初揭示前值为

B_early(v)=E[F_E(v_child)|F_start]。                          (C7)

其他内部过滤须用完整joint segment。当前冻结源为 E[Phi(v_child)]，不是 Phi(Ev)；它是已声明的离散递归。若真实计算只在返回时揭示child，把Phi替为exactF并保持before-E顺序，额外选择了信息时序，不能称无损连续化。

## 5. 原子近似的边界

Phi_h(y)=y+h a y(y+4) 是显式步，4ah≤1保证保序闭盒。设f=ay(y+4)，直接展开

Phi_s(Phi_t(y))−Phi_(s+t)(y)=st f'(y)f(y)+s a t² f(y)²，      (C8)

通常非0。分段次数增加、每段仍用dt1系数会改变目标。

确定同一无信息段上 |f|≤4a_bar、|f'|≤4a_bar。由
F_h−y−hf(y)=∫_0^h[f(F_s)−f(y)]ds
和 |F_s−y|≤4a_bar s，得到 |F_h−Phi_h|≤8a_bar²h²。长度T、最大网格hmax的同系数拼接误差≤8a_bar²T hmax exp(4a_bar T)。若另有系数近似，加 4 exp(4a_bar T)∫|a−ahat|dt。以上从逐段Lipschitz传播直接得到。

随机时不可只靠端点law套此误差：固定a时
E Phi_h(Y)−Phi_h(EY)=ha Var(Y)。
若单步方差O(1)，顺序差是O(h)。必须验证实际信息/joint increment下统一stopped-operator缺陷，才可沿既有有限递归界传播。人工网格不能额外赠送观察、动作、paid Emit或物理时长；encoder/过滤缺陷未知时不能填0。

## 6. true-P、估计器和实际 cheap 程序

| 对象 | 演化 | 可见性/费用 |
|---|---|---|
| true-P_t | 沿冻结物理/偏好动力学或公共schedule持续演化 | 不因未调用P head而停止；评价driver用true-P |
| P_hat、版本、年龄 | 仅在声明的估计器调用成功后更新 | 真实调用时长、资源、失败前缀全保留 |
| actor/critic的P输入 | 可使用已付费估计或按注册消融遮蔽 | 遮蔽输入不等于把true-P或driver置0 |

原 cheap baseline 的成功路线是两prefix encoder、两full encoder、两paid task head，0critic、0P-estimator。完整动态LR顺序是两prefix；decision；该侧full encoder；P-estimator；decision；另一侧full encoder；P-estimator；decision；head左；head右。提前Emit/Abstain只保留相应前缀。每次decision包含原reader/control工作，不能免费。

同目标比较必须固定：共同根μ和世界；clock原点/单位；同评价信息合同；true-P同动力学、参数及联合噪声；各自所有encoder/critic/P/head及必要持久化工作；同终值、停止/失败/截止映射；exact余额/held/paid/completed状态。动作可合法改变P轨迹，但不能给两个程序换动力学。物理价格未知仍未知，不把注册操作价格称为测得能耗。

原费用是 G=−eL−eR−E/32−H/1024−D/4096−N_P/4096。Emit H=2，Abstain H=0。各项只计一次。f=0、相同完整outputs时，完整动态比cheap多3decision+2P，恰多5/4096。非零时，不能沿此常数关系填cheap价值；其true-P/clock/信息尚需定义。

若两程序确实共用同评价filtration、共同停止区间和coupled law，仅终值及系数不同，由(C5)得

Uπ_0−Uβ_0 =
E[Γ_T(Gπ−Gβ)+∫_0^T Γ_t(aπ_t−aβ_t)Uβ_t(Uβ_t+4)dt]，         (C9)

β_t=aπ_t(Uπ_t+Uβ_t+4)。G差包括质量、全部费用及失败。停止时刻不同须按同一个预定吸收/停止规则嵌入，例如在共同T上令aπ_t=1_{t<τπ}a(Pπ_t)、aβ_t=1_{t<τβ}a(Pβ_t)，相应G在各自停止后保持吸收；这不是继续运行flow。不能随意增删flow。若评价filtration不同，也不能改用含所有潜在未来观察的union filtration后直接套(C9)；应证明提升不改变条件值，或使用各option的原同根joint-history算子。

## 7. 一个明确、尚未执行的最小共同-clock profile

此后继只验证clock接口，不追认真实硬件时延或重评当前策略。共同起点取两prefix已返回的边界；其2次encoder费用已在双方ledger保留。之后完整encoder、复合critic decision、P-estimator、paid task head各耗1个新注册clock unit；它是服务抽象，不是已测wall-second。deadline9units，公共true-P(t)=(0,0)，a=1/64。

cheap完整LR剩4调用，在t4完成；动态完整LR剩9调用，在t9完成。原terminal coefficients不变。公共P不授予删除动态声明的估计器调用费。Refine的输出只在返回边界揭示；head开始记paid，成功返回才记completed/output。decision/feature/所有额外读出均纳工作账，不能免费预计算。

选择交付、Abstain、失败或deadline时立即以固定G终止评价；不是先完成后到共同T免费等待。无内部新信息的操作使用(C6)的末揭示flow-after-E。label只离线评估；每个失败类型必须先声明发生边界、已花/held结算、已完成输出能否交付、未完成侧error=1及联合质量。缺这些原始输入时只允许nominal算术接口，不填failure-inclusive采纳。零经验频率不能豁免结构失败支的硬预算。

本节首先比较共同prefix返回边界的continuation；保留prefix的2次费用，不等于已经评价其此前持续时间。若完整Episode起点在prefix之前，必须前接两程序相同的prefix stopped算子。令D是prefix返回时的值差，则同driver/同过滤给ΔU_pre=E_pre[Γ_pre D]。若prefix时长≤T_pre、L=4a_bar，则有下界e^(-LT_pre)E_pre[max(D,0)]+e^(LT_pre)E_pre[min(D,0)]。证明是(C5)和Γ上下界逐路径相乘；D的普通均值为正并不足够。共同prefix无需重复执行，但其joint信息/clock不能省略。相对deadline9仍从返回边界算，不给router新增时间。

该profile在f=0时恢复完整程序费用比较；f非零时另计所有运行时间的递归flow。它是新目标epoch，不倒写原Phi每Refine一次的实验，也不证明内生P有效性。cheap须独立预承诺，router/critic/P调用均为0；任何输入相关的learned gate须另计服务时间与D费用，即使随后转cheap也不退款。固定deadline9时，先付一次router再走原9单位dynamic LR不可行，必须由剩余时间菜单拒绝，不能暗增deadline。真正内生P后继还须冻结可识别动力学/联合law及估计器合同。

数值接口可只做有理外包：A∈[0,1/4]、x=4A≤1，固定N32，
S_N=sum_(k=0)^N x^k/k!，
0≤exp(x)−S_N≤[x^(N+1)/(N+1)!]/[1−x/(N+2)]。                 (C10)

从第N+1项起的项比≤x/(N+2)<1，几何级数包尾，证明(C10)。对E∈[Elo,Ehi]⊂[1,3]、y∈[ylo,yhi]⊂I，F对y增、对E减，所以

F_E(y)∈[F_Ehi(ylo),F_Elo(yhi)]。                             (C11)

端点可全部精确有理计算。不提供F64等号、真实延迟或模型效果。完整clock/过滤/费用witness缺失时，返回数值外包也不等于真实option准入。

## 8. 风险资本保持同一个根 law

固定μ与完整程序终端错误e_j。相对同世界baseline不劣的阈值b_j=Eμ eβ_j；也可直接使用signed eπ_j−eβ_j，但它不属于[0,1]概率资本；该差须在两程序结果均定义的共同终端上取值，不能把baseline未来结果变成候选当前观测。

F0平凡时 Eμ e_j≤b_j 等价于存在有界càdlàg鞅 C_j，C_j(0)≤b_j、C_j(τ)≥e_j。充分性是optional sampling；必要性取C_j(t)=E[e_j|F_t]。càdlàg超鞅也给充分性。F0已含可见X/P时，C0是随机资本，根合同为E C0≤b；逐状态C0≤固定b是更强的另一约束。HJB先解给定资本状态，根部仍有初始分配问题，不能自动以E[value]替代注册prereveal聚合。

有限K个根law μ^k取共同参考barμ=K^(-1)Σ_k μ^k和密度鞅L_t^k=Ebar[dμ^k/dbarμ|F_t]，因此0≤L^k≤K；这里μ^k≪barμ。要求C_j^k(τ)≥L_τ^k e_j、Ebar C_j^k(0)≤b_j^k。条件塔给 Ebar[L_τ^k e_j]=Eμk e_j，所以同一共享策略同时受约束。不能每节点重新选择最坏μ；不同μ分别最优化后取最坏也不构成共享policy。一般凸U的非线性递归目标仍需完整inf_(μ∈U)，风险线性不使value自动由顶点决定。

硬资源另有 balance+held+spent=limit；不由风险或效用补偿。动作准入核所有可能费用、head交付储备、clock和活动输出，失败前缀不回补为0。

## 9. Hybrid状态与有条件HJB/QVI验证

完整Markov或充分belief状态可写为
S=(t,X,H,P,P_hat,age,mode,active,paid,completed,outputs,
balance,held,spent,deadline,history_summary,L,C)。             (C12)

history_summary只有在同动作条件joint转移、driver、终止、费用和风险均相同或有统一缺陷界时可压缩。LR/RL神经末字相同不证明clock/信息/费用相同。完整x若初始已知，未来确定性状态在数学上已对x可测；仅adaptedness不能禁止免费计算，必须有只暴露已计算字段的可执行程序和资源账。

先限自然随机reset的utility map为identity，reset只改状态R_r(S)。共同Brownian W、无共同跳的有限mark channel N^r、有界强度λ_r给
dS=b^u dt+Σ^u dW+sum_r(R_r^u(S−)−S−)dN^r。
ΣΣ^T包括两output以及P/X/H的交叉协方差；不能以各输出独立方差替代。真实确定性encoder计算不自行产生Brownian。若无完整martingale表示，保留正交项，不能令一个学习Z头自动吸收未知noise。

风险资本 dC=ζdW+sum_rβ_r(dN^r−λ_rdt) 在上面的未补偿表示下，C的drift是−sum λ_rβ_r。若用超鞅，再有−dK；下述光滑验证可限K=0。L、C的joint dynamics也须Markov闭合，否则只是full-history资本模型。

对mode内光滑v，定义
H^u v=v_t+b^u·Dv+(1/2)tr(Σ^uΣ^(uT)D²v)
      +sum_rλ_r[v(t,R_r^uS)−v(t,S)]+a(P)v(v+4)。              (C13)

exact离散资源/模式按jump更新，微分只作用连续坐标。自然reset此处是identity utility。若要给自然跳另一个非线性J_r，须先推导完整marked BSDE或transformed driver；不能替换jump项后仍声称原y-only模型未变。

受控instant reset可定义M_e v=J_e(S,v(t,R_eS))，J_e是固定保序边界。时间/资源变化在R_e，费用在注册位置只计一次。非平移性下不默认M_e v=v(R_eS)−cost；最小profile选J_e=identity，费用在ledger终值。

paid Emit或正时长option的正确算子是
M_e v=B^e_(t,σ)[1_success J_e(Sσ,v(σ,R_eSσ))
                  +1_failure/deadline G_terminal(Sσ)]。      (C14)

success/failure/deadline互斥完备，失败不套success的J。busy段true-P、clock、资源、内部过滤与joint law都在B中；可另建busy mode表示。它不是免费零时长readout。

Ready状态的条件QVI为
max{ sup_legal u H^u v, sup_legal e(M_e v−v), G_stop−v }=0。   (C15)

非法项从菜单去掉；deadline/failure/其他强制终端需v=G_terminal，不仅一个Emit obstacle。

验证命题：固定J/μ/clock/信息和对必要stopped pasting闭合的可执行策略类；状态解存在，预算/资本/paid约束逐路径成立；T有限且显式边界次数有固定上限（或另有足够非爆炸/UI前件）；每段terminal在I，J保序且把合法盒映入I；v取值于I、mode-wise C^(1,2)，Itô鞅项为真鞅；所有合法u有H^u v≤0，所有e有v≥M_e v，所有可选/强制终端有v≥G。则v≥每个合法策略的递归值。若某可执行策略沿途所用各项全取等号，它达到该固定类最优值。

证明：固定策略的一个普通段上，Itô给
dv=−f_t(v)dt−r_tdt+dM^v，r_t=−H^u v≥0。
与该段递归解Y的差用(C5)，得到段初差是正Γ运输的末差加非负r积分。option/边界用v≥M_e v及J保序。从最后终端按有限边界次数反向归纳，得到初始上界。随机停止由§3的regularity/UI保证。全部残差和边界差为0时同一论证给相等，该策略已可行，所以达到上界。证毕。

这不证明光滑v存在、神经参数全局可解、encoder充分，也不提供非矩形root ambiguity的局部minimax HJB。没有Markov/过滤前件时仍用full-history stopped operator或经验证的belief。

## 10. 与已存secant和训练接口的接合

既有Phi的状态级精确运输、signed同baseline增益、两风险概率运输见STATEWISE_SECANT_TRANSPORT_ZH.md（blob989961cc4008c2804659d23031d2b8f64ed030c7）。其中actual audit里正exact gain与负coarse下界可同时成立，不追改该结果。新只读实现还可拆 e_a=Qhat_a−Q*_a、s=maxe−mine：
2δ+α−r=(2δ−s)+(s+α−r)。
因为r≤α+s、s≤2δ，两项非负；沿同selected边pL传播，再加L−κ曲率松弛，给exact三项归因。相同完整800Q24+legal mask桶里的max_a range(Q*_a)/2只给有限同输入uniform-Q误差下界；min_a max_group(V*−Q*_a)只给同桶共同动作局部regret下界，不能升格全局不可改进或一般Markov失败结论。

连续后继分列表示/过滤缺陷、joint transition/时长/失败缺陷、flow或BSDE数值误差、critic误差、actual selector gap、两路风险门及完整程序成本。对同盒、同动作lift与同μ可用逐真实child的Delta_h=d_h+L_h max_child Delta_child传播；不能把普通加性reward界冒充递归NDU，也不能让零频率结构分支违反硬预算。

训练actor/encoder/P系数可以改变合法受控过程，utility critic只逼近固定external J。不得改变J、时间单位、费用或成功标准抬高分数。P0输入遮蔽保持true-P评价；物理P0干预另列。采纳逐同μ检查候选减baseline及两风险，不用两个独立worst之差。原cheap整程序必须保留；没有其共同clock评价就输出比较尚未成立。

## 11. 一级来源与实际边界

[1] Duffie, D.; Epstein, L. G. (1992), Stochastic Differential Utility, Econometrica60(2),353–394，作者公开全文：
https://people.bu.edu/lepstein/files-research/SDU1992.pdf
本轮核§1的条件递归/信息时序和§6 Proposition9的smooth Markov验证及可积/反馈条件；其§7.1跳跃讨论不被借作本项目一般jump扩展定理。

[2] Pardoux, E.; Peng, S. G. (1990), Adapted solution of a backward stochastic differential equation, Systems & Control Letters14,55–61，作者全文：
https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/papeng1.pdf
已读首页Brownian自然filtration/Lipschitz设置及第57页Proposition2.2的证明。本文§3另外给y-only有界条件期望证明，不称此文无条件覆盖任意过滤。

[3] Soner, H. M.; Touzi, N. (2002), Viscosity Property for Stochastic Target Problems, SIAM J.Control Optim.41(2),404–424，作者全文：
https://soner.princeton.edu/sites/g/files/toruqf4216/files/soner/files/47-soner-siam-02.pdf
已核随机目标定义/模型条件及Theorem3.1停止动态规划。本文资本等价直接用条件塔证明；不借文献声明一般约束PDE唯一性。

仓内连续父证明：e6d37b013e1ab35a06231101e5a2eb99ed0a485f，48979B，normal f891f02d4422a70e89d24d646443078cf38844cf。本文沿其usual/càdlàg、joint mark、随机初始资本和非平移边界，补具体Riccati与clock接口；不重跑旧19/1109或HJB资格。

Root已保全非零完整42原件并发布b11ef0fe2eecda3f93aa366bb256dd38cc497060，3个分析输入发布f01c4eca79aa060a1f68802af3dba39c91cd8154；本文没有自行重算科学结果。下一真实调用仅是独立作者的固定saved-secant后分析。本文共同-clock接口没有真实时延、cheap非零值、failure-law或生产采纳实际。
