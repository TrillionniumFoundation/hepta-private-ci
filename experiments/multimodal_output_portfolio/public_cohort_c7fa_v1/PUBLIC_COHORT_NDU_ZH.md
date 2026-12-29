# 公共 cohort 的有限隐藏世界 NDU：正确递归、完整导数与受控实验

状态：数学推导与新 SOURCE_ONLY 候选合同。本文不修改 natural768 V3，也不将未来运行写成已执行结果。本任务新增模型、科学参考、H 和 Colab 实际入口均为零。

## 1. 要解决的对象

设 Ω 是有限隐藏世界集，w∈Ω 含评分所需的固定四模态目标。控制器只能取得公开历史 h；公开历史包括全部实际可见输入、此前动作、已收到的外部观测和公开预算。隐藏 world 索引、split、目标向量、target loss 不能因 evaluator 有权读取而进入 h。

令 b_h(w)=P(W=w|H=h)。同一 h 必须使用同一策略 π(a|h) 和同一计算状态。共享 θ 本身不够：若每个 world 仍把不同原始 observed feature 送入 encoder，实际可见信息仍不同，不能只改一个 cohort 标签就声称它们是同一公共历史。

当前 natural768 的 train 32 个完整 observed-feature 根均不同。在仅以这些点定义的有限经验 law 中，条件分布可以退化为点质量；每行经验函数不因此一概非法。缺失的是对非退化人口条件 law 的识别。新实验明确改变观测接口，形成非退化的有限经验 cohort，验证条件化顺序；它不保留原 completion 任务的同一个条件 law。

## 2. 时间与信息合同

有限树上每个非终止公开节点先选择动作。动作选择对控制器可见；其后经过已声明的等待 tick，再收到真正的公开反馈 Y，kernel 为 Kθ(y|w,h,a)。反馈可以为空。生成器只由 h、θ 和独立公共随机数算出的输出，不自动成为关于 w 的新观测。

停止时，完整评分 Gθ(w,h) 由 terminal assessor 实现。若采用随机终端支付的解释，支付仅在所有控制结束之后实现/披露，不可提前反馈给策略。若支付不向控制器披露，停止算子的定义就是公开条件预期评分 gθ(h)=E[Gθ(W,h)|h]。在本合同的零额外停止等待下，两者给出相同停止值；不能把未公开的 G 当作中间 public state。

本离散 NDU 合同的顺序是：先在公共历史下聚合隐藏世界及真实反馈的 continuation，对该动作施加 Φ，再按当前公开动作策略混合或取明确的公共 Bellman max。它不替代连续 BSDE 极限、真实物理反馈 law 或 learned critic 一致性证明。

## 3. 一般有限反馈递归

令
pθ(y|h,a)=Σ_w bθ_h(w)Kθ(y|w,h,a)，
bθ_{hay}(w)=bθ_h(w)Kθ(y|w,h,a)/pθ(y|h,a)。
只对正概率、支持固定的 history 规定后验。固定零质量 history 不进入目标；依赖参数而穿越零质量的边界需另作方向/非光滑分析。

记 E=exp(κ)，Φκ(m)=4Em/[4+(1−E)m]。要求 κ≥0，所有评分和递归值位于 [-4,0]。κθ(h,a) 是等待开始前由公共历史确定的 clock；隐藏 world 特有、尚未公开的 duration 不能直接塞进单一 Φ。

终止与 continuation 为
gθ(h)=Σ_w bθ_h(w)Gθ(w,h)，
mθ(h,a)=Σ_y pθ(y|h,a)Vθ(hay)，
Qθ(h,a)=Φ_{κθ(h,a)}(mθ(h,a))，
Qθ(h,STOP)=gθ(h)。

给定公开随机策略，Vθ(h)=Σ_a πθ(a|h)Qθ(h,a)。本合同在该 action 的等待之前实现动作随机性，因此 π 混合位于各 action 的 Φ 外。不同随机化时点需要不同的明示合同。

公开最优 benchmark 是 V*(h)=max_a Q*(h,a)：先构成公共条件 Q，再 max。E_w max_a Q(w,a) 属于看得见 world 的另一控制器。normalized log-sum-exp 也须作用于已条件化的公共 Q，并说明其 entropy/KL 正则目标；它不等于任意实际 actor 的 ΣπQ。

对两 world 的动作收益 (-1,-3)、(-3,-1)，各半且 h 相同，公共最优为 -2，逐 world oracle 为 -1。逐 world 的有限温度 normalized softmax 仍高于 -2，不能据此称为合法公共最优控制。

