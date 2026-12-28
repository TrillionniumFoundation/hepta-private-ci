# Belief 双通道的三段策略与随参数变化的价值界

## 1. 新结果与实际源码范围

Q147 单坐标的“两端点动作足以覆盖整个参数区间”不能直接用于 B49。B49 同时改变方向相反的两个终止分数，中间可能出现 continuation 动作。完整规划器必须按参数影响的实际电路选择动作包围规则，并明确区分固定外部 law 与候选自己改变的 law。

本文给出四项源码级方法结果：B-only 的三段动作结构；两个端点漏掉中间策略的解析反例；对固定／区间 law 的精确价值包围；对 First-Passage／Reset 循环核的共同收缩扩展。本文没有运行新模型、head、DP、数值搜索、训练或测试，没有生成或评价新 checkpoint。文中的反例是数学构造，不是当前 Hepta 实测结果。

来源是研究分支提交 `569c4e15d04fc43071b55f38086f851d37d2b775` 中已全文读取的 [BELIEF_B49_DIRECT_EDIT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/569c4e15d04fc43071b55f38086f851d37d2b775/qualification/wsp_current_checkpoint_study_20261218_6016/BELIEF_B49_DIRECT_EDIT_ZH.md) 和 [RESET_NDU_POLICY_IMPROVEMENT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/569c4e15d04fc43071b55f38086f851d37d2b775/qualification/wsp_current_checkpoint_study_20261218_6016/RESET_NDU_POLICY_IMPROVEMENT_ZH.md)，以及当前冻结 `frozen_value_core.py`（4,912 B，SHA256 `b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314`）。前两份文档对应 Git blob 为 `c1f8bc884a35f70c5c136e882181b439dc74c359`、`3c617bb34dbecac9ebbeb2a4675838a89a09d806`；新取回原字的 SHA 分别为 `6b5fc680748fcf3806a3cc33fcea03281cebc22c043afcef0147c2ff075ef4f7`、`2de582c9c157ad7a9def59f2222d57d02e926caeef25918cbe82082d5537c70d`。

原 Actor 的动作顺序为 STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1；本任务的 SUBMIT 不等于生产交易订单。固定 body 与 Q 时，B 改变 logit z 及

\[
p=\sigma(\operatorname{clip}(z,-700,700)),\qquad
q=(0,c_1,c_2,c_3,1-2p,2p-1).
\]

以下使用 \(g=2p-1\)。原代码的 48 项矩阵向量乘法再加 bias，与另写的 49 项点积未必逐字相同；实际执行结论必须绑定正确的原生运算图。理想实数 sigmoid 的性质不会自动成为 NumPy exp 或现有研究核在整个参数区间上的资格。

## 2. B-only 的三段结构

固定一个状态、mask、H 与全部 continuation 分数。令 F 为合法的固定分数动作集合（STOP 及合法 continuation），令

\[
c=\max_{a\in F}q_a,\qquad
a_* = \min\{a\in F:q_a=c\}.
\]

先考虑当前非终止语义中 STOP 和两个 SUBMIT 均合法的情形。于是 \(F\ne\varnothing\)、\(c\ge0\)，而 \(a_*\le3\)，早于两个 SUBMIT。

**三段定理。** 对任何有限 \(p\in[0,1]\)，first-legal 动作为

\[
\pi(g)=
\begin{cases}
4,&g<-c,\\
a_*,&-c\le g\le c,\\
5,&g>c.
\end{cases}
\]

**证明。** 若 \(g<-c\)，则 \(-g>c\ge0>g\)，动作 4 严格压过全部其他动作。若 \(-c\le g\le c\)，固定最大分数 c 同时不小于 g 与 −g；边界 tie 由索引更早的 \(a_*\) 获胜。若 \(g>c\)，动作 5 严格压过全部其他动作。三种情形覆盖整个实数域。\(c=0\) 时中段可以只是 \(g=0\) 的单点或数值平台，仍不能删掉。\(c\ge1\) 时 p 的整个合法域都选择 \(a_*\)。证毕。

这项动作分段只需要同一状态两个终止分数的反向关系，不需要先假定 g 随权重单调。若额外取得某个 B 单坐标在连续 rank 段内的全域单调资格，则该状态沿参数至多经过两个切换、三个动作段；若单调方向反转，三个动作的顺序相应反转。一个 S 状态系统的策略边界数因而最多为 2S，而不是 Q-only 单坐标的 S。只有在各状态具有上述全域资格、固定 mask 和完整参数段时，这个计数才成立。

