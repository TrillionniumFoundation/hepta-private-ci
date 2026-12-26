# Python384 的非零递归效用后继：有限模块与接入合同

## 1. 范围与原入口

这是一个独立的 Episode 级、两输出、至多两次 Refine 的有限参考 profile。原 core INDEX `5ee437e8294a95509ce62a5b2cb0add24f0513a7` 的源码保持原字；本包没有运行模型、训练、旧例或新例。新增模块只消费已经完整保存并绑定的有限联合目录，进行精确有理数备份。它既不是原 Python384 已具备的一般 NDU 能力，也不是生产偏好的自动校准器。

已全文读原 math、fit、reference、REFERENCE_OBJECTIVE、NORMALIZATION 和 DATA_SPEC 六件。原 `teacher` 是条件期望；原 `run_experiment` 还要求 P0/learned-P teacher 的 q 相同；原 `compare` 仅比较平均终值。非零递归后，不能只换 teacher 的一行公式而保留后两项作为递归验收。

原 `preference_step` 的输入是 32 个公共 effort/history/P 控制量，未接输入内容 X。在冻结模型、相同有序动作历史下，P 可重构，不产生新信息。新模块保留并检查这一限制；不以 P 的稳定性、预测拟合度或取值变化宣称因果收益。

原 DATA_SPEC 的公开模板和标签生成规则已被本次源码阅读暴露，包括原 test 家族的规则。本次没有读取任何实际 test 产物或运行输出。旧 test 无论是否已执行，都不能因换一个目标而重新称作新 IID 证据。

## 2. 固定目标与真实 P

沿用原外部终值、二元错误及抽象费用的全部系数：

G = −[e_L+e_R+n_encoder/32+n_paid_head/1024+n_decision/4096+n_preference/4096].

Abstain 的两错误均为 1，paid head 数为 0。费用按原实际尝试/结算语义保留；本模块只计算完整成功的名义目录，不把未知故障、物理时间、能量、Transformer MAC 或训练摊销补成 0。

新 profile 在一个原子 Refine 上规定逻辑 dt=1，使用真实 P=(P_L,P_R)∈[−1,1]^2：

a(P)=(4−P_L−P_R)/256，
f(P,y)=a(P)y(y+4)，
Phi_P(y)=y+f(P,y)， y∈[−4,0].                    (R1)

P 在此原子备份中取动作前的真实值；动作结束再按同一冻结动力学更新到 child P。该先后顺序是 profile 的一部分。Q32 整数实现为 a=(4·2^32−p_L−p_R)/(256·2^32)，无需浮点 exp/log。

(R1) 是明确使用 child continuation value 的显式递归步，不是 implicit backward Euler，也不是连续 ODE 的精确时间流。dt=1 是原动作的固定逻辑时钟，并非测得的运行墙时。一次原 Refine 恰好应用一次 Phi；禁止拆成多个廉价小步、添加空 Refine、复制 identity 节点并额外应用 f，或按运行快慢增加递归次数。不同步长离散化必须另立完整一致性/误差合同，不能以旧一步结果推定半群性质。

f 在内点通常为负，表达这个新任务所声明的时间递归偏好；它不是对 encoder/head 操作费再次开票。G 中原资源价格只收一次，原计数不变。非平移不变的递归确实也会作用于包含费用的 continuation，这属于显式新偏好。旧 f=0 与新 f≠0 的数值不跨目标比较为“收益”；Root 须在任何新科学计算前接受这一固定目标。a 和尺度均不参加拟合或按结果修改。

对 y∈[−4,0]，
1/128≤a≤3/128，
29/32≤Phi'_P(y)=1+a(2y+4)≤35/32，
Phi_P(−4)=−4，Phi_P(0)=0。                     (R2)

所以 Phi 递增、保持共同值盒、Lipschitz 常数可取 35/32。二阶导数 2a>0，故为凸的 continuation 聚合器；对同均值不同 child 分支可偏好更分散的 continuation。不能把它自动称为 CRRA、风险厌恶或 Merton 解析解。P=0 时 a=1/64，依旧是非零递归；P0 不是 f0。

