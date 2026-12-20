# 原共享头的动作子集 TV 约束：560 条根层必要行

## 结论与执行状态

建议下一条小规模 upper 路线：在当前已接收的 424 变量、232E、3624F 的 inner-variance 外松弛上，只追加 560 条根层“双动作子集概率差”不等式。变量与等式不增加，F 变为 4184；原 32κ、所有 E/F、280 条根单坐标 Lipschitz、160 条 alias 等式、952 条 inner-variance cut、136 条 root tangent cut 和 424 条 unit upper 均保留。

这是对原整个 box4 共享 115/90 参数域有效的必要条件。证明不使用任何候选或其实际方差，也不依赖局部优化器收敛。当前仅完成数学与静态源准备，未执行新 LP、R、模型、AST 或 import。560 行在当前完整 catalog 系统上是否严格缩小可行域、是否降低 upper，均尚未证实。

320 条 sibling 方向已另立零 LP 冗余核验包。它们是原160条等式的正负两向，不应再次求解。本文也不把已有280条根单坐标行算作新约束。

## 1. 对任意动作子集的共同 Lipschitz 常数

五动作集合 A={0,1,2,3,4}，STOP 为4。对非空真子集 S，记

p=softmax(ell), P_S=sum_{a in S}p_a,
ell_a=(3/2)tanh(t_a), q_a=(1+11p_a)/16。

直接求导：

∂P_S/∂ell_j = p_j(1_{j∈S}−P_S)。

在 S 内的导数非负，在补集内非正，且

sum_j |∂P_S/∂ell_j|
= P_S(1−P_S)+(1−P_S)P_S
=2P_S(1−P_S)≤1/2。

因此 softmax 子集总概率与单坐标具有相同的 L∞→绝对值 Lipschitz 常数 1/2。q(S)=|S|/16+(11/16)P_S 的常数项在两个输入相减时抵消。沿 t 与 t' 的线段积分，使用 |tanh'|≤1 得

