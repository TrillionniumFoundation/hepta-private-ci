# 从 Bellman 安全动作直接求 Q 单坐标的完整安全区间

2026-12-21。本稿是新增推导和算法设计，实际新增 checkpoint、原生头、DP、训练与测试均为0。已有 Reset/NDU 稿证明策略改进条件，V47稿证明固定 Q 单坐标的一次策略切换；这里将二者组合为完整 F32 安全段和两个聚合二分。完整原件仍待独立复核。

## 1. 网络 Continuation Q 与环境价值是不同对象

每个声明 world 有固定有限 DAG、合法 mask、终止支付和两套固定 law。保存基线策略 π₀ 与各 law 的完整精确值 V₀ᵏ，按原 raw mass 的同一正总量 R 归一化，p=m/R。定义

\[
 A_k(s,a)=B^k_{s,a}(V_0^k)-V_0^k(s),\qquad
 S_s=\{a\in\mathcal A(s): A_k(s,a)\ge0\ \forall k\}.
\]

终止行的 backup 是原终止支付；继续行是 Σp(s,a,u)[V₀ᵏ(u)−fee(s,a,u)]。A 由环境及保存价值决定；网络 qθ 决定选择哪个动作。不能直接把网络输出 qθ 的改善当作真实优势的改善。

来源验证须绑定 world、law、策略和完整值向量，并逐状态核 Bellman equality；只有根值、success布尔值或近似相等均不足。若基线值已被同身份的完整原件验证，可复用这些值，不再递归计算另一份基线。新 law 归一化、残差代入、优势计算仍分别计数。

π₀(s)总在 S_s 内，所以每状态安全集非空。但基线完整参数不一定在当前单坐标族中，不能由此推断安全权重族非空。

## 2. 逐状态安全足以保留全部价值

若候选策略 π 在每个状态都选择 S_s 中的动作，则每个固定 law 分别满足 Vπᵏ≥V₀ᵏ。证明按 DAG 逆拓扑归纳：后继不降与非负 p 给出

\[
 B^k_{s,\pi(s)}(V_\pi^k)
 \ge B^k_{s,\pi(s)}(V_0^k)
 \ge V_0^k(s).
\]

将终止支付并入 r，只在非终止传播上定义 Pπᵏ，也有

\[
 V_\pi^k-V_0^k=(I-P_\pi^k)^{-1}a_\pi^k,
 \qquad a_\pi^k(s)=A_k(s,\pi(s)).
\]

DAG使逆为有限的非负矩阵幂之和。结论覆盖声明的全部状态，而不只是两个law根的平均数。两个固定 law 的结论不自动推广到连续law、候选自己改变的law或Reset循环。

这是充分条件。反例：基线在根r和后继u都STOP，价值均为0；候选在r付ε∈(0,1)后进入u，在u终止取得1。两个状态最终都提高，但根相对基线值的局部优势为−ε。因此负局部优势不能直接证明最终价值降低。

## 3. 一次切换使安全动作析取的逆像成为区间

令 I=[l,u] 是连续有限 F32 数值 rank 段，只变动一个 Q147 字。完整父模型、其他参数、H48、mask、两个终端分数、law和浮点profile固定。全段满足有限中间值、RNE、FTZ/DAZ关闭及现有seq48首合法最大值条件。

此时每状态只有一个分数随rank单调变化，其他五分数固定。因此策略至多切换一次。记左右端动作 aₗ(s)、aᵤ(s)，它们相同则全段恒定；不同则从左动作到右动作仅切换一次，严格/非严格边界归属由实际first-legal规则决定。

每状态的安全rank集合为 I_s={t∈I:π_t(s)∈S_s}，恰有四种情况：

| 左端安全 | 右端安全 | 完整 I_s |
|---|---|---|
| 是 | 是 | I |
| 否 | 否 | 空集 |
| 是 | 否 | 包含l的前缀 |
| 否 | 是 | 包含u的后缀 |

证明：不同端动作是全段唯一可能出现的两个动作；同端动作则全段只有一个。把至多一次策略切换与安全集合的固定成员关系合成，即得表中结果。

于是

\[
 I_{\rm safe}=\bigcap_s I_s
\]

是连续rank段或空集，且是当前族中满足共同安全动作条件的完整集合。这里的“完整”只相对于本充分条件；不能称为所有真实不降模型的完整集合。B49可能在两个终端动作中间出现第三个继续动作，不能直接复用本表。

## 4. 两个聚合二分

不必对每状态单独找切换点。先用两个完整端点策略观察分成上表四类。有两端均不安全的状态时，I_safe为空，保存该状态、端动作和精确优势；它只是本安全内域为空的依据。

否则，令 D₊为左不安全、右安全的状态，D₋为左安全、右不安全的状态。定义

\[
 R(t)=\bigwedge_{s\in D_+}[\pi_t(s)\in S_s],\qquad
 L(t)=\bigwedge_{s\in D_-}[\pi_t(s)\in S_s].
\]

R非降且R(u)=true；L非升且L(l)=true。空集合的合取为true。令α为R的第一个true rank，β为L的最后一个true rank。D₊为空取α=l，D₋为空取β=u。则

\[
 I_{\rm safe}= [\alpha,\beta]\quad(\alpha\le\beta),
 \qquad I_{\rm safe}=\varnothing\quad(\alpha>\beta).
\]

α用整数first-true二分，β用整数last-true二分。每步的完整策略查询可以共享同rank的缓存；失败或UNKNOWN不重新发出同科学请求。二分不能对浮点实数直接bisect，也不能省略signed-zero的存储规则。

