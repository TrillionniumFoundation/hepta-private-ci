# scorer.3 整个 A 参数预算域的 margin 可达性

状态：SOURCE_ONLY，纯数学与已冻结源码审阅；本轮没有读取私有张量、行标签或缓存数值，没有 forward、consumer、拟合、候选生成、求解或原生执行。旧 r5 实际结果、32/40 角色和 fresh holdout=0 不变。

## 1. 先固定实际对象

r5 只编辑 model.scorer.3.A，形状 (1,768)；同一 B 为 (1,1) 且非零。其余五个 LoRA 因子、scorer.3 的 base/bias、encoder、scorer.1 均固定。每一原 PRICE 行有七个已存 post-GELU 向量 h_j∈F32^768，源码从 scorer3_input 按 (1,7,768) 解码。[R1–R4]

原 RowLoRALinear.forward 的运算是

    base(x).index_add(-1, row_index, F.linear(F.linear(x, A), B))

而 norm_report 使用

    full_effective_weight = base.weight.index_add(0, row_index, B @ A)

先以 F32 形成有效矩阵，再转 F64 与保存的原 parent 比较。两者不是同一舍入路径。三层 parent 分母包含 scorer.1 的完整 768×768、scorer.3 的 1×768、act_head.2 的 2×256，不能仅使用改动坐标做分母。[R3,R4]

本次实际域保持每层 relative L2≤0.005、全局≤0.0025，以原 parent 为锚，不把 child 重新当中心。r5 内 radius_squared 是提案使用的浮点理想球半径；最终每一候选另经原 norm_report。它自身不是覆盖所有实际合格 F32 A 的外包络证书。[R1,R2]

## 2. 三个域不能混在一起

设 w0 是固定 base 行、b 是固定非零 B、c 是共享 bias、P 是保存的 scorer.3 parent F32 行的实数解释。

- 理想有效行 v(A)=w0+bA。若允许实数 A，b≠0 使这个映射覆盖整个 R^768。单输出行的 rank≤1 并不再限制方向。
- 实际 norm 有效行 E(A)=fl32(w0+fl32(bA))，每一步须按已绑定实现解释。
- 实际 logits zhat_j(A) 来自嵌套 F.linear，不能直接替成 h_j^T E(A)+c。

记 A_actual 为满足原字固定范围、原 norm gate、相关有限数值条件及原 ACT40 保留规则的 F32 A。此域为有限浮点集合，不是实数球。必要时先忽略 ACT40 得到更大的 A_norm；在更大域中排除目标仍可排除 A_actual，但理想可行点不证明 ACT 保留。

要用于实际模型，须先独立证明

$$
A\in A_{\rm actual}\Longrightarrow
\|v(A)-P\|_2\le R_{\rm out},
\qquad
|\widehat z_j(A)-(h_j^\top v(A)+c)|\le e_j
\quad\text{对该行全部 }j.
\tag{1}
$$

R_out 和 e_j 必须覆盖整个声明域，不能从一条 ray、若干候选或原点 32*2^-23 资格误差推成统一界。

只有理想球计算而没有式 (1)，只能报告 IDEAL_DOMAIN_BOUND。经过证明的实际域外包络不可行，才可升级为 ACTUAL_DOMAIN_EXCLUDED；一个未证明包含关系的“松弛”没有这种资格。

## 3. 原 parent 预算与实际外包络

暂在精确实数下解释矩阵预算，令 D_l=||P_l||F²，N_fixed 为两固定层对原 parent 的有效矩阵差平方和。理想半径为

$$
R_{\rm ideal}^2
=\min\{0.005^2D_3,\quad
0.0025^2\sum_lD_l-N_{\rm fixed}\}.
\tag{2}
$$

负余量表示这个理想条件不可行，不能据此重判已通过浮点 gate 的历史候选。实际 gate 还包括 F64 差、平方、归约、除法与平方根。

若已有证书：原 gate 通过必有 ||E(A)−P||2≤R_gate，且 ||E(A)−v(A)||2≤epsilon_merge，可取

