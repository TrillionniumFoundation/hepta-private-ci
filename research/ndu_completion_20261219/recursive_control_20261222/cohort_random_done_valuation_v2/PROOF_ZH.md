# 随机公开 Done 费用的 Riccati V2 估值接合
## 状态与范围

这是一份独立的 source-only 后继。它评估**一个已冻结来源上的固定公共策略**，新增逐分支费用回执，并复用原 counted Q48 算术。原 a6e 五源、47／38／正在准备的 52 原件均不被本包覆盖；本包只给明确的 proposal 原字与可逆增量。未编译、未运行测试、未调用 H／HIA／模型，也没有自然 law 或 owner 采用结论。

最小生产边界是：单一 immutable augmented source；提交后的等待期间只观察 StillPending 或 Done；等待期间没有新增 running fee；费用只在 Done 时公开；Done 后按完整公共 key 执行一个预先冻结的确定程序，期间 held P 不变、无新公开信号、无新费用，终点进行独立 terminal assessment。其他费用／披露过程必须提供更丰富的状态与转移，当前版本明确拒绝。

post action/definition 在本版是一个冻结的完整程序声明；没有读取真实 post 动作菜单，也没有认证实际程序能够执行。有限声明 profile 将每个 key 的唯一程序作为给定服务，生产合法性／后续 legal mask 须另行准入。

本案不引入自由 Bellman maximization。一个在有限公共 key 上定义的表也不自动属于某个共享神经 actor 参数类；后续必须独立核实同一 actor 能否同时实现全部表项。

## 1. 原始来源、实际过滤与费用语义

设冻结经验来源有 N 个等质量原始样本 i，保留每行原 sample、evidence、private join state、outcome，以及新增正整数完成时长 D_i、公开 mark、公开 next-state、公开 Done fee c_i。N 仍在 1..16384；每个 evidence 只来自这一个来源。不同 age 的视图只是同一集合的条件化，不是独立重采样或新增数据。

来源中的 outcome 和 private-next-state 是 join 字段，**不是 terminal gross assessment，不是公共控制节点**。新 assessment 表必须按原行顺序，以完整 sample/evidence 双重身份一一连接；另绑定原 terminal_assessor、units、整个 source digest 和冻结策略。缺失、重排、重复、来源不符不能用默认值填充。

令初始真实公开信息为 H_0，初始公开累计费用为 C_0。在本声明的过滤下，age k 的存活事件是 D>k，新的公开消息为：

- D>k+1：StillPending；
- D=k+1：Done(mark, public-next-state, paid-fee)，并带实际完成时钟、原信息／pending／eligibility／preference 绑定。

于是完整 Done key 包括原公开历史绑定、起始时钟、deadline、age、完成时钟、held P、公开 mark/next-state、实际 paid fee、C_0 和 C_b=C_0+c_b。相同 key 的所有原行必须共享同一 post action、post 时长及披露／费用约束。sample/evidence、私有 next-state、隐藏 outcome、尚未公开的质量均不得参与选择该程序。

这要求的是**实际过滤**，不是只假设潜在阈值相互独立。原 linear-work 勘误中，已完成输出可能揭露未完成阈值的反例仍适用。若等待期间还有文本片段、进度、外部价格、质量提示或费用观测，此处的 Still-only 历史就不充分，必须拒绝本 profile 或把这些真实消息加入新的状态／转移。

费用采用原终端累计费用语义。只在原
\[
\operatorname{terminal}(G,C)=G-C
\]
处扣费一次；这里 G 是独立 terminal assessor 对完整 post program 的 gross 结果。每行必须验证 \(Y_{i,a}=G_{i,a}-(C_0+c_b)\in[-4,0]\)。不能从旧 outcome 自动推 G，不能在父 flow 后再减 c_b，也不能把 Still 的 C_0 当作已发生 running fee 的“忽略”机制。本版本用显式 OnlyPublicCompletionFee 声明排除这种过程。

## 2. 精确等待与 Done 递推

Riccati flow 为
\[
F_E(x)=\frac{4Ex}{4-(E-1)x},\qquad x\in[-4,0],\ E\ge1.
\]
它保区间，满足 \(F_E\circ F_A=F_{EA}\)，对 x 单调递增、对 E 单调递减。后一个单调性是本稿全部负值端点方向的依据。

