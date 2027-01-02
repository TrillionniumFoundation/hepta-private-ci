# Encoder、声明信息集与物理全局终值 NDU：统一误差桥

状态：SOURCE_ONLY 数学证明与消费合同；本包没有导入或执行候选、数值菜单、模型、优化器、H/HIA、Rust 或 CI，也没有移动普通 refs。

## 0. 既有结论与本次增量

本稿接续并随包保留：
- 原全局 encoder 桥 1cfdabe1f60fc66d6485092f7eb786d7a04e07b5，特别是其 §2–5 的终值因子化、同策略耦合、K 与 2E。
- 原有限状态充分性正文 4a30330d7c722630d32c97c089813eb511e77c67 及 TV 尖锐性补充 141310a78e57bc83199dab971afdf5afd136422f。
- 信息集直接全 Π 包 6e28f4cb3a83de6da470703dedc1a21891ed1534 的原 proof/contract、information_partition.py 和 information_oracle.py。

因此 K、乘积耦合与 2E 并非本稿新发现。本次增量是：将这些结论绑定到同一个声明信息集的完整 Π；区分隐藏树路径与 actor 信息；明确 oracle 数值 gap 的一次计入、物理成本与当前版本的拒绝条件；并给出不需 beta D 门的范围无关终值扰动界。没有声称当前 encoder 已经通过这些物理前件。

本文唯一目标族为 global_terminal_ndu：
J_P(Y)=mu_P-beta*delta*(sqrt(1+Var_P(Y)/delta)-1)，beta>=0，delta>0。
全 episode 终值只读出一次。逐槽递归 NDU、每输入条件 NDU 的平均及未计费用的重建质量，是不同目标，须另行绑定。

## 1. 共同域与 TV 约定

固定共同闭区间 [L,U]，D=U-L>=0。所有比较中实际终值、声明终值及同概率空间内的线性连接均落在此区间。beta、delta、终值单位和初始总体 law 相同；它们不是待比较模型自行选择的参数。

TV(P,Q)=sup_A |P(A)-Q(A)|。有限空间中为半个 L1 距离。对于有界 f：
|integral f d(P-Q)| <= osc(f) TV(P,Q)。
本式使用振幅而不是 sup|f|，没有额外因子 2。

delta 有终值平方的尺度；beta 与另一写法
Phi_{d,b}(Y)=EY-b*(sqrt(d+Var)-sqrt(d))
的对应是 d=delta、b=beta*sqrt(delta)。不能把两种同名 beta 的数值无条件互用。

## 2. Law 扰动：K=D+beta D²/2

设 y 是同一事件空间上的同一函数，值域在 [L,U]。令 nu=Q-P、P_s=(1-s)P+sQ、mu_s=E_{P_s}y、v_s=Var_{P_s}y。因 y 有界、delta>0：
mu_s'=integral y dnu，
v_s'=integral (y-mu_s)² dnu。
第二式利用 nu 的总质量为 0；mu_s 始终在 [L,U]，故平方函数的振幅不超过 D²。

令 psi_s=sqrt(1+v_s/delta)>=1。直接微分得到
dJ_{P_s}(y)/ds
=integral [y-beta*(y-mu_s)²/(2 psi_s)] dnu。
其绝对值至多
[D+beta D²/(2 psi_s)] TV(P,Q)
<=K TV(P,Q)，K=D+beta D²/2。
沿 s 从 0 到 1 积分：
|J_P(y)-J_Q(y)|<=K TV(P,Q)。                                      (2.1)

此结论不需要 beta D<=1。delta 从统一上界中消去，只因风险对方差的导数 beta/(2 psi) 不超过 beta/2；原目标和具体风险值仍依赖 delta。

K 是覆盖全部共同宽 D 支持与 law 的最佳统一线性常数。取 P=point_mass(U)，Q_t=(1-t)point_mass(U)+t point_mass(L)，0<t<1，则 TV=t，且
[J_P-J_{Q_t}]/t
=D+beta D²(1-t)/(sqrt(1+D²t(1-t)/delta)+1)。
t 向 0 递减时趋于 K。D=0 时所有终值相同、两边均 0；beta=0 时为均值的尖锐常数 D。此为纸面极限，不是新数值实验。

