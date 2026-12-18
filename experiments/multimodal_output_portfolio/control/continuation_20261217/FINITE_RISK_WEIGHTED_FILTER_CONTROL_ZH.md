# 固定 η、隐藏累计收益的有限风险加权滤波与控制递推

状态：独立条件证明和可实现接口；未运行滤波器、算术检查、模型、策略或训练。
本页接既有信息充分性稿[I1]的ν定义，补足实际更新、参考测度和控制DPP。
只讨论固定正η的指数目标；不声称一般g_y/g_z、适应η或当前Rust接口已经闭合。

## 1. 同一有限控制模型与信息合同

取有限状态S、动作A、观测O、奖励支持R以及有限H。所有r和终值G有限，η>0固定。
y_k是动作前已观察状态：时间层、任务、已耗费用/预算、完成标记等；H_k是完整可观察history。
实际控制a_k只能依赖H_k及独立的策略随机数，不可看到S_k或尚未发生的r_k。
假设y_{k+1}=f_k(y_k,a_k,o_{k+1})，合法集A_k(y_k,b_k)非空且当前可计算。
模型的原始对象是归一化联合核
\[
K_{k,y}(s',r,o\mid s,a)\ge0,\qquad
\sum_{s',r,o}K_{k,y}(s',r,o\mid s,a)=1.
\tag{1}
\]
给定(S_k,y_k,a_k)后，整个下一联合条件law须等于K，不再依赖未保留的完整过去（包括C_k）。
不能用next-state边缘与奖励边缘相乘替代它；观测与隐藏奖励的相关性也属于K。
b_k(s)=P(S_k=s\mid H_k)为普通posterior；若合法集不用b，可写A_k(y_k)。
要求可行性、约束和terminal在这套共同信息模型内闭合，而非仅有一个encoder标签。

费用必须按实际净收益r计一次；已观察硬预算更新使用o中可见的费用字段。
若成本或可行性依赖未观察S，须另给基于b的安全约束/支持约束；本页不从期望预算推出硬可行。
reset通过K和y更新描述，不恢复真实已耗预算、时间、任务要求或已付费用。
STOP若尚需decoder/输出/结算，先执行其真实完成核，再进入吸收终态。
可把有界完成时间补到H：完成后净增量0，终值不再重复支付；具体G须与此约定一致[I2]。

先固定合法策略π，令C_k=Σ_{j<k}r_j，根目标为
\[
\mathcal P^\pi=E_P^\pi e^{-\eta(C_H+G_H(S_H,y_H))},
\qquad J^\pi=-\eta^{-1}\log\mathcal P^\pi.
\tag{2}
\]
根任务分布、quality、费用、η、信息时序和策略类都固定。这里只最小化正partition。
初始y_0已知，S_0先验b_0，C_0=0。随机prompt的pooled/平均条件CE仍须分开[I2]。
G_H可以依赖隐藏S；terminal计算是条件指数平均，不是把realized S/G泄漏给actor。
一般随机terminal可用条件E[e^{-ηG}|S_H,y_H]替换；须证明其给定(S_H,y_H)后也不再依赖隐藏过去。

## 2. 两种不同的belief及真正观测概率

定义隐藏累计收益加权的条件量
\[
\nu_k(s)=E_P^\pi[e^{-\eta C_k}\mathbf1_{\{S_k=s\}}\mid H_k].
\tag{3}
\]
ν一般不归一化，也不是普通posterior。由于奖励有限，
对实际正概率history有support(ν)=support(b)，且Σν>0。
记未加权观测转移和加权转移
\[
P_{a,o}(s,s')=\sum_rK_{k,y}(s',r,o\mid s,a),\qquad
T_{a,o}(s,s')=\sum_rK_{k,y}(s',r,o\mid s,a)e^{-\eta r}.
\tag{4}
\]
为避免行/列混淆，下文定义 \((T_{a,o}v)(s')=\sum_s v(s)T_{a,o}(s,s')\)。
真实观测概率及两个更新是
\[
p_a(o)=\sum_{s,s'}b_k(s)P_{a,o}(s,s'),\qquad
b_{k+1}=\frac{P_{a,o}b_k}{p_a(o)},\qquad
\nu_{k+1}=\frac{T_{a,o}\nu_k}{p_a(o)}.
\tag{5}
\]
此式只在实际p_a(o)>0分支使用。证明是Bayes和同一joint K下的条件期望：
过去e^{-ηC_k}与S_k相关，未来因子e^{-ηr_k}由K积分；分母仍是物理p_a(o)。
因此不允许把ΣTν当作物理观测概率。

风险归一化量β=ν/Σν满足
\[
\beta_{k+1}=\frac{T_{a,o}\beta_k}{w_a(o)},\qquad
w_a(o)=\sum_{s'}(T_{a,o}\beta_k)(s'),\quad
m^\nu_{k+1}=m^\nu_k\,w_a(o)/p_a(o).
\tag{6}
\]
w_a(o)≥0是风险加权分支质量；Σ_o w_a(o)通常不等于1。
m^ν是实际条件下的过去指数质量；丢掉它不能报告原完整目标值。
若C_k已观察，ν=e^{-ηC_k}b，故β=b；这是普通belief充分的一个明确特殊情形。
这也解释[I1]中隐藏past-reward与future相关时，普通预测posterior为何未必充分。

## 3. 正参考观测核：ρ与ν不可混名

任选事前声明、适应history的q_k(o|H_k,a)>0，Σ_o q_k=1；可取uniform，不要求等于真实观测概率。
在参考观测law Q^π下，策略仍按同一π选择a，观测按q产生；不再另采一个虚构hidden state。
定义ρ_0=b_0，按观察到的分支更新
\[
\rho_{k+1}=T_{a,o}\rho_k/q_k(o|H_k,a).
\tag{7}
\]
在真实正概率history上，令
\(L_k=\prod_{j<k}p_{a_j}(o_{j+1})/q_j(o_{j+1}|H_j,a_j)\)，则ρ_k=L_kν_k。
这是(5)(7)逐步相除的结果；策略随机化概率在两law中相同，故不额外进入L。
定义可达扩展域b≥0、Σb=1、ρ≥0、support(ρ)⊆support(b)。
在该域，p=0蕴含Tρ=0；不能对任意不相容ρ,b套此结论。
Q下的P零概率分支此后令ρ=0、取任意占位b并贡献0，不除以p，也不对log0计算CE。
这只是求期望的零权分支，不是物理上新造可达history。

**参考表示定理。** 对每个固定合法π，
\[
E_{Q^\pi}\!\left[\sum_s\rho_H(s)e^{-\eta G_H(s,y_H)}\right]
=E_{P^\pi}e^{-\eta(C_H+G_H(S_H,y_H))}.
\tag{8}
\]
证明：在每条(a,o)路径展开ρ_H；每层q在(7)分母与Q路径权重相消。
剩余对隐藏s与r求和的乘积恰为初始b_0、真实联合K、策略概率及e^{-ηΣr}；
再乘terminal指数因子，正是右侧有限路径和。有限性允许交换所有求和。
等价地，在P正history用ρ=Lν和观测路径的likelihood ratio证明同式。

ρ不是物理条件ν。某history的实际条件完整partition由ν计算，或将ρ的同次值除以L。
从ρ直接取-log会多出参考likelihood项；只有根L_0=1无需校正。
q不是风险权重、更不是实际观测概率；其作用是参考求和/模拟，(8)不准许改变K。

## 4. 正齐次DPP与q消去

固定可逐history选择任一合法action的可拼接反馈类；菜单/安全约束在ρ→cρ、c>0时必须不变。
它们可依赖b、y、k，但不可未经证明就依赖被删除的风险质量或参考q。
定义F_k(ρ,b,y)为从该信息态起最小的参考终端partition。对ρ=0定义F_k=0。
终端与递推为
\[
F_H(\rho,b,y)=\sum_s\rho(s)e^{-\eta G_H(s,y)},
\]
\[
F_k(\rho,b,y)=\min_{a\in A_k(y,b)}
 \sum_o q_k(o)\,
 F_{k+1}\!\left(T_{a,o}\rho/q_k(o),\,b'_{a,o},\,f_k(y,a,o)\right).
\tag{9}
\]
在p_o=0分支使用上述零贡献约定。有限动作、观测与H给极值存在和有限policy tree。
(9)来自分支条件期望与合法子策略拼接；独立随机动作的线性混合不优于该min。
共享NN通常不能拼接；若限制动作赔率/分布，须换成相应可行分布优化，不能冒用任意确定action。

由归纳，F_k(cρ,b,y)=cF_k(ρ,b,y)，c≥0。
终端显然线性；若下一层齐次，同一固定合法集下min和正分支和保留齐次。
因此同一个真实目标也可写为
\[
F_k(\rho,b,y)=\min_{a\in A_k(y,b)}
 \sum_o F_{k+1}\!\left(T_{a,o}\rho,\,b'_{a,o},\,f_k(y,a,o)\right).
\tag{10}
\]
q完全消去。即使q原本使用更多history，该式也说明它不改变给定模型的最优值。
不需要把T当作stochastic matrix；它一般不是。所有T元素非负，故保序。
实际起点最优partition为F_0(b_0,b_0,y_0)，最优CE是其−log/η。
同history的实际条件完整partition为F_k(ν_k,b_k,y_k)；
若持有ρ_k，则除以L_k才能还原。数值表示不同，目标不能偷换。

给定固定b,y，每个合法policy tree对应非负向量α，值为α·ρ。
终端α_s=e^{-ηG_H(s,y)}，上层α_s=Σ_{s',r,o}K(s',r,o|s,a)e^{-ηr}α^{(o)}_{s'}。
故F是有限个线性函数的最小值，在该固定b,y的锥上凹且正齐次。
这给有限模型的可编程表示；policy-tree/α向量数可随H指数增长，不声称大模型可高效精确求解。

## 5. 风险belief可压缩action，mass仍参与价值

若m=Σρ>0，记β=ρ/m。齐次给F_k(ρ,b,y)=mV_k(β,b,y)。
把w_a(o)=ΣT_{a,o}β、β'_{a,o}=T_{a,o}β/w_a(o)代入(10)，得到
\[
V_H(\beta,b,y)=\sum_s\beta(s)e^{-\eta G_H(s,y)},\qquad
V_k=\min_a\sum_{o:w_a(o)>0}w_a(o)
 V_{k+1}(\beta'_{a,o},b'_{a,o},y'_{a,o}).
\tag{11}
\]
因此m不改变该history的action排序，但须保留以还原完整根/条件值。
Σ_o w_a(o)不能丢掉：单状态单观测、terminal0、动作reward1或0时，
归一化后的分支都是概率1，但真实partition分别e^{-η}或1，原动作价值并不相等。
即使使用w/Σw模拟倾斜观测，也必须保留动作相关乘数Σw，不能称它为物理概率。

若全部合法集、K、terminal和可观察更新只依赖k,y而不依赖b，(11)归纳只需(β,y)决定action。
若有基于真实风险/机会约束的菜单或物理观测预测需求，就必须保留普通b；
β与b不能互相替代。若约束依赖m或参考坐标，须重新证明齐次和action归一化，不套(11)。
上述最优性是声明的完整反馈类；共享85/90或一般神经策略不一定能表示该action map。
不能用该DPP证明当前一次训练、自然decoder或生产接口已经取得全局NDU最优。

## 6. 精确反例：相同普通posterior，不同最优后续action

取η=log2、隐藏S∈{0,1}、先验各半。先执行一个不可选择的past阶段：
S不变，观测regime L/R各半且与S独立；奖励C_1按下表产生，但不观察奖励。
这就是合法联合核：每个S对两条(s'=S,r=C_1(S,o),o)各放质量1/2。

| 已观察regime | C_1(S=0) | C_1(S=1) | b_1 | ν_1 | β_1 |
|---|---:|---:|---|---|---|
| L | 0 | 1 | (1/2,1/2) | (1/2,1/4) | (2/3,1/3) |
| R | 1 | 0 | (1/2,1/2) | (1/4,1/2) | (1/3,2/3) |

现在只剩一次选择：A在S0支付reward1、S1支付0；B相反，之后G=0。
这是未来reward而非新的评价参数；两regime、两action采用同η、同law和同根目标。
对应未来指数向量A=(1/2,1)、B=(1,1/2)。完整条件partition为

| regime | 选择A | 选择B | 严格较优action |
|---|---:|---:|---|
| L | 1/2 | 5/8 | A |
| R | 5/8 | 1/2 | B |

风险filter保留regime造成的β差异，可实现根partition1/2、根CE=1。
若actor只接普通posterior(1/2,1/2)，且不另保留regime、past-reward相关信息或记忆，
两个history必须使用同一action分布。设A概率p、B概率1−p，不论p∈[0,1]，
根partition均为 \(\{(p/2+(1-p)5/8)+(5p/8+(1-p)/2)\}/2=9/16\)。
故该压缩类相对完整filter损失
\[
1+\log_2(9/16)=\log_2(9/8)>0.
\tag{12}
\]
这是固定共同目标、确切有限law、可实现feedback下的严格信息损失；
不是所有使用posterior的agent都失败：若另输入regime/full history，已超出这个collapsed类。
它也不是控制未来reward边缘的风险偏好差异：失去的是past-payoff与隐藏S/未来收益的相关性。
q若选1/2与真实观测相同，则这里ρ=ν；反例并不靠参考测度技巧制造差异。

## 7. 最小可实现接口及必须保留的量

| 输入或状态 | 必要字段/不变量 | 缺失时不能声称 |
|---|---|---|
| FrozenModel | S/A/O/R标签、H、η、K、terminal、y更新与source/target身份 | 同一真实联合law |
| K row | 每个(s,a,y,k)完整非负联合质量，总和1 | 可拼reward/obs边缘 |
| ObservableState | k、时钟/discount、预算/已耗费、任务及完成标记 | reset可删除历史费用 |
| PhysicalBelief | b≥0、Σb=1、同K/history更新 | β可充当物理预测 |
| RiskState | 明确ν或ρ；β与正mass；ρ模式另记q/L或说明只作reference根评价 | 任意mass均是条件概率 |
| MenuContract | A_k(y,b)、风险mass缩放不变、支持/安全规则 | 删除b仍可行 |
| Terminal | 已完成的G(s,y)或明确条件指数完成量 | latent等于兑现输出 |
| Evidence | 初始化/历史/模型版本/目标身份和数值域 | hash等于物理真实性或总体校准 |

同一原始K快照上的物理过滤伪代码如下；只描述数学接口，不是已运行实现：
~~~text
P_o[s,s'] = sum_r K[s',r,o | s,a]
T_o[s,s'] = sum_r K[s',r,o | s,a] * exp(-eta*r)
p = sum(P_o * b)                 # 真实观测概率
require p > 0 for actual observation
b_next = (P_o * b) / p
nu_next = (T_o * nu) / p
m_next = sum(nu_next); beta_next = nu_next / m_next
# reference模式才用 rho_next=(T_o*rho)/q[o]，不可把q代入b更新
~~~
控制求值使用(10)或(11)，应返回未删mass的partition以及目标域。
小概率、exp溢出/下溢、log质量累计与归一化都需明确数值界或拒绝；
正实数证明不保证任意F64实现保序、保持支持或可用。现有严格CE区间器不自动界住整个filter。
若在线重训encoder/K/target而状态含义或reward变化，旧b/ν不自动属于新模型；须重新推导或重建。
有限经验K的路径递推只保证该经验控制模型的值；总体误差、数据选择、跨节点law一致性沿[I2,I3]另证。

## 8. 范围与来源

全局固定η且所有reward以同一根单位表达，是(3)的前提。
已观察discount D可纳入y并在K中使用根单位D*r；随机duration/费用仍保留联合关系。
若η随时/state变化，可能仍有时间一致的另一递归目标[I2]，
但一个ν_k=E[e^{-ηC_k}1_S|H_k]不自动随η改变封闭；一般需要不同充分统计或重新证明。
本页不把一般NDU的g_y/g_z、innovation回归、正倾斜solver或Merton portfolio等同于该filter。

[I1] ENCODER_INFORMATION_STATE_NDU_ZH.md，Git c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1，既有信息充分性与ν范围。
[I2] DYNAMIC_ENTROPIC_TIME_CONSISTENCY_ZH.md，Git 9a43af759b52220bc1639f5752df8227f47b84f7，固定η tower、单位、STOP与经验law。
[I3] POPULATION_JOINT_ENTROPIC_ZH.md，Git b51cea8aeb903ee71a202fc94aff217abdeb28ad，总体/自适应target条件。
[I4] Rust joint_entropic.rs，Git c674248f084d67d5691dde8d0e8f4042ca377ee7，count/N单步净reward+continuation经验求值。
这些精确来源均沿既有阅读范围复用；本页的(3)–(12)按上述有限模型直接证明，不新增论文归属。

[I4]及已有joint predictor没有自动提供hidden S、O及其reward关联模型，也没有这个递归filter。
owner-terminal adapter的观测unit经验CE亦非本页完整路径净收益；本页不改变其目标域。
没有新增数据/模型/策略、恒等式检查门、H/原生/训练或旧结果重跑；没有修改已发布文件。
本页可用于冻结新的模型接口与证明义务；仍不授予生产authority、总体保证或共享神经策略全局最优。