设 \(I_k=\{i:D_i>k\}\)、\(N_k=|I_k|>0\)。令 \(B_{k,b}\) 是 D=k+1 且完整公共 Done key=b 的原行集合，\(n_{k,b}=|B_{k,b}|\)。原集合必须满足逐元素不交且穷尽：
\[
I_k=I_{k+1}\ \dot\cup\ \coprod_b B_{k,b},\qquad
N_k=N_{k+1}+\sum_b n_{k,b}.
\]
没有幸存者时不构造一个零值 Still 子节点；没有 Done 时保留唯一 Still 边。空后缀没有 0/0。

固定公共计划为每个 b 指定 action \(a_b\) 与确定 post 时长 \(\ell_b\)。若该 post 段没有中间披露／控制／费用且 held P 相同，定义
\[
W_b=
F_{E(\ell_b)}
 \left(\frac1{n_{k,b}}\sum_{i\in B_{k,b}}
 [G_{i,a_b}-(C_0+c_b)]\right).
\]
\(\ell_b=0\) 时 \(E=1\)，仍是完整公共分组下的条件均值；不能把隐藏 gross 先变成不同可选节点。

age k 的估值是
\[
\boxed{
V_k=F_{E_k}\left(
 \frac{N_{k+1}V_{k+1}+\sum_b n_{k,b}W_b}{N_k}
\right).}
\]
这里 \(E_k\) 只属于当前这一等待 tick。Done 的 W_b 已包含其真实声明的未来 post 段，但未包含本 tick；Still 的 V_{k+1} 从下一个公共时刻起算。当前 tick 的 F 只在全体条件均值之后调用一次。

**证明。** 在声明的经验 law 及完整公开消息下，下一消息 Still 和各 Done 的条件概率分别为 \(N_{k+1}/N_k,n_{k,b}/N_k\)。提交的等待动作在 tick 内无新可用消息，因此原 mean-before-flow 规则直接给方框式。Done 后所选程序对同一完整 key 共用；其确定无披露 post 段用半群关系运输 terminal 条件均值。自最后一个非空 age 向前归纳，即得固定公共计划在整个声明树上的值。证明未按隐藏行选择 action，也没有把一个来源按 age 重新拟合。

时钟对应必须分开：父等待边抵达的是 \(t_0+k+1\)，其中 Done 边 C 为 C_b，Still 边 C 为 C_0；Done continuation 的 terminal clock 是 \(t_0+k+1+\ell_b\)。前者不能改写成 post 终点，以免把当前等待时长重复或跳过。

## 3. 为什么旧共同 fee API 不能承担这条边集

原 CountedRiccatiServiceV1 只有一个 terminal_fee_q32，且所有 child 的 C 必须等于 context.C+fee；原 graph validator 也要求该共同投影。这是旧 V1 的真实语义，不能因本案随机 fee 而放松。

V2 需要每条边保存：(来源／age／成员引用、公共 Done program 或 Still、count、完成 clock、branch C、continuation interval)。这些数据由同一 source-owned partition 派生，不接收 caller 的 detached count。

本候选不调用旧服务入口并伪填 fee=0。它仅在 riccati_common_clock 的私有子模块新增一个**纯数值**入口 transport_counted_sums_v2，输入已验证的 weighted sums、mass、held P 和 duration，复用原 exp_bounds、flow_endpoint、ceil。返回 CohortTransportArithmeticV2，不含任何 invented common child cost、物理完成或来源 authority。

旧 V1 的异质 C 拒绝保持。新树的语义 gate 与原标量算术分层，不能因数值函数计算成功就认为一个真实服务完成、actor 获授权或公共观测被认证。

## 4. 原 counted Q48 位置与区间证明

固定 \(Q=2^{32}\)、\(S=2^{48}\)，原 exp 分母 \(2^{38}\)、40 项。每个纯数值调用输入：

- 正整数 mass \(M\le16384\)；
- 原 weighted lower/upper sums \(L_\Sigma\le U_\Sigma\)，均处于 \([-4QM,0]\)；
- held preference 两轴在 \([-Q,Q]\)；
- duration d 在 0..9；语义层另核 clock+d<=deadline<=11。