## 3. 同一概率空间上的终值误差

设 ||Y-Z||infinity<=epsilon，Y、Z 同时在共同盒中。

### 3.1 beta D<=1 时的系数 1

令 Y_s=Y+s(Z-Y)、mu_s=EY_s、v_s=Var Y_s。微分给
dJ(Y_s)/ds
=E[(1-beta*(Y_s-mu_s)/sqrt(1+v_s/delta))*(Z-Y)]。
括号内权重非负，因为 Y_s-mu_s<=D；其期望恰为 1。因此
|J(Y)-J(Z)|<=epsilon。                                           (3.1)

证明只使用共同盒内的连接段，不借平移后越出该盒的变量。beta D=1 仍成立，但仅保证非严格单调。确定平移满足 J(Y+c)=J(Y)+c。

### 3.2 任意 beta>=0 的安全界

令 C_0 X=X-EX 为 L2 正交投影，sigma_X=||C_0 X||2。则
|sigma_Y-sigma_Z|<=||C_0(Y-Z)||2<=||Y-Z||2<=epsilon。
函数 t -> sqrt(delta+t²) 在 t>=0 上为 1-Lipschitz，而
J(Y)=EY-beta*sqrt(delta)*sqrt(delta+sigma_Y²)+beta*delta。
故无 beta D 门时仍有
|J(Y)-J(Z)|<=(1+beta*sqrt(delta))*epsilon。                       (3.2)

共同盒还给导数绝对权重界 (1+beta D)epsilon。可取两者中已证明的较小上界；本稿主接口固定
默认 C_Y=1（beta D<=1），否则 C_Y=1+beta*sqrt(delta)；更一般地，C_Y 可代表上述任一已证明的终值 Lipschitz 系数。
有理消费端不需要新增求根：可输入已验 s_delta>=0、s_delta²>=delta，取 C_Y^+=1+beta*s_delta。也可直接用有理 1+beta D。不得用未经上包围的浮点 sqrt。

beta D>1 时 (3.1) 一般错误；不能仍把终值误差按系数 1 加入。非单调区 J 也未必落在 [L,U]，故不能仅以 D 截断其值差。

## 4. 三层对象：物理历史、声明树路径、actor 信息

固定有限期限 T。停止的轨迹按原净终值补为吸收态；失败、未决和 reset 都须按同一事件/时钟合同处理。

H_t 是截至 t 的分析用物理历史，可含 actor 不可见的潜在状态，但不以未发生的未来回执扩充 actor 信息。O_t 是真正可观察的历史；encoder 产生 I_t=E_t(O_t)。实际决策只能依赖 I_t 中合法可见的内容。

声明模型的完整路径 Z_t 保留定义 law 所需的分支，其中也可以有隐藏分支。其 actor 信息由 chi_t(Z_t) 读出。要求存在前缀一致的可测投影 Phi_t:H_t->Z_t，并在所有相关历史上满足
E_t(O_t)=chi_t(Phi_t(H_t))。                                    (4.1)

(4.1) 是信息与执行接口的前件，不是给树节点写同一个 label 就已证明。verifier 可以检查隐藏节点/目标/账本身份；这些字段不能因此进入 actor 输入。

若模型直接以编码历史为状态，Z_t=I_t 是更强的特例。一般信息集模型允许相同 information label 下有不同隐藏节点及条件 law，不强迫隐藏节点的 kernel 相同；原 6e28 oracle 正是对完整树定义 law、对 information labels 限制策略。

声明的完整纯策略集 Π 给每个信息类选一个合法 action label。所有拟比较 Π 使用的物理动作与声明节点的完整执行合同必须匹配，组内 label 菜单一致；实施所选 label 的动作语义、版本、预算与失败效果也相符。允许预先声明一个共同可行子菜单，但比较类须相应限定；声称覆盖完整物理动作类时还要完整合法菜单一致，不能省略额外可用动作的类损失。原信息集准入还检查 perfect recall 与同一路径不重复信息类；它没有验证物理可见性或动作完备性。

