# 有限正生成方向的 MM 轮询：无需 BP 的条件驻点保证

状态：SOURCE_ONLY 完整数学推导及待实现接口；0 模型、0 训练、0 优化器、0 候选、0 HIA/CI/provider 调用，0 普通 ref 修改。本文不重跑任何已有实际。有限方向直接搜索及其梯度估计是既有方法；本稿的接合是从当前 MM gap 和外向数值门逐项导出它所需的二阶 oracle 精度。没有把一般神经训练变成全局凸问题。

固定目标为同一全局终值 NDU：
J(theta)=E[Y_theta]-b delta(sqrt(1+Var(Y_theta)/delta)-1)，
b>=0，delta>0。所有比较固定输入 law、共同场景、终值评分、费用单位及版本语义。它不是逐槽递归 H36，也不由局部 Cell argmax 自动实现。
本文 theta 属于有限维欧氏空间；所有范数未注明时为欧氏范数。

## 1. 原 MM gap 与这次所需的双侧精度

记 mu(theta)=E[Y_theta]、v(theta)=Var(Y_theta)、
lambda_star(theta)=sqrt(1+v(theta)/delta)。
对 rho=(eta,lambda)、lambda>0，使用原全局辅助目标
G(theta;rho)
 =E[Y_theta-b(Y_theta-eta)^2/(2lambda)]
  +b delta-b delta(lambda+1/lambda)/2。
其精确 gap 为
A(theta;rho)=J(theta)-G(theta;rho)
 =b/(2lambda)[(mu(theta)-eta)^2+delta(lambda_star(theta)-lambda)^2]>=0。

一次轮询基点 x、步长 alpha>0，候选 y=x+alpha d，||d||=1。
旧新两侧必须使用同一个 rho；方向之间可分别选择不同的 rho，但本节全部常数及误差保证须对整次方向菜单统一成立。
真实值区间为
G(x;rho) in [l0,u0]，G(y;rho) in [l1,u1]。
旧 gap 外包围满足 A(x;rho)<=Abar0。
令 q>=0 是额外有向舍入或另已证明的保守扣减，形成实际门下界
L_d=l1-u0-Abar0-q。

这里精确恒等式为
Delta J_d-L_d
 =(G(y;rho)-l1)+(u0-G(x;rho))
  +A(y;rho)+(Abar0-A(x;rho))+q。                         (1)
每项非负，所以 L_d<=Delta J_d，即原 MM gate 的 soundness。
驻点证明还需要将整个右侧统一控制为 O(alpha^2)，不能仅引用它非负。

## 2. 不经梯度计算的显式 kappa

假设在所有本次及后续合法轮询点、方向及 alpha 上，有统一有限常数：
- lambda>=m_lambda>0；
- |eta-mu(x)|<=c_eta alpha，|lambda-lambda_star(x)|<=c_lambda alpha；
- mu 是 L_mu-Lipschitz，lambda_star 是 L_lambda-Lipschitz；
- A(x;rho)<=Abar0<=a alpha^2；
- (u0-l0)+(u1-l1)+q<=e alpha^2。

由 ||y-x||=alpha，
|mu(y)-eta|<=(L_mu+c_eta)alpha，
|lambda_star(y)-lambda|<=(L_lambda+c_lambda)alpha。
因此
A(y;rho)<=B alpha^2，
B=b/(2m_lambda)[(L_mu+c_eta)^2+delta(L_lambda+c_lambda)^2]。
把它代入(1)，得到
0<=Delta J_d-L_d<=kappa alpha^2，
kappa=a+B+e。                                           (2)

这允许明确的 conservative a；若另有更紧的 Abar0-A0 上界，可直接替换 a，不必把真实旧 gap 重复扣两次。
区间误差计的是两侧区间宽的和，没有再乘2。若接口只给点估值绝对误差 eps_i，则相应区间宽通常为2eps_i，不能把 eps0+eps1 直接当作这里的 e alpha^2。