### P0 消融必须保持同一个评价系统

主消融 `mask-P` 仅将 actor/critic 32 控制输入中的两个 P 坐标置零。真实 P 仍按同一冻结模型和真实完整历史推进，资源照收，所有 Phi 和条件分组仍用真实 P。新增 `actor_controls` 不修改 true_P；原 `keep_P0=True` 不能直接拿来作这个同目标消融。

物理地强制 P=0 会改变状态动力学和被评价的 Phi 参数，属于另一个系统干预，不进入主同目标 adoption。本模块把完整真实 P 历史表纳入 common_input_pin；即使某次干预恰巧没有改变根数值，比较入口也拒绝将不同 P 表当成表示消融。

## 3. 信息结构、预算与 paid-head 时序

固定根 law 是 N 个完整联合原子上的均匀分布，实际 fit N=64；模块允许 N≤64 以容纳独立小型闭例和未来完整 calibration 目录。N 个原子不按输出分别重抽，不丢弃失败世界，也不逐节点改用另一个 μ。每个条件组由同一根 law 按可见历史限制并归一化。

Ready 历史只有 ()、(L)、(R)、(L,R)、(R,L)。LR/RL 独立保留。状态表如下。

| 字段 | 本 profile 中的含义与处理 |
|---|---|
| 初始观察 | 两个已实际生成的 prefix 文本及各自完整 384 Q24 词 |
| 后续观察 | 按动作顺序保留已经 Refine 侧的 full 文本及完整 384 词；不以当前词覆盖过去观察 |
| 有序历史/游标 | 精确保存；每侧最多一次 Refine |
| true P | 两个 Q32 整数及其冻结来源；即使 actor 遮蔽 P 也不改它 |
| 资源 | 原五坐标 limit/used/held/remaining，逐分量守恒；预算和费用不是可压缩 latent |
| 时钟 | 原子 Refine 数/固定逻辑秒；实际耗时另记 |
| paid/completed/output | Ready 均为 0/0/None；进入 terminal 程序后按真实前缀推进 |
| 标签/未来状态 | 只供离线 target 与评价；不进入在线 actor 参数或信息组的可见字段 |
| 800 维 critic 输入 | 当前两路 full384 与 32 控制；不是完整历史的充分性证明 |

原实际 head 时序是：
付费并结算 Emit0 → head0 返回并记录 → 付费并结算 Emit1 → head1 返回并记录。
head0 失败时 Emit1 尚未发生，不能补成已经付费/完成的 pair。新增模块对完整成功 EmitPair 可压成一个 terminal expectation，充分前件是：这段 driver=0、真实 P 不更新、两 head 之间无动作选择、失败前缀不被当作成功目录。内部信息仍存在，只因这几个前件可用普通条件塔消去；不是授予免费 decoder peek。任何需要中间控制、随机失败或非零 head-duration driver 的后继必须显式增加这些节点与联合 atom。

名义 Ready(h) 的已用计数：encoder=2+|h|、preference=|h|、critic_reader=8|h|、control=4|h|、task=0，held=0。一次决策先支付 8 critic reader 与 4 control；Refine 再支付一 encoder 和一 preference；成功 EmitPair 再支付两 task reader。上限保持原 4/2/24/12/2。

主比较采用同一 scored/paid 协议下的固定最大证据程序 L→R→Emit 与已冻结 actor，两个程序都真实计算/支付真实 P 和相应 decision 账。固定程序忽略分数但不能免除已经声明执行的评分费用。这是一个明确的新参考对照，不能冒充原没有 critic/P 调用的低开销 baseline，更不能把对它的收益写成已胜过原便宜 baseline。原便宜 baseline 原字保留，仍是必须另列的强对照；本模块不免费补算其 P、不改旧费用，也不声称已闭合与它的递归可比性或成本优势。若希望将该对照纳入同动力学 profile，必须先逐动作实现并绑定其真实 P/费用程序。

