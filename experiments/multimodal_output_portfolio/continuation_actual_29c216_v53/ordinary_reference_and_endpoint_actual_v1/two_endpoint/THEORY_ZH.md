# 普通 B 的七模式：本批 word-real 目标只需两个端点

## 结论和精确适用范围

固定 Stage18 的两份输入、18 个 base 节点、完整 18×94 logit 词、原 hard payoff、原状态偏好、原 event law、原 raw-CE log 词及原费表。在下文定义的实数提升目标中，七模式按前缀长度 k 排列，满足

    J0 > J1 > J2 > J3 < J4 < J5 < J6.

因此整个已证明的 94 词偏置盒的最大值等于 max(J0,J6)。k=0 是全部 18 个首缺失字节选 ASCII97（a）；k=6 是全部选 ASCII105（i）。原 A 候选和零头分别实现这两个模式。

这是本批保存词与固定依赖下的条件定理。它没有选择两个端点中的赢家，没有计算任何新的 J；没有证明 IEEE 目标在七模式上单调，也没有替代普通 B 的完整 payload/target/hard-payoff 跨来源关系与实际资格。原冻结 B、其待运行身份和各历史失败均保持原字。

本次新增的实际工作仅为标准库读取与精确保存算术：1692 个 logit 词、180 个 hard 标量、36 个 joint mean/min 恒等式、18 个差号、6 组词映射、8 个 C0 盒和32个 child 角。`SAVED_RELATIONS.json` 保存全部有理数。没有运行模型、head、codec、native、CE、C0、solver 或候选目标。

## 1. 原件与四个相互独立的前提

| 原件 | bytes | SHA256 |
| --- | ---: | --- |
| CONTROL | 37188 | d25268f86f2efaae10ad34674962b841e4c9913432ebcfa117c1632c066276b4 |
| BEFORE | 22143 | 2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede |
| Stage18 六组结果 | 8029 | 7e3e2aabf009a2ef3aa62c99b2af8c678e24f1456a8d31cd34c43629dcc6af11 |
| 当前八行共同盒结果 | 8160 | e9efb88029a9ee50122f7b93d759e6df3595fcf090114cadbefdbbcfe116dd64 |

**P1，模式集合。** Stage18 已从全部原 logit 词、RN-even 和首 argmax 规则证明：其他92字符在整个 |βc|≤1/16 盒内不能胜出；六个同词组的舍入不确定带严格分离；全盒只有七个前缀模式，且七个都有盒内见证。本报告直接继承该已冻结集合结论，另核其六组到本次 payoff 节点的完整映射；没有重新执行 head 或 codec。

**P2，固定依赖。** β 只作用于真实生成后每个节点首缺失文本位置的94列。base/W、encoder、critic、policy、event law、状态、费用、target 和其他输出词必须固定。`hq_live.run` 先产生一次两行，再在同一 rows 上处理两个 head；`hq_live_codec.head` 核 fresh full94 原词后才作偏置。numeric 三模态保持同对象，其余文本坐标保持原字。metadata handle 不作为目标的数值输入。

**P3，普通 B payoff 与保存的两 outcome 相同。** 对每个真实节点，当首位置选 i 或 a 时，完整 payload、target、hard reward 必须与 BEFORE 的对应 outcome 一致。这里只核 CONTROL 与 BEFORE 的 packet、key、首位置和 i/a logit 逐词映射，不能由它推出 P3 的完整语义资格。该桥接仍须实际 B 的零头72payload/五词重现、新头完整输出/target seal、原 reward 以及独立 saved reader，或同等完整且明确的逐字段来源证明。P3 没有在此提前置真。

**P4，指定实数提升。** 输入的保存 binary64 词解释成精确有理数；hard reward 与 fee 保持原 Fraction；BEFORE 的 `a_definition=exact_one_plus_rho`、`payoff_semantics=original_hard_fractions` 保留。C0 内部算术和 tanh、三次逆根按实数定义，CE 用实数 exp/log。没有把机器中间 RN 结果与理想实数混用。此目标区别于原机器程序，在第7节列明差异。

P1 与当前保存数据的 P4 数值前提已有有限证据。P2 是已读源码结构要求，必须由真正 B 执行的来源与输入门落实；P3 尚待 B 独立资格。定理是 P1–P4 联合成立后的结论。

## 2. 六组严格分成两行，包含全部 Stop 和 paid 节点

记 γ=l97−l105。下表按 γ 递增；组内两项原字分别相同，不只是差相同。

| 组 g | 节点 | γ |
| ---: | --- | --- |
| 0 | row0 Stop，以及 paid modes1/2/3 各两支，共7 | −3651926278332065 / 36028797018963968 |
| 1 | row0 paid:0:− | −1696369125172947 / 18014398509481984 |
| 2 | row0 paid:0:+ | −3391874607625695 / 36028797018963968 |
| 3 | row1 Stop，以及 paid modes1/2/3 各两支，共7 | −1161427952474601 / 36028797018963968 |
| 4 | row1 paid:0:− | −1889374174027043 / 72057594037927936 |
| 5 | row1 paid:0:+ | −471920872155955 / 18014398509481984 |

