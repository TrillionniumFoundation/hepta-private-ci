# 固定条件联合样本到有限递归 NDU 改进下界

本稿是 encoder 有限 DAG 误差定理 v4 的统计前件补充。父正文为 ENCODER_RECURSIVE_ERROR_ZH.md，blob 47bacc96428650654610249396819bfd7adc8766；父接口为 STATE_TRAIN_INFER_CONTRACT.json，blob af3c9c9491085580cd19ac255ba9fe90033a3730。两件均已全文读取，父 SOURCE_BINDINGS.json 为 2eadc520efad3360225b66e7a98231538625b59d。本文不修改这些原件，也不修改 PEN、fixed48、UJI、数据拆分、效用、菜单或已发表科学判据。

**结论范围。** 在预先冻结的有限状态／动作／完整联合分支目录内，若每行得到固定数目的独立条件样本，并且已有真实 operator 的比较性、共同不变值盒、表示误差与精确可行 lift，则一个同时覆盖全部行的 TV 事件，足以统一控制该值盒中所有 continuation。因此同一批样本之后再拟合 critic、选择 policy，仍可使用该事件。资源、逐输出风险和根输入权重族另行验收。结论不保证训练一定找到改进，不把有限目录最优扩为非凸神经网络或连续时间全局最优。

本交付只有证明、算法接口和一份解析样本量算例。没有采样、随机数、候选运行、模型调用、H／宿主动作、下载或 ref 更新；算例的数目不是实测记录。

## 1. 在采样之前必须固定什么

### 1.1 图、状态和程序

令 rank 为 t=0,...,T，本稿递推的每条 continuation 边必须从 t 到相邻 t+1。任意严格前进但跳级的 DAG 不直接满足此 profile；须先显式补 identity 节点并重算层、行及 L。允许提前 failure、deadline 和成功终止：若它作为依赖 e_T 的 terminal child，先补 identity 吸收链到 T；若本步直接 inline assessment，则其误差归本步 epsilon_term、之后不再传播该终值误差。补齐保留全部精确执行状态和原费用，只是证明的 bookkeeping：不新增观察、物理时间、paid Emit、driver flow、资源成本或 policy 自由度，不授予新的免费在线操作。若展开在不同深度复制同一原状态，原受限 policy class 的跨副本一致性仍须单独验证，不能凭新层标签增加策略自由度。不能只在成功条件下归一化。精确执行状态记 D_t，误差记 Delta_t，二者不混用。D_t 至少包含：

| 字段 | 本定理的处理 |
|---|---|
| 剩余预算、used、held、条件风险资本／承诺 | 精确保留；每个可能的后继都核守恒与上限 |
| 已支付输出 mask、输出存在性、completion／failure／cancel 状态 | 精确保留；不得把 post-Emit 当免费 Ready |
| 各输出游标、活动输出集、真实 mode、时钟、deadline | 精确保留或使用已证明的保守可行替代；不能仅按距离近似 |
| 固定 generator／decoder／driver／外部 terminal utility 身份 | 整个 sampling 和 acceptance epoch 固定 |
| encoder latent、belief、可压缩 history | 允许近似，但必须给真实全 fiber 表示／风险误差 |
| critic 参数与 policy 参数 | 可在本批样本之后拟合；其输入、费用、菜单权限仍固定 |
| 标签、未付费 decoder／未来计算字段 | 不能进入在线 policy 观察；离线 target 角色分开 |

只声明随机变量对初始完整输入可测，不能证明程序没有免费计算。可行性同时约束允许读取的字段、动作实现、状态更新、decoder／critic／encoder 的实际工作，以及失败前缀。

将可比较的行预先列为 r=(t,z,a)，其中 a 包含足以确定条件 law 和合法风险／资源分配的动作参数。有限目录记 R。若某个参数可改变 law，它不能在采样后无界搜索而继续冒用同一行。若资本向量仅为验收用 continuation 承诺、不改变物理 kernel，允许在其预定盒内后选；第 6 节会给统一门。

完整可行目录 C 必须能按这些增广状态拼接。原根部四项 hard gate 本身不自动给出这样的 C。双方同菜单、可实现 lift 和反向动作覆盖是最优值比较的前件；只有单向覆盖时，采用第 4.3 节的单向结论。

### 1.2 完整联合 atom

每行预先规定有限 alphabet A_r，大小 k_r。一个 atom 联合绑定相邻 rank+1 的后继 state、duration／clock 更新、实际资源与已付输出更新、成功／失败类型、可见 observation、reset／completion 标记，以及该 profile 需要的终端 assessment 或其固定条件表示。inline 常量终值可以忽略后继的值，但不能据此漏记本步误差。不能把这些变量分别拟合成互相独立的边际再称为同一 joint kernel。

必须知道所有结构上可能的分支；真实概率可为零，经验频率也可为零。具有未知新分支的连续 law，只有在另行给出完整离散化、盒覆盖和误差界后才能进入此有限 profile。样本中观察到的最小／最大值不自动成为真实值域。资源／paid／completion 等精确字段不能为了减小 k_r 而合并。

