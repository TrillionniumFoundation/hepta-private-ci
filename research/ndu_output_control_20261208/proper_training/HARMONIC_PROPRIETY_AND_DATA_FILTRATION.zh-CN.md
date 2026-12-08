# Harmonic NDU、条件分布学习与数据 filtration

状态：独立数学审计与纯有理数参考已执行；新的 native pair 接口、训练协议均未执行。本文不修改已封存的固定终值资格、两步正即时效用资格、temporal source 或其结果。

## 1. 必须区分的目标

真实条件分布学习要求：在可实现的模型类中，最优生成律为数据的完整联合条件律 $Q_\theta(\cdot\mid x)=P(\cdot\mid x)$，而不是只输出最合意的一个样本。偏好控制要求：在资源、时间与信息约束下选择具有最高决策效用的生成过程。两者可以合作，但任意风险偏好效用并不会自动成为分布学习的严格 proper 目标。

标准 proper scoring rule 的判据是预报真实分布使总体期望评分最大，strict proper 还要求最优分布唯一。这里使用的正定 characteristic kernel 的 MMD 恒等式，为完整联合分布提供可验证的判据。该背景来自 Gneiting–Raftery 的 proper scoring rule 理论与 Gretton 等的 MMD 研究；下面的具体变换、反例、梯度和成本结论均在本文独立推导。[1][2]

设 $k:\mathcal Y^2\to[0,1]$ 为对称正定 characteristic kernel；$T\sim P$ 是目标，$Y_1,Y_2\overset{\mathrm{iid}}\sim Q$，且两次完整生成与目标独立。定义

$$
 S=k(Y_1,T)+k(Y_2,T)-k(Y_1,Y_2),\qquad -1\le S\le2.
$$

两次独立生成允许偶然相同的输出；不能删除重复输出，也不能把同一次生成复制成两次。这里的 kernel 必须作用于四模态联合观测。只把各模态 marginal kernel 相加，通常不能识别模态之间的依赖：在两位输出上，$P=\frac12(\delta_{00}+\delta_{11})$、$Q=\frac12(\delta_{01}+\delta_{10})$ 的所有单模态边际相同，但联合律不同。参考程序对此给出 marginal MMD² 为 0、joint delta MMD² 为 1 的精确结果。

## 2. 两个不能用于分布学习的直接构造

### 2.1 单输出相似度效用会偏向 Bayes action

若 $G(Y,T)=1+k(Y,T)$，则

$$
 H(Q;P)=\left[\sum_y Q(y)\,\mathbb E_T\frac1{1+k(y,T)}\right]^{-1}.
$$

括号内对 $Q$ 线性。最大化 $H$ 通常把全部质量放到最小期望 reciprocal cost 的一个输出上；这是一种决策问题，而不是恢复 $P$ 的目标。

例如 delta kernel、$P=(3/4,1/4)$、$Q=(q,1-q)$ 时，

$$
 H(q)=\frac8{7-2q},\quad H(P)=\frac{16}{11}<H(\delta_A)=\frac85.
$$

因此已通过的固定终值 $G=1+k$ 资格，只证明完整实际 generator 的相应目标与梯度接口可以计算；它没有证明该目标可以训练真实条件分布。

### 2.2 把 proper pair score 平移成正效用仍不够

若设 $G=2+S$，取倒数后优化的是 $R(Q)=\mathbb E[1/(2+S)]$，而不是 $-\mathbb E S$。对于三类 delta kernel，逐项枚举给出

$$
 R(Q)=\frac12+\frac12\sum_iQ_i^2
       -\frac13\left(\sum_iP_iQ_i+\sum_iP_iQ_i^2\right).
$$

令 $P=(1/2,1/3,1/6)$。Hessian 对角元为 $1-2P_i/3>0$，唯一 simplex 最优点为

$$
 Q_*=(67,47,32)/146\ne P.
$$

精确值为 $R(P)=55/108$、$R(Q_*)=889/1752$，差 $29/15768>0$；对应 $H(P)=108/55<H(Q_*)=1752/889$。原始 pair score proper，并不能授权任意非线性逐样本效用变换。