不需要计算 BP 或 grad J 来构造(2)，但 rho 精度、L_mu/L_lambda、误差宽和旧 gap 外包围必须有真实来源。声明这些常数不等于现有模型已经满足它们。
一个合法的构造方式是对旧均值和旧根保留逐步收紧的有理包围，从中选 rho 并证明上述两个 O(alpha) 半径；不允许以未验证浮点根冒充精确旧锚。

## 3. 一次完整失败轮询给出的梯度界

设 J 在包含全部线段 [x,x+alpha d] 的邻域上可微，梯度 L_grad-Lipschitz。
有限单位方向集合 D 的 cosine measure 定义为
mu_D=inf_(||g||=1) max_(d in D) g dot d>0。
等价地，D 正生成整个参数空间；并且每个本次候选与线段都合法可行。

假设每个方向都有已完成的(2)下界，且整菜单均满足
L_d<=tau alpha^2，tau>=0。                              (3)
由 L-smooth 下界，
Delta J_d>=alpha grad J(x) dot d-(L_grad/2)alpha^2。
由(2)(3)，
Delta J_d<=L_d+kappa alpha^2<=(tau+kappa)alpha^2。
故每个 d 有
grad J(x) dot d <=(tau+kappa+L_grad/2)alpha。
若梯度非零，按 cosine measure 选方向，得到
||grad J(x)|| <= [(tau+kappa+L_grad/2)/mu_D] alpha。       (4)
梯度为零时同式自然成立。

(4)只要求一次已完成、完整覆盖的失败轮询；这是有限预算下可实际使用的结果。
程序无需计算梯度，只需保留全部方向的下界/精度/可行性证明及共同常数。若常数本身没有被模型证明，返回的只能是条件数学界。

## 4. 成功保持步长、失败缩步的算法

固定 alpha0>0、0<sigma<1、tau>0。
每个完整迭代保持当前 x、alpha 和完整冻结目标：
1. 冻结方向菜单 D_k，要求 mu_(D_k)>=mu_bar>0、单位长度和全部候选可行。固定 D 是特例。
2. 依预声明次序取得每个方向的 L 及其(2)精度。可在首次 L>tau alpha^2 时停止本轮，接受该真实候选；下一轮保持 alpha。
3. 只有全部方向已成功返回、精度与身份均成立且均不超过阈值，才记 COMPLETE_UNSUCCESSFUL；保持 x，令 alpha_next=sigma alpha。
4. UNKNOWN、预算耗尽、输入拒绝、不可行方向、数值精度未达标、stale currentness 或取消均不是第3项。暂停、保留原尝试或以明确状态结束，不能据此缩步并冒充数学失败。

设同一目标在迭代点上有有限上界 J_max，所有接受均真满足 Delta J>tau alpha^2，且分析的是无限多个“已完成迭代”，不是无限等待或异常重试。
若仅有有限次失败，之后 alpha 为某个常数 alpha_bar>0；后续所有完整迭代必成功，每次提高超过 tau alpha_bar^2，与 J_max 矛盾。
故失败次数无限，alpha_k=alpha0 sigma^(失败次数)趋于0。

此外，对全部接受步，
tau sum_(success k) alpha_k^2 <= J_max-J(x0)，
所以成功步长平方可和；失败步位移为零。
严格逐项不等式不必强行写成无限和仍严格；上述弱总界足够。

此结论需要 tau>0 才能直接用统一 forcing function 排除固定正步长下无限成功。
tau=0 时不能从这个论证沿用相同结论；某些额外离散网格前件可能给其它结果，但不属于本合同。

## 5. 失败子列的驻点与约束/子空间边界

在全部失败基点，由(4)和 alpha->0，梯度范数趋零。
若失败基点落在紧集内，它至少有一个聚点；梯度连续给每个失败子列聚点 grad J=0。
所以“至少有一个驻点聚点”还需有界/紧致迭代前件。仅有 J 有上界不保证参数不逃向无穷。
本稿不据此宣称整个参数序列收敛、所有成功点聚点驻点、局部最大或全局最优。

