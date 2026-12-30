# HCSNQ001 的完整实状态方向二阶 jet：一般 S23 的具体接合补充 v1

状态：SOURCE_ONLY / PAPER_DERIVATION。没有运行 QVI、模型、AD、采样、训练、求根、provider 或新菜单。本件单独封存，原 R363 与一般 neural S23 主包均不改。所有源码事实绑定 hcsn_qvi.rs blob 2494aed61430e9b3b712dd669d8b1e8de253cc67（18313 B / SHA256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28），完整原文在主包 SOURCE_ARCHIVE.json。以下是实数版本的代数，不把它宣称为 Rust f64 程序已经导数资格。

## 1. 具体前件：finite 输入检查不等于有界输入合同

源码 262–265 行只检查 5 个输入分量为 finite，31–33 行 profile 是 external-normalized / no-input-transform。没有输入幅值范围，也没有绑定 shared_encoder Q24 的 ±8。若输入权重在 0、其他 drive 有界，则该权重的 preactivation 导数正比于任意大的对应输入。因此“所有 finite 输入”不给统一参数 Jacobian/Hessian 上界。

实施必须选明：完整实际有限输入集合，或有证明的 encoder/预处理输入域和全序列 bounds。不能偷偷借 Q24 范围。下面的区间 jet 需要真实 theta0+d、完整 feature 序列 x_t(theta) 及其一二阶界；未知项保持 UNKNOWN。

每 cell 的真实状态为 b、a∈R^40、r∈R^8、e，分别是 boundary、active mass、remaining-age queue、escape。8 cell 共 400 状态。精确数学域要求 b∈[LOW,HIGH]、质量非负且 sum(a)+sum(r)+e=1。代码允许少量 floating tolerance，不能直接将其当严格概率域；若要搬运实数证明，需数值状态误差/合法性桥接。

以 theta(t)=theta0+t d，dot/ddot 表示沿该实际参数线段的一、二阶导数。theta0/d 必须含全部共享参数坐标。law_state_dot 或 law_state_ddot 不是新概率分布，可以有负分量；不能对它们做概率 clipping。序列长度在本 profile 中固定；若学习 STOP/长度，必须另接原 NDU 的行动/分支合同。

## 2. 解析 observations 的 jet

固定常数 h_grid=1/20、DT=1/80、R=1/2、Q=1、TAU=1/10、RESET=1/5、mu=−1/2、sigma=1/4、RELAXATION=3/2。它们是本166参数 profile 的常数；将其改为可学习参数会产生新的参数化合同，不能省其导数。令
    kappa=(sqrt(mu²+2R sigma²)+mu)/sigma²>0,
    delta=exp(−R TAU)∈(0,1), M=1−delta>0,
    H(b)=exp(−kappa(RESET−b)),
    psi(b)=H(b)(2−H(b)), D(b)=1−delta psi(b),
    amp(b)=M/D(b).
这里 H 只是 hit exponential，区别于 NDU 的 implicit driver。b 在声明域使 0<H<1，所以 D>=M>0、0<amp<=1。

精确导数：
    H_b=kappa H, H_bb=kappa² H,
    psi_b=2kappa H(1−H),
    psi_bb=2kappa² H(1−2H),
    amp_b=M delta psi_b/D²,
    amp_bb=M delta psi_bb/D²+2M delta² psi_b²/D³.           (Q1)
例如 |psi_b|<=kappa/2、|psi_bb|<=2kappa² 是无需采样的充分界。可进一步用实际 b 区间收紧；kappa、exp 和分母在实现中仍须可靠数值包围。

设 I(b)=Q/R*(b+sigma² kappa/(2R))、
S(b)=I(b)+Q/(R kappa)*(kappa(RESET−b)+expm1(−kappa(RESET−b)))。
则
    I_b=Q/R, I_bb=0,
    S_b=(Q/R)H, S_bb=(Q/R)kappa H.                         (Q2)
source fields.call_scale=C>0、active call weights c_j、active risk weights psi_j 及 waiting w_l=exp(−R(l+1/2)DT) 都是本 profile 固定常数。C>0 因 u+exp(−u)−1>0 对 u=kappa LENGTH>0 成立。

局部 observations 正好是
    Call(b,a,r)=sum_j a_j c_j +sum_l r_l (w_l S(b)−I(b))/C,
    Risk(b,a,r)=amp(b)[sum_j a_j psi_j+psi(b)sum_l r_l w_l]. (Q3)
这里名字 Risk 是 native 局部 observable，不等于全局 NDU 的风险函数 R(U)；不能混用其目标定义。