## 4. 生成动作不等于取得信息

若 Y=Fθ(h,a,U)，U 给定 h 后与 W 独立，则 Kθ(y|w,h,a) 对所有 w 相同，Bayes 更新给 bθ_{hay}=bθ_h。动作本身也不更新 belief：公共 πθ(a|h) 在 Bayes 分子分母中约掉。

这不表示 law-changing derivative 为零。Dπ 仍在 V=ΣπQ 中出现；它只是不应在同一 action-conditioned posterior 中再算一次。

若生成器输出随 θ 连续移动，可用固定支持的公共 seed u 索引树，把输出放入公开状态的可微更新 Fθ。不能把移动的 Dirac 位置假装成固定类别概率再编造 score。真实外部反馈或明确的主动观测动作实际读到新数据，才有 world 相关 likelihood。

本次候选没有真实新反馈；refine/decoder 只改变公开计算状态，hidden targets 留在 assessor。整个 episode 的 world law 始终是根 cohort 的固定均匀 law。

## 5. 完整共享参数导数

D 表示沿参数方向的全导数，包含公开内部状态对 θ 的变化。假设有限 tree/support 固定、各函数 C1、被考虑的 history 有正分母，所需域条件成立。

若 qθ_h(w) 是未归一化 world likelihood，
Db_h(w)=[Dq_h(w)−b_h(w)Σ_u Dq_h(u)]/Σ_u q_h(u)。
在各项正时，也等于
b_h(w)[D log q_h(w)−Σ_u b_h(u)D log q_h(u)]。
公共 action policy 的 likelihood 在 posterior 中抵消，world-dependent observation likelihood 不抵消。

一次反馈满足
Dp_y=Σ_w[(Db_h(w))K_y(w)+b_h(w)DK_y(w)]，
Db_{hay}(w)=[D(b_h(w)K_y(w))−b_{hay}(w)Dp_y]/p_y。

终止与 continuation 导数为
Dg=Σ_w b_h(w)DG_w+Σ_w(Db_h(w))G_w，
Dm_a=Σ_y p_y DV_{hay}+Σ_y(Dp_y)V_{hay}。

设 d=4+(1−E)m，Q=Φκ(m)，
A=∂Φ/∂m=16E/d²，B=∂Φ/∂κ=Q(1+Q/4)，
DQ_a=A_a Dm_a+B_a Dκ_a。
不能用 AΣpDV 取代此式而丢掉 DP 或 Dκ。费用若依赖 θ，导数必须保留在 DG 中；内部 duration 与外部 utility clock 各自存在的依赖都要求导。

公开随机策略的总导数为
DV=Σ_aπ_a DQ_a+Σ_a(Dπ_a)Q_a。
π=softmax(ℓ) 时，actor 部分为 Σ_aπ_a(Q_a−V)Dℓ_a；共享 θ 仍同时改变其实际连接的 encoder、initializer、rates、readout、belief 和 clock 路径。

一般 root law λθ 给 DJ=Σ_cλ_c DV_c+Σ_c(Dλ_c)V_c。本次 λ=1/4、b=1/8、无反馈 K、固定 κ，故 Db=DP=Dκ=Dλ=0 是合同的真实特例；Dπ 与模型状态/terminal 导数保留。本实验不声称验证非零 Db、DP 或 Dκ。

max 在唯一最大 action 处的局部导数是该 DQ；平局处的一般方向导数是活跃 action 中最大的 DQ[v]，不能任意选一个固定线性梯度。固定温度 log-sum-exp 则有自己的平滑导数与正则目标。

## 6. 无新反馈共同 law 下的递归 Jensen 比较

定理要求同一 θ、同一公共状态/动作图/π、共同 world law，没有改变 belief 的真实新反馈，且各 world 的 clock 相同并公开。它不能直接比较分别训练出的不同 θ。

令 T_i(w) 是节点 i 立即停止的逐 world terminal，累计费用已在其中。末层 R_j(w)=T_j(w)，C_j=E_bT_j，所以 Δ_j=E_bR_j−C_j=0。向前递推：
R_i(w)=π_i0 T_i(w)+Σ_{a≠0}π_ia Φκia(R_child(w))，
C_i=π_i0 E_bT_i+Σ_{a≠0}π_ia Φκia(C_child)。
R 是 row-first 递归，C 是正确公共 cohort 递归；terminal utility 和 actor 相同，仅隐藏 law 与 Φ 的次序不同。