对受约束 Theta，(4)要求所有正生成方向的候选与线段都合法。一般边界点不满足这一前件。
反例：Theta=[0,1]、J(x)=x、x=1。+方向不可行，-方向无改进。把“不可行”当成失败方向并套完整空间定理，会错误推出 grad J=0；真实梯度为1。它只是一个合法约束最优点。
若要边界结果，须另用可行切锥/投影驻点度量和相应几何覆盖，不得把同一 mu_D 原样套上。

若只在一个固定 r 维参数子空间 S 轮询，则定理给
||P_S grad J(x)||<=[(tau+kappa+L_grad/2)/mu_(D,S)] alpha，
而不是全模型梯度范数。低维 head/LoRA/选定坐标实验必须按这个范围报告。
完整 p 维坐标方向 D={+/-e_j} 的 mu_D=1/sqrt(p)，一次失败需2p个方向；这是有限而可能昂贵的菜单，非维数无关方法。

## 6. 可以由光滑终值表示给出的保守常数

为了使“存在常数”变为可复核接口，可考虑同一共同场景上的 C2 终值表示，在覆盖所有线段的凸邻域内：
Y_theta in [L,U]，D=U-L，
||grad_theta Y_theta(omega)||<=B1，
||Hess_theta Y_theta(omega)||_op<=B2，
并有足够的可测/支配条件使微分与期望交换。

则 L_mu<=B1。
因为 grad v=2E[(Y-mu)grad Y]，且 E|Y-mu|<=sqrt(v)<=D/2，
有 L_v<=D B1。
又 grad lambda_star=grad v/(2 delta lambda_star)、lambda_star>=1，
可取 L_lambda<=D B1/(2delta)。

对随机终值的函数 J，其二阶 Fréchet 导数算子在 L2 中范数不超过 b：
J(Y)=E Y-b sqrt(delta)||(sqrt(delta),Y-EY)||+b delta，
其中中心化投影的算子范数为1，范数项的分母至少 sqrt(delta)。
链式法则遂给一个合法保守值
L_grad <= b B1^2+(1+bD)B2。
若另已证明 bD<=1，则一阶随机权重非负且期望为1，第二项可收紧为 B2：
L_grad <= b B1^2+B2。

这是条件推导，不是对现有 HCSN/encoder 已观测出的常数。状态 reset、离散路由、真实时间费用和分支边界可能破坏 C2 或共同邻域；当前 literal 实现还需其自身数学/机器桥。
本轮询定理直接使用光滑 J 和 MM gap，本身不另外需要 bD<=1；如果 oracle 的评分/核误差传播是靠 NDU 单调性得到，则那份传播的 bD<=1 门仍须保留。

## 7. 固定辅助参数门的明确反例

取一维 theta in [-1/4,3/4]，确定终值 Y_theta=-1+theta，
b=1/4、delta=1。因此 J(theta)=-1+theta，grad J=1，L_grad=0；
完整支持 [-5/4,-1/4]，D=1，bD=1/4。
在基点 x=0 使用现有固定 profile eta=-1/4、lambda=1。此时旧根精确为1，但均值锚不是接触点：
A0=Abar0=(1/8)(-1+1/4)^2=9/128。

对正方向 y=alpha，直接展开同一 G：
Delta G_+=19alpha/16-alpha^2/8，
L_+=19alpha/16-alpha^2/8-9/128。
若 0<alpha<=1/32，
L_+<=19/512-36/512=-17/512<0。
负方向的
L_-=-19alpha/16-alpha^2/8-9/128<0。
D={-1,+1} 是完整单位正生成集，mu_D=1，两个候选均可行。

因此，若错误地仅凭“该 gate 总是 sound”就执行所有失败缩步，它会永远留在 x=0、alpha趋零，但真实梯度始终为1。这里没有数学或机器 false acceptance；失效的恰是(2)的 O(alpha^2) 精度前件。新 gap A1 在 alpha->0 时趋于9/128，不是 O(alpha^2)。