|q(S;t)−q(S;t')|≤(33/64)||t−t'||∞。                 (1)

原所有 root 的 budget=(1,0)、四 mask=1、bias 相同。固定同一个共享头时，

t_a(c)−t_a(d)=sum_{i=1}^{16} w_ai(h_ci−h_di),

且 |w_ai|≤4。故对原所有共享参数，所有 root 对同时成立

|q_c(S)−q_d(S)|≤L_cd,
L_cd=(33/16)D_cd,
D_cd=sum_i|h_ci−h_di|。                              (2)

积分路径不必是 catalog 中已有节点；共享头作为实数函数在整条路径上有定义，导数界全局成立。没有把 context 拆成独立权重，也不需要改变原90域的六边形 lift 条件。

## 2. 原 RHS 的同一性

当前 COUPLED_MATRIX.json 的 root_coupling.coefficient 已保存为33/16；其28项 pairs 保存 h16_l1 与 q_coordinate_bound。原独立 audit REPORT.json 的 rebuilt_root_pairs 保存同一28项。从原件逐字读取确认这些字段存在，未新算距离。

未来固定 producer/checker 应从原八个 root 的128个F32字作 exact dyadic 解码，重建28×16个绝对差项，逐项核这些原有有理 D 与 L。不是拿某个候选的经验差值当 Lipschitz 常数。

每一对现有10个单坐标±方向的 RHS 都须等于 −L_cd，且原 root budget/mask 必须逐字相同。若任何项不符，停止，不自行改常数。

## 3. 五动作只需新增560条行

归一化给 sum_a(q_c,a−q_d,a)=0，所以一个子集与其补集的差互为相反数。五动作的每个非空真子集都有大小1或2的代表：

- 5个单动作，两个符号，原来每对已有10条；
- 10个双动作子集，两个符号，每对新增20条。

28个 root 对共增加28×10×2=560条。对 S={a,b}、c<d、sign∈{+1,−1}，采用原 F·x≥rhs 格式：

sign·(u_c,a+u_c,b−u_d,a−u_d,b) ≥ −L_cd。            (3)

每行只有4个非零整数系数。所有 root 的 reach 为1，所以原 u_root=q_root；此处没有不同 reach 造成的除法或乘积。

加上原280个单动作行后，这些条件恰为

TV(q_c,q_d) = (1/2)sum_a|q_c,a−q_d,a|
           = max_S |q_c(S)−q_d(S)| ≤ L_cd。           (4)

如果 L_cd 很大，某些行可能无效；固定菜单仍保存全部560条，不依据数值结果挑选子集、context 或方向来制造改善。

## 4. 非蕴含结论的准确范围

给定0<δ≤1/4，令

q+ = (1/5+δ/2,1/5+δ/2,1/5−δ/2,1/5−δ/2,1/5),
q− = (1/5−δ/2,1/5−δ/2,1/5+δ/2,1/5+δ/2,1/5)。

二者均归一且正。对应 latent p=(16q−1)/11 的最大、最小坐标为1/5±8δ/11，正数比值≤21（δ=1/4时恰为21）。所以二者满足完整单节点 P21 比例域，而不仅满足非负 simplex。每个坐标差的绝对值≤δ，双子集 S={0,1} 的差却是2δ。

这证明：一般五维归一化加单节点P21加单坐标 Lipschitz，不蕴含同 RHS 的双子集界。

这不是当前原完整 P 的可行反例。它未配置剩余六个 context、全部子节点、跨 context 根行以及32项质量约束，因而不能据此声称：

- 当前560行一定不由所有旧E/F共同蕴含；
- 当前完整可行域一定严格收缩；
- 当前NDU upper一定下降；
- 原共享神经头能同时实现这组违反必要条件的q（实际上不能）。

对当前 P 的严格非蕴含，需要一份满足旧全部E/F且违反至少一条新行的精确见证，或者相关严格证书。这个菜单暂不额外开560次可行性/分离LP。一次新的NDU上界LP若给出更小的可靠dual界，只能直接证明新的更好上界；若未改善，须照实报告，不能归因于未验证的结构猜测。

## 5. 对旧全局证明链的保持

设原 occupancy 外松弛为P，新必要行定义 P_TV⊆P。任意原固定 catalog 的 box4 共享头的occupancy都属于P_TV。原32κ及质量support不变；upper仍不加入训练认证所用的δ、γ、P15强化门。

旧解析 inner variance floor ν、原根层ρ及其统一递减 D_root 在整个P上已证明，故在P_TV上仍成立。设 Vν 为已扣 inner floor、尚未扣真实根方差的两层 cubic-inverse上包络；旧证明给所有u∈P：

J_original(u) ≤ Vν(u)−D_root。

本次求解的是同一K=16切线LP在P_TV上的最大目标，若纯有理dual证明 B_TV≥sup_{P_TV}Vν，则

sup_shared J_original ≤ B_TV−D_root。              (5)

采用 min(旧已证U, B_TV−D_root)。D_inner 已在Vν的952条inner cut中，不再扣一次。17/221184是两层 variance-free切线网格误差，不是原global gap、不是此560行收益，也不应再加到一个本已覆盖Vν的dual上界。

mean 与 recursive_mean_variance 两个 profile继续报告旧已证上界及已接收的新strict lower。新LP唯一objective仍为implicit原递归NDU的外松弛，不能改成三profile平均。

## 6. 最小源改动与精确验收

以实际已正常保存的 variance-dual-transport LP_SYSTEM 为旧系统，生成新对象，不覆盖原文件：

1. 原 E232逐字有理保留；原 F3624逐字有理保留，追加(3)的560条。
2. 变量仍424，objective仍sum_{c=0}^7 U_c/8。原32quality预条件只对原行执行；新560行不做另外的缩放或右端修改。
3. 原quality行 f·x≥κ 经原 H_c=九个flow行之和、span s（常量text取s=1）变为 (f−κH_c)·x/s≥0。dual回原尺度为 z=z'/s，所有该context flow乘子 y+=κz。应逐项核全部424列及dual objective完全相等，不能仅记录“transform passed”。
4. scipy最小化−objective、Aub=−F、bub=−rhs。回原尺度后 d=Eᵀy−Fᵀz−c。z的非负投影、数值边界及记录规则沿用原已审程序。
5. 新行追加在F[3624:4184]。原unit upper仍为F[3200+j]=−x_j≥−1，j=0,…,423。令epsilon_j=max(0,−d_j)，将其加到对应unit-upper的z。逐列精确证明修复后d≥0，bound增加sum epsilon，完整保存232个y、4184个z、424个前后残差和epsilon。
6. 源的 NUMERICAL 与 CERTIFICATES 保留全部有限marginal的原binary64 hex及修复有理值。独立checker不调用solver，不导入producer，从原bundle与旧LP独立重建全部560行，再核完整双对偶与(5)。
7. 原 accepted strict三角色包的ROOT_NORMAL和RESULT按完整bytes/SHA绑定。旧lower保持有效；只用严格eligible head的lower计算[0,U−lower]，不把U−candidate的正下端叫global gap下端。

增量有理工作为128个原F32字解码、28×16个距离项、560行2240个系数；完整LP为424变量/232E/4184F，dual乘子总数4416。单文件1MiB约束保留；如完整LP序列化超过该上限，应在冻结合同前固定分片，不能在结果后删字段。

## 7. 固定的下一数值菜单与费用界

拟议一次HiGHS-ds，最多4秒、10000iter、threads1、parallelfalse；不增加模型、候选训练、R或inverse调用。沿用25CPU/40wall工作、28/43封装、RLIMIT_CPU30/31、512MiB AS、1MiB单文件、64fd、core0、45秒alarm、一个允许CPU、nice≥15。

应记录原数值返回状态、迭代数、warnings、CPU/wall、全部dual与完整manifest。原 finite source/admission/source pins都需冻结后由ROOT全文审及唯一启动。本研究目录不提供可直接启动的 PROCESS；append_root_subset_tv.py只是待接入完整producer的纯有理源片段，尚未执行或import。

若solver失败、资源不足或完整证书核验不通过，仅沿用原已证U；不能把沿用旧U写成新LP成功。即使正常求解，B_TV−D_root不比旧U低时，结果应为“新560行未提供更小已证上界”，不删case、不换目标、不增加预算重跑。

## 8. 为什么先于不同-reach McCormick

原64个物理child按160条alias等式可用32个条件law代表，但其32个reach彼此不同。对两节点，正确约束是 |ν_n/W_n−ν_m/W_m|≤L，而不是 |ν_n−ν_m|≤L·某一个reach。

一个安全的后续lift可加160个条件q变量，每个representative满足5维simplex与P21，令ν=Wq，并以McCormick四行外包。P21直接推出

q∈[6/85,16/25],  W=q_root,parent/2∈[3/85,8/25]。

其原因是 latent p 满足五维归一化及 p_i≤21p_j，故1/85≤p_i≤21/25，代入 q=(1+11p)/16 即得上述界。这里没有把 q 的比例误写成 latent p 的比例。

对W∈[l_r,u_r]、q∈[l_q,u_q]，四行是

ν≥l_r q+l_q W−l_r l_q，
ν≥u_r q+u_q W−u_r u_q，
ν≤u_r q+l_q W−u_r l_q，
ν≤l_r q+u_q W−l_r u_q。

每个原共享头可取其真实条件q作为lift，故所有这些行是安全外松弛。32个条件simplex加32E；20个P21方向/representative加640F；160个乘积加640F；160个新unit upper加160F。若只对32个不同child代表的全部496对加5个坐标±界，另加4960F。相对于旧3624F，共584变量/264E/10024F。尚未加入任何不同stage的可用非平凡耦合。

这个lift不恢复全部共同80权重/10offset结构，McCormick也不等于乘积图。全域矩形的单侧误差上限为(u_r−l_r)(u_q−l_q)/4；除以小reach后误差可能很大。用更窄reach区间可加强，但必须覆盖所有区间、取所有分支的最大upper，不能只保留某个候选附近以缩小原类。全90域的global收敛与可行lower发现仍需要另证，有限LP本身不能承诺闭合全部gap。

因此当前优先560个root子集行，是最小可实施的结构增量。是否有实际收益由固定原系统上的正常结果决定；它不替代全72节点共享参数可实现性的剩余问题。

## 9. 当前不可被新提案改变的状态

已接收 implicit lower=6101950862283476080337319/9671406556917033397649408，约0.630926931504015144896。原upper约0.6437827347073094，来源仍为独立接收的root-variance包；gap upper约0.0128558032032942675875。新研究未改变任何一个数。

peer promise_finalize_v3 对本文件第1、3、4节的核心代数给出消息审阅：常数33/16、560计数和δ≤1/4的P21例成立；未核实际catalog收紧、未执行科学，也不代表完整源码执行证书。最终文档与适配源仍由ROOT独立审阅。