## 4. 有限递归定义、BSDE 对应与证明

令 h 是完整可见 Ready 组，S_h 为同根条件原子集合。对一次 Refine a，child 由同一原子确定并保留原条件质量：

B_{h,a}(v)=|S_h|^−1 Σ_{ω∈S_h} Phi_{P(h)}(v(child(h,a,ω))).    (R3)

成功 Emit 的 Q 为 E[G|h]；Abstain 的 Q 为该 h 的确定 G。风险始终另作线性条件期望，不能用一个 utility 标量恢复两输出风险。

固定完整非预见策略 π 时，U_h^π=B_{h,π(h)}(U_child^π)。代码检查 π 在所有相同 observed group 中选择同一合法动作，包含未到达的完整历史；episode_id 只能用于原始资料 join，不能决定动作。所有条件分布来自同一个原子表；到达事件不提供额外隐藏信息，因为策略为已观察历史的确定函数。

在一次 Refine 内定义
D_{h+1}=Phi_{P(h)}(U_{child})−E[Phi_{P(h)}(U_child)|h]。
则 E[D_{h+1}|h]=0 且
U_h=U_child+f(P(h),U_child)−D_{h+1}.                    (R4)

这是本有限显式离散 BSDE 的精确等式。D 是该联合过滤下的鞅差，不是参数反传梯度，不需要凭空添加 Brownian Z。真实 encoder 在冻结输入/实现下的确定性计算，与根任务/标签不确定性明确分开。

**有限控制命题。** 假设全部名义联合原子完整、真实状态/费用/P 表正确、所有结构动作可行、同一历史的策略目录允许合法拼接，且 terminal G∈[−4,0]。按深度逆序取
V_h=max_{a∈A(h)}B_{h,a}(V_child)
有唯一有限计算结果，全部值仍在盒内；取每组一个最大动作构成完整物理合法策略，并达到 V。此最优仅相对完整观察历史与本物理菜单，不包含未知失败、风险资本额外限制、原便宜 baseline 或任意神经参数族。

证明：末层只能 Emit/Abstain，值在盒内。若 child 值在盒内，(R2) 和正条件权重使 (R3) 在盒内并对每个 child 保序。有限菜单最大值存在。对任一合法策略，归纳假设 U_child^π≤V_child，单调性给 U_h^π≤B_{h,π(h)}(V_child)≤V_h。选择最大动作并递归拼接实现等号。相同完整信息组用同一动作，故非预见；原预算上限逐路径满足。正是拼接闭合这个前件阻止把一般 ridge 参数族也称作达到 V。

原 actor 的“多个最大分数则 Abstain”可能连真正最大动作都不选；若 Abstain 不在 argmax 内，其 gap 非零。本 oracle 只在真正最大动作中按最小动作序打破平局。该差异不会偷偷改在线 actor，必须在真实 actor 的 α 中保留。

初始两个 prefix 已揭示前的入口显式规定为 driver=0 的线性期望，因此根值是各初始组 U 的原质量加权平均。这个 prereveal 选择是本任务定义，不能推广为任意递归 NDU 都是平均条件值。

## 5. 联合性、风险资本与可拟合 target

(R3) 必须先对每个条件 child 值用 Phi，再按原条件质量求和；一般不等于 Phi(E child)。固定 P0 时，终值 {0,−2} 各一半：
E Phi(X)=−33/32，Phi(E X)=−67/64，差 1/64。
同样，两个输出的边际错误均为 1/2、共同固定成本 1/16 时：
完全相关错误的递归值 −17951/16384，
完全反相关错误的递归值 −18207/16384。
两者平均 G 都为 −17/16。只保留各输出边际和平均 G 不足以确定新递归值；也不能把早/晚揭示或 LR/RL 合并。