**定理。** 所有公开节点均有 Δ_i≥0。

**证明。** 末层成立。若 child 的 Δ≥0，则
E_bΦ(R_child)≥Φ(E_bR_child)≥Φ(C_child)。
第一步由 Φ 在 [-4,0] 上凸，第二步由单调性及归纳假设。STOP 的期望恰等于 cohort STOP，其余权重非负，求和得到结论。κ=0 时 Φ 为恒等映射，所有 gap 均为零。证毕。

两条递归使用同一合法公共 actor，不是 hidden-oracle 策略比较。较大 row-first 值来自另一个非线性评价顺序，不能仅以值更大认定其策略更好。

## 7. 可计算的方差 gap 传播

E=exp(κ) 时，
Φ''κ(y)=32E(E−1)/[4+(1−E)y]³。
其半曲率在 [-4,0] 上满足
lκ=(E−1)/(4E²)，uκ=E(E−1)/4。
由二阶余项或强凸/光滑界，
lκ Var_b(Y)≤E_bΦκ(Y)−Φκ(E_bY)≤uκ Var_b(Y)。

记 σ²_child=Var_b(R_child)。利用 Φ'∈[exp(−κ),exp(κ)]，逐 action 分解
EΦ(R_child)−Φ(C_child)
=[EΦ(R_child)−Φ(ER_child)]+[Φ(ER_child)−Φ(C_child)]，
得到
Σ_aπ_a[lκa σ²_child+exp(−κ_a)Δ_child]
≤Δ_i≤
Σ_aπ_a[uκa σ²_child+exp(κ_a)Δ_child]，
和仅取非 STOP actions。

从叶端 L_j=U_j=0 定义
L_i=Σ_aπ_a[lκa σ²_child+exp(−κ_a)L_child]，
U_i=Σ_aπ_a[uκa σ²_child+exp(κ_a)U_child]，
则归纳得 0≤L_i≤Δ_i≤U_i。这是共同 b 下 row continuation 的 population variance，不是 unbiased sample variance，也不是跨不同 public histories 随意混合的 variance。

这些数值可从同一保存的 world terminals、公共 actor 与递归节点算出，无需额外模型 forward。κ>0 时，若可达边有正 action 权重及正 world variance，根下界可以严格为正。

E=2、Y=-1/-3 各半时，Φ(EY)=-8/3，EΦ(Y)=-88/35，gap=16/105。此 fixture 已在 observability_control_v1 固定；本任务不重跑那个参考。

浮点候选记录 gap/L/U/variance，并以预声明 2e-12 容差检查数值一致性。这不是 interval certificate；若失败，保留原数值，不调整容差重跑。

## 8. 单侧目标误差的 regret 转移及梯度边界

在同一可行参数类 Θ 中，若所有 θ 都满足
0≤J_row(θ)−J_cohort(θ)≤ε，
且 θhat 是 row 目标的 η 近最优点，即 J_row*−J_row(θhat)≤η，则
J_cohort*−J_cohort(θhat)
≤J_row*−J_row(θhat)+[J_row(θhat)−J_cohort(θhat)]
≤η+ε。
上确界足够，不需要最优点存在。单侧界给 ε+η，不是通常双侧误差的 2ε+η。实际候选的32步 SGD不提供 η 证书，因此不能把这个定理写成已获全局 regret 保证。

小的值 gap 不自动给小的梯度 gap。例如 δ(θ)=ε[1+sin(nθ)]/2 始终在 [0,ε]，但导数最大 εn/2。对固定 b/κ、可微 Yθ，可另外写
D[EΦ(Y)−Φ(EY)]=E[(Φ'(Y)−Φ'(EY))DY]，
从而以 2uκ sqrt(Var(Y)) sqrt(E|DY|²) 控制局部 Jensen-gap 导数。其使用了额外 sensitivity 信息；多层还需传播 child 梯度差，变化的 law/clock 还要加入 Db、DP、Dκ。不能从保存的 variance gap 单独认证全部参数梯度误差。

## 9. 与旧证明的接合

MODEL_ERROR_ZH 比较需要共同公开状态、policy class 和 law。一边条件化、另一边逐 world 施加 Φ，即使 terminal 数值完全相同，算子仍不同，不能把它称为一个已经为零的 terminal fitting error。

