# 固定 fit 完整程序费用与误差检查：独立审阅

日期：2026-12-22。审阅者：nonzero_peer_v3。仓库：TrillionniumFoundation/hepta-private-ci。

## 结论

对冻结的 f0 English384、原 64 fit 世界、已接受 stable200 参数与原 baseline/learned 两个程序，未发现阻止一次固定诊断的确定数学或源码逻辑 blocker。这里的结论是源码与论证可进入 Root 的执行前审查，**不是新检查已成功、质量优势已证、生产允许采用或全部科研 blocker 闭合**。

本审阅未编译或调用候选模块，未运行 teacher、fit、encoder、rollout、H 或旧资格。只读 immutable Git 原件、比对字节/pin/精确 patch，创建本审阅的 immutable blobs。普通 refs 与唯一执行权仍属 Root。

冻结交付 INDEX：3020b38e477e4493ccb9675a5a9ea9949f105923，9636 B，SHA256 c869db7e961c406b3706a07df036c0ed1acda54a1c39eaa46836137b3df3a212。
MANIFEST：3fbc4b6ec3165ffd021f3572fb39311087d95bb5，1874 B，SHA256 fd4dde2d1aab311aead911d88061f3ac38815ae9f23ba1cec79d749568e039c8。5 个 payload 共 91040 B，已全部独立取回及核 pin。

## 1. 原完整程序费用，保留 cheap baseline

原 terminal_utility 对 encoder/task-reader/decision/P 的收费分别为 1/32、1/1024、1/4096、1/4096。原 rollout 的 baseline 分支直接选择 Left→Right→Emit，其账为 (4,2,0,0)；learned 完整同路线为 (4,2,3,2)。同一世界、相同两输出时，错误指标与 E/H 费用相消，J_learned−J_baseline=−5/4096。此差不随 critic 精度改善而消失。

原 teacher 的 Emit 在深度 d 使用 (2+d,2,d+1,d)，Abstain 使用 (2+d,0,d+1,d)。preview 将二者统一写成 H=2 的错误已在 final 修正。收费动作目录没有“从根直接执行零 critic/零 P 的完整 cheap 程序”这一候选。付费 gate 后再转 baseline 也不能抹去已付账。

core 调用原 english_pair_reference.rollout；compare_complete_programs 从返回的 used/held/decision/paid/abstain 状态读账，显式核 baseline 原账与 learned 的 8×decision critic-reader、4×decision control。未以一个同样付 critic/P 的替代 baseline 消除结构性差距。

## 2. 精确目标、凸优化余量及误差分解

原 critic_fit 的 320×800 设计由当前两侧 384 Q24 words 和 32 原 controls 构成；合法列数为 (320,128,128,320)，共 896。core 仅对合法列重现原 (n/d)/64 的 F64 target，不重建 teacher、不换目标或再除一次 64。最终 W/B 取实际 F64 little-endian words，按精确 dyadic 值解释，并与原 Q24 export RNE 逐系数接合。

四列的目标均为 masked mean square + (1/1024)||W||²，bias 不罚。core 精确累加 residual、gradient 和 ridge；g_W=2 Xᵀr/n+W/512，g_b=2 mean(r)。与 stable 最后记录的四个有理目标要求完全相等。

外 K 为两个半径 1/8 的 L2 球、半径 1/2 的 control L1 球与 bias 区间 ±1/8。先核最终参数属于 K，再计算
Gbar = <g,theta> + (||g_L||_up+||g_R||_up)/8 + ||g_C||_infinity/2 + |g_b|/8。
凸性及 K 的支撑函数给 F(theta)−min_K F ≤ G ≤ Gbar。实际 stable 的内缩投影不妨碍对较大外 K 的这个界；这不是理想 PGD 收敛证明。sqrt_up 用整数 isqrt(floor(x·2^64))，随后按精确平方比较向上修正为 ceil(2^32 sqrt(x))/2^32，方向正确。

A8 的二次展开和受约束最优点的一阶条件支持预测优化项 ≤sqrt(n Gbar)，utility 单位乘 64。但这不估计最优函数对 teacher 的表示/正则偏差，也不建立未见状态误差。