### 实际 F64 的反向关系与零

在明确的 RNE、有限 p∈[0,1]、无 FTZ/DAZ 改写的算术合同下，乘以 2 精确，记其公共结果为 u。数值上

\[
\operatorname{RN}(1-u)=-\operatorname{RN}(u-1)
\]

由 nearest 舍入的符号对称性成立。实际分段使用 \(g_{\rm FP}=q_5=\operatorname{RN}(u-1)\)，并以 \(q_4=-g_{\rm FP}\) 的数值关系代入三段比较，不把理想实数 2p−1 偷换成机器结果；当 u=1 时，两次相减都可产生正零，因而不能要求两个原字通过逐位取负互相相等。first-legal 比较中正负零视为相等，不影响三段定理。若实现更换非线性、运算顺序、异常模式或引入 NaN，须重新绑定这些条件，不能从本定理直接接受该实现。

### mask 的分支

若 F 非空且仅有一个 SUBMIT 合法，动作仅在该终止动作与 \(a_*\) 之间按相应单阈值切换；两个终止动作都不合法时只需固定 \(a_*\)。F 为空或 STOP 不合法时，应按实际 mask 单独处理；上面的 \(c\ge0\) 不能继续使用。规划接口必须接收并验证完整 mask，不能把当前任务的便利条件写成所有模型的默认事实。

## 3. 两个端点可能给出错误的价值上界

考虑一个固定状态，WAIT 分数为 1/2，其他 continuation 分数为 −1，STOP 为 0。设单坐标在理想 logit 中产生 z=t−2，取可精确存储的 F32 点 t=0、2、4。端点 logit 为 −2、2，中点为 0。由 \(e^2>1+2+2=5>3\)，两端的 |g| 严格大于 1/2；中点 g=0。因此三个动作依次为

\[
\pi(0)=\mathrm{SUBMIT}_0,\quad
\pi(2)=\mathrm{WAIT},\quad
\pi(4)=\mathrm{SUBMIT}_1.
\]

端点动作集合只有两个 SUBMIT，遗漏 WAIT。这一反例使用的是可存储参数位置和理想 sigmoid 定义；它不声称当前 B49 保护域包含 [0,4]，也不声称已运行对应 F64 checkpoint。

再令同一外部价值合同下两个即时 SUBMIT 收益为 0，而 WAIT 以零费用进入一个固定价值为 1 的后继。后继表示可选为对这个被编辑坐标不敏感，从而其动作和值不随 t 变化。则端点根价值均为 0，中点为 1。如果只把两个端点动作送入 min/max DAG，得到的“上界”为 0，反而小于中点真实价值。这个错误足以使规划器误删本可满足保护门的区间。

因此，Q-only 的端点策略包围定理必须在类型和来源上约束为 Q-only；B-only 需要自己的动作包围构造。这个结论不依赖中间动作是否最终提高当前真实数据的收益。

## 4. 可供实现的 B-only 动作包围

设已取得整个参数段有效的数值区间

\[
g_L(s)\le g_t(s)\le g_U(s),\qquad t\in I.
\]

在第 2 节三个动作均合法的条件下，构造

\[
\begin{aligned}
4\in\mathcal A_I(s)&\quad\text{若 }g_L(s)<-c(s),\\
a_*\in\mathcal A_I(s)&\quad\text{若 }g_U(s)\ge-c(s)\text{ 且 }g_L(s)\le c(s),\\
5\in\mathcal A_I(s)&\quad\text{若 }g_U(s)>c(s).
\end{aligned}
\]

**包围性质。** 每个 t 的实际动作均在该集合中。证明只须将三段定理中的实际 g 与包围端点比较。该集合可能包含离散 F32 段上实际没有出现的动作，因此它是安全外集，不是动作可实现性保证。与法定动作 mask 的交集不会漏掉真实动作。

g 区间有三个明确层次：

