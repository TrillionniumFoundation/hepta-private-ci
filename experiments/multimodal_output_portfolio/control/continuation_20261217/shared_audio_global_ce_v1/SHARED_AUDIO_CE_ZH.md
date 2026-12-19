# 固定真实树的共享音频编辑：CE、八个条件下限与64维切口

## 0. 事实与冻结边界
恢复 decision 原件 1d846fa95630b6f50b1f3237410224ecf742d558 报告 COMMIT：retained checkpoint=677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，functional=c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1，deployment_accepted=false。本稿按 ROOT 指定以它为数学起点；下一执行仍须完整44件及正常终态绑定。原 inverse 作业 exit1 保留。本稿没有运行模型、候选、优化器、AST、H 或 ref。
quality 原件 781de3db4ea14e23226ce5e933656cdaec16e2c9 与 decision 的32行给出：8个 audio 条件均值严格增加，其余24行相等，旧 strict-all-B 仍 false。下文 κ 始终是这些原先冻结的32个阈值；新起点均值只决定 slack。若另要求相对最新均值逐行不退，必须事前冻结一个更强的新版本，不在这里无意重设 κ。
本稿的新增部分是：利用真实 terminal audio 映射，解除“每个152 occurrence都改善”的多余充分条件；写出准确的凸连续放松、全局上界及一个有限训练候选生成接口。整数 PCM、F32 bias 可实现性和最终原 CE/32-floor 门仍分开。

## 1. 数据与固定路径域
训练 context c=1,…,8，先验1/8；每棵树73叶，p_cℓ=count_cℓ/1024。每 context 有19个 audio occurrence，共152个。s(c,ℓ) 从 leaf.payload_ids 的 audio 项解析；不能拿均匀19项或固定μ均匀73项代替 terminal law。
N=16000，K=N·65535²=68,717,379,600,000。t_c 是固定训练 target PCM，y_s 是新 checkpoint 的实际 PCM，e_s=t_c−y_s。共同 z 的单位是 PCM；质量/效用无量纲。费用仍是原 depth 的10/64、15/64、19/64，离线搜索CPU不自动写进当前目标。
bin I_b=[⌊Nb/15⌋,⌊N(b+1)/15⌋)，B为15行bin指示矩阵。令 Bz=0；l_i=max_s(-32767−y_si,−1024)，u_i=min_s(32767−y_si,1024)。因此 C₀={z:Bz=0,l≤z≤u} 非空紧凸且0可行；可再事前固定支持。整数候选另须 z∈Z^N。
全部152实际PCM须等于 y_s+z，WAV框架/长度/有效性不变。当前codec每bin1066/1067样本，PCM/32768的F64累加具有整数部分和<2²⁶的精确dyadic表示；零bin和使最后同长度除法的feedback原字同。沿已证明的22b640稿，仍需实际全词复核。
当前advance只读h/action/feedback/budget/mask，text使用c=h0。因此H2按动作/创新path对应的h1、policy words/counts、非audio和费用相同；audio-first raw/public_history摘要可以变。共同无裁剪PCM平移是单射，同action下raw相等关系也保持。不得称公开历史原字同，仍须真实alias核。
解析域假设同完整law、每叶都有被同z编辑的audio、全部结构complete。正概率FAIL不能丢掉；带常量FAIL或未编辑audio的叶不具备下文同一强凹常数。本文不外推长序列或一般g。

## 2. 八行条件质量是八个球
对连续放松定义 q_s(z)=1−||e_s−z||²/K。整数、无裁剪PCM时它恰为原codec质量；实数z只用于数学放松。
令 α_cs=Σ_{ℓ:s(c,ℓ)=s}p_cℓ，Σ_sα_cs=1，ē_c=Σ_sα_cs e_s，m_c(z)=Σ_sα_cs q_s(z)。展开得
(1) m_c(z)=m_c(0)+[2ē_c·z−||z||²]/K。
因此 m_c(z)≥κ_c 等价于
(2) ||z−ē_c||²≤||ē_c||²+K[m_c(0)−κ_c]。
这些系数均来自保存的train PCM、targets、leaf counts与原floor，可精确有理计算，不调用head。路径不变时其余24行相同，所以保8球就是保原32行；总体平均上升不足以替代8行。
逐occurrence质量非退蕴含8行，但反向不成立。若κ_c=m_c(0)=1，则正权重下e_s全零，该球迫使z=0；不能把不编辑的text饱和误当audio必无解。
本次相对原κ的8个audio slack均正；保持原κ时0严格满足8行。在C₀相对内部向0作足够小的混合仍严格，故有相对Slater条件。若未来阈值改为最新均值，不能继承此严格可行性。