## 3. 一个保留总体分布最优点的 terminal profile

把 reciprocal 本身设计成评分的下降仿射函数：

$$
 G=\frac6{5-S}\in[1,2],\quad X=\frac1G=\frac{5-S}{6}\in[1/2,1].
$$

记 kernel mean embedding 为 $\mu_P,\mu_Q$，则直接展开内积有

$$
 \mathbb E S=2\langle\mu_P,\mu_Q\rangle-\|\mu_Q\|^2
           =\|\mu_P\|^2-\operatorname{MMD}^2(P,Q).
$$

所以

$$
 q=\mathbb E X=\frac{5-\|\mu_P\|^2+\operatorname{MMD}^2(P,Q)}6,
 \qquad H=\frac1q.
$$

characteristic kernel 使 MMD² 仅在 $P=Q$ 为零，故该总体目标有唯一分布最优点 $Q=P$。若模型类不可实现真实律，最优点是该模型类中的 MMD 投影；不能承诺恢复无法表示的信息、encoder 丢掉的条件信息或未提供的跨模态联合关系。

这里要求 kernel、其观测 embedding/带宽及评分定义相对于被优化的 generator 参数固定且非退化。若让被评分的 generator 同时优化 kernel 或 reward，$C_P$ 不再是常数；甚至可把 kernel 塌成常数，使所有分布的 MMD 都为零。当前 registered joint kernel 的常数可以冻结。Hepta 内部决定生成 law 的可训练参数，与外部偏好、评分和数据律参数必须分开，不能用后者的自由变化制造虚假的拟合改善。

这严格说是 proper-score-compatible 的**总体训练目标**。它不是无需总体期望即可逐个 target 计算的一个新 scoring rule。其正确性需要下一节的数据期望顺序。

对于完整条件分布，可定义全数据律版本

$$
 q_\theta=\mathbb E_{(x,T)\sim\mathcal D}\,
   \mathbb E_{Y_1,Y_2\sim Q_\theta(\cdot\mid x)}[(5-S)/6].
$$

于是 $6q_\theta=5-C_P+\mathbb E_x\operatorname{MMD}^2(P_x,Q_{\theta,x})$，其中
$C_P=\mathbb E_x\|\mu_{P_x}\|^2$ 与模型参数无关。因此 $H=1/q_\theta$ 与已有的总体 proper kernel score 有相同的全局最优点，甚至在受限模型类中也保持相同的目标排序。

由正定性和 $k\le1$，$\mathbb E S\le C_P\le1$，所以总体 $q\in[2/3,1]$，虽然单个 $X$ 的一般样本范围仍是 $[1/2,1]$。这两个范围不能混用。

## 4. Target 放在哪层期望内，决定是否 proper

三个不同目标如下。

| 目标 | Reciprocal moment 的数据范围 | 结论 |
|---|---|---|
| $1/\mathbb E_{x,T,Y_1,Y_2}X$ | 全数据律在倒数内 | 与全局 expected proper score 完全同序 |
| $\mathbb E_x[1/\mathbb E_{T\mid x,Y_1,Y_2\mid x}X]$ | 固定公共输入，但 target 条件律在倒数内 | 可实现模型下逐个 $x$ 的真实律最优；受限模型类的权衡不同 |
| $\mathbb E_{x,T}[1/\mathbb E_{Y_1,Y_2\mid x}X]$ | 固定一个 target 后先取倒数 | 一般不 proper，不能复用旧 fixed-target A/D 身份来声称前两者 |

第三行即使使用 $G=6/(5-S)$ 仍有反例。取二类 delta kernel、$P(A)=3/4$，则

$$
 J(q)=3\left[\frac{3/4}{q^2-2q+3}+\frac{1/4}{q^2+2}\right].
$$