原 counted 路径先包围 mean：
\[
z_L=\left\lceil -L_\Sigma/M\right\rceil,\quad
z_U=\left\lfloor -U_\Sigma/M\right\rfloor,\quad
[\bar L,\bar U]=[-z_L,-z_U].
\]
所有量此处按 Q32 raw tick 表示。保留
\[
\epsilon_{\rm mean}
=M(\bar U-\bar L)-(U_\Sigma-L_\Sigma),\qquad
0\le\epsilon_{\rm mean}<2M.
\]
mass=1 的后续 endpoint 调用只是这段已包围 mean 的数值映像，不能篡改 source count 或 law。

随后
\[
u=(4Q-P_0-P_1)d,\quad 0\le u\le54Q,
\]
原 exp_bounds 得到 \(e_{\rm lo}\le S\exp(u/2^{38})\le e_{\rm hi}\)。令
\[
N(e,z)=4ezQ,\quad D(e,z)=4SQ+(e-S)z.
\]
输出按原接口：
\[
L=-\lceil N(e_{\rm hi},z_L)/D(e_{\rm hi},z_L)\rceil,\quad
U=-\lfloor N(e_{\rm lo},z_U)/D(e_{\rm lo},z_U)\rfloor.
\]
真实 mean 被包围，F 对 mean 递增、对 E 递减，负向的 ceil/floor 又向外，故该输出包围精确 flow。归纳所有 Done 与等待节点，可包围整个声明固定计划的精确值。u=0 保留原精确分支。

本候选没有重新实现 exp40 或 endpoint，没有修改其溢出／尾项／width／值域检查。它也不继承“整个树误差只有两个 tick”的结论：每个 group mean 与每个等待 mean 的新增宽度都保留，后续层继续传播。此 source-only 接合不是此前 HIA 单标量返回的重新资格，也没有实际 native 调用。

## 5. 原声明 profile 的三组必要反例

以下分数来自已经冻结的 cohort 数学原件及手工等式；本轮未重跑参考入口。这里的每 tick \(E=2\) 是明确的数学 profile，**不是** canonical P=(0,0) 的一 tick；后者实际 exponent 是 1/16。

### 5.1 完成时长和质量联合 law

两个等质量 atom：D=1,G=-1 与 D=3,G=-3，所有新 fee=0；Done 后 post=0。后两个等待 tick 给
\[
F_4(-3)=-48/13,\quad
m_0=\tfrac12[-1-48/13]=-61/26,\quad
V_0=F_2(-61/26)=-488/165.
\]
替代成平均时长得到 -16/5；开始就公开 D 得到 -68/25；把 D/G 拆成独立 law 得到 -104/33。这三者都不是原有限公开-history 递推。

### 5.2 同净均值但不同 cost joint

所有 D=1，Done 后明确一 tick post，动作固定。A 的两行是 (gross=-1,cost=0) 与 (-2,1)；B 是 (-1,1) 与 (-2,0)，公开 mark 保留 gross-one/gross-two 的原声明。两者 terminal net 均值都为 -2，但
\[
W_A=\tfrac12[F_2(-1)+F_2(-3)]=-88/35,\quad
V_A=F_2(W_A)=-176/57,
\]
\[
W_B=F_2(-2)=-8/3,\quad V_B=F_2(W_B)=-16/5.
\]
差来自已声明的公共 Done 分组与其后服务。若 post=0，两例此处的根均值都先归为 -2，不能把它们笼统说成“随机 fee 必然造成差”。

### 5.3 事后扣 fee 不等价

F 不具平移不变性。在同 E=2 下，
\[
F_2(-1-1)=-8/3,\qquad F_2(-1)-1=-13/5.
\]
因此不能先用忽略费用的值经过当前 flow，再在父节点任意减 fee。反过来，若 continuation 已从 terminal gross 扣完整 C_b，再在父 service 扣一次，又是重复费用。

## 6. 公共跨来源 shared actor 的边界

本版只接受单一 source digest，拒绝用同标签把不同 source 合并。context.state_id 仍是原 private join ID；它不因为出现在 Rust struct 里就变成 actor 可见信号。Done key 没有它，在这个单 source、完整初始 public binding 固定的范围内足够。

未来跨 source 共享 actor 至少必须单独证明：