1. 只有 p∈[0,1] 的数值域资格时，使用 g∈[−1,1]，仍可得到保守的动作外集。
2. 若只有 logit 的全域区间，必须再使用对整个 logit 区间有效的非线性包围，不能只评价两个端点的未认证 libm 输出。
3. 若完整实际 g(t) 电路在 I 上已证明单调，则两个实际端点可以给出 g 的外界，随后仍须用上述三段公式补上可能的中间固定动作。

现有有限条 Belief 数值资格不自动证明整个参数段的 exp 单调性或误差范围。缺少该条件时，选择保守外界或返回未决，不能以两点实验替代全域条件。对子区间可将新外界与父外界求交，动作集也与父动作外集求交，从而保持嵌套；父、子两者均有效时，这不会删掉真实动作。

若 B 只改变 Actor 选择，而价值的外部 terminal reward、费用、转移与状态图固定，则将这套至多三动作外集送入已有精确 min/max DAG，便得到 B 族的价值上下界。其正确性与动作外集来自两个还是三个动作无关。每个 law 仍须单独计算。

## 5. 当候选也改变 learned law 时

当前 `frozen_value_core.py` 从固定 raw law 读取 posterior、terminal rewards、edges、probability-sum error；`prepare_law` 对每个 continuation 行按 \(m_e/R\) 精确归一化。它没有接受 B 参数并自动构造新 law 的入口。因此，仅凭沿 B 族复用此 law，取得的是**冻结外部合同的 counterfactual 评价**。要同时将它解释为候选自己的 law，另须证明该 B 编辑在全域不改变实际共同 law C，并且完整冻结对象 F 与 C 相同；仅有两个候选的 C₀=C₁，并不证明它们等于 F，也不证明相对于 F 的 mismatch 为零。缺少这层实际来源绑定时，不能自称已得到候选自己的 learned-law 价值。

如果另一实现把候选 Belief、首达参数或 Reset 参数用于 law 构造，应显式提供对整个 I 的以下来源绑定：共同状态及所有可能边、参数相关 raw mass、费用、terminal rewards 的可靠区间。旧 graph 只包含某个端点的正边时，不足以覆盖新候选；区间内可能从零变正的边也必须纳入共同支持。

### 非负 raw mass 的有向区间 backup

对一条 continuation 边给定

\[
m_e\in[\underline m_e,\overline m_e],\quad
f_e\in[\underline f_e,\overline f_e],\quad
V_e\in[L_e,U_e],\qquad 0\le\underline m_e\le\overline m_e.
\]

于是 \(x_e=V_e-f_e\in[L_e-\overline f_e,U_e-\underline f_e]\)。乘积区间由这两个闭区间四个端点乘积的最小、最大值取得；各边求和得到分子区间 [N_L,N_U]。若

\[
0<R_L=\sum_e\underline m_e\le R\le R_U=\sum_e\overline m_e,
\]

则归一化 continuation 值属于四个比值

\[
\left\{N_L/R_L,N_L/R_U,N_U/R_L,N_U/R_U\right\}
\]

的最小值与最大值之间。分子与分母相关会使这个包围偏宽，不会破坏其外界性质。必须保留有向符号：若 x=−1、m∈[1/10,9/10]，乘积下界为 −9/10；误用下界乘下界得到 −1/10 并不是下界。

若 R_L=0，但结构资格已经保证每个实际 t 的 \(R_t>0\)，仍可利用归一化非负权重的凸组合性质：

\[
\min_e(L_e-\overline f_e)
\le \sum_e(m_e/R)x_e
\le \max_e(U_e-\underline f_e).
\]

这个保守界不需要已知统一的正 R 下界。不能用它掩盖实际 R=0 的非法候选；逐参数正总质量仍是独立前提。两种界都可用时，可以求交收紧。固定概率时，直接使用原精确 m/R 点系数，避免引入无谓区间宽度。

terminal 动作使用其实际外部收益区间，不能把 Actor 自报 p 当作外部 posterior。对所有允许动作取 backup 下界的最小与上界的最大，并在共同有限 DAG 上反向递推，即包围所有候选的根值。证明按拓扑次序归纳：实际动作在外集，实际后继值、mass、fee 在对应区间，每一步区间运算包含真实 backup。

### 策略不变也可能价值变化

