# Encoder 状态压缩到全局 NDU 控制：条件误差界与混叠下界

状态：独立复核后的 V3 条件推导修订，尚无新增科学执行。本版保留原 TV 路线，分别限定最优 continuation 与实际部署策略 continuation 的 W1 敏感度；误差参数仍须另行证明或估计，源码存在不意味着它们为零。

来源：V2 原件 Git blob 95d921ae97cbda9543c0ad5f4f555ec9046b1a98，9707 B / SHA256 e650c529a35865fa8c58dc3010c082134f88cad457d505d4635a7bba9ba65432，完整保留。本版不修改原件，不修改任何已冻结实验或目标。主要修订是第3.1、4、5节的策略量词，另显式写出事件度量、历史策略拼接及直接 STOP 的范围。

## 1. 对象和同一个原目标

h_t是决策时的完整可用历史，z_t=E_t(h_t)是encoder和状态更新器保留的信息。剩余预算、已生成前缀、时钟等决定合法动作的量必须保留，或者另给精确动作对应。编码初始输入不自动证明随后z_t具有Markov充分性。

采用项目当前固定单步真实函数：
F_P(Y)=E_P Y-beta(sqrt(1+Var_P(Y))-1)，beta>=0；
H_a(u)=A_a u+B_a logcosh(u)，u属于I=[-4,0]。
相关H在I上连续严格递增，统一斜率下界m_t>0、上界M_t。

STOP是直接终值G_t(h)，不经continue H；mandatory setup单列。
继续值：
Q_t(h,a)=H_{t,h,a}^{-1}(r_t(h,a)+F_{P_{t,h,a}}(V_{t+1}(H')-c_t(h,a,H')))。
抽象模型用相同合法动作、抽象下一状态与同事件费用形成hat Q_t(z,a)。

动作a表示完整的控制合同。若a包含随机输出分配，须先定义其联合law及clock/operator；不能把具有不同H的动作无定义地放入同一个概率混合。以下策略可以确定地选择这样的联合law控制；额外策略随机化须在两系统中具有同一个明确评价语义。

## 2. 原F的稳定性

### 2.1 固定law，完整payoff盒上的单调性和1-Lipschitz