$$
R_{\rm out}=R_{\rm gate}+\epsilon_{\rm merge}.
\tag{3}
$$

执行仍用原 gate；外包络只用于保守不可达证明，不放宽实际预算。

### 条件性的 merge 舍入界

若两次 F32 运算有限，并对乘法/加法有
|fl(x)−x|≤u|x|+eta、0≤u<1、eta≥0，则逐坐标

$$
|v_i-E_i|\le c_E|E_i|+c_W|w_{0i}|+c_\eta\eta,
$$
$$
c_E=\frac{u(2-u)}{(1-u)^2},\quad
c_W=\frac{u}{1-u},\quad
c_\eta=\frac{2-u}{(1-u)^2}.
\tag{4}
$$

证明令 t=fl(bA_i)、E_i=fl(w0_i+t)。反向界
|bA_i|≤(|t|+eta)/(1−u)、
|w0_i+t|≤(|E_i|+eta)/(1−u)，再用
|t|≤(|E_i|+eta)/(1−u)+|w0_i|；
将两次舍入差相加即得。因此

$$
\epsilon_{\rm merge}\le
c_E(\|P\|_2+R_{\rm gate})
+c_W\|w_0\|_2+c_\eta\eta\sqrt{768}.
\tag{5}
$$

这须先绑定后端 basic-op 模型。本文没有据 dtype 自动认证 Torch 内核舍入、FTZ、归约或溢出语义；R_gate 还须从已资格 F64 gate 误差或其它严格方法取得。

## 4. 整个球的 pairwise margin 极值

固定一原行和目标类 j，令 d_jk=h_j−h_k。理想共享 bias 消掉，m_jk(v)=d_jk^T v。在 ||v−P||2≤R 上，

$$
L_{jk}=d_{jk}^{\top}P-R\|d_{jk}\|_2,\qquad
U_{jk}=d_{jk}^{\top}P+R\|d_{jk}\|_2.
\tag{6}
$$

Cauchy–Schwarz 给界；d≠0 时 P±Rd/||d|| 取到，d=0 时恒零。相对 child 的表达是
m_jk(v_child)+d_jk^T(P−v_child)±R||d_jk||，不能省略 parent 偏移。

有式 (1) 时，实际 margin 上界为 U_jk+e_j+e_k。对目标实际 margin≥gamma，

$$
U_{jk}+e_j+e_k<\gamma
\Longrightarrow \text{目标在整个实际域不可达}.
\tag{7}
$$

gamma=0 且严格小于时连并列也排除。严格唯一 argmax 的上界≤0 也足以排除严格唯一性；实际 first-index argmax 的零边界须按原 tie 规则处理。

d≠0 时单对给必要半径
max(0,(gamma−e_j−e_k−d^T P)/||d||)；
它不是六个竞争类同时可达的充分条件。

## 5. 六个竞争类要同时成立

定义

$$
\Gamma_j=\max_{\|v-P\|\le R}\min_{k\ne j}d_{jk}^{\top}v.
$$

球与六维概率单纯形均紧凸，目标双线性，交换 max/min 得

$$
\boxed{
\Gamma_j=
\min_{\lambda\in\Delta_6}
[P^\top g_\lambda+R\|g_\lambda\|_2],\qquad
g_\lambda=\sum_{k\ne j}\lambda_kd_{jk}.
}
\tag{8}
$$

所以各 pairwise 上界允许正 margin，不意味着存在共同 v。一个 lambda_k≥0、sum lambda=1 的显式有理对偶向量就给整个球的上界；不必把数值求解器报告当证明。

加上逐对误差和所需 gamma_k，任一该 lambda 给

$$
\max_{A\in A_{\rm actual}}\min_{k\ne j}
[\widehat m_{jk}(A)-\gamma_k]
\le P^\top g_\lambda+R_{\rm out}\|g_\lambda\|_2
+\sum_{k\ne j}\lambda_k(e_j+e_k-\gamma_k).
\tag{9}
$$

右侧严格负排除共同目标。有限对偶搜索找不到负证书只能 NOT_RULED_OUT，不能宣布实际可达。