对固定 pi in Π，声明决策为 pi(chi_t(Z_t))，物理 lift 为 pi(E_t(O_t))。两条投影路径匹配时，由 (4.1) 保证动作相同。若交付的是另外一个共享参数网络、近似动作选择或读取了额外信息的程序，不能称为该 lift，须另给实现误差或重新声明策略类。

## 5. 统一条件核误差与非 Markov 物理过程

设 Q_t(.|z,a) 是声明树的完整下一事件 kernel。其事件包含下一个树分支、停止/失败、评分和费用累计所需的共同标记。P_t^Phi(.|h,a) 是真实下一事件经同一投影后的条件 law。

对每个 pi in Π 可达的每个物理历史 h、每个待比较的可行动作 a，要求
TV(P_t^Phi(.|h,a),Q_t(.|Phi_t(h),a))<=epsilon_t，
0<=epsilon_t<=1。                                               (5.1)
初始投影 law 另满足 TV<=epsilon_init。所有 epsilon 是确定的统一上界，或在一个明确的同时有效校准事件上成立的上界。

真实过程无须对当前 latent 向量 Markov；P_t^Phi 可以依赖 h。若只观察到投影历史 z，其条件 law 是这些真实条件 law 的混合，(5.1) 的统一界仍成立。不能用训练数据平均 TV、某一条政策的访问频率误差、只对完成回执的误差代替 (5.1)。

在有限事件空间，逐步最大耦合可显式构造；一般空间要求相应可测耦合成立。初始匹配概率至少 1-epsilon_init；条件于此前均匹配，第 t 步动作相同并可使下一事件继续匹配的概率至少 1-epsilon_t。归纳给
q=1-(1-epsilon_init)*product_{t=0}^{T-1}(1-epsilon_t)，
TV(P_pi^Phi,Q_pi)<=q。                                          (5.2)

q 无须各步误差独立；只用匹配前缀上的统一条件上界。它不等于真实分离概率。也有 q<=min(1,epsilon_init+sum epsilon_t)。若不使用可测最大耦合，可直接以逐步 kernel 三角不等式得到后一个和式界；不能无前件把任意历史加权均值放入乘积。

随机策略只在共同的合法行为 kernel/独立随机源已绑定、匹配历史时能同步动作的情况下扩展。当前全 Π oracle 的结论首先针对其完整纯计划，不自动覆盖期望预算约束下的任意随机混合。

## 6. 固定 pi 的物理值误差

声明 terminal 是同一个有界可测函数 bar r(Z_T)。真实物理净终值为 Y(H_T)。要求对全部相关物理终端历史统一有
|Y(h_T)-bar r(Phi_T(h_T))|<=epsilon_Y。                          (6.1)
二者均在 [L,U]。若评分还依赖被投影丢掉的历史、随机 target 或费用，则须把相应信息纳入投影事件/累计状态，或者证明 (6.1)；不能只在已保存样本上拟合一个输出后声称成立。

在真实概率空间先以 bar r(Phi_T(H_T)) 替换 Y，使用 §3；再保持同一 bar r，替换投影轨迹 law，使用 §2 和数据处理的 TV 收缩。因此对每个 pi in Π：
|J_real(lift(pi))-J_declared(pi)|<=E，
E=C_Y epsilon_Y+K q。                                           (6.2)

beta D<=1 时即 E=epsilon_Y+(D+beta D²/2)q。
若参数为统一有理上界，则以 C_Y^+ 得保守 E^+。没有对真实轨迹再运行一个 NDU 递归；此处 J 只在最终完整 law 上作用一次。

