# 单调非线性 continuation 的有符号改进界（独立 revision 03）

本包先冻结原文/输入/工作帽，再按 Root 的明确授权仅执行一次新的小型 V8 有理诊断。旧 r2 和旧 26 检查、原 PEN/NumPy/actor/live8 实验均不修改。本定理是有限完整算子的条件结论；随附核只实现三个明示的有理 profile，不宣称一般 BSDE、随机时延 law 或神经网络全局最优已实现。

## 1. 相对已接受 r2 增加什么

r2 用正仿射近似 q+Σw_j v_j 传播 critic 误差与改进。本次允许真实备份 F_{s,a} 非线性，以共同值盒上的偏导区间传播。关键新增项：负 child 改进下界必须乘偏导上界，而非下界。单调性与 Lipschitz 仍是两项不同条件。

真实接口仍是完整 PEN PortfolioSession 的付费 Refine、付费 Emit、失败前缀与剩余/held 资源。teacher 的 Emitted 观察不能恢复为免费 Ready。本数学核不运行这些模型；live8 outer 的实际准入与成功不由本定理代替。

## 2. 固定 epoch、完整状态与菜单

有限 DAG 的状态有严格下降 rank，可直接采用完整公开 history。采用 encoder 商状态时，须先证明相同可见状态对后继 law、菜单、资源、时钟、utility 和信息揭示时序充分；192 个神经字或相同 point count 不自动满足此条件。

每个非终点 s 有有限非空可行菜单 C(s)。动作绑定同一完整条件 option：物理正支概率、child state、duration、费用、已付输出、failure/deadline/成功分支及内部过滤。F_{s,a} 是该 option 对 continuation 的真实标量 NDU 评价，不是由 endpoint/duration 边际拼出的另一个对象，也不是一条既定路径的 clip 反折。

同一 epoch 固定 driver、terminal G、reset/paid-head maps、模型和数值 profile。改变 utility/decoder/模型/信息/费用需另立 epoch 和共同状态 lift/完整算子误差；critic 自报值变大不是外部收益。

成功、failure、deadline 边界互斥且各自固定，已付 Emit 不退款。随机动作若加入菜单，须把 coin 和揭示时序作为一个完整 option 绑定；一般非线性 NDU 不允许省略这一步而直接写 Σπ_a F_a。

## 3. 不变共同值盒与 Jacobian 条件

每状态有有限闭区间 I_s=[l_s,h_s]，critic 记 q_s。动作 child list 为 c(a,1),...,c(a,n)，可重复 child。

(A) 固定 terminal G_s∈I_s，q_s∈I_s。
(B) 每个 a∈C(s) 的真实 F 把 Π_j I_child 映入 I_s；所有 π、σ、DP 使用的动作都满足同一闭合条件，不能只检查当前 critic 点。
(C) F 对盒内每条坐标线绝对连续，且整个盒上有统一界
0≤m_{saj}≤∂_j F_{s,a}(v)≤M_{saj}<∞。                 (1)
可用完整 C1 区间 Jacobian；分段 C1/ReLU 需覆盖全部片段和边界单边/广义导数，不能只抽样可导点。
(D) 近似 Fhat 的完整盒缺陷已证：
sup_{v∈Π I_child}|F(v)−Fhat(v)|≤η_{s,a}。              (2)

未知 η 不能设0，MSE 或少量终点 words 接近不提供该界。单次固定 q 的代数仅需该点缺陷，但这里保留较强完整盒合同，支持同 epoch 内 q 更新。

盒闭合按有限 rank 保证 Vπ、Vσ、V* 全在盒中。critic 也在盒中，所有比较坐标路径/线段因此在共同盒内。不能对盒外 policy 值沿用盒内导数。

## 4. 有符号比较引理

令 d=x−y，d⁺=max(d,0)，d⁻=min(d,0)。共同盒内有
Σ_j(m_j d_j⁺+M_j d_j⁻)≤F(x)−F(y)
≤Σ_j(M_j d_j⁺+m_j d_j⁻)，                             (3)
且 |F(x)−F(y)|≤Σ_j M_j|d_j|。

证明：依次替换坐标，每条坐标路径仍在盒内。第 j 项为 a_j d_j，绝对连续性及(1)给 a_j∈[m_j,M_j]。d_j<0 时不等号翻转，故下界必须用 M_j；相加即得。F 保序，而单独 Lipschitz 界不推出保序。□

定义
T_{s,a}(L)=Σ_j[m_{saj} max(L_child,0)+M_{saj} min(L_child,0)]。 (4)
每项关于 L 连续且单调非减。所以真实 child 差 d≥L 时，F(x)−F(y)≥T(L)。重复 child 不损坏界，但忽略坐标关联会保守，不承诺紧界。

