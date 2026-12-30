# R349：共同 law、可达政策等价与完整矩凸包

状态：纸面证明与保存数据核对。没有运行新的 NDU 备份、非线性求根、优化器、采样、模型或 H。原四批、八根及其所有负下界原字保留。

## 1. 固定来源与三种对象

原始实际是 R349_EVIDENCE.original.tar.gz，401397 B，SHA256 `9d915f4099672a9bd8f7ab3c74d96ecbc902c8298c8749c99b22d5f47f37f501`，500 成员。使用其中 `source/{simulator,calibration,reference,driver,fit,protocol,decision}.py`、PROTOCOL、完整 LAW 支持、四 POLICY freeze、144 条旧矩记录与 72 份已保存 calibration 联合 index。V3 源是 `b05f65595f92a0b7b2971e62c78904dbf89b86c3`；V3 原 actual bundle 为 405673 B / `9bfa19b4d992ad7c7f4dc9ad9e7c3766b400868ad5b35f3636f0b0a33c9b85c5`。

必须区分：原冻结 simulator 的一个具体 law（已有 truth reference）；只保留 E0、公开支持、费用和 profile 的未知 law 集合；以及对该集合的数值松弛。负的松弛下界不能证明存在非正政策差；完整集合中的可行非正见证才有这一含义。替代 law 不是对原 simulator 真概率的改写，也不要求用原 PRNG seed 重放同一 index 序列。

当前完成原记录的线性约束、身份、策略图与已有有理下界接合。下文矩凸包和 root.0 角点定理尚未做新的数值备份，不能宣称已构造三个剩余正例的替代 law。

## 2. 原模型与共同 E0

状态为 after.c.s（c,s∈{0,1}）及 root.c；继续动作 cheap/balanced/quality，另有确定 STOP。root.c 仅转入 after.c.0/after.c.1。after 的一个联合 atom 同时决定四模态分数和 consistency，五个分量不是五个独立样本。全部阶段共用

\[
h=1,\quad\rho=1,\quad\lambda=\beta=1/4,\quad Y\in[-1,0],
\]
\[
F_p(Y)=p\cdot Y-\tfrac14(\sqrt{1+\operatorname{Var}_pY}-1),\quad
H(v)=2v+\tfrac14\log\cosh v,\quad\psi=H^{-1}.
\]

继续节点为 V=ψ(F−k)，只收取原 RHS 中一次阶段费用。root 的 k 是 1/64、1/32、1/16；terminal 动作的 k 是 1/128、1/64、1/32，after.1.0 额外加 23/32。STOP 不承担被跳过的继续费用。[-1,0] 上 7/4≤H′≤2、1/2≤ψ′≤4/7，H 凸而 ψ 凹；原最大费用 3/4 与值盒保持不变。

simulator.law 的参数只有 state/action，没有 seed/n。因此四批 (39001,64)、(39001,4096)、(39002,64)、(39002,4096) 观测同一组 18 行 law。不同训练 critic 只是对同一转移 law 的不同冻结测试函数。

E0 是四批、两 critic、全部 18 行的均值和二阶矩同时事件，共144记录、288双侧标量矩条件。原1/32保证针对这一联合事件。每个 state/action 的全 E0 集合必须交四批全部约束：

\[
\mathcal P_{sa}=\{p\in\Delta:\ |p\cdot g_{b,r}-\widehat m_{b,r}|\le e_b,
\ |p\cdot g_{b,r}^{\,2}-\widehat q_{b,r}|\le r_b,\ \forall b,r\}.
\]

只满足一个 batch 的 law 不能作为“满足 E0 全部条件”的反例。E0 本身没有跨 state/action 的参数关系，本文集合为这些行集合的乘积；若另加跨动作参数约束，须重新核验可达性。

保存核对确认 root.0 三动作在每一批均允许 p0∈[0,1]，共同交集仍为 [0,1]。root.1 共同集合受 n4096 约束限制，不能用 n64 单批全区间冒充。

## 3. 已闭合：四份 root.1 是同一个政策差

四候选在可达 DAG 上均为 root.1 选 quality、after.1.0 选 STOP、after.1.1 选 cheap；四 baseline 三状态均选 quality。root.0 子图选择不影响 root.1。