这也说明为什么当前固定 eta=-1/4、lambda=1 的 HIA 五 u64 门不能直接获得本稿的驻点结论。固定 lambda 对有正方差的基线也通常有同样的非消失 gap。特殊精确接触实例可另证，不构成一般保证。

## 8. 固定 u64 精度、lambda 域与真实参数存储

现有固定 profile/S=2^40 的五整数门统一量化损失严格小于
q_max=35/(16S)=35/2^44。
这是常数上界，不是对任意 alpha 的 e_q alpha^2 上界。若想用这份统一界满足后者，至少需要
S>=35/(16 e_q alpha^2)。
相应地，固定 S 的此种证明只能覆盖 alpha^2>=35/(16S e_q) 的尺度。某些逐字精确整数量化例可能 q=0，但必须另有该步的更强 witness，不能由固定分辨率统一推得。

提高 S 受 checked-u64 量程限制。本次视频盒的左右矩部分统一上界为(175/8)S，扣减项还占用右侧量程；任意精度 alpha->0 不能永远依赖同一个有限 u64 profile。
因此可执行版本有两条不同范围：
- 有限精度终止：预先固定 alpha_min 和所有精度/量程门，在一次完整失败后给(4)的有限容差；
- 数学渐近版本：允许随 alpha 提高的任意精度/多字数表示和真正达到所需区间宽，另有合法物理预算；不能把此极限当作现有固定硬件已经执行。

类似地，lambda_star可能超过既有 Fraction 核的 [1,64] 域。若 lambda_star>64 而辅助值强制<=64，其误差有固定正下界，不可能 O(alpha)。每个合法轮询区域必须另证精确尺度在可逼近的已准入域内；不能把截断误差删除。eta、delta、位宽和 op cap 也都保留真实入口拒绝。

实数 y=x+alpha d 与实际浮点参数编辑不是自动同一对象。若真实编辑为 y_tilde=x+alpha d+r，且 ||r||<=c_r alpha^2，另有 J 的值 Lipschitz 常数 L_J 和针对真实 y_tilde 的(2)，则由
|J(y_tilde)-J(x+alpha d)|<=L_J c_r alpha^2
可在(4)中把 kappa 替换为 kappa+L_J c_r。新点 gap 的 B 必须按真实位移上界另算，不能仍无条件使用距离恰为alpha的版本。
固定 FP32/FP64 参数在极小 alpha 下可能直接舍入为同一 checkpoint，这时 r 为 O(alpha) 而不是 O(alpha^2)。本稿不证明有限机器参数空间中的实数全梯度驻点。

## 9. 预算、额外训练成本与无限序列的含义

一次完整失败轮询通常需要所有方向的真实候选估值。预算合同必须在调用前说明完整菜单的可行性；剩余预算不足时只能停为 BUDGET_LIMIT，不能将未评方向填成失败。
“无限完成迭代”的理论可理解为允许预算增长的一族过程；任何单次有限 GPU/CPU/费用预算不会自动实现这个极限。有限实际只可报告已发生的完整失败证据及其条件界。

每次候选的 net terminal Y_theta 必须包含目标所承诺的运行费用。若新增观察/验证/selector费用是由比较器另扣，为了保持(2)，其扣减与相应误差总和也必须有 O(alpha^2) 上界，或明确计入 e。
固定正开销不会随 alpha平方消失，因而不能隐含满足该前件。

还要区别“优化某个固定策略质量函数 J(theta)”与“把搜索过程本身的全部已付费用放入总效用”。若一次失败 poll 也消耗费用/预算，后者的完整状态会改变，即使 theta不变。算法第4节的“失败保持 x，所以J不变”不再描述该总控制过程。
因此不能把本稿的质量值单调序列直接宣传为训练全过程净收益单调。若要包含全部试探费用，需要以(策略、已付账单、预算、信息状态)建立新的目标/控制证明；未知费用不能填0。