在共同公共树上，Φ 的 state Lipschitz 常数≤exp(κ)，且 |∂κΦ|=|Q(1+Q/4)|≤1。用 TV(P,Q)=sup_A|P(A)−Q(A)|，有保守局部界
|Q−Qhat|≤exp(max(κ,κhat))[Σ_y p_y|V_y−Vhat_y|+4TV(p,phat)]+|κ−κhat|。
STOP 另加 terminal/belief 误差；若 policy 改变，再加 4TV(π,πhat)。这不能跨越未声明的信息接口改变。

MONOTONE_SCHEME 的小步接口是 κ=βh 时
EΦκ(Y)−Φκ(EY)=βh Var(Y)/4+O(h²)。
隐藏 uncertainty 若 Var(Y)=O(1)，逐行替换是 O(h) 局部误差，不是同一 generator 所需的 o(h)。只有另有 Var(Y)=O(h) 等条件才可能降为 O(h²)。

一般 NDU 敏感度需要完整条件 law 与 shared-parameter 导数；entropic partition 的特殊无偏形式不是本 Riccati/cohort 递归的通用替代。先随机估计 m 再套 Φ 通常有 plug-in bias；本候选完整求和八 world，避免该特定估计问题，不由此得到人口一致性或全局最优。

## 10. mode-only 受控任务与不可识别方向

使用原 c7fa/173987 私有 bank 的八个 train worlds；历史八个 eval worlds 仅作终态观察。定义公共粗化 C(x_o)=o，完全丢弃原 observed feature。公共输入是模态提示 o 与固定 dense 模板 t_j=(-1)^j a，其中 a 是 1/sqrt(768) 的已固定 binary64 值：
a=float.fromhex("0x1.279a74590331dp-5")。
768-word little-endian 模板为6144 B，SHA256 6d211f30bf7092445ecfd1a8ebca273c4a1a489ac2c35297fd4fdf1bdd70b170；f64 norm²为1.0000000000000002。此身份计算只构造公开常量，不读取私有数据或模型。

原模型实际输入 [4,4,768] 的第 o 行仅 slot o 为 t，其余为零；observed=[0,1,2,3]。模板不取训练均值、feature hash、world index 或 label。这是“模态提示的隐藏三模态分布重建”任务；o 只决定公共提示和不计分模态，不能称已经给了模型原自然 observed 向量。

根 o 各概率1/4；给定 o 的 train world law 为八 context 各1/8。每公开根只构造一张 state/actor/decoder 图，assessor 将同一预测与八 world 比较。目标数组不作为 original enumerate 的参数。终值仍为每 world 的 G=-s/(1+s)−depth/64，s为隐藏三模态 SSE 的平均。先计算每 world 的 bounded utility 再平均；L(mean SSE) 与 E[L] 是不同目标。

即使 dense 模板使很多梯度坐标非零，它也只激发每个 encoder 的一个输入方向。任意 ΔW t=0 的扰动不改变输入投影；仅四个 encoder 矩阵就至少有4×12×(768−1)=36816个这样的不可识别方向。bias、embedding及后续重参数化还可能有额外不唯一性。126118是实际参数计数，不是可识别参数数，更不是已验证每个方向的 derivative。该科学边界写入候选报告，不用 dense 代替 identifiability 证明。

## 11. 三个 arm 与固定训练

arm 为 cohort_ndu、cohort_risk_neutral、row_first_ndu。同一原 InitialStatePortfolio body，D768/W12、29张量/126118参数；固定 seeds2801/2802；readout weight/bias 各仅除以 sqrt(768) 一次，三个 arm 同 seed 初始内容必须相等。

每 arm 32次全批更新。每次一张 B4 公共 graph，对train八 world完整评分；学习率1/64，全梯度L2 cap1，无weight decay、早停、checkpoint选择。κ=1/16、fee=1/64；RN训练κ=0。各实际forward同时观察三种目标，以便做同参数比较；五个actor的导数全部保留。末步fold不放进本候选，以隔离条件化顺序。

三个arm的model schedule相同；不同scalar objective的反向计算仍可能不同。每seed只对共享初值做一次public forward，由同一输出分别评分train/eval law；六个最终模型各做一次同样观察。历史eval不进入更新、cohort选择、模板、阈值或seed选择。同参数下两个split的actor实际就是同一forward的原输出。

## 12. 固定计划、结果与失败

计划为6初始化、192更新、192训练F/B、2共享初始观察F、6最终观察F，共200F/192B。B4原enumerate有114个Linear calls，共22800。每行weight MAC1613701，前向1290960800；反向input/weight MAC reserve2478644736；前向bias adds52100000。