行的 reference 条件分布记 pbar_r；经验分布记 q_r。真实 history h 的 law 或 operator 可能在同一个 encoder fiber 中变化。该变化是 representation defect，不因 pbar_r 采样增多而消失。

### 1.3 固定条件采样假设 S

在所有本批样本之前固定：

1. 行集合、alphabet、完整动作／lift、共同值盒、operator profile、误差分解、confidence allocation、n_r、采样及中止规则。
2. 对每行 r，X_(r,1),...,X_(r,n_r) 在该 epoch 下独立同分布于 pbar_r。n_r 是预定整数；k_r>=2 时 n_r>=1。已知 singleton 行可直接使用其唯一 atom。
3. 不要求不同行相互独立。跨行共用随机性仍须保证各行自身上述 iid 条件。
4. 每次预定尝试都保留。可观测的失败是对应 atom；未知／丢失的结果使采样完整性不成立，不能删除后重归一化或继续尝试直到凑够有利成功。
5. alphabet 外出现结果时拒绝当前 profile，保留原始记录，不就地扩 alphabet 后沿用原置信额。
6. 若先用独立旧数据训练 encoder，再冻结 epoch，则可对该旧信息 sigma-field F_0 条件化。行集合、n_r、盒和置信额须为 F_0 可测；对几乎每个 F_0，行内 iid 与后续证明须成立。积分后仍得到同一概率结论。

一般在线自适应轨迹、随机访问次数、罕见状态到访后的筛选、观察到良好 loss 后停止，都不自动满足 S。它们可能有另外的 martingale／time-uniform 定理；本稿不借用这些未证明前件。固定有限数据表中重复读取同一记录也不是新的独立任务样本；若有放回抽样的对象就是该固定表，结论至多指向这张表的经验 law。

S 是统计设计前件。完整 count 表、SHA、receipt 能证明所消费字节的身份和数量，不能单独证明任务样本独立、总体代表性、conditional sampler 正确或 encoder 充分。

## 2. 完整证明：有限 alphabet 的统一 TV 界

采用 TV(p,q)=1/2 sum_i |p_i-q_i|。以下每一步均在冻结 epoch 下进行；有 F_0 时全部概率、期望先条件于 F_0。

### 2.1 Bernoulli 指数矩

令 Y 为 Bernoulli(p)，p∈[0,1]。定义 g(lambda)=log E exp(lambda(Y-p))。p=0 或 1 时 g 恒零。其余情况对有限和直接求导：

g(0)=0，g'(0)=0，

g''(lambda)=Var_lambda(Y)=p_lambda(1-p_lambda)<=1/4，

其中 p_lambda 是指数倾斜后的 Bernoulli 概率。因此对 lambda>=0，

g(lambda)=integral_0^lambda (lambda-s)g''(s)ds <= lambda^2/8。       (S1)

这一步无需正态近似。令 Y_j=1{X_j∈A}，则对固定 A，行内 iid 给

E exp(lambda sum_j(Y_j-p(A))) <= exp(n lambda^2/8)。

Markov 不等式于是给，对 epsilon>0、lambda>0，

P(q(A)-p(A)>epsilon)
 <= exp(-lambda n epsilon+n lambda^2/8)。

取 lambda=4 epsilon，得到

P(q(A)-p(A)>epsilon) <= exp(-2n epsilon^2)。                     (S2)

### 2.2 从子集到 TV

记 d_i=q_i-p_i，sum_i d_i=0。正坐标集合 A_+ 达到最大子集和：

max_(A subset A_r) sum_(i∈A) d_i
 =sum_(d_i>0)d_i
 =1/2 sum_i |d_i|
 =TV(p,q)。                                                   (S3)

空集与全集的和均为零；对 epsilon>0，它们不会触发超界。对所有非空、非全集使用 (S2) 和 union bound：

P(TV(p_r,q_r)>epsilon)
 <=(2^{k_r}-2) exp(-2n_r epsilon^2)。                           (S4)

这里没有额外乘 2：我们已对全部子集取单侧偏差；负偏差由补集包含。k_r=1 且 alphabet 确实完整时 TV 恒为零。

给每个非 singleton 行预定 delta_r∈(0,1)，sum_r delta_r<=delta_K<1。可选

beta_r=min{1, sqrt(log((2^{k_r}-2)/delta_r)/(2n_r))}。             (S5)

若平方根>=1，TV<=1 是确定事实；否则 (S4) 适用。由逐行 union bound，

P(G_K)>=1-delta_K，
G_K={对全部 r，TV(pbar_r,q_r)<=beta_r}。                         (S6)

跨行独立性未用于这一步。beta_r 若以数值计算，必须向外取整；普通浮点 log／sqrt 点值不能自动作为上界。已有 exact profile 时也可直接给预定 beta_r 并核 (S4) 的右端。

### 2.3 无 log／sqrt 的精确有理准入式