AUDIT_SHARED_LAW.py 不只比较动作字符串，还构造完整递归值图：同 simulator/calibration/protocol/LAW 身份、共同 row-law 符号、转移次序、terminal 联合支持和五分量、STOP payoff、每节点同 h/ρ/λ/β、一次 RHS 费用。四个 candidate 图逐字相同，四个 baseline 图逐字相同，图 SHA256 为：

- candidate `c417f807212dd4f679350dd49a29f3efc06b6eb9cf897dc0b36f1bb49f956f96`；
- baseline `231a3b16ece0e1e7608e1f8bc1e0c46d17ca7f04b147ef2c82b07f4d69cb2ec8`。

等价定理：相同可达值图的两政策，对任意共同 law 根值相同。由终端/STOP 向根归纳，相同子值、law、profile、费用进入同一 F、ψ 即得相同父值。故四份 candidate-minus-baseline 是同一个函数 D(p)，无须 critic 本身相同。

若 E0 上每个旧 V3 下界 L_b≤D(p)，则同一事件上 max_b L_b≤D(p)。本次只对四个已有有理数取 max：来自39001/n4096，显示值约0.001673330750637049，完整分子分母在 SHARED_LAW_RESULT.json。四个 root.1 均继承此正下界。

这是使用四批同时 E0 和 n4096 证据的 pooled transfer，不能称64样本单独证成或样本效率提高。原八行不改，新四行仅为附加证明；三个真值正的 root.0 仍待界定，39002/n64/root.0 的负真差仍拒绝。

后观察证明仍可有效：对任意数据 D 和 law p，E0(D,p) 蕴含所有旧界有效；按可达图身份分组取 max 是点态确定性推论。不能称历史预注册或新盲测。

## 4. 完整 terminal 矩凸包的有限极值

固定 terminal 行的公开联合 atom 总效用 y_i∈[-M,0]。两个 critic 的 terminal 测试函数相同，交四批后得均值盒 [mL,mU]、二阶矩盒 [qL,qU]。精确可行矩集

\[
C=\operatorname{conv}\{(y_i,y_i^2)\}_i\cap([m_L,m_U]\times[q_L,q_U])
\]

是原 simplex law 的线性像，不拼接独立模态。每个点均可由原联合 atom 概率实现；二维 Carathéodory 给最多三 atom 的有理见证。重复 y 按固定最小原 index 提升，不能遗失 atom 身份。

设 C 非空，其 m 投影为 [α,ω]。排序后不同 y 的下凸包为相邻点连线，上凸包为两个极端 y 的弦；截盒后的纤维端点 q_−(m)、q_+(m) 连续分段仿射，每段是原弦或水平盒边。

对 h>0、β≥0、βM≤1，令
\[
f(m,q)=m-h\beta(\sqrt{1+(q-m^2)/h}-1),\quad s=\sqrt{1+(q-m^2)/h}\ge1.
\]
\[
f_q=-\beta/(2s)\le0,\qquad f_m=1+\beta m/s\ge1-\beta M\ge0.
\]

弦 q=(u+v)m−uv、m∈[u,v] 上
\[
df/dm=1-\beta(u+v-2m)/(2s)\ge1-\beta(v-u)/2\ge1-\beta M/2>0.
\]

水平边使用 f_m≥0。两纤维边界上的 f 随 m 非减，接缝连续，因此
\[
\min_C f=f(\alpha,q_+(\alpha)),\qquad \max_C f=f(\omega,q_-(\omega)).
\]

无需一般非线性优化。β=0 用固定 tie rule；单点/线段 C 使用闭域结论。空 C 必须拒绝，不能改半径。固定费用与单调 ψ 保留极值及见证。

本文没有算这12个共同 C 的新非线性值；保存的12个矩形非空不冒充已验证它们与 moment hull 相交。

## 5. root.0 全 E0 最差差值化为四角点

四份候选 root.0 都选 cheap（cC=1/64），baseline 都选 quality（cB=1/16），两个动作各自共同 E0 概率集合都为 [0,1]。

对子值 u,v，d=u−v，
\[
F_p(u,v)=v+pd-h\beta(\sqrt{1+p(1-p)d^2/h}-1),
\]
\[
\partial_pF=d[1-\beta(1-2p)d/(2\sqrt{1+p(1-p)d^2/h})].
\]