本文件的 rho=理想 real affine（原 clip 后×64）对 teacher 的误差，delta=原 integer readout 对该理想函数的误差；alpha=max_legal z−z_selected。原 tie→Abstain 保留，故 alpha 不能默认 0。单状态 regret ≤2(rho+delta)+alpha 成立。实际 delta 已直接比较两个固定函数，不能额外重复加通用量化界。它也不是 F64 BLAS evaluation rounding；该字段为 None 正确。与非零包中 delta 表示总 teacher 误差的命名不同，使用时须同时引用各自定义。

alias_key=(完整 800 整数 words,action)，同键 teacher 最大差 d 给任意仅依赖该键的确定性函数 uniform 误差下界 |d|/2。legal actions 分开处理正确。输出零下界仅表示未找到这种证据，不能证明表示充分；也不能把 rho 全部归因于优化不足。

## 3. 动作层到完整程序的连接具有明确前件

final 新增 A1b：
E_mu[V*_charged(s0)]−V_mu^learned = E_mu[sum_visited r_s]，
V_mu^learned−V_mu^baseline = (E_mu[V*_charged(s0)]−V_mu^baseline)−E_mu[sum_visited r_s]。

对有限深度、同一 root law、同一条件核、沿 Refine 嵌套的信息单元和对这些单元可测的 actor，Refine 的条件期望与 terminal 的含累计账效用逐步抵消，等式成立。终值已含累计费用，不再逐步重扣。

core 检查每个 support 为一致非空单元、Refine 子单元包含于父单元、同一单元 selected action 相同，并把原 rollout 每个 critic 事件接回审计行；最后以原两个完整程序的 fit utility 精确核等式。不可把条件未通过当作可以继续的警告。

**尚待实际证据的前件：** 原 f0 teacher.visible 只按“当前”文本分组，Refine 会替换 prefix；仅从该源码不能推出所有固定数据上的信息单元嵌套。当前检查 fail-closed 是正确处理，尚未执行就不能称前件已成立。本审阅没有另算 actor、teacher 或新性能指标来预先填过门结果。一般非零 Phi 也不能直接复用此无权望远镜恒等式。

## 4. 两输出风险来自原标签和同世界配对

固定调用用原 rollout 完成 baseline 64 行、learned 64 行；保存特征、投影和 task scores 的复用仍保留原程序抽象费用。true P 和每个实际 critic 分数分别接回原 fit 状态与审计行。该调用不会改变模型或训练第三个候选。

两组完整输出先交给 commit_outputs；只有回执匹配后才调用 read_fit_outcomes。风险来自原 fit.outcomes.jsonl 的两个 terminal 标签逐侧计算，绝非 scalar Q 反推。每世界记录 d_L、d_R、DeltaC、DeltaJ，逐行核 DeltaJ=−d_L−d_R−DeltaC，再对同一个原 64 世界 uniform law 取平均。逐侧风险不增与 strict utility gain 分开，右侧受损不能由左侧获益或费用节约掩盖。

这些标签已参加原训练；迟读 callback 的顺序不使其成为新留出集。即使 finite_fit_gate_passes 为 true，也只是该 fit law 上的精确事实，非独立验证或泛化。源码 production_adoption=False、generalization=False 和外层 adoption=False 与此一致。没有 CAL/TEST/UJI 内容或新参数搜索。

## 5. 执行前仍须 Root 完成的边界

- source-only 交付没有本次优化 gap、alias、风险、收益、时间、内存或成功结果；未知项必须保持未知。
- 275 个执行输入的 4436744 B、五个运行源码、原 fit 供给与四个 stable 原件须按固定请求接入；本独审全取回四个 stable 原件和 268 项 map，并未重新读取全部 268 个数据 member。
- core 无时钟，原 rollout 的 tick 注入 no_clock；finite_fit_gate 只核原抽象预算账与经验比较。真实 wall/CPU/内存、CPython/stdlib epoch、Owner/H 闭合、失败前缀落盘须由外层合同提供。proposed 600 秒、512 MiB 不是测量或已成立事实。
- commit_outputs 的 matching pin 不能单独证明 durability；create-only、完整写入、fsync、完整 readback 与失败保留仍在 caller。进程被杀时，pure 函数不能承诺 durable 中间前缀。
- certified_f0_choice 仅是已有同 law 质量/费用/风险上界加 physical_feasible 的算术门；它不生成或验证这些外部前件。
- 非零 Phi 依赖 true P。cheap 程序的零 P 调用、演化时间与收费须另有明确合同；不能从共同付费非零根值机械减去 5/4096。当前非零 convex Phi 仍只作冻结递归实证，非 Merton CRRA 或一般全模态最优性结论。