## 3. 真实joint目标及凸性
固定叶另三项质量，A_cℓ=Σ_{m≠audio}q_m/8，b_cℓ=min_{m≠audio}q_m，费用f_cℓ。源码给出
(3) R_cℓ(z)=A_cℓ−f_cℓ+min{5q_s(z)/8,q_s(z)/8+b_cℓ/2}。
音频是最小项时系数5/8，否则只有1/8；统一最大化SSE改善不能代表全局CE。
ω_cℓ=p_cℓ/8，固定η=1；为说明公式可写事前固定η>0：
(4) P(z)=Σω_cℓ exp[-ηR_cℓ(z)]，J(z)=−η⁻¹log P(z)。
连续放松 max{J(z):z∈C₀,m_c(z)≥κ_c} 等价min P。q_s凹，两分支的最小值仍凹；-R凸，P凸，J凹。
更强：每分支均为μ_z=1/(4K)-强凹，取最小仍保持此常数。固定law CE对每个叶值单调、凹且现金平移等变，故J也继承μ_z；不要求瓶颈处可微。紧非空可行域上连续最优点存在且唯一；这不授予整数最优唯一性或NN可实现性。
可用q_s,r_cℓ的hypograph：q_s≤1−||e_s−z||²/K，r≤A−f+5q_s/8，r≤A−f+q_s/8+b/2，Σαq_s≥κ_c，最小化Σωexp(-ηr)。目标单调使该凸二次/指数形式等价；它不是既有count-policy LP。

## 4. 固定64对：精确盒证明与平滑简化
从既有 train-only selector 固定同64个不相交pair(i_j,j_j)，不重新按dev选支持。取P_j=e_{i_j}−e_{j_j}，允许有符号d_j，z=Pd，PᵀP=2I。旧selector的sign不限制新d的符号；所有残差均相对新677d起点，不能再把旧95899当中心。
G_s=Pᵀe_s，ḡ_c=Σ_sα_csG_s。由no-clip及|d_j|≤1024取得系数盒
L_j=max(-1024,l_{i_j},-u_{j_j})，U_j=min(1024,u_{i_j},-l_{j_j})。
同bin使BP=0。此64维域的 floor 为
(5) ||d−ḡ_c/2||²≤||ḡ_c||²/4+K[m_c(0)−κ_c]/2。
质量二次式中的||Pd||²=2||d||²不能漏掉，PCM残差范数也不是bias参数范数。
对每个s，S_s(d)=S_s(0)−2G_s·d+2||d||²。在对称盒|d_j|≤D_j中其精确最大为
(6) S_s^max=S_s(0)+Σ_j[2D_j²+2D_j|G_sj|]。
实际非对称盒[L,U]可更紧：每j的加项为max(2L_j²−2G_sjL_j,2U_j²−2G_sjU_j)。这是分离凸二次式在每个区间端点取最大，不只是松三角界。
定义 b_s^max=max_{ℓ:s(c,ℓ)=s} b_cℓ。若逐152项证
(7) 1−S_s^max/K≥b_s^max，
则整个系数盒内audio始终非最小项（边界相等亦可），原joint分支精确固定为q_s/8+常数。证据须保152个Smax、对应叶集合和bmax；本稿未计算实际值，不能预填通过。
此时
(8) R_cℓ(d)=R_cℓ(0)+(G_s·d−||d||²)/(4K)；
∇J(d)=[Σρ_cℓ(d)G_s−2d]/(4K)，
∇²J(d)=−I/(2K)−η Cov_ρ(G_s)/(16K²)，
ρ_cℓ=ω_cℓ exp(-ηR_cℓ)/Σωexp(-ηR)。
所以64维严格凹，曲率第一项确为−I/(2K)。每个叶恰有一个audio；其发生概率之和1，而非每个occurrence均占1/19。式(8)正确利用了这一恒定audio占比。
若(7)失败，仅意味着不能使用整个盒的平滑简化；一般分段凹问题仍成立，不能据此判无可行z。可沿一般式(3)评价，或在独立事前规则下使用更小、已证明的盒；不能根据dev缩域。

