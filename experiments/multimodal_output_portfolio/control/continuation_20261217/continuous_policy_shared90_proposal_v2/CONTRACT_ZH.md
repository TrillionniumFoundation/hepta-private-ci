# 固定目录全共享头训练提案 v2

## v2修改范围与v1实际前缀

v1唯一运行 bfe420 → session55670 → b76732 以exit1结束，primary为UNKNOWN_RESOURCE_LIMIT Limited:time，最终为UNKNOWN_PUBLICATION_PREFIX。两次SLSQP entered但只有一次returned，117callbacks、138cohort、8832个local值；8条原gradient检查通过，导出head为0。v1已有3件原字节保留，不能作为完成提案。本v2是ROOT明确授权的数值kernel改进新身份，不重复未知作业、不增预算、不减原菜单。

新增固定6对scalar/batch对照，所有费用计入原预算。完整数学、索引及误差口径见KERNEL_PROOF_ZH.md，完整逐字差异见SOURCE_EXACT_DELTA.patch。实际是否加速到完整结束必须由ROOT唯一执行决定。

## 本包可做出的结论

本件准备原 115 参数 box4 共享 policy 在固定 72 个节点上的完整训练提案。它输出数值优化记录、准确的实数参数 lift、最终 F32 policy 字节，以及从这些最终参数重新计算的 72 节点 binary64 预测。它不把数值分数作为已证新下界；ROOT 仍是唯一启动方，实际 Torch 与严格概率法则验收需另行完成。

原 8 个 context、584 个叶、56 个 public continuation groups、32 个质量阈值 κ、原三 profile、context 权重 1/8、原固定 generator checkpoint 全部绑定。三个 profile 分别报告；主目标仍是 implicit_cubic_q8over9，mean 是同结构同预算的强对照。

## 初值身份与当前下界

两次训练共用同一 90 元 binary64 初值，源码与输出逐字核对其 720 字节表示。80 个 state 权重为零；root/child 的十个 preactivation 来自原 constructor 已保存的 binary64 trace，不重新选择有利初值。

| 身份 | 原 implicit NDU 数值定位 | 本包用途 |
|---|---:|---|
| 原 index3_exact_real，两 stage 共 8 个概率自由度 | 0.6196145336001708 | 两次训练的共同初值来源；binary64 trace 与原实数 q 有数值近似区别 |
| 后续 exact-prefix v3 的 implicit 候选 | 0.6269311477944751 | 当前已证下界；不是本次初值，不被数值提案覆盖 |
| 原 Hamilton16 incumbent | 0.5935079128068688 | 另一个参考概率实现，不作为连续共享类成员证明 |

原 index3 CANDIDATES 为 209280 B，SHA256 44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0。当前文件是原字节副本 producer_candidates.original.json。constructor CANDIDATE 为 7553 B，SHA256 4ca899ca19e1b60262e8ae6a46c2cb5cbcc6654412566fb0e08a57622bf9025c。admission 核 index、两 stage q、tau、checkpoint 与 producer SHA 的完整对应；从原目录直接重算 index3 的 32 margin 和 24 normalized margin 并与原记录精确相等。两个文件均不能混同为当前 v3 优化候选。

当前上界与下界的来源是已正常结束的 root-variance RESULT / ROOT_NORMAL。只绑定并读取这两个已验原件作为现有结论来源；本程序没有重跑其祖先证明，也不声称重新收取全部历史文件。当前 implicit 上界约 0.6437827347073094，gap 上限约 0.016851586912834303，保持原结论。

## 完整参数类与约束

每个动作用 16 个 state 权重 w 与 root offset a、child offset b，共至多 90 个有效系数。80 个 w 分量各在 [-4,4]；每个动作的准确域是

|a|≤24，|2b−a|≤24，|a−b|≤4。

SHARED90_ZH.md 已证明它与原 115 个 box4 参数在当前全 mask=1 目录上双向等价。不是把 64 个 child 独立优化，也不把 root 与 child 的 state 权重分开。未计算 feature rank，不宣称 intrinsic dimension 等于90。

SLSQP 保留 24 个非恒定 normalized quality guard：
E[(quality−κ)/span] − δ/span − γ ≥0，
其中 δ 是原 binary64 1e−10 的准确有理值，γ=原 tau/16。另有30条六边形线性行；原8个 text 行由完整 support 检查为恒等零。输出仍分别列出全部原32 margin。训练域不附加旧8自由度 P15 限制；原结构 1.5*tanh 自身保持 latent ratio < exp(3) <21。