使用 dyadic allocation delta_r=2^{-q_r}，q_r 为预定正整数；目标 beta_r=a_r/b_r∈(0,1)，a_r,b_r 为正整数。由指数级数的正项：

exp(7/10)>=1+7/10+49/200+343/6000=12013/6000>2，

故 log 2<7/10。又 2^k-2<2^k。因此下述**精确整数**不等式充分：

20 n_r a_r^2 >= 7(k_r+q_r)b_r^2。                              (S7)

证明：它等价于 2n_r beta_r^2 >= 7(k_r+q_r)/10，
而 log((2^k-2)2^q)<(k+q)log2<7(k+q)/10。代入 (S4) 即得该行失败概率<2^{-q_r}。同时用精确有理数核 sum_r 2^{-q_r}<=delta_K。

S7 是略保守、可直接实现的 profile，不枚举 2^k 个集合，不调用 exp／log／sqrt。最小满足该充分式的样本数为

n_r=ceil(7(k_r+q_r)b_r^2/(20a_r^2))。                            (S8)

beta=1 可直接使用确定 TV 上限；这并不表示 kernel 精确。整数／有理运算仍须有实际位宽、调用数和溢出拒绝门。本文不提供已经执行的数值 kernel。

## 3. 为什么这个事件覆盖采样后选择的 continuation

### 3.1 整个值盒，不是一次 critic evaluation

对任意 p,q，以及任意向量 w_i∈[m,M]，减去常量 m 后利用 sum_i(p_i-q_i)=0：

sum_i(p_i-q_i)w_i
 <=(M-m)sum_(p_i>q_i)(p_i-q_i)
 =(M-m)TV(p,q)。

交换 p,q 得到

|sum_i(p_i-q_i)w_i| <= (M-m)TV(p,q)。                           (S9)

这对盒内**所有** w 同时成立。因此在 G_K 上，即使 w、critic 参数、最终 action 或 policy 是整个样本数组的任意可测函数，只要仍在该预先核定盒／目录内，S9 仍然成立。无须再按所有 policies 或所有 critic 参数作 union bound。

反之，只证明某个预先给定 critic 的 sample mean 接近其期望，不等于证明整个盒的 operator defect；用同批数据挑出另一 continuation 后，不能自动复用那一个点的界。采样后改变 encoder、alphabet、generator、decoder、utility、风险定义或未覆盖的动作，则改变了被估计对象，也不能借 S6 覆盖。

### 3.2 对接父文 E10／E11

本节给出可计算的 y-only 非线性递归 profile，不把它改写为普通加性 reward。成功 atom 的真实／模型 transformed branch 分别为

psi_i(y)=J_i(y)+h_i f_i(J_i(y))，
psihat_i(y)=Jhat_i(y)+h_i fhat_i(Jhat_i(y))。                     (S10)

h_i 和保护性 execution transition 在该 profile 精确相接。failure／deadline atom 用各自的 terminal assessment；不能把成功 J 套在失败终值上。父文 E11 的统一前件为：

- 真实与模型的 J 各自保序，使用共同 Lipschitz 上界 L_J>=0；
- 真实与模型的 f 各自满足共同绝对 Lipschitz 上界 L_f>=0、负 secant 下界 -L_f^-，且 h_i L_f^-<=1；
- 真实、reference、模型 backups 和所有受比较 continuation 位于共同不变盒；
- 对该盒全部 y，J／f／inline terminal 的误差分别有 epsilon_J、epsilon_f、epsilon_term；
- inline terminal 误差归 epsilon_term，作为 terminal child 的误差归 e_T，二者不重复。

于是 psi 保序，backup 的 continuation Lipschitz 可取
L_r<=L_J(1+h_max L_f)。这允许 L_r>1，且 Lipschitz 条件不能替代保序条件。

令 S_r 是 psihat_i(v_i) 跨该行所有 atom 和全部允许 v 的预定跨度上界。令 d_rep,r 统一控制真实 history operator 到该行 reference operator 的误差。三角分解依次为真实到 reference、真实 branch 到模型 branch、pbar 到 q。由父文 E11 和 S9，在 G_K 上得到

sup_(h in fiber_r, v in box)
|B_h^a(v o E)-Bhat_r(v)|
 <= d_r
 := d_rep,r
 +(1+h_max L_f)epsilon_J,r
 +h_max epsilon_f,r
 +epsilon_term,r
 +S_r beta_r。                                                (S11)

若 branch profile 采样后拟合，则其 uniform branch-error 与跨度／不变盒仍须另证；不能只看其训练 loss。它们若也是随机可信事件，按第 5.3 节分配额外失败概率。

本文一般有限 Bellman 定理只需保序、共同盒、L_r 和统一 d_r，不限于 S10。真正 z／jump 依赖的 driver 往往还通过 p 构造 Z、Q、协方差或 compensator；改 p 也会改 psi。此时“跨度×TV”仅控制固定 branch 向量的换权项，不能漏掉这些额外变化。必须另外给出全盒 operator-law sensitivity，或直接验证父 E2。原 NF 的 y-only 定义和扩展 z／jump 的证明条件继续分开。