固定 π 的两风险分别为
C_j(h)=E[e_j^π|h]，j=L,R。                         (R5)
Refine 时 C_j(h)=E[C_j(child)|h]；Emit 时取同一联合原子的 terminal 错误，Abstain 为 1。故条件资本塔成立，按原 μ 的根风险是 prereveal 平均。不同子组可得到不同资本，不要求每个子组重复满足同一个根阈值。本模块输出这些资本，却不声称 risk-constrained 最优；其 teacher 是物理菜单最优，最终策略仍须分别通过根两风险门。

模块 `critic_targets` 把 exact teacher 的有理字符串转成原 `critic_fit` 接受的整数 numerator/denominator tuple。64 行×5 Ready=320 行、896 合法目标，原 800 维、/64 尺度、四输出 mask 不变。值盒保证归一化 target∈[−1/16,0]，不 clip target。原 200 次 full-batch、lr=1/8、ridge=1/1024 可以原函数复用；浮点 fit/量化不是精确 Bellman 求解。

若完整原文已在程序初始内存中，单靠数学适应性不能禁止免费读取未来信息或计算 decoder。这里的 observed history 还依赖可执行程序合同：actor 只能取得已生成字段，额外特征/预计算/head 均计费。模块的组内 action 一致性只检查有限统计非预见性，不能代替真实 producer 的访问/费用证据。

完整历史 teacher 与只读当前 800 维的 critic 不具有自动等价性。旧观察可能被当前 encoder 向量混叠；同一 800 维特征可能对应不同 teacher Q。此时拟合只是投影，不能把表示误差或 Bellman 残差记作 0。

若有共同值盒上的 uniform backup 缺陷 d_h、terminal 误差 e、critic/selector 误差，可以使用已冻结训练定理的 nodewise 递推；这里 L≤35/32，每条路径最多两个非线性步。具体取 ρ_h≥|u_h−max_a hat B_{h,a}(u)|，α_h≥max_a hat B_{h,a}(u)−hat B_{h,σ(h)}(u)。要求 u 与真实最优/策略 child 值均在盒内，同一完整菜单及可行 lift 成立。令 terminal E*=Eσ=e，非终端
E*_h=ρ_h+d_h+L_h max_child E*_child，
Eσ_h=ρ_h+α_h+d_h+L_h max_child Eσ_child。          (R6)
逐节点加减近似 backup 并逆序用三角不等式，得 |u−V*|≤E*、|u−Vσ|≤Eσ，从而 V*−Vσ≤E*+Eσ；不是只凭 MSE 下降得改进。
对不同近似子条件概率，span≤4，TV≤δ 给 backup 误差≤4δ；真实 P 也近似时另有 (|ΔP_L|+|ΔP_R|)/64，数值与状态表示缺陷另列。若 P 精确，则仅这个 P 项为零；不是所有未知模型误差为零。风险使用自己的 [0,1] span 与独立条件概率/目标误差，不能从 utility (R6) 推出。

更直接地，用旧策略的 continuation 估计 u，在同一 h 将动作 π 改为 a 后继续旧策略。若 |u−U^π|≤E_child，两个 action backup 缺陷分别 d_a,d_π，则真实一步增益至少
[hat B_a(u)−hat B_π(u)]−d_a−d_π−(L_a+L_π)max_child E_child。 (R7)
证明是分别给两个真实 backup 加减其近似值并应用绝对界；正负方向分别取最坏。a 经近似 argmax 取得时，α 是同一可行菜单上的实际 gap，不能省略。多节点同时改动须用 (R6)/既有完整定理，不可把独立 (R7) 简单相加。以上所有结论逐同一个 μ；本包不建立无限凸 μ 集的最坏值，也不把有限顶点硬风险线性结论移用到一般非线性根效用。

## 6. 最小训练/评价接入

新模块不执行这些科学步骤；它让原入口的必要变化变得明确。