$J'(3/4)=18944/203401>0$；$J(3/4)=624/451$，而 $J(4/5)=2075/1496$，高 $211/61336$。程序还验证：有限 $K=1,2,12$ primitive 的同 target A/D 同样产生非零导数，而正确的全局数据目标在 $Q=P$ 的导数为零。

实现全局版本时，normalizer 与 D 必须各自独立抽取**完整数据案例**及两条生成轨迹。只有 generation RNG 不同，但共享固定 target，不能得到全局 $q$ 的乘积矩。固定同一 $x$ 的 conditional 版本则需要独立的 $T\mid x$ 样本或另行资格的条件矩估计；单个观测 target 不是其替代品。

生成 stream 的身份绑定公共输入、模型快照、schedule、codec、runtime 和逻辑样本索引；不得包含仅用于离线评分的 target 字节。完整 objective/packet 身份仍必须绑定数据分布、target 观测、评分与聚合层次。这同时保留准入强度和 target-only 重放的生成非干扰性。

## 5. 双轨完整生成梯度与现有实现的复用

固定 ((x,T)) 后，令 $L_1,L_2$ 是两条独立完整路径的 score，$\dot S$ 是合法 transport/direct 路径项。理想实数律下，在可积和交换微分的条件成立时，

$$
 \nabla\mathbb E S=\mathbb E[\dot S+S(L_1+L_2)].
$$

设 $a_i=k(Y_i,T)$、$b=k(Y_1,Y_2)$。另一条轨迹的 target 项是 own-particle-excluded baseline，因此也有

$$
 \nabla\mathbb E S=\mathbb E[\dot S+(a_1-b)L_1+(a_2-b)L_2].
$$

baseline 可以依赖公共输入、target 与另一条轨迹；它不能依赖被评分的随机轨迹。共享参数不妨碍这种条件独立，但对 baseline 系数必须 stop-gradient。

现有 `joint_hepta_20261029/kernel_control_variate_v4.py` 的 K=2 路径正是这一结构：完整每轨 global-H score、conditional-survivor transport、全部媒体的同 raw-Gaussian CV，以及双侧 text direct/pair-kernel 梯度。新的 $q$ surrogate 可以作仿射变换

$$
 \mathcal S_q=(5-\mathcal S_S)/6,\qquad D=\nabla\mathcal S_q.
$$

这复用的是已注册生成 law 和正确的原始 proper-score 梯度结构。它需要新的 paired-output payoff、全数据律、receipt 和 source/protocol 身份；不能把旧 $G=1+k$ receipt 改名后使用。

若 $C,P_f,P_p$ 分别是 canonical score、同 raw 媒体的 fixed smooth proxy、pathwise smooth proxy，原 CV 的结构是

$$
 \mathcal S_S=C-P_f+P_p
 +\sum_i\operatorname{sg}(\alpha_i^C-b_i)L_i^H
 +\sum_i\operatorname{sg}(\alpha_i^C-\alpha_i^{P_f})L_i^{\mathrm{Gaussian}}.
$$

这里每个 $L_i^H$ 包含整条生成轨迹全部 kernel H 事件。不能遗漏未命中路径，不能把第二条轨迹或 encoder/prefix 图 detach，不能同时再加入 quantized-cell LR，也不能把 raw-dependent proxy 从 quantized-cell LR 中减掉。

文本有完整 $63\times17=1071$ outcomes。因为新 reciprocal 是 S 的仿射函数，可以分别精确积分两个 target kernel 和一个 pair kernel，不必逐项保存 $1071^2=1,147,041$ 个输出组合。每个 text head 的 pair 相等质量是 $\sum_c p_{1c}p_{2c}$，不等质量应显式求所有 off-diagonal 乘积；两头条件独立才能再相乘。边界资格应比较完整枚举并保留极小非目标质量。当前旧 proper-score 实现用归一化恒等式压缩成 `c+(1-c)*p` 或 `c+(1-c)*dot(p1,p2)`；新 pair qualification 应单独记录其极端舍入边界，不能假称已经继承 v1 的显式 rare-complement 资格。