### 3.3 representation 与 belief 不能被样本量洗掉

若同一 encoded row 中两个真实历史在同一 continuation 上相差 c，则任何单一模型对二者的最大误差至少 c/2。证明是三角不等式：c<=|B_1-Bhat|+|Bhat-B_2|。令 n 趋于无穷只使 q 接近 pbar，不会消除这个下界。

belief 更新也须按父文 E13 另计：若联合 prediction 的 TV 缺陷为 delta，真实与模型 observation probability 均至少 kappa>0，归一化 posterior 可用 2delta/kappa 加 projection error 的界；罕见 observation 没有统一 kappa 时不能假设稳定。样本频率为零更不证明真实 observation 不可能。

## 4. 有限 T 的统一价值定理及完整归纳

### 4.1 固定 policy

对每个 rank 取 d_t=max_(r at t)d_r、L_t=max_(r at t)L_r，L_t>=0。终端真实／模型 assessment 的统一差为 e_T>=0。定义

Delta_T=e_T，
Delta_t=d_t+L_t Delta_(t+1)。                                  (S12)

设 sigma 是在采样后选定、但属于冻结可行目录 C 的任意 policy，真实执行使用其已证明的 lift。对全部合法 history，

|V_t^{lift(sigma)}(h)-Vhat_t^sigma(Eh)|<=Delta_t。               (S13)

**证明。** 在事件 G_K 上固定一份任意样本表。终端由 e_T 成立。假设 rank t+1 成立。在 rank t 取 sigma 的同一个合法动作，加减 B_h^a(Vhat_(t+1)^sigma o E)。第一差由真实 B 的 L_t 与归纳假设控制为 L_t Delta_(t+1)；第二差由 S11 对整个模型 continuation 盒的统一界控制为 d_t。相加得到 S12。failure 等提前终端严格按第 1.1 节的两种互斥归属处理：inline 终值差进入本步 d；依赖 e_T 的 terminal-child 路径必须已用 identity 层补齐到 T。每个受传播后继均在 t+1，因此归纳不能跳过中间的 Lipschitz 因子。所有动作与 history 都在预先覆盖目录，故归纳对任意事后选择的 sigma 同时成立。

展开递推：

Delta_0
 =e_T product_(j=0)^(T-1)L_j
 +sum_(t=0)^(T-1) d_t product_(j=0)^(t-1)L_j，                  (S14)

空乘积为 1。不是把 reward 误差直接相加：递归 operator 的各层 Lipschitz 倍率必须保留。

### 4.2 完整动作覆盖下的最优值

另假设：真实与模型在每个增广状态有同一有限可行菜单；所有最大值可取得；双方的 action 对应覆盖完整目录且保持可行；该目录按所有正支拼接。则在 G_K 上

|V_t^*(h)-Vhat_t^*(Eh)|<=Delta_t。                              (S15)

模型最优 policy sigma_hat 的真实可执行 regret 满足

0<=V_t^*(h)-V_t^{lift(sigma_hat)}(h)<=2Delta_t。                 (S16)

**证明。** 终端相同。逆向归纳时，对每个对应 action 使用与 S13 相同的 L_t Delta_(t+1)+d_t 界，再用
|max_a x_a-max_a y_a|<=max_a|x_a-y_a|，得到 S15。有限菜单选一个固定 tie-breaking argmax；pasting 和合法 lift 使它成为真实完整 policy。S15 与 S13 对此 policy 的误差相加即得 S16。非负性只来自真实最优值定义。

这个最优值只相对于 C。若当前根风险门不具逐状态可拼接性，必须先使用精确条件资本／历史增广构造 C，不能直接套 S15。随机化 policy 只有在其随机化及费用已经被完整动作／joint-law operator 表示时才在 C 内；不能把局部 CE 的平均当作完整 policy lottery。

### 4.3 单向 coverage

只有 abstract→true 的 sound lift 时，S13 仍成立，因此
V_true^*>=V_true^{lift(sigma_hat)}>=Vhat^*-Delta。
没有 V_true^* 的相应上界，也没有相对完整真实动作集的 2Delta regret。

只有 true→abstract 的表示覆盖并且对应 policy 的误差成立时，可以得到
V_true^*<=Vhat^*+Delta；
却不能据此返回一个可执行的模型 argmax。若两个方向仅在一个闭合子目录内成立，则 S15–S16 仅用于该子目录。

## 5. critic／actor 的可计算改进验收

### 5.1 完整菜单残差和 gap

以固定数学经验 operator Bhat 为基准。拟合后的 critic u 可以依赖同批全部样本。对每个状态，实际 residual 与 actor gap 定义为

r_B(z)=|u(z)-max_a Bhat_z^a(u_next)|，
g_A(z)=max_a Bhat_z^a(u_next)-Bhat_z^{sigma(z)}(u_next)>=0。       (S17)