1. Root 先绑定原 task head、P 模型、f0 critic、完整 fit joint cache/scores/labels 与来源/runtime/数据拆分。这里只复用其真实已冻结产物，不因 source core 存在便认作训练完成。没有这些完整 pin 则停，不自动重训父实验。
2. 对真实 P 调用原冻结动力学得到完整历史表，并绑定字节与计数。模块的表域检查不证明该表确由原动力学生成，外层须核这一条。actual fit 不允许用 None 代替真实 P；None 只保留给 N≤2 的闭合算术检查。
3. 只在原 fit64 的完整联合表生成 recursive teacher，逐件持久化/完整读回后调用原 critic_fit 一次；task/P 不重训。另写新 artifact 名称和 objective pin，禁止覆盖旧 f0 teacher/critic。原 teacher_P0==teacher_P 断言仅在旧包保留，新目标不调用它。
4. 冻结三条 scored actor：新 recursive critic、旧 f0 critic（在同一个非零 driver 下评价）、新 recursive critic 的 mask-P 表示消融；另冻结共同付费固定 L→R→Emit。真实 P 总是同一动力学，不能以 keep_P0 改真状态。在线仅当前可见特征/control，不读取离线 q/label/完整未来 catalogue。
5. 只有 complete joint evaluation 才比较 U_new−U_base、两输出风险差以及原 mean_G 差；递归值与 mean_G 分栏。接受的有限算术门是 U 严格增加且两风险均不增。物理资源/交付/独立泛化另有必要证据，模块永不自动 production_adopt。
6. 非递归 valuation f0 单列作消融，不能拿 f0 值和新递归值作同目标增益。原低开销 baseline 也单列，不能因新对照共同付费便消失。若新方案不能在所需真实对照及完整成本下通过，保留拒绝。

原 calibration 已有四种 potential feature 可供明确 saved-only 诊断，但其 actual/身份未由本包核定。旧 test 通常只有各已执行策略的 selected paths，不能补造完整条件树；不能复用旧暴露 test 去调新 Phi、P、学习率、候选、阈值或取得新 IID 宣称。本包未规定任何新数据取得或模型调用。新独立评价若要进行，须在候选和目标冻结后另绑定完整 joint trajectory、费用与失败规则。

动态 w 在这里是每个 Ready 的离散动作/计算配置。提前公开独立 seed 先选整条完整策略，是另一种受限策略混合；只有此处 prereveal 线性入口、seed 在递归开始前可见、seed/dispatch 费用按同一合同计入时，根效用才对完整策略列权重线性。不可把不同策略局部 CE/P/Q 混合当成动态分配，也没有在本模块实现 LP 或最优混合。q 是联合条件 law，w 是策略权重/动作配置，P 是真实偏好状态，C 是两输出风险资本，四者不互相代替。

## 7. 固定纯检查与未闭合事项

附八个闭合 case、37 个显式检查，预计 7 次 catalogue API（4 complete、3 指定拒绝）、3 次比较（1 complete、2 指定拒绝）、14 次独立 Phi 尝试（12 返回、2 域拒绝）。全部是两原子或孤立有理数手算，未执行。它们覆盖非零递归、凸偏好/信息时序、完整联合性、P 表示/物理干预区别、两原子 teacher、非预见拒绝与未知故障 law 拒绝；不使用真实 English/PEN/UJI 数据。

二原子闭例的唯一 physical-menu 最优为先 RefineLeft 再 Emit，根值 −109862535/1073741824；立即 Emit 值 −2313/4096，同 law 增益 496476537/1073741824，风险差 (−1/2,0)。这只核实现与公式，不是本真实任务新 actor 的成绩，也不是原便宜 baseline 的比较。

当前没有 Python syntax compile、单元资格、fit、forward、真实失败 law、总体误差界、生产成本或新任务采用结果。源码静读与字节 pin 不能替代这些证据。有限结果不自动成为连续时间 BSDE 的数值结果；连续 counterpart 还需共同 filtration、真实时钟/P 跳更新、系数可积/Markov 或 history 闭合、失败边界及离散化误差。若把 f 通过 y 的 clamp 延到全实数，可得一个有界 Lipschitz y-only driver，但这仅给将来连续模型的候选定义，不是当前 encoder 已有内生 Brownian 或通用 NDU 求解能力。