配套 rational_margin_certificate.py 仅验证
M+E+sqrt(R2*V)<threshold：
令 t=threshold−M−E，检查 t>0 且 R2*V<t²，无需算平方根。它不验证这些数来自真实源；可信路径、向量和域绑定另行必需。

## 6. 嵌套 F32 forward 的统一误差

设经独立资格的运算模型给固定 base affine 误差 e0_j，并给内层 dot

$$
|s-A^\top h_j|\le\gamma_I\sum_i|A_i h_{ji}|+\nu_I.
$$

外层乘法、末加法分别满足 u|x|+nu_M、u|x|+nu_A。球内有

$$
T_j=(\|P-w_0\|_2+R_{\rm out})\|h_j\|_2
\ge |b|\sum_i|A_i h_{ji}|,
$$
$$
Z_j=(\|P\|_2+R_{\rm out})\|h_j\|_2+|c|
\ge|h_j^\top v+c|.
$$

逐步传播给出

$$
e_{r,j}=[(1+u)\gamma_I+u]T_j
 +(1+u)|b|\nu_I+\nu_M,\qquad
e_j=(1+u)(e0_j+e_{r,j})+uZ_j+\nu_A.
\tag{10}
$$

关键等式 |b|sum|A_i h_i|=sum|(v_i−w0_i)h_i|，避免只因 b 小就在主项中引入 1/|b| 放大；下溢项仍保留。gamma_I、nu_I、e0_j 和 operation profile 必须来自实际 backend 资格。一次观测误差、dtype 名字、原点兼容资格和 F64 合并公式都不能提供该证书。

若域内中间溢出/非有限路径未涵盖，要明确限定到实际成功有限输出域并证明界在那里成立，或返回 UNKNOWN；不能静默删除失败候选。

## 7. 固定 consumer 后 raw margin 不等于分类 margin

r5 PRICE 路径为实际 F32 logits→F64 softmax→原 _probabilities 再归一化→固定 centered-Brier consumer。prior、mean、weight 均固定。新权重仅使用隔离反事实比较器，不冒充新的 candidate 已有原 profile 资格。[R1,R2,R5]

理想实数消费者为 q_j=(a_j+w p_j)/S，a_j=prior_j−w mean_j，S=sum a+w>0。共同 S 不改 argmax，不同 intercept 却使 raw 排序不再等于最终排序。

### 已有全输入排除直接复用

旧独审 child profile
8090d993d55edf69e86639f053f02c78325e3f0e01f4351a76ba85ea89a9ec3c
对每次成功的原 consumer 调用排除 argmax 类 {0,1,4,5,6}，未排除 {2,3}。该严格有理界及 F64 余量为原证据，本轮未重跑。[R7]

因此目标若是上述五类之一，只改 A、scorer.1 或 encoder 都不能突破固定 consumer 的 argmax 集合。这只否定该分类目标，不否定 Brier、NLL、校准等概率目标，也不证明 consumer 是实现错误。

### 其余类别需要 softmax/consumer 外包络

精确 softmax 下，若实际 logits 的 margin 已有 L_jk、U_jk，

$$
\frac1{1+\sum_{k\ne j}e^{-L_{jk}}}
\le p_j\le
\frac1{1+\sum_{k\ne j}e^{-U_{jk}}}.
\tag{11}
$$

该界放松了各 margin 的关联，不声称端点可同时达到。原 F64 softmax、exp、sum、再归一化须另有有效误差包络，才能把 (11) 转为原 consumer 实际归一化输入 r_j 的界 [l_j,u_j]。

R7 的原证明对固定输入/环境及成功返回给出：坐标差误差≤64u64，末两次除法差误差≤16u64，总和 S≤1+epsilon，epsilon 为原 binary64 1e-5。于是若输入包络有效且

$$
a_j-a_k+w(u_j-l_k)+64u_{64}
 +16u_{64}(1+\epsilon)<0,
\tag{12}
$$

实际返回必有 q_j<q_k。证明把前归一化差的上界记为 M<−16u64(1+epsilon)；除以正的 S≤1+epsilon 后仍小于−16u64，再加入两次除法误差即得严格负。没有新的 softmax 包络时可退回原全输入界，但不得声称新的逐行排除。