纯有理数参考已独立核对双 score 与 own-excluded 版本的三个参数方向，结果均为 $(5/24,1/12,-1/800)$。漏掉第二轨 score 得到 $(5/48,1/24,-27/1600)$。含 conditional text law 的完整联合枚举与 RB-direct + 双 core score 三方向同样完全相等。该有限数学参考不是 native Hepta 的全域无偏或二阶矩证书。

## 6. 有限 normalizer 的目标、偏差和成本

独立全数据样本 $X_j$ 与 D 给出

$$
 A_K=\sum_{n=0}^K(n+1)\prod_{j=1}^n(1-X_j),
 \quad \mathbb E A_K=T_K(q)=\sum_{n=0}^K(n+1)(1-q)^n.
$$

$-A_KD$ 对以下 primitive 的梯度无偏（仍以 D 的理想律有效性为条件）：

$$
 \widetilde H_K(q)=\sum_{n=0}^{K+1}(1-q)^n.
$$

它对 q 严格下降，故保留相同的分布最优点。它不是原 harmonic CE，也不是常数保持的 CE；不能直接逐层替代动态 continuation 并沿用原偏好解释。

$$
 1-q^2T_K(q)=(1-q)^{K+1}[1+(K+1)q].
$$

利用这里总体 $q\ge2/3$，$K=12$ 的梯度系数相对尾界为 $29/3^{14}$。primitive 的 value 相对缺口至多 $1/3^{14}$，绝对缺口至多 $1/(2\cdot3^{13})$。它们不是整模型梯度的相对误差证书。

全局 terminal 版本的 population 梯度满足

$$
 \nabla H=\frac1{6q^2}\nabla\mathbb E S.
$$

因此这一步只改变全局正标量。它不是新的分布学习机制。给定同一 D，独立随机 A 相比固定其均值增加的 covariance 为 $\operatorname{Var}(A)\mathbb E[DD^\top]\succeq0$；不能把额外 normalizer 自动称为降方差机制。学习率、optimizer 历史和费用必须如实对照。

一个独立 pair 样本需要两次 encode、两条完整轨迹、两次 emission、八个实际媒体文件。固定长度 h 时，D4 pair + N12 共 32 次完整生成、32h 个 native transitions、128 个媒体文件；其中八条路径保留梯度图，24 条 no-grad。RB 的组合项不是额外的实际生成次数。

### 同生成量和反传量的强基线

每个独立 TRAIN 案例生成 K=8 条 iid 轨迹，其中预定 r=2 条保留图，其余六条只作为独立参考。用所有 K 条构造 proper U-statistic，但只对 r 条路径求导，再乘 K/r=4。对称性给出

$$
 \mathbb E[(K/r)\,\nabla_{\text{active paths}}\widehat S_K]=\nabla\mathbb E S.
$$

一个 update 用四个案例，刚好也是 32 forward、八条带图、24 条无图。它利用了额外生成样本，而不把 baseline 人为限制为四个 pair。K=4/r=2 和 K=8/r=2 的 32、512 个有限 outcome 已独立精确枚举，梯度均为 7/5。实际 kernel 算术、CPU wall time、峰值内存和读取的数据案例数仍不同，必须单独记录；计数相同不代表总耗时相同。

## 7. 正即时效用的两层递归仍可破坏分布一致性

完整独立两层参考与更多充分条件另见 `RECURSIVE_PROPRIETY_BOUNDARY.zh-CN.md` 和对应参考程序。关键反例不把 target 交给 generator。

| 时点 | 已实现的信息 | 新抽样 | utility 操作 |
|---|---|---|---|
| 0 | 数据律 P、模型律 Q、固定公开任务 | 无 target 值 | 评估根 utility |
| 1 | 两个独立完整生成输出 $Y_1,Y_2$ | $Y_1,Y_2\sim Q$ | $U_1=1/2+(1/2)/\mathbb E[1/G\mid Y_1,Y_2]$ |
| 2 | 同上，随后观测独立 T | $T\sim P$ | $G=6/(5-S)$ |