全部18个 (row,key) 恰好覆盖一次。关键跨行间距为

    γ3−γ2 = 1115223327575547 / 18014398509481984.

Stage18 的单次 RN 统一绝对误差 E=2^-46；不同组闭带为 [γg−2E,γg+2E]。跨行带间仍有

    γ3−γ2−4E = 1115223327574523 / 18014398509481984 > 0.

因此这不是用近似十进制排出来的顺序，也没有忽略边界和平局。一个模式由前 k 组取 i、后 6−k 组取 a 定义。下文按离散模式 k 证明次序；不声称机器模式只依赖 δ=β105−β97，或在舍入带内不受共同平移影响。

## 3. 全18个 joint 硬收益差的符号

令 Δr,key=U(i)−U(a)，U 是原 exact_reward 的 joint Fraction。检查器对每个 outcome 还核

    U = ( (qT+qI+qA+qV)/4 + min(qT,qI,qA,qV) ) / 2.

全部36个恒等式成立；全部180个硬标量在 [0,1]；同节点两 outcome 的 I/A/V 三列完全相同。没有拿文本分数差代替 joint 差。

| row / keys | 数量 | 精确 joint(i)−joint(a) |
| --- | ---: | --- |
| row0 的全部9个节点 | 9 | −5/152 |
| row1 Stop、paid:0:±、paid:1:±、paid:2:± | 7 | 34942333/732441600 |
| row1 paid:3:− | 1 | 31100543/651059200 |
| row1 paid:3:+ | 1 | 839716289/17578598400 |

row1 三种差值不能合并写成同一个数，但符号都严格为正。因阈值分组恰好先 row0 后 row1，模式0→1→2→3只降低 row0 硬终端，模式3→4→5→6只提高 row1 硬终端。Stop 也在改变；本证明没有把旧 Stop 值固定下来。

## 4. 原 C0 在本批共同盒内严格坐标单调

固定某一实际 (row,mode)，原保存的正 raw 权重归一为 w−,w+，且和为1。原保存增量为 x−<x+，记 d=x+−x−。对两原子、非退化的同一个 event law，在精确实数下

    Cov(X,V)=w−w+ d (v+−v−),
    Var(X)=w−w+ d²,
    z=Cov(X,V)/Var(X)=(v+−v−)/d.

这是固定单位参考时钟下的两原子回归恒等式，不把保存机器 covariance 强置为1；duration_micros=1000000 仍是旧 h1 模型参考时钟，并非墙钟或 QVI 物理步长。

令 a=1+ρ>0，κ≥0，A≥0，定义

    F(y)=a y+κ y³,
    B(v−,v+)=w−v−+w+v+−A tanh((v+−v−)/d)²,
    C(v−,v+)=F⁻¹(B(v−,v+)).

F' = a+3κy²>0，且 F 的值域是整个实数轴，因此逆根唯一、严格递增。C 不需要也不被假定为现金平移不变。

在矩形 I²，I=[−7/20,1]、直径 D=27/20 上，设

    M=min(w−,w+)d²−2AD.

因为 |tanh z|≤|z| 且 sech²z≤1，

    ∂B/∂v− = w− + (2A/d)tanh(z)sech²(z) ≥ M/d²,
    ∂B/∂v+ = w+ − (2A/d)tanh(z)sech²(z) ≥ M/d².

本次8行都按原保存权重/增量/系数重建有理数，所得 M 与原共同盒报告逐项完全相等，全部严格为正。于是

    ∂C/∂v± ≥ M / [d²(a+3κC²)] > 0

在 I² 成立。对 v≤v' 且至少一坐标严格，沿两点间直线积分即得 C(v)<C(v')。矩形的凸性保证积分路径一直在域内；这不是用单点 native gradient 或两点割线冒充统一导数界。

每行的四个可能 child 值，是两 branch 各自 U(i) 或 U(a) 减该 mode 的同一 terminal fee。全部32个角在 I；任何七模式取出的 child 对及坐标比较路径因此也在 I²。没有重新分配费用位置，outside current fee 在 C 后扣除，dynamic_root 也在原位置扣除。

## 5. raw-CE 也严格坐标单调，不需要质量恰好为1

原 J 使用固定 η=4 的未归一 raw CE：

    Rℓ(v)=−(1/η) log Σj exp(ℓj−ηvj).

对每个有限的原支持 log 词，

    ∂Rℓ/∂vj = exp(ℓj−ηvj) / Σi exp(ℓi−ηvi) > 0.

