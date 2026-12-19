# 从有限经验 joint law 到总体动态价值：条件、界与反例

状态：新理论与未执行的解析检查计划；不改 e8732f21 的 Rust 三源，不新增样本、训练或旧门重跑。
本页补“经验求值正确”与“真实政策价值受控”之间的统计条件，不把它们合并成一个成功状态。
外部来源限原始论文 [H,F,W]；面向当前接口的常数、反例与组合式均在下文证明。

## 1. 当前接口已有与尚缺的对象

当前 count/N Rust 模块从不可变 JointWorldModelV1 查询同一 (state,action) 的联合原子。
若原始 N 行确为所需 law 的独立重复观测，合并同 (next_state,outcome) 的计数不改变任何经验均值。
但 sample/evidence ID 唯一、模型 digest、count 总数和 immutable target 都不证明 IID、无选择偏差或总体支持覆盖。
N≤16,384、联合原子 K≤1,024 是表示/工作上限，不是有效独立样本量的证明。
同一轨迹的多次访问、复制/增强样本、共享 seed 和依据 outcome 决定的保留/停止，不能直接按 N 个 IID 样本计。

固定节点的真正条件 law 记 P，联合变量 O=(r,S')；固定 η>0、共同信息态/合法动作及净 reward 单位。
完整 continuation C 必须在 P 的全部可能后继有定义。当前有限 state→F64 表本身只定义已列状态。
未见 state 不可默认 C=0；必须另有覆盖完整有限命名空间的合同，或冻结全域函数/带界的扩展。
原 r 若只是实际 reward 的 Q32 表示，还须另计上游表示误差；模块内 raw→F64 精确不消除它。
当前模块的 numerical_error_bound 与 population_error_bound 都是 None；本页不将它们改成数值或 accepted。

声明的实数对象是
\[
 X_C(O)=r+C(S'),\quad Z_P(C)=E_P e^{-\eta X_C},\qquad
 B_P C=-\eta^{-1}\log Z_P(C).                                      \tag{1}
\]
费用已在 r 中只记一次。一般递归 g_y/g_z 的算子不由式(1)定义，见第7节。
state 是连续 latent 的离散 label 时，先固定 label 的共同解释与信息损失界；StableId 类型不意味着无损有限状态。

## 2. 为什么经验 TV 不是可用总体误差

采用 TV(P,Q)=sup_A|P(A)−Q(A)|。若 P 无原子、经验 Q_N 的有限支持为 A_N，则 P(A_N)=0、Q_N(A_N)=1，故 TV=1。
该结论对每次样本实现成立，与 N 大小无关。弱收敛、频率守恒或训练 atom 拟合都不改变它。
只有对真正有限、完整、事先声明的类别投影，才可能用频率界控制那个投影的 TV；投影/编码误差另计。
仅匹配 reward 与 next-state 两个边缘也不足；既有配对测试已有相反风险的例子，本页不重复运行。

直接的自适应反例：S~Uniform[0,1]，r=0，观察 D_N={S_i} 后选择 C_D(s)=1{s∈D_N}。
经验 CE=1，而真实 C_D(S)=0 几乎处处，所以总体 CE=0，误差恒为1。
“冻结并 hash”这个数据选择出的表不修复统计依赖。此 C_D 非 Lipschitz；
后文若用 Lipschitz 类，须有事前统一常数，不能训练后任取随 N 爆炸的常数。

## 3. 最直接可用路线：冻结 payoff 的独立校准

先条件于训练/模型选择信息 F；η、完整 C、节点、reward 合同、总体界 l≤X_C≤u 及 N 对 F 可测。
之后取得 O_1,…,O_N，在给定 F 后 IID~P；N 不依据这批 outcomes 的中途结果决定。
l,u 必须是真实总体范围，不是样本 min/max，也不能仅由已接收的 FixedQ32 rows 推出。
设 D=u−l，a=exp(−ηD)，Y=exp[−η(X_C−l)]∈[a,1]，m=E Y，mhat=N^-1ΣY_i。
对 M 个与该校准银行独立的冻结 target，令
\[
 t_N=\sqrt{\log(2M/\delta)/(2N)},\qquad s_N=(1-a)t_N .
\]
以至少1−δ的联合概率，
\[
 |mhat-m|\le s_N,\quad
 |B_P C-B_{Q_N}C|\le
 b_H:=\min\{D,\eta^{-1}\log[1+(e^{\eta D}-1)t_N]\}.                 \tag{2}
\]
各 target 可用自己的 D、η；共同 t_N 仅用于有限 union。不同 N 可分别分配 δ_j，Σδ_j≤δ。

**证明。** 有界 Z∈[a,b] 的 log-MGF 二阶导是倾斜方差，至多 (b−a)^2/4。
在0处中心化并积分两次，log E exp[λ(Z−EZ)]≤λ²(b−a)²/8。
独立相乘、优化 Chernoff λ 给单侧 exp(−2Nt²)，两侧与 M 个函数 union 得首式 [H]。
m、mhat 都≥a，所以 max(m,mhat)/min(m,mhat)≤1+s_N/a；取 log/η，且两 CE 都在[l,u]，得(2)。
这是固定函数期望的保证，不是完整高维 P 的 TV 保证。证毕。

同事件上更紧的数据相关区间为
\[
 m_-=\max(a,mhat-s_N),\ m_+=\min(1,mhat+s_N),\qquad
 B_PC\in[l-\log(m_+)/\eta,\ l-\log(m_-)/\eta].                    \tag{3}
\]
Rust point value 不是已验证的精确经验 CE。另有 |computed−B_Q C|≤b_num 时才可向外加 b_num；
缺该界时，统计定理仍成立，但 computed endpoint 不能充当严格总体 endpoint。

当 η→0，b_H→min(D,D t_N)；仅在 t_N≤1 时等于 D t_N。固定 D、要求 b_H≤ε<D，一个充分样本条件是
\[
 N\ge\frac{\log(2M/\delta)}2
 \left(\frac{e^{\eta D}-1}{e^{\eta\epsilon}-1}\right)^2.           \tag{4}
\]
它显式但保守；大 ηD 使其昂贵，不能将这个 e^{2ηD} 充分量级称为最优下界。
低方差情形可另用适用的 empirical-Bernstein/精确有界区间；选择和联合置信预算仍须固定。

### 3.1 风险范围造成的必要信息障碍

令 P_0 的 reward 总为 D，P_p 的 reward 为0（概率p）或D（概率1−p）。
样本全为 D 时，两者的原数据相同；但
\[
 CE(P_0)-CE(P_p)=\eta^{-1}\log[1+p(e^{\eta D}-1)].                \tag{5}
\]
固定 ηD=16log2，p=1/(2^16−1)，差为 D/16。
N≤16,384 时，全好样本概率 (1−p)^N≥1−Np≥49151/65535>1/2。
因此确定性程序若在这份全好记录上给出排除 D−D/16 的窄区间，在 P_p 下失败率>1/2。
这不是自然 law 的断言，而是仅靠 N 上限与 bounded rewards 无法统一排除稀有坏结果的证明。
让这种“全好记录上的排除”有失败率≤δ，必要条件为 N≥log(1/δ)/[-log(1−p)]。
无总体下界或指数尾矩时，极小概率的任意大负 reward 还能使 CE 任意差；有限样本 extrema 不能解决它。

## 4. 自适应 target：有效处理与当前容量内的反例

1. **外层冻结后独立校准。** 先固定完整 C、policy/generator/encoder、η和任务，再取新银行；条件化 F 后用(2)。
2. **固定有限或统一函数类。** 预先 M 个候选共用银行并 union，随后选择仍有效。
   若 C 类有固定 sup-norm ε-net、大小 M，且整类与 net 的 X 都满足同一范围，则
   \[
   \sup_C|B_P C-B_{Q_N}C|\le 2\epsilon+b_H .                     \tag{6}
   \]
   entropic 对 continuation 是1-Lipschitz；分别连接 C→net→C 即证。
   参数个数不是 M 的替代；须给参数域、全状态范围及参数→payoff 的统一连续性界。
3. **统一 law 事件。** 已验证 W1(P,Q_N) 半径，且整类 C 有共同 Lipschitz/范围界时，第5节同时覆盖数据选择出的 C。

交叉验证的名称不保证独立：C 若用了当前校准 fold，或模型选择间接读取它，(2)不能直接用。
逐层独立银行只在 C_next 对当前银行条件独立时有效；节点间可依赖，只要每个条件尾界确实成立。
子 critic 若通过父银行生成的节点位置间接依赖父数据，也须审查，不能按文件分组宣称 split。
可按此前信息选择新节点/冻结函数，再取固定 N 个新条件样本并分配 δ_j。
看到结果后扩大 N、条件于随机访问次数 n、或反复改 target，需对 n/target 额外 union 或 anytime-valid 界。
off-policy 银行也不自动来自目标 P；重要性权重/覆盖/方差须另证，当前 count/N 模块没有该加权接口。

**容量内精确反例。** 真 S 均匀于16,384个 StableId，r=0，N=1,024 原始行 IID，η=1。
每个实现至多1,024个 joint atoms，符合当前模型上限；完整 target 也恰在16,384条上限内。
看完样本令 C_D(s)=1（seen），0（unseen）。经验 CE=1；seen 真质量 q≤1/16，所以
\[
 CE_P(C_D)=-\log[1-q(1-e^{-1})]\le-\log(15/16)
 =\log(16/15)<1/15 .
\]
每个实现误差均>14/15。target 完整、有限、有总体[0,1]界且冻结后不可变，问题只在数据依赖。
若误把它当 M_targets=1 的事前固定 target，δ=1/20，由 log40<4、e<3 得 t_N<1/16、b_H<log(9/8)<1/8。
错误用法对所有样本都失败。本页未实例化/运行反例。
离散0/1 metric 下这些 C 都1-Lipschitz，但 W1=TV≥15/16；合法 W1界不会给它小误差。

## 5. Lipschitz/Wasserstein 路线：统一性需要几何条件

固定 joint metric ρ，证明相关真/经验支持中 X_C 范围宽≤D，
|X_C(o)−X_C(o')|≤L_Xρ(o,o')。support、metric、D、L_X 均须在校准前固定或由适用统一事件覆盖。
若 ρ=|r−r'|+d(S',T')，C 对 d 为 L_C-Lipschitz，可取 L_X=max(1,L_C)。
W1(P,Q)≤w 时，
\[
 |B_PC-B_QC|\le b_W(w):=
 \min\{D,\eta^{-1}\log[1+\eta L_Xe^{\eta D}w]\}.                 \tag{7}
\]
**证明。** f=exp[−η(X−l)] 的 Lipschitz 常数≤ηL_X。
任一 coupling 给 |P f−Q f|≤ηL_X Eρ；取 inf，再用两 partition≥exp(−ηD) 与第3节 log-ratio 式。证毕。
D,L_X 对整类统一时，(7)同时适用于自适应选择的 C，无需为这一步逐 C union。

当前 StableId 表没有 metric 或未见 state 的 C；须由外部冻结的信息态/embedding 合同补齐。
有限表相容条件为 |C_i−C_j|≤L_Cd(s_i,s_j)；上下延拓
sup_i(C_i−L_Cd(s,s_i)) 与 inf_i(C_i+L_Cd(s,s_i)) 给可能 extension 的包络。
选其中一个作 target 必须明确冻结；不能将任意 extension 冒充原有 continuation。

### 5.1 显式、保守的有限样本半径

已知支持直径≤B，预先固定 K 个可测 cell、各直径≤r。
对每个 cell 子集用单侧有界均值不等式，union 2^K 个子集得
\[
 TV(P_{\rm cell},Q_{N,\rm cell})\le
 t_K:=\min\{1,\sqrt{(K\log2+\log(1/\delta))/(2N)}\}.
\]
同 cell 可匹配质量为1−TV、成本≤r；余量成本≤B。因此
\[
 W1(P,Q_N)\le w_{\rm grid}:=\min\{B,r+B t_K\}.                  \tag{8}
\]
这控制完整 joint metric 的运输误差；连续空间 TV 仍等于1，两者不矛盾。
事后选 grid 需相应 union/统一分析，不能取最小半径却只付一次 δ。
[0,1]^d 的 l_infinity metric 中，B=1、每轴m格给r=1/m、K=m^d。
要使(8)≤ε，可事前取 m≥2/ε、N≥2(Klog2+log(1/δ))/ε²。
此单尺度充分式不宣称最优；[F]给更好的、仍依赖维数/矩条件的经验 Wasserstein 界。
[W]刻画覆盖/内在维数；latent 向量宽度既不证明低维流形，也不提供这些常数。

### 5.2 不依赖估计方法的下界

P 为 [0,1]^d 均匀 law，Q 任意支持点数≤N。取 r=1/[2(2N)^{1/d}]。
N个 l_infinity 半径r球总体积≤N(2r)^d=1/2，至少一半P质量距Q支持≥r；所以
\[
 W1(P,Q)\ge r/2=\frac1{4(2N)^{1/d}}.                            \tag{9}
\]
N≤16,384、d≥16时，下界严格>1/8；若只能存K≤1,024个不同atom，还可在(9)代K。
这是允许的高维 law 反例，不是实际 latent 几何测量；它阻止对任意高维总体承诺很小 W1。
它不阻止单个冻结 payoff 用(2)得到较紧界：一个期望与整类 Lipschitz 函数需要不同信息。

## 6. 跨节点与真实 policy 的结论

继承既有充分信息态、共同合法集合、完成/STOP/预算/time/reset 合同 [I]；本页不重证现实encoder充分。
真固定η entropic backup B_k^u C=CE(r+C(S')) 单调且 sup-norm 1-Lipschitz。
u为 action lottery 时使用对应 joint action/outcome law，一般不是Σp_a CE_a。
有限动作各自CE误差≤b时，其partition逐项乘法夹界经任意相同概率的正和仍成立，故共同误差也覆盖任意这种lottery。
真实连续物理allocation改变kernel，不自动属于这个有限action混合结论。
对同一π或同一可按状态拼接的合法控制集取sup，1-Lipschitz性保留。
mask、generator/encoder或目标改变时，使用各自真实P并回到共同信息态，不直接转移旧银行。

设本次冻结critic C的全部相关(k,s,u)同时满足
\[
 |\widetilde q_k-B_k^uC_{k+1}|\le e_k,\quad
 |C_k-\sup_u\widetilde q_k|\le b_k,\quad
 0\le\sup_u\widetilde q_k-\widetilde q_k^\pi\le\tau_k,\quad
 \|C_H-G\|_\infty\le e_H .
\]
e_k包含选定统计界b_H、b_W或(6)，另加数值、表示及其它已验证偏差；相同误差不重复计算。
有限且完整的节点可分配δ_j、Σδ_j≤δ；连续域须uniform界或覆盖延拓，不可只核访问点。
令E_H=e_H、E_k=E_{k+1}+e_k+b_k，则联合事件上
\[
 \|C_k-V_k^*\|_\infty\le E_k,\qquad
 0\le V_0^*-V_0^\pi\le2E_0+\sum_{k<H}\tau_k .                  \tag{10}
\]
**证明。** 一步critic残差≤e_k+b_k，以真Bellman的1-Lipschitz性反向归纳。
实际π的一步残差绝对值≤e_k+b_k+τ_k，同样递推并相加。只需冻结C上的统计事件 [I]。
初始任务分布/encoder若随机，作为共同初始算子另校准；不能混同平均prompt CE与joint-root CE。

共享85/90网络一般不能按状态拼接；(10)只对其真实τ有效，不能代入未实现的逐点greedy。
另一合法结论：若预先固定共享类中每个π都统一有|J_P^π−Jhat^π|≤E，
且训练确得经验类的全局ε_opt近优解，则sup_πJ_P^π−J_P^{πhat}≤2E+ε_opt。
三角不等式即证；局部驻点和较小训练loss不提供ε_opt，也不提供这个统一评价事件。

只验证两份完整冻结policy的改善更弱也更实际：分别校准policy-evaluation残差，
E_k^j=E_{k+1}^j+e_k^j+b_k^{j,eval}，终端另有e_H^j，则
\[
 J_1-J_0\ge C_0^1-C_0^0-E_0^1-E_0^0 .                         \tag{11}
\]
根差随机估计时以有效下置信界替换其差，联合分配δ；仅右侧>0才支持这对真实候选改善。
固定η终端entropic子类也可直接用独立完整rollout的净总收益校准根CE；须证明可展开且给总收益范围。
同一rollout的多个transitions不是独立根样本。一般递归NDU不自动可如此展开。
这些验收不要求共享网络全局最优，但仍要求真实采样、总体范围、数值界和域覆盖。

## 7. 一般递归NDU：只替换正确的统计项

已有implicit公式y=μ+Δg(y,z)、z=E[XW]/Δ的稳定误差为[I]
\[
 e_{\rm op}\le(e_\mu+\Delta L_z e_z+\Delta e_g+
 \widehat G e_\Delta+\rho)/\kappa,\quad\kappa=\inf(1-\Delta g_y)>0 . \tag{12}
\]
校准对象是X和XW/Δ的联合函数类，不仅是X或(r,S')的两个边缘。
若总体|X|≤M、|W_j|≤b_j，可给各坐标Hoeffding半径2Mb_j t_N/Δ；
同时事件须把全部坐标纳入union或δ分配。L_z按欧氏范数定义时，e_z应取sqrt(Σ_j radius_j²)，不能仅代单坐标半径。
W=√ΔU时表现为Δ^-1/2放大。Gaussian W无界，不可照搬bounded公式。
须另有尾矩/截断误差、回归中心化和Gram条件；当前Rust predictor不含W，不能替它补造e_z。
单调性、根存在和有效域须属于真正参照离散算子；Gaussian Euler负权问题仍在。
采用已证单调的有限facet/tilted solver，也须校准加权numerator、normalizer与正分母下界，另计scheme一致性误差。
固定有限facet/函数类可以union；无界exponential tilt不能凭观测最大值使用Hoeffding。
真参照Lipschitz常数L_k时，(10)(11)递推变为E_k=L_kE_{k+1}+e_k+b_k，
τ_j乘以前面L_i的积[I]。一般g不自动L=1，更不能用统计准确性弥补比较定理缺失。

## 8. 最小可验收计划与当前结论

当前API最接近闭合的路线：外部先冻结完整payoff/节点语义和总体范围，提供固定N的独立条件校准银行，
保留原行count来源，另给数值界，再按(2)(3)接固定critic残差。它不要求估计高维总体TV。
复用同银行适应多个critic时，选择有限/覆盖函数类或真实metric/覆盖证明的W1事件，不只更换target digest。
必要字段：sampling-design与target-before-validation pins、完整支持/extension、range/metric/L、
N/δ分配、节点覆盖与后继闭合、数值界、终端完成、实际actor的τ或评价残差。未闭合项保留null。

附check_population_bounds.py仅为待执行解析算术检查，不读自然数据、不拟合分布、不启动Rust/旧Python门。
冻结检查：稀有坏结果(5)的纯有理余量、容量内自适应反例、(9)的精确幂比较、单尺度grid的保守性，
及三组风险参数下(2)(4)的两种Decimal精度诊断和样本数代回。Decimal诊断不是新严格误差证明。
本页未运行该文件，没有据任何planned数值把总体guarantee/accepted改为true。

## 原文与已有接口来源

[H] W. Hoeffding (1963), Probability Inequalities for Sums of Bounded Random Variables, JASA58,13–30；
https://doi.org/10.1080/01621459.1963.10500830 ，原论文扫描 https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf 。
本文给出所用有界MGF/Chernoff推导，不把扫描文本提取失败冒充原文逐行OCR审阅。
[F] N. Fournier, A. Guillin, On the rate of convergence in Wasserstein distance of the empirical measure；
https://arxiv.org/pdf/1312.2128 ，实际读pp1–3的定义、Theorems1–2及维数/矩条件。
[W] J. Weed, F. Bach (2019), Sharp asymptotic and finite-sample rates of convergence of empirical measures in Wasserstein distance；
作者刊版 https://www.jonathannilesweed.com/files/WeeBac19.pdf ，实际读pp2620–2628的metric、覆盖维数、主定理与离散支持下界范围。
[I] 仓内NDU_CLOSED_LOOP_ERROR_BUDGET_ZH.md，Git blob9959c32740f3e41e7429a15c7121851f8e65da6e，全文读取；复用其共同目标/状态、比较及残差递推。
[J] e8732f21 count/N Rust core c674248f084d67d5691dde8d0e8f4042ca377ee7，合同2c27cc30ff6018c9b6b6e0e05dbcd887a6d3d662。
这是充分条件与必要缺口分析，不宣称真实自然数据已满足它们。