## 5. critic 误差和真实改进

固定 incumbent π、candidate σ，均在同一 C(s)，使用相同信息与外部目标。计算
ρ_s=|q_s−Fhat_{s,π(s)}(q_child)|，
α_s=max_{a∈C(s)}Fhat_{s,a}(q_child)−Fhat_{s,σ(s)}(q_child)≥0。 (5)

terminal：E_s=|q_s−G_s|，L_s=0。                        (6)
L_terminal=0 依赖两策略同一 G；terminal critic 误差不默认0。

自底向上：
E_s=ρ_s+η_{s,π(s)}+Σ_j M_{s,π(s),j}E_child，            (7)
a_s=Fhat_{s,σ(s)}(q_child)−q_s−η_{s,σ(s)}
                          −E_s−Σ_j M_{s,σ(s),j}E_child， (8)
L_s=a_s+T_{s,σ(s)}(L_child)。                            (9)

**定理1。** 在(A)–(D)、同一合法可拼接目录与固定边界下，
|Vπ_s−q_s|≤E_s，Vσ_s−Vπ_s≥L_s。
根 L>0 是同一外部递归 NDU 严格改善的充分条件；L≤0 只是未获证，不自动证明实际 harm。

证明：terminal 成立。假设所有小 rank 成立，由(2)、(3)及三角不等式，
|Fπ(Vπ_child)−q_s|≤ηπ+ρ_s+ΣMπ|Vπ_child−q_child|≤E_s。
再分解
Vσ_s−Vπ_s=[Fσ(Vσ_child)−Fσ(Vπ_child)]
          +[Fσ(Vπ_child)−Vπ_s]。
第二括号由(2)、(3)和 E 下界为 a_s；第一括号由 child 归纳、(3)与 T 的单调性下界为 Tσ(L_child)。有限 rank 归纳完成。□

(8)第一项可写 max_C Fhat(q)−α_s，显式分开 residual、完整模型误差与 actor gap。资源不合法动作不在 max 中。σ 不必 greedy；不良候选允许被拒绝。

有限 C、完整可拼接状态和单调 F 下，V*_s=max_a F_a(V*_child) 仍由 backward induction 成立。这只是固定目录最优，不是全 NN 参数或未知全模态过程最优。

## 6. entropic 子类的明示导数界

固定 η>0、p_j≥0、Σp=1，
F(v)=c−η⁻¹ log Σ_j p_j exp(−ηv_j)。
p_j>0 时 ∂_jF=w_j(v)=p_j exp(−ηv_j)/Σ_k p_k exp(−ηv_k)；p_j=0 的导数为0，c 是该 state/action 的固定偏移。

对 child 区间 [l_j,h_j]，可取
m_j=p_j e^(−ηh_j)/[p_j e^(−ηh_j)+Σ_{k≠j}p_k e^(−ηl_k)]，
M_j=p_j e^(−ηl_j)/[p_j e^(−ηl_j)+Σ_{k≠j}p_k e^(−ηh_k)]。 (10)
证明：比例对自身 exp 单调递增、对其它 exp 单调递减，故对应端点给极值。单支 p_j=1 时均1。若共同区间宽 S，
m_j=p_j/[p_j+(1−p_j)e^(ηS)]，
M_j=p_j e^(ηS)/[p_j e^(ηS)+1−p_j]。                   (11)
η→0 两界趋于 p_j，F 趋于 c+Σp_jv_j。

真正数值使用必须外包 exp/除法，F64 点值不充当严格 Jacobian 界。本包不执行 exp/log，不声称一般 driver 有该 entropic 导数。

每个 w≥0 且Σw=1，因此 E 传播与(8)中的 child E 惩罚可进一步用 max_j E_j 代替 ΣM_jE_j。改进项可用
T_simplex(L)=min{Σ_jw_jL_j:m≤w≤M,Σw=1}。               (12)
这是有限线性问题：先分配 m，再按 L 从小到大填剩余质量至 M。直线积分所得平均 w 仍在此多面体，故(12)有效；它不少于忽略行和条件的(4)。不能对任意 F 无条件假设 M 行和为1。

费用若依 child，须在同一个 atom 用 v_j−c_j 并同步移动值盒，不能把平均费用移出指数。每输入共同、跨输入不同的费用也不能在根 μ 风险权重或绝对硬资源帽中自动抵消。

## 7. 资源、时钟与根同 μ