随机费用必须与输出共同建模。若同一物理路径上 terminal score 误差<=e_T、每个实际已发生费用换算误差<=c_t，可在相同计费与停止合同下用 epsilon_Y=e_T+sum c_t。共同随机费用只有作为两边同一实际量在同一算子位置出现时才能抵消。均值相同、相同区间或同名单位均不够。None 不代表费用为 0。

## 7. 消费完整全 Π oracle 的 B

原 oracle 正常完整返回为每个 pi 提供 [l_pi,u_pi]，并选择 pi_hat 取得最大下界：
L_oracle=max_pi l_pi，U_oracle=max_pi u_pi，B=U_oracle-L_oracle。
本节 L_oracle/U_oracle 是求解器界，与 §1 的终值支持端点 L/U 分开。
于是 l_pi<=J_declared(pi)<=u_pi，J_declared(pi_hat)>=L_oracle，且
sup_{pi in Π}J_declared(pi)-J_declared(pi_hat)<=B。                (7.1)

B 必须来自同一完整 Π 的已完成枚举，已含根区间等原数值 gap。仅已完成前缀的 max upper 不是完整 Π 的上界。不能再把同一 root width 加一次，也不能用训练 loss、某个最优值点估计或另外一个动作类替换 B。

结合 (6.2)，直接得到物理上下界与同类 regret：
sup_{pi in Π}J_real(lift(pi))<=U_oracle+E，
J_real(lift(pi_hat))>=L_oracle-E，
sup_{pi in Π}J_real(lift(pi))-J_real(lift(pi_hat))<=B+2E。         (7.2)

若有各策略单独、同时有效的 E_pi，可用
max_pi(u_pi+E_pi)-(l_pi_hat-E_pi_hat)
作为同一固定所选策略的更紧界；这不是许可在 test 上重新选策略。

常数 2 在一般统一模型误差下不可删去：两个确定终值策略，真实值 0、-2e，声明值都为 -e，固定 tie 选后者；B=0、每策略误差 e，真实 regret=2e。

## 8. 编码类、完整物理类和执行类不能互换

若完整物理可行策略类 Π_phys 包含 lift(Π)，定义
A_class=sup_{pi in Π_phys}J_real(pi)-sup_{pi in Π}J_real(lift(pi))>=0。
则完整物理 regret 至多 A_class+B+2E。A_class 未知时保留未知；不能因当前 oracle 完整枚举自己的 Π，就把它填 0。

另一个方向同样重要：若真实共享 theta 策略类不含所选 lift，(7.2) 还不能作为该程序的部署保证。需要可执行映射，或对实际执行策略的独立差界。普通逐状态 Bellman 的拼接前件不是此有限信息集枚举的自动结论。

若全部历史状态精确充分、允许全部相应历史选择且闭合前件成立，可以另证类损失为 0；那是额外命题。完整 Π 受期望总预算等跨轨迹耦合约束时，纯计划枚举/逐路径可行性不能无证明替代随机预算策略类。

## 9. 实现与置信范围

所有前件必须绑定同一个 objective、初始总体 law、encoder/decoder/模型版本、actor 可观察信息、动作/时钟/reset 合同、终值来源与费用单位。动态训练更新、异步未决效果或不同 context law 会改变这些对象；只能在已覆盖的版本域内使用统一界，或关闭旧 epoch 后重新准入。

统计校准若给概率至少 1-alpha 的同时事件，本文结论在该事件上成立。数据自适应的 encoder、模型与 policy 选择必须已被该事件共同覆盖。只固定一个候选的区间，事后选多个候选中最好的，不能继续沿用同一 alpha。

应明确是给定训练数据后的冻结未来 law，还是把训练数据/初始输入随机性也放入总体 law。E_D[J(Y|D)] 与 J(Y) 通常不同；不能通过平均条件 regret 偷换全局目标。

具体字段、拒绝状态、费用与 actor 信息边界见 CONSUMPTION_CONTRACT_ZH.md。本稿只给条件证明和完整来源，不把 payoff_scope 字符串、哈希一致、签名、HIA 原生算术正确性或已有有限数据质量结果当成 uniform 物理准入。