每split assessor实际算4cohorts×8worlds×21paths×4modalities×768=2064384个squared-error cells，再排除提示模态。192次训练评分加16次初始/最终split评分，共429391872 cells。per-modality报告复用同一误差张量；variance/flow/reduction/hash/JSON另计，不藏为零。

公共prediction载荷2064384B；单split broadcast residual16515072B，不是Torch RSS实测。新owner另冻绝对期限、内存硬帽、create-only输出与失败prefix。拟上限为外层1800s、内层绝对1680s、2GiB、CPU100、Torch单线程、112MiB正常输出+16MiB失败保留；旧H授权和实际结果不自动转用到本候选。

保存实际actor logits/logs、path law、逐world path MSE/L/G、cohort terminal、递归nodes、variance/gap/L/U，以及参数/grad pins；初始/最终完整f64le权重独立保存。完整world记录是私有产物，普通Git只放获授权的源码、身份与聚合结论。

任一源/数据/参数/概率/域/计数/数值bound检查失败停整个任务，保留参数、partial grad、proposal和应用prefix；不换seed、加steps、改template/容差或扩帽重跑。完成不要求任一arm有正gain。训练32步并不提供全局η近最优证书。

### 12.1 同源训练均值STOP基线

候选另计算一次无需模型入口的训练均值预测器。四模态各768个坐标由八train worlds取均值，拟合标量项24576；16个train/eval worlds的四模态误差各只算一次，共49152个squared-error cells，再供四cue复用。该predictor不读当前world索引或split决定输出，策略固定STOP，故是合法公共比较项。它的bounded-loss最优性不由平方均值性质推出。

原readout可用weight=0、bias=各模态train mean表达这个常量预测；纯STOP属于公共策略单纯形边界。32步网络优化未达到该已知可行比较点时，不能把arm差异全部解释成更好的portfolio控制。固定κ还会影响梯度尺度和有效步幅；这些属于优化诊断，需要完整轨迹和独立后继对照。

## 13. joint-clock 与后续真实反馈

main26b5b860…的joint_clock图四rates读同一prestate并同时推进四模态，可承载单公共cohort状态；但W12的feature维114/initializer输入16，与原顺序图109/12不同，不能无声复用actor/rates/initializer权重。

joint-clock的q是确定性服务份额，不是categoricalπ；导数通过service、internal state、terminal传播。外部κ/fee若依赖q，要额外保留Dκ/Dfee。q=0或idle仍实际算四rates，逻辑服务不等于真实MAC。

固定horizon、无外部反馈、总clock固定的确定性路径满足半群化：
Φκ1∘…∘ΦκH(g)=ΦΣκ(g)。
每个独立可控cohort的最优terminal g与RN相同；共享θ跨cohort会改变权衡，不能把它说成已验证的随机反馈投资组合效果。非线性HCSN未来质量也不会自动满足continuous allocator的仿射漂移/二次目标/正曲率QP条件。

未来若加入实际读取另一个保存输入粗码的观测动作，可明确其world-dependent kernel和公开posterior；它是主动观测的新合同，不能把hidden loss作为无成本“生成反馈”。静态粗码可以形成非退化posterior，但Db仍可能为零；验证非零Db/DP需要另冻可微observation/law model、固定支持/正概率条件，不能通过任意调 evaluator world权重来改善目标。本次uniform8world不声称完成这些验证。

## 14. 原件索引与范围

相关原件：observability_control_v1 bundle e6a3cccea96f8e3e993a687e5023d2aa150ba8c3；MODEL_ERROR_ZH cdcbcac937935a9b19d4790d347e46baad4b6389；MONOTONE_SCHEME_ZH cdf248bfeaa52561dc4168947aa91e4fe59fec3b；原InitialState model440f9e61fc361c7fbbea7e62c03d90b62a0df59d；natural768V3 fe705ef47e7cc9512872ecf3961af6e5826e88e5；末步支配证明ed11c5faa61f1265aeb7ae886c5a24172b7f5988及peer6ef1033f140490d91174354db906623f52d320f6。

cohort、template、三arm和更新超参数在收到natural768新结果之前已选定。随后Root报告原natural开发结果，明确要求加入同源训练均值STOP基线；本候选依该新指示加入该基线，不改三arm或更新预算。这是公开记录的后继开发设计，不称新独立确认。新候选不改变已完成的原实验。