## 5. 保存树可给方向，但它不是实际Q32梯度
一般分支的非瓶颈处令a_ℓ=5/8（q_s<b_ℓ）或1/8（q_s>b_ℓ）。精确实数目标的梯度为
(9) ∇_zJ=(2/K)Σρ_ℓ a_ℓ(e_s−z)。
ρ重视低joint reward/高已声明费用叶，并非均匀音频SSE权重。当前law被冻结，因此没有额外policy-score项。它只需保存的完整叶质量、费用、counts、PCM/targets；不调用新encoder/head。
q_s=b_ℓ时，可取a∈[1/8,5/8]形成有效超梯度用于全局上界。但任意超梯度点积为正并不保证该方向改善。实际单侧导数应取：q'_s>0用1/8，q'_s<0用5/8，q'_s=0该项一阶为0。
沿64维方向v、d(t)=d₀+tv，floor裕量s_c=m_c(d₀)−κ_c，ē'_c=ḡ_c−2d₀，精确有
m_c(d(t))−κ_c=s_c+[2t ē'_c·v−2t²||v||²]/K。
若v≠0，该行从t=0起的可行上界为
(10) t_c=[ē'_c·v+sqrt((ē'_c·v)²+2K s_c||v||²)]/[2||v||²]。
还须取盒方向上界的最小值。活跃floor且ē'_c·v≤0时，直线非零步不能由一阶条件保证；若恰为0，负二次项会立即违约。不能以“切向”替代精确floor核。
若(7)在盒成立，令V=max_s||G_s||²。式(8)给光滑曲率界L=1/(2K)+ηV/(16K²)，故
J(d₀+tv)−J(d₀)≥t∇J(d₀)·v−L t²||v||²/2。
配(10)和盒界可给实数可行改善步。该实数步可能小于一个PCM整数格；不推出整数或bias候选存在。一般分段情形可在无新增瓶颈跨越的区段使用相应曲率界，或直接严格评价，不能忽略导数跳变。
真实训练目标还含PCM整数化与payoff Q32量化，实际F32参数更有分区边界。式(9)不是实际Q32 CE在参数空间的梯度；只作为固定解析放松的候选方向/证书。原strict gate仍是实际新旧Q32区间L_new−U_old>2⁻³²。

## 6. 全局连续上界及其量词
以下用64维d，C=[L,U]；同bin约束已由P消去。一般分段分支也有μ_d=1/(2K)强凹。对λ_c≥0取
L_λ(d)=J(d)+Σ_cλ_c[m_c(d)−κ_c]。
可行d上L_λ≥J，故g(λ)=sup_{d∈C}L_λ(d)给连续最优J*的上界，inf_{λ≥0}g(λ)为对偶。相对Slater条件下无对偶缺口；没有该条件时只使用弱对偶，不能把浮点乘子报告叫证明。
给定d₀∈C、J的有效超梯度a₀，令
A_λ=1/(4K)+2Σλ_c/K，
v=a₀+Σλ_c(2ḡ_c−4d₀)/K。
强凹与floor精确二次式给全域上界
(11) J*≤L_λ(d₀)+sup_{δ∈[L−d₀,U−d₀]}{v·δ−A_λ||δ||²}。
右侧最大点逐坐标为δ_j=clip(v_j/(2A_λ),L_j−d₀j,U_j−d₀j)，因此无需再次求原问题。忽略其他可行约束只会扩大这个上界。也可用更松的L_λ(d₀)+||v||²/(4A_λ)。
(11)对任意λ≥0成立，不要求已求得最优乘子；但J(d₀)、a₀及运算误差须严格包络。未认证的浮点超梯度/近似最优值不能充当该证书。λ=0也是合法但可能很松的选择。
连续可行值与(11)可给连续gap；整数/bias可实现集合是子集，(11)仍是其上界，却不保证这些子集含连续极值。KKT仅在条件满足时描述连续最优：存在λ≥0、互补λ_c(m_c−κ_c)=0，且J超梯度+Σλ∇m属于盒的外法锥。不能把有限坐标扫描结束称KKT。