## 6. 可复查原件

| 原件 | immutable Git blob | bytes | SHA256 |
|---|---|---:|---|
| final core | c6d75a361da8c0e4a4acb0ade107cd02ed2be863 | 33499 | e204ca710fb187066969f87a7b1dcf37b23baa7bac3ad8b325151cdd479017aa |
| final proof | dd16fc6fff325f00e985f3b0d7137e627067c199 | 17194 | 53e46f1a6b18b51010699c9670066df55eb1fda7a32f886e2df54b011128287f |
| fixed request | aafd5d341f7b19c19feb489614def91b4c84df3a | 14895 | 237f1b35b3460fc9f671911761c726b92a830bfd65849d9c4ebcafef9c03cec6 |
| source binding | 7c2396fac5508b38f52b1641f2cd6ea2f032af24 | 13917 | 6f9ab5bc07d44c96cf423d848fd8594b24df43c1f8e2366aa99c11da0a3e9eda |
| exact preview patch | 8fd35d89e173dc260292380d8848fd006918ded6 | 11535 | 2c07dfbfc3a31559d998fb7a20e28576b7bf936c82696327b0acd47de147f254 |

独立重构 patch：core 3 hunks +64/−2，proof 3 hunks +23/−2；两者正反字节一致。未将 patch/source integrity 当作科学成功。

语义对照父源码：english_pair_math.py b29f218ea73b73a065c147381ddf64ddbd823594；english_pair_fit.py adef4898506466d96e14e4b4e5393aa9f29d66eb；english_pair_reference.py a9ff8ae53ab5f0810d46d86fa5069b03a964a2df；english_critic_conditioned.py 88fea676f01da443eaa4f05d80158474e028b721；english_critic_certificates.py 38cabc3b01a09a63b7ddb1f730f31d1e479de2db；english384_head_export.py f60fdadfc5ea5aa283585f3f5026507b9ab64021。完整大小/SHA 见同 pin SOURCE_BINDINGS，本审阅缓存独立匹配这些六件。

stable 实际来源普通 commit 07df16632c2399d004f030a4ebc9b99d1bf658e9；四个输入 blobs：TRAIN_CRITIC 3089738a0d378b33ee1c1fa9d48172b48c6f88fc、CRITIC_Q24 8882ae623f4a0a8ba9bee39bee046b74369f088c、quantization certificate 9691401ddd1ccc93ac6dffe343f1c70409241abf、teacher rounding 76db7f38716bcdcc1c3906f46393499e83f7b1a9。只读现存结构/结果字段，未重算。

原 fit.outcomes：79b9f1de54e4f573cafda7a60becbf9b6e079a2b，10112 B，SHA256 212fc39fffc004c3b99c7a5ee80ea7baee4f7d4e275e285104c32390fd98898b。原 FIT_TASK_SCORES：3e243628cdc72e1320afb7b5c184c34c7f678013，3027 B，SHA256 6234212b5686546b156b2f6cb6cbac49f4d9d4b40b3632427c44ed1fbd46b651。

## English review statement

No definite mathematical or source-logic blocker was found for the single frozen fit diagnostic. The convex support bound, exact master/export decomposition, feature-alias lower bound and paired complete-program cost/risk comparison are coherent with the pinned parents. The performance-difference identity requires the nested-cell and actor-measurability checks to pass on the fixed data; that result does not yet exist. This review does not execute the candidate, establish generalization, authorize production adoption, replace host/resource evidence, or close the broader multimodal/NDU research problem.