1. 一个真正公开、冻结的 information/target/model-version scope，含 held P、clock、C、pending、合法动作条件；信息身份需来自实际观测或可信解码，不是 source 名称。
2. 若 state_id 是公开状态，就明确其 disclosure 和公开表示绑定；若只是私有 join，就只能用于来源连接，不能切控制节点或选择不同 action。
3. 完整相同公共 key 上必须共用 action/随机核；不同 source/evidence、隐藏质量或私有 latent 不得成为策略表索引。
4. 经验 law 的跨来源合并要有完整样本/evidence 去重、权重/计数与 assessment 单位接合。当前“每来源各自守恒”不等于合并后的条件 law 正确。
5. 若最终 policy 必须来自同一个共享 θ，需要实际参数实现与全 key 选择验证。自由公共表的优化最多是更大策略类的 relaxation，不能当共享 θ 最优值。

本候选既不建跨来源状态商，也不建立泛化／population sufficiency。策略 digest 是审计绑定，不是策略合法性的证书或执行授权。

## 7. 可执行接口与失败保留

在同一个 EpisodeCohortV2 上按顺序：

1. prepare 原 augmented source；
2. next_partition 直到同源末尾完全完成；
3. prepare_fixed_policy_valuation：全量接合 programs 和 assessment；
4. evaluate_fixed_policy_valuation：先原 terminal assessment，再所有 Done post，再逆 age 等待；
5. 仅读 receipt/value 和完整 progress。没有 owner commit、账本支付或 HIA dispatch。

数值次数在成功时应恰为：N 次原 terminal_assessment；G+K 次纯 counted transport，其中 G 为完整公共 Done 分组数、K 为非空等待 age 数。post=0 的 mean 包围仍是一次数值调用；没有把未执行工作记零。partial error 只报告已经进入的真实调用前缀。

原 private EpisodeCounter 独占借用沿 EpisodeWorkMeter::new 原 offset 接合，所有 copy／scan／numeric 预费在调用前进入同一账户；不创建 LocalWorkMeter，不重置累计 report，不使用 prediction profile getter 选择便宜账。新 8192 是每次 numeric 的明确结构收费，不是物理指令上界、服务 fee 或一 tick wall-time。

原 262144 retained-source-reference cap 不提高：本后继额外保存 row→program 映射 N 个引用、assessment 行 N 个引用、terminal attempt N 个引用，分别在实际创建前检查并计入原 retained 总量。费用／参数 header 先留原声明；正常失败和 caught unwind 后，原 source、partition、收到的 assessment、已经返回的 terminal/numeric 结果仍可读取。未完成 prefix 不会生成新完成回执。

## 8. 本轮验收范围与后续门

包内新增 27 个 authored test 函数，涵盖真实 V1 数值对照、随机费用边、C 前缀、cost joint 的 post 条件、duration 相关链、隐藏字段不得分组、mass65 外包均值、同账户预费、边界与各类拒绝。测试没有运行。

源码接合只有机械 text/identity/patch 审查。下一门必须在准确正常 parent（包括 52 的最终真实源，如已产生）上机械 rebase，并执行仓库正常测试／fix／fmt；不能因本包引用 accepted a6e 或旧 Q48 标量原件而继承新的编译或数值通过。

完整 owner V2、真实随机费用发生／公共信号采集、真实 terminal assessor、跨 source 共享 actor、多 post-stage 公共事件、任意 running cost，以及 HIA/native 对该整树的采用，仍是后续独立边界。

## 原件索引

- cohort 生产契约：fe90dc50398db79475a0c62cd0238d59ab33324d，7721 B／204476b05397fcc7c7760a96b1b9a96e884d401dbbd9b2c5306c3a32728eb99e。
- 同源数学原件：8ad3a27a3ad61cc05d9273ba74bd1a3dbffa8fdd，148332 B／9420057df369469e9597c619d6bc15de6484facf7229fe447226f56fad200551；本包 prior_math 保留原证明及相应输入逐字。
- 原 counted 代码：固定 f607，blob00017979295de97238e0109819bb0970756dd35d，10413 B／d9537141ecffabbb867b8e334290ca4c919f9f978b1a878f31c1a4b0a3d515e5。
- 真实过滤勘误：3431db4793e32e102d251111f2806b7f6b35dce5，6014 B／27625fe71472370c839569ca5dea4a42d151fe3c63c0620e42d6646b4212a554。

以上是明确来源及条件化数学结论。本稿没有通过新实验验证实际公开过滤、自然 terminal assessor、物理费用或独立输出风险。