方括号≥1−βM/2>0，所以最小/最大分别选较小/较大子值的确定转移。两个 root 动作的 law 变量不同，对固定 terminal law，
\[
\inf_{p_C,p_B\in[0,1]}(V_C-V_B)
=\min_{i,j\in\{0,1\}}[\psi(C_i-c_C)-\psi(B_j-c_B)].
\]

有限 min 与剩余 law 的 inf 可交换。每个角点必须使用一份共同完整 law：

- 不同子状态或同状态不同动作：terminal 行互相独立，可同时取 C_i 的最小值与 B_j 的最大值。STOP 是常数。
- 同子状态同动作：它是同一个值 z，不能分别取独立极端。因 ψ 凹且 cC<cB，g(z)=ψ(z−cC)−ψ(z−cB) 满足 g′≤0，最差取共同 z=U。相反费用顺序取 L；相同费用恒0。

故每个 root.0 的完整鲁棒 inf 恰为四个可实现角点的 min。每个角点可附18行概率见证，被用 terminal 行取上述矩极值，未用行取固定可行 law，被用根行确定转移，其他根行取共同区间固定点。四角点可以有不同见证，不能称一份 law 同时实现全部。

完整四份 root.0 均保留，含负真值控制。四角点认证下端全正才是全 E0 正证明；某个完整可行角点上端严格负才是负替代 law；只有负下端或跨零仍未决。本文尚未作这些新数值备份。

## 6. 闭 simplex 与严格正概率 law

E0 允许零概率，角点可能给观察过的 atom 分配零概率。闭集零差只否定闭 E0 上统一正下界，不自动给严格正概率模型的负反例。也不要求新 law 重放原固定 PRNG。

一个不读真概率的全支持 anchor 构造：令 z 为 C 全部顶点的平均，u 为原全部 atom 均匀 law 的矩；用 moment hull 内向仿射 facets ℓ_j≥0。当前支持有至少三个不同 y，u 在 hull 内部。若各 ℓ_j(z)>0，取
\[
t=\min\{1/2,\min_j\ell_j(z)/(2\ell_j(u))\},\qquad v=(z-tu)/(1-t).
\]
则 v 在 hull；把 v 的最多三 atom 见证与 t 倍均匀 law 混合，得到矩为 z 的全支持 anchor。若某 facet 为0，C 全部顶点均在该面，不能声称得到全支持 anchor。根行还需共同区间与(0,1)相交。这是后继有限有理几何，尚未执行。

若已有完整全支持 anchor a 和闭集严格负见证上界−d<0，令各行 pη=(1−η)p*+ηa。凸性保全部 E0。固定 Y∈[-1,0] 有
\[
|F_p(Y)-F_q(Y)|\le(1+\beta/2)TV(p,q)=9TV/8.
\]
均值差≤TV；`Var=min_a E(Y−a)²` 给方差差≤TV；sqrt(1+x) 在 x≥0 斜率≤1/2。经 ψ 的4/7 Lipschitz，terminal 值改变≤9η/14。风险正边际且 cash-invariant，因而对 Y nonexpansive；root 单政策值改变≤99η/98，两政策差≤99η/49。取
\[
\eta=\min\{1/2,49d/198\}
\]
保留至少 d/2 严格负差及全 atom 正概率，无需再备份 NDU。d=0 或 anchor 未得到时必须保留限制。

## 7. 原五个未证正例的真实边界

两个 n64/root.1 已定位为跨 batch 共享 law/政策等价未接合，本次复用旧正界解决。三个其余正例都在 root.0；转移矩未缩小 [0,1]，但便宜根费用仍可能胜过全部 terminal 不确定性。因此宽 P 本身不能证明 E0 信息不足。

旧 terminal mean/variance 盒未使用完整 joint-support moment hull；不同动作根比较也存在共享 leaf 关联损失。V4 导数权重松弛与本证明互补，P全区间时不能替代可实现性核验。后继固定菜单见 ROBUST_CORNER_PROTOCOL_ZH.md，没有“所有八根转正”的门。

范围：同一历史数据的合成有限任务内证明增强。原阶段费用保留；采样/规划/证明/采用的物理成本未标定，adopt=false。没有自然媒体、生产采用或神经全局最优结论。条件-iid 概率定理不是两个固定 PRNG seed 的经验覆盖资格。