写 O(b,m)=sum_s m_s o_s(b)，m=(a,r,e)，escape 对应系数 0。每个 o_s、o_s'、o_s'' 都由 Q1/Q2 和乘法法则得出。例如 active Risk 系数为 amp psi_j；age Risk 系数为 amp psi w_l。沿线段
    dot O=sum_s dot m_s o_s +dot b sum_s m_s o_s',
    ddot O=sum_s ddot m_s o_s
          +2 dot b sum_s dot m_s o_s'
          +ddot b sum_s m_s o_s'
          +(dot b)² sum_s m_s o_s''.                       (Q4)
这显式保留 mass/boundary 交叉；只对 boundary 求导会漏掉 law-state sensitivity。由于 m 非负、总和1，可用 max_s |o_s^(j)| 包围相应真质量加权和；对 dot m/ddot m 必须用其真正范数上界，不能同样当概率归一。

## 3. drive、gain、boundary 及所有共享参数项

令 n(b)=2(b−LOW)/SPAN−1=5(b−LOW)−1，n_b=5、n_bb=0。
源码 drive 对 cell i 是
    pre_i=bias_i + 1_(i<4) sum_j W_ij x_j
            −gainC_i Call_i+gainR_i Risk_i
            +self_i n(b_i)+1_(i>=4)sum_{l<4} cross_il n(b_l),
    gainC/R=softplus(rawC/R),
    target_i=LOW+SPAN sigmoid(pre_i),
    velocity_i=(3/2)(target_i−b_i).                         (Q5)
所有 cell 读同一个旧 boundary vector。低层到高层的 cross 因此要用对应旧 b_l 的 jet；不能提前换成本步更新后的 b_l。

当前 profile 的各 raw 参数是 theta 的 affine 坐标时：
    dot gain=sigmoid(raw) dot raw,
    ddot gain=sigmoid(raw)(1−sigmoid(raw))(dot raw)².
若有非线性参数 map，另外加 sigmoid(raw)ddot raw。即使 raw affine，gain 也不是 affine。

对每个乘积 u(theta)v(theta)，分别用
    dot(uv)=dot u v+u dot v,
    ddot(uv)=ddot u v+2 dot u dot v+u ddot v.               (Q6)