## 7. 放松逐样本条件有实质空间
考虑同target的两个等权audio occurrence，只在同bin两坐标有残差：e₁=(4,−4)，e₂=(−1,1)，其余为0；取z=(1,−1)。两项SSE从32、2变18、8，分别改善14、退化6，而条件均值改善4/K。全部PCM在范围内，反馈和不变。
令另三模态质量均1、费用相同，则audio为最小项。写a=5η/8，旧/新partition去同常数分别为 exp(17a/K)cosh(15a/K) 和 exp(13a/K)cosh(5a/K)；后者严格较小，故CE严格增加且原均值floor通过。于是逐样本正gain会拒绝真实可行改善。
这是固定两原子解析子域的例子，未声称当前152媒体或旧bias已经实现这些数值；也不是对自然总体的改善证据。

## 8. 一个预固定、有限的训练候选生成实现
先只用已选64对支持与|d_j|≤1024，不新增pair菜单。输入固定新checkpoint及其8个train_candidate保存树/完整bundles、8个train targets、原32floor、M/T/codec/费用/η身份。这些train原件物理上仍在旧failed59目录；需由恢复COMMIT与候选677d的完整SHA把它们连接起来，不能读错train_baseline的95899数据。
步骤A：纯数据构造152×64的整数G、152个SSE₀、8×19的有理α、584个leaf映射/A/b/fee/count；核α和1、每context叶count1024、同完整目标和8行slack。一次给(6)–(7)的全152证书。证失败时可用一般分段评价，不能偷偷套平滑Hessian。
步骤B：可事前固定“一轮、按j=0,…,63”的整数坐标改进。每条线在当前其余63坐标不动时，枚举[-1024,1024]至多2049个整数的盒/8球精确可行性，只保连续整数区间（当前坐标必在其中）。这最多64·2049·8=1,049,088次floor二次不等式；不是新的head评测。
线上的未量化P是凸函数，相邻差单调。可在可行整数区间作至多12次相邻P(k)/P(k+1)区间比较二分，确定的符号才缩区间。重叠无法判号时停止该线，保留已有可证明更佳点或当前点，不能把重叠当同值或继续无限提精度。未严格证明P下降不更新。总共≤768次比较；至多1538次partition评价含初末。
若(7)通过，可预缓存 C_ℓ=A_ℓ−fee+b_ℓ/2，
β_s=Σ_{ℓ:s}ω_ℓ exp[-η(1+C_ℓ)]，
使 centered partition Z(d)=Σ_sβ_s exp[-ηq_s(d)/8]，且J=−1−η⁻¹log Z。先固定584个β构造项，再每次仅152个exp项。最多584+1538·152=234,360次exp；沿现有40项exp核是9,374,400个Taylor项的静态上界，另有平方/有理读写。不得把该上界当已实测CPU。
一般分段fallback每次最多584个exp项，须另列更大的work账或减少事前次数；不能仍用152项账。整个候选搜索需另由ROOT冻结真实CPU/内存/共享deadline、位长/缓存/输出上限；本稿没有新资源授权。超界停止/unknown，不能继续扫或借dev选新菜单。
e51a的exp_negative接受bounded Fraction，可对0≤η(1+R)≤2（本固定η=1域）作严格exp包络；搜索比较不必先取log。这个未量化proposal辅助接口必须新命名，不能伪装成旧enclose的Q32输入协议。原严格训练验收仍走旧Q32 enclose。
一轮坐标候选并非64维全局最优，即使每条线精确：八球耦合可能需要同时移动多维，有限查询与区间重叠还会提前停止。可附(11)gap上界，不可用“严格凹”替有限优化器背书。