所有可比较payoff及连接线段位于共同盒[l,u]，D=u-l，beta D<=1时，
partial F/partial Y_i=p_i[1-beta(Y_i-mu)/sqrt(1+v)]>=0，
这些导数之和为1。因此
Y<=Y' => F_P(Y)<=F_P(Y')，
|F_P(Y)-F_P(Y')|<=max_i|Y_i-Y'_i|。

对一般有界随机变量，在同一耦合空间上沿线段求导，再用有界支配收敛得到相同结论。原F未被替换为另一风险泛函；beta D<=1是明确的充分前件。

### 2.2 不同law的尖锐total variation系数

定义TV(P,Q)=sup_A|P(A)-Q(A)|。同一个可测payoff Y取值于[l,u]时，

|F_P(Y)-F_Q(Y)|<=C(D)TV(P,Q)，C(D)=D+(beta/2)D^2。       (L)

证明：均值项满足|mu_P-mu_Q|<=D TV。
方差使用Var_P(Y)=min_b E_P[(Y-b)^2]，最小点mu_P属于[l,u]。
对任何b属于[l,u]，(Y-b)^2振幅至多D^2，因此两个期望之差至多D^2 TV。
对两个下确界应用同一界，得|Var_P-Var_Q|<=D^2 TV。
sqrt(1+v)在v>=0上的导数不超过1/2，合并即得(L)。

该仅依赖D、beta的统一系数是尖锐的。取P=delta_u，
Q_epsilon=(1-epsilon)delta_u+epsilon delta_l，则
TV=epsilon，
F_P-F_Q=epsilon D+beta(sqrt(1+D^2 epsilon(1-epsilon))-1)。
除以epsilon并令epsilon趋近0，极限为D+(beta/2)D^2。
beta=0、D=0各有自然退化形式。
(L)本身不要求beta D<=1；第2.1节及后续payoff传播需要它。

## 3. 将输出与费用保留在同一个事件中

抽象一步事件omega=(z',kappa)。真实历史/动作推前law为P^E_{t,h,a}，
模型law为hat P_{t,z,a}。要求在全部可达合法(h,a)上一致成立：

- |G_t(h)-hat G_t(E_t(h))|<=epsilon_stop,t。
- |r_t(h,a)-hat r_t(E_t(h),a)|<=epsilon_r,t。
- |c_t(h,a,H')-hat c_t(E_t(h),a,omega)|<=epsilon_c,t，逐事件成立。
- 使用TV路线时，TV(P^E_{t,h,a},hat P_{t,E_t(h),a})<=epsilon_P,t；第3.1节允许在适用payoff上改用W1路线。
- sup_{u属于I}|H_{t,h,a}(u)-hat H_{t,E_t(h),a}(u)|<=epsilon_H,t。
- 真实/抽象合法动作集合相同；各continue RHS属于相应H(I)。
- 所有用于比较的真实/抽象continuation payoff及其连接线段处于同一宽度D_t的盒，beta D_t<=1。对最优值与固定策略分别核实这一前件；若需要由递归定义推出历史策略动态规划，盒还须覆盖全部合法可拼接continuation，而不只是已选动作或两条已求值路径。
- 相应H及hat H的斜率都至少为m_t；价值及逆区间处于声明域。

上述“全部可达”是声明策略类下的全部历史及合法动作，不能缩成当前执行所访问的有限节点。抽象值须在真实推前和模型law共同事件域上均有定义。真实到抽象的事件映射、动作对应、时间层及同事件费用必须固定且可测；若算法另有私人记忆，它须纳入状态或另定义相同策略评价语义。

可以将完整随机费用并入omega，使epsilon_c=0；若费用另有逐事件数值或预测误差，则显式保留epsilon_c。平均费用误差不能替代逐事件误差前件。

同一H给epsilon_H=0。仅A、B有差异且|u|<=4时，由logcosh(u)<=|u|得
epsilon_H<=4|A-hat A|+4|B-hat B|。
这是保守界，不需要新超越函数计算。

### 3.1 连续latent的Wasserstein替代界

TV可能不适合支撑不重合的连续隐空间；不能用有限样本MSE直接填epsilon_P。
共同事件空间采用与其可测结构相容的度量d，例如带Borel sigma代数的Polish空间；P、Q在同一空间上具有有限一阶矩。固定同一个可测payoff f，假设它是K_t-Lipschitz，范围仍在宽度D_t的共同盒。这里不是比较两个不同readout后直接忽略其差异。
则

|F_P(f)-F_Q(f)|<=(1+beta D_t)K_t W1(P,Q)。                (W)

证明：取任意耦合(X,Xhat)，Y=f(X)、Z=f(Xhat)，
Y_s=(1-s)Y+sZ，Delta=Z-Y。沿共同耦合空间有
dF(Y_s)/ds=E[(1-beta(Y_s-EY_s)/sqrt(1+Var(Y_s)))Delta]。
因|Y_s-EY_s|<=D_t，其绝对值至多(1+beta D_t)E|Delta|。
积分并用|Delta|<=K_t d(X,Xhat)，再对耦合取inf即得(W)。
该law界本身不要求beta D_t<=1；child误差的1-Lipschitz传播仍需它。

当D>0时，系数1+beta D也是统一尖锐系数；D=0时payoff恒定，真实差为0。实线度量、f(x)=x下，取
P_epsilon=(1-epsilon)delta_u+epsilon delta_l，
Q_epsilon,eta=(1-epsilon)delta_u+epsilon delta_(l+eta)，0<eta<D。
W1=epsilon eta；先令eta趋0，再令epsilon趋0，
[F_Q-F_P]/W1趋于1+beta D。

应用到最优值时，同一payoff是
f_t^*(z',kappa)=hat V_{t+1}^*(z')-hat c_t(z,a,(z',kappa))；
应用到一个固定部署策略hat pi时，它改为
f_t^pi(z',kappa)=hat V_{t+1}^{hat pi}(z')-hat c_t(z,a,(z',kappa))。
分别记全声明历史/动作域上的已证Lipschitz常数K_t^*和K_t^pi。固定策略只需覆盖该策略实际指定的动作及其全部可能未来历史；用全动作一致常数也是充分的。K_t^*不能自动用于f_t^pi，即使hat pi在模型初态最优；最优值可平滑而策略的值在状态切换处不连续。

对j属于{*,pi}，law误差可选择
epsilon_law,t^j=C(D_t)epsilon_P,t，或
epsilon_law,t^j=(1+beta D_t)K_t^j epsilon_W,t。             (Wj)
只有对这个同一f_t^j两套前件都成立时，才能取两界较小者。
TV路线对共同盒内任意有界可测payoff成立，不增加Lipschitz前件；
W1方案不要求同时证明小TV。一个明确耦合的E[d]上界也可直接替代W1上界。
经验样本平均、sliced distance或判别器分数并非自动的全状态一致W1上界；
K_t^j必须是已验证的完整payoff敏感度，不能将它隐含为1。
若存在同一个K_t同时覆盖f_t^*与f_t^pi，则可为两者采用共同epsilon_law,t；否则必须保留分别的两条误差递推。

## 4. 全局有限horizon误差定理

真实最优值可以对完整历史策略取sup；抽象最优值在z上求解：
V_t^*(h)=max(G_t(h),sup_a Q_t^*(h,a))，
hat V_t^*(z)=max(hat G_t(z),sup_a hat Q_t^*(z,a))。
若没有合法continue动作，节点只取直接STOP；sup空集约定为负无穷，不调用空law或H逆。终端同样直接使用终值。

设e_T^*=epsilon_stop,T，
d_t^*=epsilon_c,t+epsilon_law,t^*+epsilon_r,t+epsilon_H,t，
e_t^*=max(epsilon_stop,t,(e_{t+1}^*+d_t^*)/m_t)。       (E*)

则全部可达h满足
|V_t^*(h)-hat V_t^*(E_t(h))|<=e_t^*。

证明：先在同一个真实推前law内替换child价值和同事件费用。
逐事件差至多e_{t+1}^*+epsilon_c,t，第2.1节给相同的F误差。
再固定最优抽象payoff f_t^*而替换law，按(L)或(Wj)加入epsilon_law,t^*，最后加rate误差。

若x=H(u)、y=hat H(v)且u,v属于I，则
|H(u)-H(v)|<=|x-y|+epsilon_H,t。
由斜率下界，
|H^{-1}(x)-hat H^{-1}(y)|<=(|x-y|+epsilon_H,t)/m_t。
故continue Q之差不超过(E*)第二项。sup与max不扩大一致误差，
加入直接STOP误差后反向归纳完成。

这里不先假设真实最优策略是z-Markov；第3节的一致条件覆盖同一z的全部历史。
本定理使用所声明的递归、时间一致目标。真实历史策略类须允许逐后继历史拼接，抽象策略类也须允许按抽象状态作合法选择；共同模型参数若跨节点耦合限制策略选择，不能无证明改成逐节点自由sup。
可测性、正则条件分布、动态规划成立及可测近最优选择等前件仍须满足。有限历史节点且每节点有限动作的DAG可直接取有限最大值并拼接，单纯“状态有限”不代表连续动作也已取得最大值。
若需要从策略评价推出所写Bellman式，使用共同盒内F的单调性与H递增性：各子树的最优值支配每个可行子策略，再利用允许的拼接实现最优或一致近最优子策略。没有全域盒、拼接或可测选择前件时，只能把本节读成已声明两个递归算子的比较，不能自动提升为全部历史策略的最优比较。

## 5. 部署损失、优化差距和严格数值界

对一个指定合法的固定抽象状态策略hat pi，部署到真实系统时严格使用同一规则hat pi_t(E_t(h))。按第1节评价其完整控制；不得偷偷改变动作law、STOP时点或信息。
设e_T^pi=epsilon_stop,T，
d_t^pi=epsilon_c,t+epsilon_law,t^pi+epsilon_r,t+epsilon_H,t，
e_t^pi=max(epsilon_stop,t,(e_{t+1}^pi+d_t^pi)/m_t)。    (Epi)
固定控制重复第4节推导，得到
|V_t^{hat pi}(h)-hat V_t^{hat pi}(E_t(h))|<=e_t^pi。
这里law比较必须使用f_t^pi的适用界，不能只因hat pi模型内最优便复用K_t^*。

若模型内已证明hat V_0^*(z_0)-hat V_0^{hat pi}(z_0)<=eta_opt，则

V_0^*(h_0)-V_0^{hat pi}(h_0)<=e_0^*+e_0^pi+eta_opt。   (P)

证明是三个差的望远镜相加：真实最优与模型最优、模型最优与模型策略、模型策略与真实部署策略。若两比较都用同一TV界，或者有同一K_t及共同盒同时覆盖最优与部署payoff，两递推可由同一个e_t上包围，这时恢复2e_0+eta_opt。只给最优payoff的K_t时，该化简不成立。
eta_opt必须来自明确的模型内优化结论，例如
完整DAG上下值带或共同情景凹portfolio的FW差距；训练loss下降和checkpoint存在不能令它为零。

严格区间后处理的数值余量计入eta_opt或其已证上界。
完整DAG选择达到最大下界的可拼接策略时，root区间宽度给eta_opt上界。
相同mandatory setup Psi(v)=H_setup^{-1}(v-c_setup)使价值差至多再除以m_setup。
若setup也有编码/费用/H误差，须独立加入该层误差；不能将其隐含在STOP中。
上述结论逐初始历史成立；对同一个固定初始分布积分可取一致界。若训练和部署的初始context权重不同，必须另计初始law误差，不能只沿用此处的eta_opt或重加权容易样本。

## 6. Encoder混叠的不可优化消除下界

考虑一个没有额外STOP优势的一步continue子问题。两个历史h_1、h_2被映为同一z；
两动作a、b费用/rate均为0，H相同。payoff l<u，D=u-l>0：
h_1下(a,b)产生(u,l)，h_2下产生(l,u)。
选择l,u使所有相关混合RHS都在H的声明域内。

完整历史控制各选较好动作，值H^{-1}(u)。
仅保留z、时间和声明公共信息的控制器，在这两个历史采用同一个随机continue law，对a的概率只能是同一个p；未声明的历史记忆不属于这个受限策略类。
至少一个历史的均值payoff不超过(l+u)/2；F不超过均值，
所以至少一个历史的价值不超过H^{-1}((l+u)/2)。
若H'<=M，则最坏历史损失至少

H^{-1}(u)-H^{-1}((l+u)/2)>=D/(2M)。                     (A)

这包含随机continue law，风险惩罚只能加强该下界。
例如当前beta/H下取l=-1、u=-1/2即可；这里只给代数构造，没有新增实验。
若保留直接STOP，可赋予它不高于H^{-1}(l)的固定值；在beta D<=1下其不会改善最佳continue选择。
本例没有给不同clock的STOP/continue另创一个混合H。

同一动作a的两个历史law为不同点质量，TV=1。
任何仅依赖z的共同模型law至少对一个历史有TV误差>=1/2，由三角不等式得出。
因此这个encoder的uniform epsilon_P不能在不增加信息的情况下任意趋近0。

该下界并不否定encoder→forward初值结构；它要求初值后的状态持续保留决策相关信息。
共享latent并不自动意味着文字、声音、图片、视频的信息无损且足够决策。

## 7. 对本仓工作的准确接口

固定64保存joint DAG可给模型内价值/策略差和冻结law下的数值误差，
还不能给真实环境uniform epsilon_P、epsilon_stop、epsilon_c。
g002旧128任务混合不是同事件联合law；其严格H资格不证明encoder充分性。
同一个全局递归NDU可把状态/联合kernel的建模误差与策略优化差分开审计。
HIA可以实现有界算术、状态更新、严格逆和部署；它不能恢复encoder已丢失的信息。

本文件提供条件误差定理和混叠下界，不表示全模态foundation训练完成或全部blocker闭合。