即使每个接受步自身净收益为正，许多被拒/失败试探的费用也可能使全过程净收益为负；本稿不以未来调用次数假定摊销。费用作为实际旁账时必须明确旁账范围。

## 10. 自适应查询、统计覆盖与历史身份

理论中的 J 是固定真实函数，(1)(2)是实际查询点上的真不等式。
若通过统计区间实现 oracle，所需事件是对所有实际选到的版本、rho、方向、alpha及查询时刻同时覆盖。仅有每次固定点的置信度，不能直接在自适应停止/选点后推出整条路径成立。
可以条件于一份已证明同时有效的覆盖事件作上述确定性推导；覆盖概率仍由那份独立校准合同决定。本稿不制造新的 encoder/law 或总体校准。

在冻结的有限经验 atom law 上做精确保存数据运算，是另一种明确的目标；对该固定经验函数可无统计误差，但不自动给未见样本或人群的结论。validation选方向/候选后再次读取test来改策略会改变原冻结合同。

版本接合也不是数学符号的附属细节：
- 所有 L 的旧点必须对应同一 x，不能混用并发更新后的参数；
- 未接受的新候选不得改变当前 x；
- 成功提交必须对应已比较候选和真实原子提交/版本CAS；
- stale/取消/回执未知是独立状态，不得记作 COMPLETE_UNSUCCESSFUL。
一旦换目标、输入 law、费用单位或参数表示，原单调序列和 kappa 前件都须重新绑定。

## 11. 最小接口及停止语义

建议的后继接口仅依赖函数值/矩，不调用BP：
PollRequest固定 objective_family/global-profile、input-law identity、old checkpoint/version、alpha、tau、sigma、完整D、方向顺序、feasible域、rho精度与moment/root来源，以及a/B/e/L_grad/mu_bar的证明来源。
每方向保留 intent -> actual_attempt -> returned/failed/unknown，先保存 old/new G区间、Abar0、真实q或其完整上界、L和所有拒绝前缀，再判断阈值。
只可能产生：
ACCEPTED：某一完整返回 L>tau alpha^2，实际提交同一候选；
COMPLETE_UNSUCCESSFUL：完整方向菜单均返回，所有误差/域/预算前件成立，所有L不超过阈值；
INCOMPLETE/UNKNOWN/NUMERIC_LIMIT/BUDGET_LIMIT/STALE：不触发数学失败缩步，不把未发生的估值补为0。

坐标版本可用 D={+/-e_j}，以有理保守 mu_bar=1/p 代替1/sqrt(p)进行完全有理的上界记账；得到的范数界较宽但方向几何无sqrt计算。
若只改r维子空间，返回字段必须是 projected_gradient_bound，不命名为全模型stationarity。
有限停止条件可取一次真实 COMPLETE_UNSUCCESSFUL 后，已证常数给
(tau+kappa+L_grad/2)alpha/mu_bar <= requested_tolerance。
若当前预算在成功步后耗尽，不能借前一个不同点的失败界宣称当前点也已达到该容差，除非另有点间Lipschitz桥。

## 12. 本次可交付结论与明确未完成项

已完整证明：
(1) MM下界的精确松弛分解；
(2) 可用的 kappa=a+B+e；
(4) 一次完整失败的显式梯度界；
成功保持/失败缩步且tau>0时无限完成过程的步长趋零，以及紧失败子列的驻点性质。
给出了固定旧锚在非驻点无限缩步、以及不可行方向不能当失败的两个解析反例。

未证明也未执行：当前HCSN全参数满足光滑常数、当前encoder为充分状态、未知费用被覆盖、当前固定u64/FP精度支持任意缩步、全方向有限物理预算充分、全部神经训练全局最优、任何新实际策略激活。
当前已冻结gate/33源/机器输入/历史UNKNOWN均未修改。本稿只是独立后继训练方法的完整条件证明和接口规格，实际owner/算法源码及资格菜单需另行审阅。