固定动作且其收益为参数相关 p(t) 的一个状态，已经给出 \(V_t=p(t)\) 的简单反例。类似地，固定策略在两个不同收益后继之间改变转移概率，价值也随参数变化。因此，Q-only 的“策略恒定单元内只需选最近权重”仅在全部价值合同也固定时适用。B 改变 law 时，常策略区间仍需按上述包围继续优化，不能直接使用该捷径。

## 6. First-Passage／Reset 循环系统的条件扩展

对含 reset 的系统，不能把新边强行塞进原有限 DAG 逆序算法。令 \(\mathcal U_I(s,a)\) 为覆盖 I 内实际收益与非负核行的集合，定义保守算子

\[
(T_I^-x)_s=\inf_{a\in\mathcal A_I(s),(r,K)\in\mathcal U_I(s,a)}(r+Kx),
\]
\[
(T_I^+x)_s=\sup_{a\in\mathcal A_I(s),(r,K)\in\mathcal U_I(s,a)}(r+Kx).
\]

假设有限状态、各允许动作集合及其核行集合均非空、各收益统一有界，并且存在同一个严格正 v 与 \(\kappa<1\)，对所有允许动作、参数与包围核行均有

\[
\sum_jK_{sj}v_j\le\kappa v_s.
\]

那么这两个算子在加权最大范数下单调且为 κ 收缩。其唯一不动点 \(L_I,U_I\) 包围每个实际候选策略的价值。

**证明。** 每个仿射 backup 的非负核保证单调性，共同核界给出 κ-Lipschitz；有界集合的 inf、sup 保留该 Lipschitz 界。Banach 不动点定理给出唯一不动点。对实际候选算子 T_t，有 \(T_I^-x\le T_tx\le T_I^+x\)。从 \(L_I=T_I^-L_I\le T_tL_I\) 出发，单调迭代 T_t 收敛到其唯一价值，故 \(L_I\le V_t\)；从 U_I 的相反不等式同理得到 \(V_t\le U_I\)。

若只能求得近似不动点，分别令 \(\eta_L=\|T_I^-\widehat L-\widehat L\|_v\)、\(\eta_U=\|T_I^+\widehat U-\widehat U\|_v\)。加权范数误差各不超过 \(\eta_L/(1-\kappa)\)、\(\eta_U/(1-\kappa)\)，因此实际逐分量外界为

\[
 L^{\rm safe}_s=\widehat L_s-\frac{\eta_L v_s}{1-\kappa},\qquad
 U^{\rm safe}_s=\widehat U_s+\frac{\eta_U v_s}{1-\kappa}.
\]

不能省略权重 \(v_s\)；若残差或核界本身是数值包围，还应使用其可靠上界。接近 κ=1 时，局部数值误差会被放大。零等待 reset、质量守恒或正确的首达解析解本身都不能代替共同 κ<1。当前实际 BP4 DAG 无需这项循环资格；现有 HCSN／生产 Reset 也尚未被本文证明满足它。

一般非线性递归 NDU 可以使用同样的算子夹逼思路，但必须对实际聚合证明单调性、共同收缩以及映入同一完备空间。当前仓库的硬门、Pareto、Q32 溢出／舍入及弃权语义仍独立核验。

## 7. 对原生规划器接口的要求

| 编辑子空间 | 必须绑定的动作包围 | 价值合同 |
| --- | --- | --- |
| Q147 单坐标 | 固定 H／B／mask 下两端点动作外集 | 固定外部 law 才可复用原精确 DAG |
| B49 单坐标 | 三段终止／固定动作外集及全域数值界 | 区分固定外部 law 与候选自己改变的 law |
| Body／状态表示 | 对所有受影响分数重建可靠包围 | 新状态映射、共同支持与实际执行资格 |
| First-Passage／Reset 参数 | 实际解析核及参数区间外界 | 有限 DAG 或明确的共同收缩／比较条件 |

这些分类不能只由调用者提供一个 `monotone=true` 或 `law_fixed=true` 布尔值。owner 应绑定模型与参数片段、输入表示来源、算术实现、law 构造代码、完整域和对应检查结果。不能接受将 Q-only 来源换名用于 B-only 的请求。

当前正在实现的规划源码只接入 Q147 单坐标与固定 raw law，明确拒绝把这一方法扩张到 B49、Reset 或 body。新增三段与区间 law 方法给出了后续 adapter 的真实输入和证明义务；完整非线性区间实现、实际候选与独立质量对照仍待实验。