rho_t、alpha_t 是它们在完整声明状态／菜单上的非负上界，不是任意把训练 loss 命名为 residual。若每个数学 backup 有包含其值的区间 [ell_a,upper_a]，则

r_B(z)<=max{|u(z)-max_a ell_a|, |u(z)-max_a upper_a|}，
g_A(z)<=max_a upper_a-ell_sigma(z)。                            (S18)

**证明。** max_a Bhat_a 位于 [max ell,max upper]；selected backup 至少为 ell_sigma。两式直接成立。区间须涵盖真实算术／driver／必要 exp 误差；F64 点估计或不知误差的库函数不等于区间。

定义终端 critic 对模型 terminal 的上界 rho_T。令

E_T^*=E_T^sigma=e_T+rho_T，
E_t^*=rho_t+d_t+L_t E_(t+1)^*，
E_t^sigma=rho_t+alpha_t+d_t+L_t E_(t+1)^sigma。                  (S19)

在 S15 的覆盖条件下，

|V_t^*-u_t(Eh)|<=E_t^*，
|V_t^{lift(sigma)}-u_t(Eh)|<=E_t^sigma，
V_t^*-V_t^{lift(sigma)}<=E_t^*+E_t^sigma。                       (S20)

**完整归纳。** 终端由两项终端误差的三角不等式。对真实最优值，加减 max_a B_h^a(u_next o E)，再加减 max_a Bhat_z^a(u_next)。三个差分别不超过 L_t E_next^*、d_t、rho_t。对 selected policy 固定其 action，使用相同前两步；最后
|Bhat_z^sigma(u_next)-u_t(z)|<=rho_t+alpha_t。
由归纳得到 S19；两条绝对值界相加得到 regret。只有 sound lift 时，selected-policy 的界仍可用；最优值部分不扩大到缺失动作。

也可直接核 selected-policy residual
rho_t^sigma>=sup_z|u_t(z)-Bhat_z^sigma(u_next)|，
并把 rho_t+alpha_t 替换为 rho_t^sigma。不能把同一个 gap 再收费一次。采用 state-specific 后继误差时，可以逐行使用已证明的局部 Lipschitz 传播；本稿的 max 版本较保守但完整可算。

### 5.2 同一任务的改进下界

分别对固定 incumbent pi_0 和 candidate sigma 得到 (u_old,E_old)、(u_new,E_new)。在同一真实 law、同一根状态、同一外部 utility／driver 下，

V^{lift(sigma)}-V^{pi_0}
 >= u_new-u_old-E_new-E_old
 =:G_lower。                                                  (S21)

若真实根值还有 pre-reveal aggregator，必须按第 6.3 节处理，不能任意平均 conditional CE。只在 G_lower 大于预先声明的严格 margin、全部独立风险门成立、执行资源可行时接受；否则保留 incumbent，并记录拒绝。critic 拟合降低 loss、u_new 上升、模型最优值上升，都不能代替 S21。

若在采样后据保守风险门筛掉部分动作，统一事件仍覆盖原预声明全部行。但最终菜单 C_data 必须明确、闭合且可拼接，incumbent 必须仍合法。S15 的“最优”这时仅指双向覆盖的 C_data；不能默认为完整真实可行集。sigma 可以依赖样本选择，外部目标、任务尺度、confidence allocation 与科学阈值不可在看到结果后更换。

### 5.3 概率的准确含义

若表示／branch／终端／数值域条件是确定已核前件，则上述结论同时在 G_K 上成立，概率至少 1-delta_K。若还使用另外证明的随机事件 G_j，失败概率上界为 delta_j，则

P(G_K intersect all G_j)>=1-delta_K-sum_j delta_j。              (S22)

无须这些事件独立。一个事件已统一覆盖的全部 metrics、continuations 和 policies 不重复扣 confidence。反过来，没有依据的表示／model／risk 常数不能通过记一个任意 delta_j 来变成可信界。

在这些前件下，可以写
P(程序接受且其所声明的任一改进／风险结论不成立)<=delta_total。
这不是“给定程序已经接受，错误概率仍<=delta_total”的一般条件概率声明；后者还依赖接受事件概率。也不保证该程序会接受任何候选。

## 6. 独立风险门、同根 mu 和零频率硬预算

### 6.1 Value defect 不自动成为 risk defect

d_rep,r 控制递归效用 operator，未必控制逐输出风险。对风险另外提供以下二者之一：

- 完整对应 atom 上，对每个真实 history 的 TV(p_h,pbar_r)<=b_rep,r；
- 对预定风险／资本 continuation 盒的直接 uniform risk-operator 缺陷 kappa_rep,r。

第一种给，在 G_K 上，
TV(p_h,q_r)<=b_r:=min{1,b_rep,r+beta_r}。

设 c_i 是每个后继真实条件风险的合法上界，c_i∈[c_min,c_max]。则可验条件资本门是