utility 的 E/L 只在资源已核 C 上比较。所有物理正支须逐分量满足
cost_saj+budget_child≤budget_s，
time_s+duration_saj=time_child≤deadline，
并保留未付 Emit 全部预留；paid/failed/held 不得由 critic 改写。

条件期望 promise 用同一物理 joint p：
Σ_jp_j(local_constraint_j+promise_child,j)≤promise_s。
它与 Jacobian/risk 运输 m/M 不同。负 quality 的 signed promise、操作余额和路径硬帽分列；风险权重不验证物理预算。资源模型误差须独立裕量覆盖，utility 误差界不能补偿越界。

根固定经验 μ 集合不是每节点独立重选 μ 的 rectangular 集合。需要每原根顶点的一致 posterior/条件 promise，或更强逐输入保证，然后在根核原 gates。明确线性根目标 Σμ_iV_i 的下界是 Σμ_iL_i；在 μ=(1−ε)U_n+εδ_i 的凸包上，最坏下界为(1−ε)mean L+ε min L。非线性根评价须作为固定额外 F 节点按同合同传播，不替换为局部 CE 平均或逐时 inf。

在线 policy 只读可见状态、余额与已付输出，label 仅用于固定训练/校准 target。学习后 action/feature/menu 变更仍须同盒和同目录条件。本包不依据已暴露 test 负门修改当前 split、λ、α 或阈值。

## 8. 有理实现与可证伪反例

参考仅支持：
1. constant：F(v)=c；
2. quadratic：F(v)=c+v+κv²；
3. mean_square：F(x,y)=c+(x+y)/2+κ(y−x)²，物理 p=(1/2,1/2)。

κ≥0。核从完整 child 盒计算真实偏导界，m<0 立即拒绝。真 F 的盒像由已证单调性在两个角计算，必须落入父盒。Fhat 仅加固定 d，故 η=|d| 是全盒精确缺陷。此核不是未知神经 F 的通用自动证明器。

mean_square 中 D=y−x∈[l_y−h_x,h_y−l_x]，导数为1/2−2κD、1/2+2κD；端点给有理 m/M。quadratic 的导数为1+2κv。κ=1/8 的 mean_square 在[0,1]²上 m=(1/4,1/4)、M=(3/4,3/4)，对应有限一步 F=E Y+z²/2、z=(y−x)/2；不声称等于连续 BSDE 的精确解。

**负 L。** F(v)=v+v²/4，v∈[0,2]，m=1、M=2。child 从2降到1，L=−1，真实父差5/4−3=−7/4。错误 mL=−1 并非下界；正确 ML=−2 是下界。即使 F 全盒严格单调仍存在此符号问题。

**同终端边际不识别非线性递归。** 固定 F(x,y)=(x+y)/2+(y−x)²/8。终端0,1/2,1/2,1各概率1/4。分组 A=(0,1)|(1/2,1/2) 的 child=(5/8,1/2)、root=289/512；分组 B=(0,1/2)|(1/2,1) 的 child=(9/32,25/32)、root=9/16。物理终端边际和 terminal 平均1/2全同，递归值却差1/512。完整条件分组/过滤进入算子，单次 terminal 平均不足。

**全盒条件。** 将 κ 改成1，在[0,1]²上的最小偏导为−3/2，不能用少量正常点掩盖；必须拒绝。将父盒缩至[0,1/2]，原 κ=1/8 的完整像仍到1，同样拒绝。另两固定拒例破坏物理正支预算与同 atom clock，不能靠 utility 改进豁免。

## 9. 固定诊断与真实接入

新四组7个 API、28个实质检查。前三个完成有限 DAG，后四个指定拒绝。F1 含非零ρ、η、E：根 E=7/128、L=7/64、真实 gain=5/8。F2 保留 harm=−7/4并拒绝。F3 从显式物理路径独立重构相同 terminal 边际。F4 分别核 Jacobian、盒、资源、clock。旧 r2 的26检查不调用。

每 API ≤16 states/48 actions/192 atoms，整数中间值≤4096 bits，复用原精确有理算术。输入形状/数组帽先于扫描；失败保留前缀和计量；complete 只在 summary 和所有有界运算完成后设置。PLAN 固定结构计数、工作帽和输入；源码/输入先封存，本次仅运行新入口一次，不因失败重跑。

真实 PEN 接入顺序：先 live paid 字级/余额及时钟来源；再给固定外部目标的完整 F，或统一缺陷/Jacobian；再于同一合法目录计算(5)–(9)；最后独立核 root same-μ、双输出与资源门。现 terminal moment critic 仍是末端统计提案。有理机制成功不补齐全域校准、一般 F、随机 completion、隐藏状态充分性或完整物理费用。