所以在所有有限 v 上，Rℓ 严格坐标单调。此结论不要求 Σexp(ℓj)=1。固定质量产生的 −log(Σexpℓ)/η 不能从 J 偷删；本证明完整保留它，也没有把 J 改成 H 所用的 normalized CE。

两行的五 action log 词及一个两 context log 行共12词均已完整读为有限数。完整支持都为正，故每个真实 action、每个 context 对值都有严格正权重。只要一项值严格改变，就能把严格次序传到上一层。

## 6. 按原费用位置完成递推证明

固定 row r、模式 k，定义原 source 公式的实数提升：

    Zr,0(k) = Ur,stop(k) − fs.stop,
    Zr,m+1(k) = Crm(Ur,m,−(k)−fs.terminal[m],
                    Ur,m,+(k)−fs.terminal[m])
                −fs.current[m]−fs.dynamic_root,
    Vr(k) = R_policy_r(Zr(k)) − fs.critic,
    Jk = R_context(V0(k),V1(k)).

以上 stop 字段对应原 `static_total[15]`；BEFORE 保留其 exact Fraction。current、dynamic_root、critic 全在源码原位置。本式没有使用 C 的现金平移不变性，也没有添加四 H floor 或改变 Stop。

从模式 k 到 k+1，只改变组 k 的节点，a→i。

当 k=0,1,2，变化全部在 row0，且每个变化终端的 joint 严格降低。组0改变 Stop 及 modes1/2/3；组1、2分别改变 mode0 的一支。第4节说明对应 paid action 严格降低，Stop 直接严格降低；其他 action 不变。第5节说明 V0 严格降低，V1 不变，最终 J 严格降低。因此 J0>J1>J2>J3。

当 k=3,4,5，变化全部在 row1，且每个变化终端 joint 严格提高。同理 V1 严格提高、V0 不变，最终 J 严格提高。因此 J3<J4<J5<J6。

任意内点 k=1,2 比 J0 小；任意 k=4,5 比 J6 小；k=3 比两端都小。因此

    max(k=0…6) Jk = max(J0,J6),

且最大模式只能来自 {0,6}；两端可以相等。结合 P1，这就是整个固定94词盒的实数提升目标的最大值。没有遍历或优化原 encoder/W，也没有证明其他输入、不同偏置盒、可变 ψ、费用、law、动态控制或共享参数网络的全局最优。

若只具有弱坐标单调性，则严格符号应退为 ≥/≤，但两端点的最大值等式仍成立，内点可能并列。本批已核正余量与严格 hard 差支持上面的严格版本。

## 7. 何时不能直接用于原 IEEE 目标

原 `gc_objective` 会把 hard−fee 转成 float；adapter/native 有有限精度矩、tanh、三次求解残差门和其他 RN，原 CE 也有 exp/log 数值实现。统一实数导数正不自动使这些复合程序在全区间保持严格或弱单调；成功 residual 门和一条 native pullback 也不是全程序单调性定理。

所以本结论不将原冻结 e032 的两次实际机器值比较升级为“整个盒的 IEEE 全局最优”。取得这种升级至少需要以下一种独立资格：

1. 对原机器全部备份及边界证明适用范围内的坐标单调性，并闭合 P2/P3；或
2. 分别给七模式的真实机器返回与完整独立读回，按精确字值比较；或
3. 给足够严格的实数包围与整个机器数值误差界，证明所有内点的实数差距压过相应误差。

一般可给一个较弱但严格的量化桥：若七个模式均成功且 |Jmachine(k)−Jreal(k)|≤ε，则选择两个机器端点中的较大者，距离该机器盒内最大值至多2ε。证明为 max_all Jmachine≤max_end Jreal+ε，而 max_end Jmachine≥max_end Jreal−ε。这里只给条件推论；ε、数值误差资格和新机器返回全部仍为空，未从小残差猜出它们。

## 8. 最小可实现后继

原 e032 已有零头与 A 候选两端点，不需为本实数结论改源码、费表、policy 或目标。优先完成它现有的真实来源/环境/native/完整旧 baseline 门，再执行完整两端点并独立保存读回。其结果回答实际 paid J 是否严格改善。

若进一步需要理想目标的端点最优判定，可从已准入的两端点各自完整原 hard Fraction、固定原 log/系数/fee 生成两份有向实数区间。L0>U6 可证明模式0严格最优；L6>U0 可证明模式6严格最优；否则保持并列或未分离。这里不能用 A 随机 law 的值替代普通 B 硬输入的值。

真实 ordinary B 的完整 P3 关系尚未成立时，本文只对这批保存 hard 数构成的条件模型成立。只要 state/policy/event law/fee/target 随 β 改变、节点映射变化、盒被越出、阈值正负组交错或原算子不再坐标单调，端点定理便不能照搬。当前冻结来源没有因本文发生任何变更。