sum_i q_(r,i)c_i+(c_max-c_min)b_r <= C_parent。                 (S23)

**证明。** 真实该步条件风险最多 sum_i p_(h,i)c_i，再由 S9 得到 S23 左侧上界。每个 c_i 必须先覆盖该后继真实风险；逆向到终端即证明根风险不超过 C_root。若使用第二种表示前件，换成
sum q_i c_i+span(c)beta_r+kappa_rep,r<=C_parent。
inline assessment 的误差也须有明确归属，不得遗漏或与 terminal error 重复。

多个输出风险和多个根权重顶点均可使用同一 G_K；无需为它们再次对样本作 confidence union，因为 S9 已覆盖整个预定资本盒。风险自身的估计／assessment 误差仍另计。固定 policy 的 risk-evaluation 误差可以按
zeta_t=kappa_rep,t+kappa_assessment,t+S_risk,t beta_t+zeta_(t+1)
传播，终端初始化为真实风险终值误差。这里是线性期望算子，continuation Lipschitz 为 1；不能用 recursive utility 的误差 E 冒充它。比较两 policies 时，风险差上界包含两者误差，或使用另行预声明并证明的 paired-joint profile。

joint scalar moment 的改善不推出任何一个输出风险改善。两个风险预测器的逐项 clipping 也不构成同一联合转移 law；本稿要求原始联合 atom 和与它一致的 assessment。

### 6.2 同一个根权重族

设初始输入 I 的参考分布 rho(I)>0，原声明不确定集 U=conv{mu^(1),...,mu^(K)}，支持都在 rho 上。对每个 vertex 和每个风险门 ell，以同一完整 trajectory law 定义

Z_(nu,ell)= [mu^(nu)(I)/rho(I)] [Loss_ell-b_ell(I)]。             (S24)

把 I／该 likelihood weight 所需的历史留在数学增广状态中，并对所有正支使用同一 law 的条件资本；这不新增在线观察权限。若 I 尚未揭示，实际动作与可执行资本分配只能依赖原允许信息或其已证明充分的 belief，不能借风险记账泄露隐藏字段。若 S23 递推给 E_rho C_0^(nu,ell)<=0，便得到 E_(mu^(nu))[Loss_ell-b_ell]<=0。期望关于根权重线性，所以全部 vertices 足够推出每个 mu∈U 的这些 hard risk gates。权重和损失的真实盒须有界，不能忽略 likelihood ratio 对跨度的放大。

不在中间节点重新挑一个独立最坏 mu。那会 rectangularize 原问题，并改变 feasible class／objective。随机初始资本只在其真实根期望门成立时可用，不能免费给各初始输入独立的大资本。

### 6.3 一般 recursive NDU 目标不从 vertices 自动闭合

一般目标 inf_(mu∈U)V_mu 的误差需对**完整 U**统一。上述风险线性论证不证明 recursive V_mu 在 mu 上的最大／最小值由有限 vertices 取得。

一个具体充分接口是：I 在已声明的根揭示点出现；后续每个输入的真实／模型 graph 具有本稿统一界；其 conditional kernels 不因重新混合根权重而改变，或这种变化已统一计入 d；根 aggregator R_mu 已固定、保序，关于 conditional continuation 的 sup norm Lipschitz 常数统一不超过 L_root。若根 aggregator 数值缺陷为 d_root，则

|V_mu-Vhat_mu|<=d_root+L_root max_I Delta(I)，对全部 mu∈U。       (S25)

证明对每个 mu 直接应用该 root operator 的一致性和 Lipschitz。对整个 U 取 inf 保留此统一界。同样，可在完整 U 上核 R_mu(u_new)-R_mu(u_old) 减去两项误差的 inf，作为 worst-mu gain 下界。若 R_mu 是线性期望可作有限权重计算；非线性时仍须证明其求 inf 的合法方法。

若 posterior／row kernel 本身随未知 mu 改变，必须另外给全 U 的参数／belief／operator 界，或预先覆盖其有限 profile。一次对 reference rho 的 row sampling 不自动证明这个统一性。不能把“检查 K 个风险 vertices”改写为“一般 NDU worst-mu 目标已全检”。

### 6.4 零频率分支与 hard path budget

对每个结构上可能的 atom，不论 q_i 是否为零，都须核：

- 正支 cost／held／used／remaining 的原始守恒；
- deadline、paid mask、completion 和合法下一动作；
- 失败前缀已花工作、保留资产、后续一次必要 paid Emit 储备；
- c_i 的有效性、终端 assessment、所有后继状态的定义。

即使一个危险分支 n 次均未出现，真实概率仍可为正。有限 TV 只限制概率质量，不把小概率变成“不可能”；任意正概率的超预算仍违反 pathwise hard gate。只有结构证明该分支不可能，才可从完整可达目录删去。采样计数为零不是这种证明。

未知 physical price 仍未知。通过操作向量的共同绝对 cap，与完整费用不高于 baseline，是不同验收模式。本文不把质量-only NDU 的改善改名为完整成本收益。

