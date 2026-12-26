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