若M=u−l+1，每个二分最多ceil(log₂M)次完整策略查询，总上界为

\[
 2+2\lceil\log_2M\rceil.
\]

M=1只需一个端点；空D₊/D₋跳过对应二分。这个上界与状态数无关的是查询次数，并非工作量。一查询覆盖全部声明world/状态，实际HIA调用数还须乘以所有world的chunk数之和，每chunk最多2048行。现有native核仍计算三个Q头，须计144mul和147add/状态，以及完整checkpoint序列化/回读、内存和fenv检查等实际成本。

本方法不对每个查询重做候选价值DP。它需要一次已绑定基线的优势导出，再做有界策略查询和成员判断。没有梯度不等于没有搜索或验证成本。

## 5. 最小修改与最大收益必须采用各自目标

若目标是在I_safe中保持这些价值不降并最小化相对完整参考参数的L2，其他4323字固定，距离是常数加当前字平方差。非空安全段内最近的一个或两个F32 rank就是该目标最优点，按冻结的coordinate/rank/word规则择同。整数RN32种子加相邻精确距离核对避免F64双舍入。

若目标是最大化NDU或研究价值函数，最近字不能自动替代目标。可把I_safe作为保留保证明确的内域，再使用区间价值上下界搜索，或寻找可达严格优势。安全内域为空时，原参数域仍可能有负局部优势而最终提高的模型，应保留全域价值方法。

被S_s排除的点应标记 `outside_sufficient_safe_inner_domain`，不能标成 `globally_value_infeasible`。只有已证明的价值上界低于真实floor等必要条件才可按原完整目标剪枝。

选定最近点若未通过额外参数、真实Actor、器官或资源门，也不能否定全段。未冻结新搜索合同就继续挑第二、第三点，之后仍称“单候选”，会丢失真实选择成本。

原147族共同父为563a；在e6上再改另一个坐标会同时改变两个字，不能继承原support≤1的球、盒及结构证明。完整参考距离包括body、B和其他Q的固定差，不只当前147头。

## 6. 用可达优势给出严格根收益

固定law下，若所有局部优势非负，状态s的优势≥ε>0，候选策略从根到s有一条长度d的正概率路径，边概率为p₁,…,p_d，则

\[
 V_\pi(root)-V_0(root)\ge\epsilon\prod_{j=1}^d p_j.
\]

这是非负矩阵幂展开中特定路径项的贡献。无折扣原合同中不额外加入γ；引入折扣时应同步改变基线、优势和传播定义。

若安全段上该路径节点的动作均恒定、完整law固定，而目标动作在全段有统一正优势下界，则同一下界适用于全段。单Q一次切换定理可把端动作相同升级为全段恒定；不能仅凭两点实验如此判断。两law分别保存其路径和下界，某个law的必要边概率为0时，该law的严格收益条件尚未完成。不能拼接不同law的边形成虚假共同路径。

这让修复解释指向实际决策及其到根的传播，而非只列参数修改量。最后仍应核真实原Actor及NDU；研究下界不等于未来市场收益。

## 7. 下一步有限实际资格

采用old33_08_train_07原319状态、两raw-law、R3/native/Adam三策略和六份saved exact VALUES。三策略来自既有完整checkpoint，不能作为同一单坐标段的端点。

该有限catalog能独立验证公共DAG核：R3的逐状态Bellman equality、所有合法动作相对R3的精确优势、三策略的局部负优势及正支持可达标记、一般允许动作集合的min/max、收缩到已保存策略后祖先增量是否等于完整原VALUES。所有新backup、分数运算、访问和保存均计入成本；不重跑原evaluate、Actor或训练。

真正的两个聚合二分另需实际F32族、全模型/H、数值域、通用native runner与完整查询轨迹。不能用catalog编号冒充rank，不能用假Family56给Q封套做资格。本稿没有发出上述任何运行。

## 8. 当前NDU与参数事务

本方法只保护明确声明的价值轴。NDU还需要真实objective/generation、完整required organs、轴方向、policy/normalization、风险/资源硬门，然后处理Pareto、可选FixedQ32标量化和advisory/abstain。不能用有理均值替换实际Q32排序。

candidate-owned law、状态表示、First-Passage/Reset改变时，应重新绑定算子或给出覆盖全段的外包围。循环Reset只有在非负核、基线误差和共同收缩等条件已完成时才能继承比较逻辑；Q一次切换仍须独立成立。

事务应同时保存完整基线、优势来源、权重族和唯一请求，以及规划、查询、点验收、参数编辑和失败恢复的实际成本。当前已执行的五补丁事务资格不等于这个新规划方法已接入生产MCP。

## 来源

- [RESET_NDU_POLICY_IMPROVEMENT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/569c4e15d04fc43071b55f38086f851d37d2b775/qualification/wsp_current_checkpoint_study_20261218_6016/RESET_NDU_POLICY_IMPROVEMENT_ZH.md)，8284B，SHA256 `2de582c9c157ad7a9def59f2222d57d02e926caeef25918cbe82082d5537c70d`，本轮完整读取。
- [Hepta_Weight_Interval_Value_Bounds_20261221_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/569c4e15d04fc43071b55f38086f851d37d2b775/qualification/wsp_research_continuation_20261221_v47_6016/Hepta_Weight_Interval_Value_Bounds_20261221_ZH.md)，14528B，SHA256 `4a605f18ad6fc079b51afe294b63a2c419095be897cb58e3b793b7322105e410`，已独立复核并发表到研究分支。

新增贡献是安全rank集合的连续段性质、两个聚合二分、完整查询上界及与最小完整参数距离的连接。它们是当前模型结构下的算法推导，尚无新增实验结果。