## 7. 样本量、误差分配与真正的样本成本

### 7.1 按根误差反推每行样本量

令 w_t=product_(j<t)L_j，S_t=max_(r at t)S_r。若目标每层采样 TV 上限为 beta_t，则 S14 中单个 policy 的统计部分不超过

Delta_stat,0<=sum_(t<T) w_t S_t beta_t。                         (S26)

比较两条 policy 可保守使用 2sum w_t S_t beta_t；若分别的路径／常数更紧，可以分别传播，不凭同批数据自动抵消误差。

预先给总统计余量 tau_stat>0，分配 tau_t>=0，sum tau_t<=tau_stat/2。对 w_t S_t>0 的层取 beta_t<=tau_t/(w_t S_t)，并限制 beta_t<1；若所需精度为零却存在非零统计传播，则有限样本不能保证 beta=0。w_t S_t=0 的项不需要为了该 value 项提高统计精度，但风险或资源前件仍可能要求该行。

对每行取 beta_r<=所分配 beta_t，并用

n_r>=ceil(log((2^{k_r}-2)/delta_r)/(2 beta_r^2))                 (S27)

或 S7–S8 的纯有理充分 profile。若 R 行具有同一个 k、beta，并取 delta_r=delta_K/R，则统一样本数可用
ceil(log(R(2^k-2)/delta_K)/(2beta^2))。
实际 R、k、boxes、L、S 和 confidence allocation 都应在本批采样之前固定。

这个设计只压低 sampling 部分。d_rep、branch／终端错误、critic residual、actor gap、数值误差和风险误差仍留在最终门内。n 越大不能代替更准确的 encoder 或对错误目标重新锚定。满足样本量不承诺存在或发现正的 G_lower。

### 7.2 操作成本

总条件尝试数是 N_draw=sum_r n_r。逐坐标保守采样工作预算应写为

Cost_sample <= sum_r Cost_setup,r
             +sum_r n_r Cost_draw,r^max
             +Cost_store_count
             +Cost_full_menu_backups
             +Cost_fit_and_actor_checks。                      (S28)

Cost_draw 包括合法到达／构造该 state、所需 encoder／decoder、模型层、观察、重置、成功及失败前缀。若抽到某个 conditional state 需要 rejection sampling、重放前缀或随机等待，而没有预定有界合法生成机制，则 S28 不能被假装为有限物理预算。不能把已经 Emit 的 teacher 状态免费恢复成 live Ready；不能把一次昂贵 forward 的多个副本算成独立任务条件样本。

数学 count 更新仅需 O(sum_r n_r+sum_r k_r) 工作、O(sum_r k_r) 计数存储；收集、保存原始联合记录、源身份、过滤与费用证据的工作另计。完整菜单残差需实际覆盖声明的行；critic fitting 和在线选择的额外算术也不能从样本账消失。硬位宽／调用数／字节／wall 上限由将来的具体执行 profile 声明，超帽保留失败前缀，不自动扩帽或重试。

已知 operation counts 不等于已知物理价格。只有在预先冻结单位、价格和效用映射后，才能把费用作为原效用的一部分；否则报告质量 NDU、操作 cap 和未知物理量，保留原任务边界。

## 8. 最小训练／推理准入接口

本稿不建立新的 Owner、scheduler 或执行框架。FINITE_SAMPLING_ADMISSION_CONTRACT.json 给现有有限 step／条件预算／critic 接口的输入输出规范。核心调用顺序如下：

1. **freeze_epoch**：固定 source identity、外部 utility／driver、generator／decoder、encoder／belief 更新、完整 state-action-atom graph、精确 D、boxes、同菜单 lift、条件风险定义与根 mu 合同。预先固定 n_r、delta_r、beta_r、sample-cost cap 和科学接受 margin。
2. **admit_samples**：核每行确有 n_r 个预声明尝试，atom 身份合法，失败不删，未知结果不伪造；返回整数 counts 与 exact q_i=counts_i/n_r。设计证据不能由 counts 自证。
3. **admit_confidence**：核 S7 和精确置信额总和，或具有 outward numerical proof 的 S27；输出每行 beta 和 theorem 的条件范围。不得据观察结果改 n／confidence 然后追认。
4. **form_operator_bounds**：在全盒核 monotonicity、invariance、L_r、representation／branch／terminal 界，形成 S11。z／jump profile 没有完整 sensitivity 时拒绝该推广，不退化为假零误差。
5. **fit_critic_and_propose_actor**：可消费该批 counts 拟合 continuation critic、产生候选；标签仅 target 使用。终端 moment critic 不能未经 Bellman backup 当作 continuation critic。critic 自报值不改变固定 utility。
6. **recompute_full_menu**：对候选和 incumbent 的全声明菜单重算 S18／selected residual；核所有结构分支的精确资源与风险资本。不以访问频率或拟合训练 loss 代替。
7. **accept_or_reject**：在同一固定 root law 或已证明的全 U root profile 下，要求 S21 严格超过预设 margin、全部独立风险上界<=0、protected execution gates 全过。返回已核目录内的具体 policy 与有限下界，或明确拒绝；原 incumbent 与全部失败证据保留。
8. **execute_frozen_policy**：复用真实权威 session 的 D 更新与 paid Emit。只暴露已计算字段；计算 critic／特征／动作所花工作入账。遇到原 alphabet 内零频率分支仍按完整模型处理；新未知分支／合同错误不伪造成功或免费 fallback。