## 固定训练、导数检查与导出菜单

顺序固定为 mean 后 implicit。两者均为同一全90系数类、同一初值、同一 SLSQP maxiter=80、ftol=1e−12、同一约束、同一 13 个 endpoint 菜单，没有随机 seed、restart 或专给主目标的附加搜索。CPU25秒、wall40秒由两次优化和全部导出共同使用，不是每次各25秒。

两组固定90维方向、两个步长 1e−4 / 2e−5、两个目标，共8条中心差分记录。每条同时检查目标导数与全部54条约束 Jacobian。解析梯度保留 root probability、child probability、public group weight 与 group 内 conditional utility 的全部链式项。

若 SLSQP 返回向量在 exact binary64 解码后有原参数域的微小越界，只沿零向该向量的径向缩放修复原 box/hexagon；必要时再乘 (2^40−1)/2^40。这个步骤只保证参数域，不保证质量，不声称最优。原 endpoint 和修复因子完整保存。

每个训练目标固定导出 λ=2^(−k)，k=0..12 的13个参数 endpoint；再加共同 seed，共27个 head。参数线段因域凸性留在原类，但经过 tanh/softmax 的 quality 不再是二次多项式。本包只评价 endpoint，不套用旧 q-ray 二次证明，不声称整个更新路径可行。

## 精确 lift 与 F32 后评价

对每个动作，取 S 属于以下交集的中点：
[-20,20] ∩ [a−4,a+4] ∩ [2b−a−4,2b−a+4]。

令 u=a−S、v=2b−a−S，四个 mask 权重与 bias 都为 S/5，16 个 state 权重不变。逐动作精确验证所有原参数在 box4 且重新投影得到准确 a,b。

115 个有理参数以整数算法直接 RNE 到 F32，处理 ties-to-even、subnormal、normal carry；不先转 binary64 再二次舍入。27个 head 共3105次 RNE，每一个最终 F32 词重新解码为精确有理数，再核 box4 与其90系数投影。HEADS.f32le 固定12420字节；每460字节按 policy_w 的5×22行优先顺序，然后 policy_b[5]。只生成 policy 部分，未创造或改写完整 checkpoint 的其余827008参数。

所有三个 profile 的输出数值分数与32+24质量记录，都重新从最终115个 F32参数和原22-feature rows产生，不能直接沿用优化器未舍入的分数。这里使用 NumPy binary64 linear/tanh/exp，明确属于数值预测；它不是原 Torch F32 运算字节。完整27组、每组72个节点的 p/q 都保留，包括数值不满足 guard 的端点。数值选择仅是建议索引。mean若强于主目标会明确报告，不删除其结果。

## 后继严格验收的三个不同对象

1. 原实数 tanh/softmax 法则：最终 F32 参数作为准确实数系数，原 F32 feature 也作为准确实数。必须对非线性函数误差作可靠包围，验证32κ与24 guard，并给原递归NDU的有理区间，才可把此候选作为连续共享类的新 lower。
2. 原模型实际 Torch 法则：在绑定完整 generator checkpoint 与所有非policy字节后，真正把最终 F32 head 载入原模型，重新运行全部72节点并完整接收实际输出词。不得用实数参数等价证明 F32 运算顺序或逐字节相同。
3. 执行概率变换：对实际 Torch 词的 normalized continuous、fine64、Hamilton16，各自构造完整叶法则、逐项验证与报告。不能自动把 Hamilton16 或任意舍入 law 纳入已证连续类上界；真实 shared-real lower 与执行性能属于不同验收。

本包未替代任何尚未知状态的旧 Torch job，也没有发起其恢复。旧已证 lower/upper 在以上相关验收之前保持不变。对整个参数更新路径的质量证明如有要求还须另作 interval/导数界；endpoint通过不能替代它。

## 边界、资源与失败

SLSQP 是局部数值方法，未证明全局最优或全局收敛。扩大共享头能力是否实质提高下界由实际结果决定，不预报必然收益。也未训练 encoder、generator、连续时间模型或验证未见输入/缺模态泛化。

过程要求唯一 ROOT launch、正常终态 exit0、完整10个输出、原件前后字节一致以及 manifest 全字回读。任一资源限额、例外、未完成菜单或输出缺失均记为未知/拒绝，不缩小菜单宣称成功。程序不产生新下界证书，不能仅据 proposal 完成就宣布任何全局或部署 blocker 已闭合。