取 $P(A)=3/4$、$Q(A)=q$。三个条件 reciprocal 值为 $q_{AA}=3/4$、$q_{BB}=11/12$、$q_{AB}=2/3$。当两层的即时效用和 β 都为 1/2，根值为

$$
 U_0(q)=\frac12+\frac{1/2}{M(q)},\qquad
 M(q)=\frac67q^2+\frac{22}{23}(1-q)^2+\frac85q(1-q).
$$

严格凸的 M 在 $q_*=63/86\ne3/4$ 最小。精确值

$$
 U_0(P)=5931/5422,
 \quad U_0(q_*)=198/181,
 \quad U_0(q_*)-U_0(P)=45/981382>0.
$$

原递归 NDU 表达了对风险和信息到达时间的偏好；反例不否定这种控制效用。它否定的是：仅凭 terminal proper 变换，就声称任意正即时效用递归训练仍等价真实条件分布学习。

## 8. 实现路线与仍未闭合的结论

**A. 条件律先做 strictly proper 学习，NDU 再控制预算和 STOP。** 分布拟合沿用完整联合 proper score；NDU 使用冻结的、校准的条件模型和外部偏好做推理决策。生成器训练、actor 梯度、critic 校准、控制改进分别资格。全局 harmonic 的正标量重标度不能当作新学习机制。

**B. 明确做偏好倾斜的 generator fine-tuning。** 可以优化原递归 NDU，但需承认其最优生成律可能不同于数据律。保留独立 proper-score/校准约束或多目标，明确可接受的质量、覆盖、资源和偏好变化；约束有效性需要另行实验，而不是把偏好最优叫作分布恢复。

**C. 通过可逆 utility-level 变换构造新 profile。** 定义 $U_t=h_t(\mathbb E[h_{t+1}^{-1}(U_{t+1})\mid\mathcal F_t])$ 可利用 tower 保留总体 proper 目标。但这是不同的 aggregator；下一层的即时 offset 与 scale 会被逆变换除去，不再按原 NDU 的方式累积实际效用。

目前 qualification 的 $i=\beta=1/2$、$G\in[1,2]$ 也不能直接作为实用 STOP 标尺：一步 continuation 至多 1.5，两步初始 continuation 至多 1.25。若 current STOP utility 已超过对应阈值，模型结构就偏向 STOP。未来 controller 必须先明确即时收益、终值、贴现和成本的共同单位，再比较反馈 policy。

下一训练试验只是 interface/optimization 的候选，见 `NEXT_TRAINING_STUDY_DRAFT.zh-CN.md`；没有执行新的神经训练，没有打开 TEST，没有继承旧任务的结果为新 profile 通过。

## 证据与参考

- 精确参考：`proper_harmonic_reference.py`，289 行，SHA-256 `91b8843d069f457ec0cd63350f1a96c1bf0e74c9210b40cf1bfd459475b0daf6`。
- 实际结果：`proper_harmonic_reference_results.json`，SHA-256 `5404ac67f9e8a7ab0fb1d4391b28596c25e1f9ef8094cd97f9820b0082fa6aae`。1666 个 P/Q/kernel 检查、70 个对角唯一最优、双轨与 RB 三方向、544 个 partial-graph U-statistic outcomes；0 neural、0 RNG、0 optimizer、未读 TRAIN/DEV/TEST。
- 开发过程中本地断线、一次负例 fixture 无区分力、一次 V8 语法错误，单独记录在 `DEVELOPMENT_ATTEMPTS.json`，没有删除或替换已封存科学任务。
- [1] Gneiting, T. and Raftery, A. E. (2007), [Strictly Proper Scoring Rules, Prediction, and Estimation](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf), JASA 102(477), 359–378；尤其 proper 定义与 kernel score 部分。
- [2] Gretton, A. et al. (2012), [A Kernel Two-Sample Test](https://jmlr.org/papers/v13/gretton12a.html), JMLR 13, 723–773；kernel mean/MMD 的总体分布判据。