若 terminal moment critic 只是预测“某个完整终止菜单”的 M，它可能服务于一次 root choice。多步 recursive critic 必须学习并核验本稿 B(u_next)，包括 paid／failure／clock／risk state。这个区别不因使用相同网络宽度或相同 eta 消失。

### 8.1 明确拒绝条件

下列任一情形阻止相应保证：完整 alphabet 未知；存在未补齐的跳级 continuation 边；少于固定 n 的结果被静默丢弃；基于本批数据重定义 encoder／law／目标；共同值盒不成立；仅 Lipschitz 而比较性失败；unknown operator／risk 常数填零；缺失动作却声称完整最优；零频分支不核 hard budget；把 root 同 mu 换成节点独立最坏权重；未核数学 backup 而仅报告 F64 loss；baseline 不在同一合法比较目录。

拒绝本统计保证不等于证明模型没有用，也不抹去已有实测；只是不能把缺失前件当成已经满足。当前已保存 PEN teacher／cal／test、fixed48 和 UJI 记录不会由本文自动变成 iid per-row 训练 oracle。

## 9. 一个完全解析的样本设计算例

以下是预先指定数字的代数说明，没有生成样本、没有 counts／policy 实测，也不是 PEN 或任何实域性能结论。

假设四行，每行完整 alphabet 大小 k=3，预定 beta=1/16、delta_r=1/256=2^{-8}，所以 delta_K=1/64。S8 给

n=ceil(7(3+8)16^2/20)=ceil(19712/20)=986，
N_draw=4*986=3944。

整数门为 20*986=19720>=19712。另有
2n beta^2=493/64，
493/64-77/10=1/320>0，
因此每行 S4 上界<1/256。这里没有计算随机成功率，只验证设计充分式。

再假设两层均有已证明 L=3/2、S=1，e_T=0，representation／branch／terminal 误差均**作为本解析模型假设**等于零。则 d_0=d_1=1/16，

Delta_1=1/16，Delta_0=1/16+(3/2)(1/16)=5/32。

假设候选的全菜单 residual 上界 rho=1/128、gap 上界 alpha=1/256；incumbent 的直接 selected-policy residual 上界为 1/128，两个终端 critic 误差均零。S19 给

E_new,1=19/256，E_new,0=95/512，
E_old,1=9/128，E_old,0=45/256=90/512。

**如果**未来数学区间核得 u_new-u_old>=3/8，则 S21 至少为

3/8-95/512-90/512=7/512>0。

这个 if 不能写成已观察到 critic gap，更不能写成已训练成功。同一个例子中的独立风险门若资本跨度为 1/2，单步 TV buffer 为 (1/2)(1/16)=1/32。经验风险 slack 只有 1/64 时，该门仍不能接受，即使上面的效用改进下界为正。这说明效用改善和风险可行必须分别核算。

## 10. 与既有结果的精确关系

本 r2 保留初稿 blob 7e8b94b30ffc11ae16c21a1932c7d9cd64995a79。初稿“任意严格前进 rank”比 S12／S19 的相邻层递推前件更宽：T=2，root rank0 以 identity 直接到 rank2，L0=1、d0=0；rank1 的另一节点是常量，L1=d1=0；terminal error e2=1。旧式给 Delta2=1、Delta1=Delta0=0，实际 root 差为 1。补入 identity rank1 后该层全目录 L1 至少为 1，不能沿用原来的零。本修订明确相邻层准入及早停误差归属；TV、S7、样本量和原解析数值不变。新算术核会对包括零频率在内的每个 atom 核 child_rank=rank+1。

- S11 将本批 kernel sampling 误差接入父 v4 E11；新增的是一个有明确 iid／置信分配前件的统一随机事件，不替代 representation 或 driver 证明。
- S12–S21 是在该事件上对父 E4／E15–E19 的完整有限归纳；保持非加性 recursive backup、same-menu lift 和独立风险门。
- S23–S25 保留父 v4 第 7 节的同根 law／条件资本与完整 U 范围；不会因有限样本而获得 rectangularity。
- 连续时间、随机时长、first passage／reset 仍须父连续桥接的正运输、表示／比较、边界、可积性与一致离散化前件。本有限统计界不能直接替代那些条件。
- 当前真实 point／portfolio 的权威状态和精确 paid work 沿用父源接口。本文没有修改 Rust、NumPy、模型权重、旧门、样本选择或失败记录，也没有声称新实际科学收益。