例如 W x 的二阶项包括 2 dot W dot x；−gainC Call 包括
−ddot gainC Call−2 dot gainC dot Call−gainC ddot Call。
self/cross 与 b 的二阶项同理。参数共享仍在唯一 theta 坐标内计算，不能把不同项的 dot raw 当互相独立随机量。

    dot target=SPAN sigmoid'(pre)dot pre,
    ddot target=SPAN[sigmoid''(pre)(dot pre)²
                              +sigmoid'(pre)ddot pre],
    dot velocity=(3/2)(dot target−dot b),
    ddot velocity=(3/2)(ddot target−ddot b).                (Q7)
|sigmoid'|<=1/4、|sigmoid''|<=1/4 是安全解析界；实际参数/activation 区间可以更紧。
    b_new=b+DT velocity=(157/160)b+(3/160)target
及其一二阶 jet 均由此线性组合。target/b 在域中保证 b_new 在域中；不需要凭有限轨迹猜测可达性。

## 4. B3 deposition：完整向量，不对 floor 伪求导

令 u=(RESET−b_new)/h_grid−1/2，m=floor u、t=u−m。有效四槽 m−1..m+2 的权重为
    ((1−t)³, 3t³−6t²+4, −3t³+3t²+3t+1, t³)/6.           (Q8)
b_new∈[−0.45,−0.05] 给 u∈[4.5,12.5]，因此四槽始终在 0..39 内。
主证明已逐侧核同完整向量在整数 u 处 value、一阶、二阶接合。实数精确 sum B=1、sum B_b=0、sum B_bb=0；source 除 total 在实数表达不改变这些身份。不能用当前一个 slot 的索引局部导数跨 knot，却丢掉进入/退出槽。

对 0<=t<=1，四个 u 一阶导数分别为
    −(1−t)²/2, (3/2)t²−2t, −(3/2)t²+t+1/2, t²/2。
其绝对值和为 1+2t−2t²<=3/2。二阶向量为
    (1−t,3t−2,1−3t,t)，
其绝对值和是凸的分段线性函数，最大值在 t=0 或1，均为4。因此
    ||B_b||_2<=||B_b||_1<=3/(2 h_grid)=30,
    ||B_bb||_2<=||B_bb||_1<=4/h_grid²=1600.                (Q9)
这些是纸面全域上界，未运行任何 spline 或求根。值 B 的 1-范数是1；严格 f64 partition/rounding 和导数实现误差另记。

## 5. 完整 finite law-state 更新及方向二阶项

固定一 cell，velocity 记 v。right=25/2+10(mu−v)，left=25/2−10(mu−v)，kill=25。
v∈[−3/5,3/5] 给 right∈[3/2,27/2]、left∈[23/2,47/2]。内部 outgoing=25，边界 outgoing<=97/2，故 stay>=63/160>0。所有概率系数非负。

用 A(v) 表示 source active-to-active 的40×40 tridiagonal 矩阵，列按旧 active slot 编号：
    A_jj=1−DT[(j<39?right:kill)+(j>0?left:kill)],
    A_(j+1),j=DT right  (j<39),
    A_(j−1),j=DT left   (j>0).
A(v)=A0+v A1；A1 的相邻项为 −1/8、+1/8，两端对角为 +1/8、−1/8，内部对角为0。因此
    ||A1||_1<=1/4, ||A1||_infinity<=1/4, ||A1||_2<=1/4.
A 非负、列和<=1，内部行和1；首行和为13/16+v/4<=77/80，末行和为9/16−v/4<=57/80，所以 ||A||_2<=1。此处范数界来自完整矩阵结构，不是样本观测。

设 q=r_0 是本步退出 refractory 的质量，B=B(b_new)。源码精确的状态映射为
    a_new=A(v)a+q B,
    r_new_l=r_(l+1), l=0..6,
    r_new_7=DT kill a_0,
    e_new=e+DT kill a_39.                                (Q10)
因此重置释放在 NEW boundary frame，而不是旧 b。dot/ddot 为
    dot a_new=A dot a +A1 a dot v
                +dot q B+q B_b dot b_new,
    ddot a_new=A ddot a+2 A1 dot a dot v+A1 a ddot v
                +ddot q B+2 dot q B_b dot b_new
                +q[B_bb(dot b_new)²+B_b ddot b_new].      (Q11)
age queue/escape 的 jet 按 Q10 线性传播。所有 v 的 jet 已含 observations、encoder、共享权重与其他旧 boundary；不能把 v 当冻结 external control 再宣称 total parameter derivative。

完整质量守恒为
sum a_new+sum r_new+e_new=sum a+sum r+e。
由于 sum B=1、sum B_b=sum B_bb=0，沿合法参数族的导数也满足
sum dot mass=0、sum ddot mass=0。此身份是可审实现的强约束，但通过它仍不证明所有 jet 数值正确。

Q11 特别指出两个容易漏掉的 cross term：
    2 A1 dot a dot v,
    2 dot q B_b dot b_new。
若冻结旧质量、只对 velocity 或 boundary 做局部差分，会遗漏它们。因为实际 transition 包括 observations 的 old-law-state feedback，本 profile 不能直接使用 input-frozen Erlang affine scan 来代替全序列 sensitivity。

## 6. 学习初始 boundary 也是 encoder 的完整初值

源码 246–256 行不是固定 zero-law-state：对每个 cell，
    b0=LOW+SPAN sigmoid(theta_(68+i)),
    a0=B(b0), r0_vector=0, e0=0.
因此沿 affine theta 线段
    dot b0=SPAN sigmoid'(raw0)dot raw0,
    ddot b0=SPAN sigmoid''(raw0)(dot raw0)²,
    dot a0=B_b(b0)dot b0,
    ddot a0=B_bb(b0)(dot b0)²+B_b(b0)ddot b0.             (Q12)
若只把 neural feature 当 encoder 输出，漏掉学习初始 boundary 及其整条 deposited law 导数，就不是 full initial-state chain。

有两种一致分解，必须选明：

A. 将完整 feature 序列与 (b0,a0,r0,e0) 一起纳入 augmented E_full(theta,x)，body value 固定这些实际初值做偏导；原 initial-boundary 的8个参数只通过该初值 map 进入（除非明确又共享到 body）。

B. 将 native forward wrapper 的 initial_state(theta) 留在 body 内，则其完整参数导数已经含 Q12；外层 encoder 项只能加尚未包含的 feature map。

两者可以描述同一数学函数，但不能既用 wrapper 的 total parameter derivative，又重复加 Q12 的 encoder 项。全局 parameter alias map 负责共享权重。若 features 是 neural E_theta(x) 输出的整个序列，可以把序列与固定读取 index 放进完整初始 chart；也可以逐步显式纳入 F_theta，二者必须作同一函数的完整分解，不可漏掉未来帧的 encoder sensitivity。

## 7. readout、可计算方向界与不能跳过的 NDU 定义

native features 是上层4个 cell 的 normalized boundary 的全步均值及最后一步，共8维。N 固定时
    f_mean_j=(1/N)sum_{k=1}^N n(b_(k,4+j)),
    f_last_j=n(b_(N,4+j)).
其 dot/ddot 按同一线性式传播。logit_o=bias_o+sum_j head_jo f_j，因此
    dot logit=dot bias+sum_j(dot head_j f_j+head_j dot f_j),
    ddot logit=sum_j(2 dot head_j dot f_j+head_j ddot f_j) (Q13)
对 affine head 参数；非线性 head 参数映射需额外 ddot head、ddot bias。mean 不能把旧/新 boundary 或 step count 混用；source 用更新后 boundary 的逐步累计。

Q11 立即给不借 critic Hessian 的方向界。例如在精确概率域，||a||_2<=1、0<=q<=1、||B||_2<=1：
    ||dot a_new||_2
       <=||dot a||_2+(1/4)||a||_2 |dot v|+|dot q|
                          +30 q |dot b_new|,
    ||ddot a_new||_2
       <=||ddot a||_2+(1/2)||dot a||_2 |dot v|
          +(1/4)||a||_2 |ddot v|+|ddot q|
          +60|dot q||dot b_new|
          +q[1600|dot b_new|²+30|ddot b_new|].             (Q14)
这些 quantities 必须是整条 theta 线段的可靠包围；不是取一个 trajectory point 的数值。对8个 cell、queue、escape、body weights 与原始输入应按真实向量维数组合，不能把各 coordinate 最大值无因子地叫 Euclidean norm。

Q4 的可计算方式例如
    |dot O|<=||o||_infinity ||dot m||_1
                      +|dot b| max_s|o_s'|,
    |ddot O|<=||o||_infinity ||ddot m||_1
        +2|dot b| ||o'||_infinity ||dot m||_1
        +|ddot b|max_s|o_s'|+|dot b|²max_s|o_s''|.         (Q15)
与 Q5–Q7、Q12–Q14 顺序组合，可得到真 native logit map 沿线段的二阶界；长N可能使界很大，数学有效不等于能过S23。

要接一般 NDU 主证明，仍须把 native logits/local Call/Risk 与真实 output utility g、cost c、生成 law 及多模态 portfolio action 的定义接上。本源码本身不是 global NDU optimizer。若把400维 law-vector map 当确定性 transition F，内部质量演化不自动等于外部生成 law 的 score；若另以 latent outcome law 表示，必须选明参考测度，避免漏记或重复记概率变化。R362 toy 的实际 EG/EK 也不能直接搬给这166参数模型。

## 8. 可审查 implementation payload；没有新的运行菜单

该具体 profile 的最小 jet adapter 可保存同一 shape 的三元组
    (state, directional_first, directional_second)
并逐步按 Q1–Q15 传播；每一个区间都覆盖 Theta_seg，而非只一个 t。参数/输入的区间、初值/alias/source 身份、flow order、完整 scalar operations 和可靠数值误差由主 IMPLEMENTATION_CONTRACT 指定。point full-gradient 则需另有正确的完整 VJP/gradient residual；一个 direction jet 不能代替参数梯度误差球。

实现审查的必要、可核对身份是：
- 8个cell都使用旧 boundary/law state；
- initial_state 的 B3 jet 进入全部 active 初值；
- law release 使用 new boundary；
- 40 active、8 age、escape 全部进入 state 和 sensitivity；
- gain/drive、mass/velocity、refractory-release/B3、head/feature 的二阶交叉项齐全；
- total probability 的0/1/2阶归一身份及 B3 knot 接合；
- actual feature domain、整个参数 segment、所有数值分母与范围有证据；
- 每个新 critic residual 和 score 必须属于这个明确对象，而非原toy或只跑过的节点；
- 原生 f64 误差、实数参考目标、输出Q24/量化部署若出现，各自有误差桥接。

该补充关闭了实际源码到 primitive directional jet 的代数路线，尚未关闭任何实现精度、全域输入或新NDU实际结果。没有执行模型来填参数常数，也没有造训练 oracle。后续应在 Root 审核具体 adapter/source 和证据边界后通过正常 runtime 资格；本件不新建或更改任何 provider 请求、实验菜单或普通 Git ref。