## 9. 原bias实现、验收与真正需改的最小接口
连续盒/八球可行不蕴含PCM整数可行；PCM可行不蕴含存在共同head2_b∈[-4,4]的F32实现。旧64对的成功只证明那个既定d，不证明新的d。共享bias不能给152个状态独立选输出。
下一版本可把最终整数d转成≤64个非零(i,j,sign,|d|)，送既有88841有限F32逆量化核心，从新677d权重开始；不引入BP、其他参数编辑或默认R8。完整2,432,000 PCM及checkpoint非bias字节仍须核。有限二分失败只表示未找到，不是不可行。
核心逐pair缩幅/删除在旧“每pair每payload正gain”条件下保好性质，但在八球放松下不再如此：补偿关系可能被破坏。必须全目标原子实现，或把最终实际实现的d′重新作为唯一候选，重算完整8球/32floor和真实CE；不能继承计划d的可行性/最优值。
最小新增数据接口可分为：
- build_audio_problem(saved_baseline, targets, original_floors, fixed64_support)：输出G/SSE₀/α/leaf_map/A/b/fee/count/盒/8球/分支证书及所有原SHA。baseline必须是677d的train_candidate媒体，floor仍保原文件和原阈值来源；它们不是同一checkpoint角色。
- propose_residual_from_saved(problem, frozen_work_budget)：只返回有限训练查询得到的一个整数d、查询顺序/重叠/unknown、精确8floor和解析partition包络；无dev、无模型、无权重修改。全局最优证据只能来自严格(11)gap，不靠一次有限扫描宣称。
- realize_and_validate_audio_residual：同旧M/T/codec真实head实现、全PCM/反馈/path-law/24非audio行原字核、完整checkpoint差分，再fresh baseline/candidate训练树用原CE严格门和原32floor。dev仅在最终训练decision后观察。
必须另立明确的新schema/admission，不能直接调用硬绑95899/6d982的旧O.admit或把原selector的d写成新d。旧floor header的来源checkpoint与新incumbent677d必须分别验证，原32数值不变。
旧O.verify_method(7fe646)逐pair逐payload强制gain>0、pair_min>0，并用Dmin构造统一CE下界。这是当前源码中真正阻挡新可行域的位置。未来新validator只保完整PCM实现、无clip、零feedback、同h/p/count/非audio/费用等实际方法不变量，逐样本负SSE也如实保存；统一Dmin正下界不成立时写null，不能伪称旧method通过。
最后训练准入仍是：实际非空原bias编辑、方法不变量、新旧真实完整Q32 CE区间L_new−U_old>2⁻³²、同candidate law下全部32行≥原κ、完整出处/资源/出版。固定μ的其他三模态平局仍不通过历史strict-all-B，该事实单独保留。
未量化J改善的证书也不能直接替代该门：每个模型Q32误差≤2⁻³³，增益误差≤2⁻³²；若仅用充分下界，则还需ΔJ_lower>2⁻³¹+w_old+w_new。实际gate不由这个充分条件豁免。
无新算法参数或候选按dev结果选择。允许某些train occurrence下降也不等于允许context floor下降，更不代表自然总体或隐藏context的新保证。一般g、未冻结law、非矩形歧义或共享动态策略的凸性均未在本稿证明。

## 10. 原字依据与状态
T ae8ae423f7811f6b896e9da2039fe07a426b9b0f：evaluate_tree 148–159、strict_batch/improvement 193–214、memory builder；codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97：feedback 239–250、quality/joint_quality/fee/q32 263–290。
O 7fe646452363a4ba4cc6828d836d6ba19ef671be：固定旧admit、verify_method 517–615；W97481871a5e3907985dc8bc9cbfa88364450a4d8：cohort_metrics/law_floor_gate 510–578。这两旧源未因本文修改。
e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40：exp_negative 95–117，192-bit grid、40项、4096 rational-bit域；新未量化辅助协议尚未实现。原Q32 enclose不变。
恢复 source a0e3ab55239e754302499ba9a737d654439d9bea、decision1d846fa95630b6f50b1f3237410224ecf742d558、quality781de3db4ea14e23226ce5e933656cdaec16e2c9。本人读取后两原字，只以其固定身份/声明作起点，没有重新执行恢复或完整媒体评分。
原反馈保持242行22b640ea271654689eff02129b1089678bc1ed28与有限参数切空间稿989e4e606ab911b82bb437daacbe95710465aa78的既有条件继续有效；本文只新增上述目标/八球/对偶/有限接口。所有新branch证书、solver结果、bias实现与实际收益均待未来正常审阅/执行，未预填成功。