在理想精确 softmax 层，克服正 intercept 差
t=(a_k−a_j)/w∈(0,1) 必须有
z_j−z_k≥log((1+t)/(1−t))，
因为正 margin 时 p_j−p_k≤tanh((z_j−z_k)/2)。这是可与式 (6) 组合的必要条件，不是多类充分条件，不能跳过 F64、归一化与 tie 误差。t=1 的极限、w=0 和负 t 各自单列；当前旧 profile 的 w>0 来自既有审查，不在本轮重算。

完整 calibrated argmax 一般不是 raw SOCP。区间不分离或 raw 球可行仅为 NOT_RULED_OUT。Brier 最优性需另一个目标下界，不能由分类排除推出。

## 8. ACT40 与“必须修状态”的量词

ACT_tail 从 raw PRICE 的 F32 softmax 提取 top1、top1−top2、归一化 entropy 和 marker 数，拼接固定 pooled768，经 ACT0/GELU/MaskedActionLinear。detach 只切梯度，不消除 A→PRICE→ACT 的前向依赖。[R5,R6]

在忽略 ACT40 的更大外包络上排除目标，可排除任何满足 ACT40 的 A。外包络上未排除或理想点可行则不证明 ACT 保留。实际可达需要 F32 A 见证、原 norm、原 forward/consumer、ACT40 与恢复全通过，属于另一次预冻验证；本轮不生成这种见证。

整个 A-only 域排除意味着必须改变至少一个当前固定前提。可能是状态 H、上游 scorer.1、其它参数族、consumer 或预算；不自动证明状态表示有缺陷，也不保证改状态成功。consumer 本身排除的类别，改状态也无效。目标若只是 Brier 改善，分类排除不能拒绝它。

本稿固定历史输入的界不覆盖策略改变后出现的新历史分布；泛化、真实交易收益和 NDU 仍需独立证据。

## 9. 最小有界验证的范围

可冻结设计：对原32训练目标各与六个竞争类计算 exact dyadic 的 M=d^T P、V=||d||²；每行另用固定 lambda=1/6 形成共同对偶证书。共192单对、32统一对偶，最多224算术证书。不重跑 ray，不训练，不生成 A，不调用模型、consumer 或 SVD。

这需要新的一次已授权保存数据数学审查；本轮没有执行。32个 H 原件为 old72/000_scorer3_input.bin 至031，每个21,504 B，合计688,128 B，维数共172,032个 F32 字。原 parent 三层共591,104个 F32 字。这些身份已在 r5 freeze/portable manifest；本轮只读描述符，未打开数字。

另需原32角色/标签身份、parent/base/bias、固定 B/其余五因子、固定 PRICE 参数，以及 R_gate、merge、nested-forward 和（求 calibrated 分类时）softmax/consumer 证书。原40 PRICE标签、已暴露85行、新标签和 future holdout 均不读取。ACT40输入只在未来真实见证验证使用，不混入当前外包络构造。

只有理想几何输出 IDEAL_DOMAIN_BOUND；缺少 (1) 时实际域为 NOT_COVERED；没有负证书为 NOT_RULED_OUT。源、输入、环境、预算、独审、owner 须在派发前完整绑定，root 持唯一派发权。MINIMAL_VERIFICATION_PROTOCOL.json 只给一次性上限与字段，不冒称已获执行资格。

## 来源与保全

R1 r5 CONTRACT；R2 core；R3 原 model；R4 原 deployed_oracles；R5 原派生 generated_rules；R6 原 resident_model；R7 固定 PRICE capacity 独审；R8 r5 PROTOCOL；R9 r5 SOURCE_FREEZE。精确 blob、SHA、范围见 SOURCE_BINDINGS.json。

只读已公开安全 source subtree 和已审原快照。首个猜测路径 fetch 返回404，未取到模型；随后按 HIA 的快照找回 model.py，SHA64bfa801…e29d 与 r5 freeze 一致。没有改写原件、恢复私有权重或触碰 HIA 资格/事务。
