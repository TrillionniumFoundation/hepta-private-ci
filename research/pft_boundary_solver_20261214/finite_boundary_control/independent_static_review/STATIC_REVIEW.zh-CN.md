# 有限参数边界控制：首次执行前独立审阅

范围：只读 `finite_boundary_control/` 的 theory、protocol、fixed inputs、kernel 和 qualification 源，不调用其任何函数或执行资格。所读状态的 SHA 见 `SOURCE_AT_REVIEW.json`；若后续冻结前修改，应以新源另行记录。

## 总体判断

未发现阻止这 6 个固定有限模型开始资格运行的实质数学或代码缺陷。Gibbs 路径倾斜、KL gap、Doob h 变换、线性 backward potential 与条件初始分布修正是已有原理；源码与文稿已将其归于正式文献和既有仓库研究。新增价值应表述为明确的参数编辑语义、精确 CTMC 核、rank-2 终端表示、局部 snapshot 消息、控制族冲突与固定有限核验的落实。

本次不是一般 LLM 权重反演，未从输入 x 推出训练参数初值；初始 checkpoint/参数状态、参考编辑图、噪声/控制通道与终端函数都是额外给定信息。正 likelihood 选择软目标的路径律和终端分布，未证明终端参数唯一、目标以概率一实现或未知输入质量改善。

## 1. 理论恒等式核对

在固定初态、正且有界 likelihood g 下，dQ*/dP=g/Z 是归一化、与 P 等价的路径密度。链式 Radon–Nikodym 恒等式给 βKL(Q||Q*)=J(Q)+βlogZ，故最优路径律唯一；这不等于历史参数可识别或终端参数集中于一个状态。初态分布固定时改为 g/h(0,Θ0) 的条件归一化正确，最优值为初态分布下 -βlogh 的期望。

有限 CTMC 采用 row generator，h(t)=exp((T−t)A)g。连续/离散时间 h 变换的 row normalization 与 Chapman–Kolmogorov 由中间 h 相消成立；off-diagonal rate=Aij hj/hi，diagonal 是负行和。因为 h∈[epsilon,1]，速率落在 [epsilon Aij,Aij/epsilon]，零边保持零。有限且有界 rates 不产生爆炸问题。

value V=-βlogh 的 HJB 符号正确：V_t=βΣ(A*−A)；相对熵 running cost 与 generator-on-V 逐边最小值是 βΣ(A−A*)，二者抵消。utility=-V 的区别明确，没有将 cost V 直接改名为原 PFT backward utility。扩散的参考过程 Itô drift=+|Z|²/(2β)，最优受控过程下为负号，也核对无误。

式 (14) 的 tensor semigroup 分解只依赖独立参考 Cell 与显式有限终端分解。signed OR 系数不会被当作概率混合；整体 likelihood 正下界由具体 AND/OR 构造保证。控制后的 Cell 通常相关，文稿没有误称它们继续独立。

势误差的 ratio bound、Markov semigroup Duhamel 上界、离散 kernel telescoping、同一正 likelihood 倾斜后的 TV 与 log-value 上界都成立。共享 birth rate 在终端需要 2 与 3/2 的反例有效，且由连续性延续到终端前一小段时间；它只否定该明确共享参数子族的精确可写性，不能未经映射扩展成整个 HCSN 的结论。

## 2. CTMC 核与实现的独立核对

基础矩阵 A0=[[-1,1,0],[1,-2,1],[0,1,-1]] 满足：A0·1=0、A0·v=−v、A0·w=−3w，其中 v=(1,0,-1)、w=(1,-2,1)。三向量互相正交，平方长度分别为 3、2、6；对应三个投影之和为 I。因此 `kernel` 的分母 2^(rate·steps+1) 和 6·2^(3·rate·steps) 正确，确实表示 exp(rate·steps·log2·A0)。这补足了“P 的幂等于谱式”自洽检查之外，与实际 BASE_GENERATOR 的独立关联。

joint kernel 的逐 Cell product 和 joint generator 的 Kronecker sum 使用同一 product-state 排序。对所有固定 snapshot/state，qualification 将完整 backward action 与 local factors 对比；generator 的 tensor action 也逐状态核对。代码变量 `derivative` 表示剩余时间 τ=T−t 的导数 Ah，自然时间导数是 -Ah；theory 的 backward equation 符号正确。

排己 product 的零计数逻辑正确：无零时除自己的值，恰有一零且自己为零时保留其余乘积，其他情况为零。特别是一个 Cell 且自身 factor=0 时，排己乘积为 1，代码也正确处理。生成的两条局部通道均在 [0,1]，OR 的负号只出现在外部系数，受控速率的总分母仍严格正。

`rates_from_messages` 对每一个支持边重建只改变本 Cell 的完整 h ratio，和 joint rate 逐边一致。sampled-time controlled kernel 是 P·h_next/h_current；它不是把一个 snapshot rate 矩阵按常系数取指数。实际 forward marginal 和完整网格路径密度的 telescoping 正好对应这一非齐次过程。

消息检查核对指定 epoch/step/model、Cell 去重与数量，不认证参与者诚实或归属。资格里的消息是单进程构造并按相反顺序聚合的有限代数检查，没有在两宿主异步网络中运行参数控制，也未测通信时延和调度成本。共同 snapshot 假设不能自动推广到乱序、过时连续控制。

## 3. 资格数值链

六例的全部概率、P/h/factor/rate/path identities、normalizer、mean/variance gain 和离散耦合 TV 界均使用 Fraction。80 位 mpmath 只用于 log/KL/目标值的数值诊断，预先给定 1e-60 余量；这些十进制误差不是机器严格区间包围。

chain KL 正确使用当前 rho_i Kij [log h_next(j)−log h_current(i)]。由于参考有限链在正时间有正质量且 g>0，终端 KL 不会出现固定六例的零除。完整网格路径枚举从固定中间权重状态出发，所有 destination sequences 的概率总和与实际 forward marginal 比较。枚举的是观察网格路径，不是把所有连续时间跳转次数逐一枚举；连续 path law 身份来自理论 h 变换。

同输入 gain=(1−epsilon)Var(f)/Z 的精确检查正确。另一输入 x=-1 的表现只记录，不预置改善。耦合例将共同离散核混入将状态送到索引 (2,2) 的核，明确不将该混合假装成指定 CTMC 的指数；它确实检查非零模型差异、operator telescoping 和 tilted TV 上界。

10 项拒绝检查只覆盖协议列明的非法 rate/steps/epsilon/family/shape/kernel/backward consistency 与 duplicate/missing/stale messages。它们不是生产环境所有恶意消息、外部类型或身份验证的完备覆盖；固定内部数据域下没有发现形状或除零问题。

## 4. 执行前可用的独立手算对照

每个参考 Cell 从 θ=0 出发，对称链使 Eθ=0，所以 E[(1+θ)/2]=1/2；参考 Cell 独立。因此 AND 的参考均值为 2^(-K)，OR 为 1−2^(-K)，与 rate 和 horizon 无关。以下 normalizer 和组合计数是在没有执行代码时推得，不能计作六例已通过：

| case | Z | 网格路径数 | 消息包数 | 瞬时有向边检查数 |
|---|---:|---:|---:|---:|
| one_and | 17/32 | 27 | 12 | 16 |
| two_and | 19/64 | 729 | 72 | 96 |
| two_or | 97/128 | 81 | 54 | 72 |
| three_and | 23/128 | 19683 | 324 | 432 |
| three_or | 57/64 | 729 | 243 | 324 |
| four_and | 31/256 | 6561 | 972 | 1296 |
| 合计 | — | 27810 | 1677 | 2236 |

路径数为 (3^K)^H；消息包数为 K·3^K·(H+1)；支持上的有向边数每 snapshot 为 4K·3^(K−1)。终端有一个 local factor 为零的 packet 计数应依序为 1、6、6、27、27、108，总计 175；严格正时间的局部 semigroup 不产生这些零分量。

这些计数用于防止将有限路径枚举误记为独立训练样本、LLM 数量或物理任务调用。

## 5. 冻结前已补充并再次核对的三点

本审阅发出建议后、首次科学执行前，root 已更新当前被 SHA 绑定的 theory/protocol/qualifier。补充均已重新只读核对，没有保留为未解决问题：

1. 扩散段明确区分任意随机 u 的控制能量与 state-path KL；最优 u*=σᵀ∇logh 位于有效 range。密度 D_t=h(t,Θ_t)/h(0,θ0) 有正上下界，对 D log D 局部化 Itô 展开得到 E[D_T log D_T]=(1/2)E_P∫D_t|u*|²dt=(1/2)E_Q*∫|u*|²dt。终端密度本身是参数路径可测的，故遗漏辅助 Brownian 坐标不会在此最优候选丢失相对熵。其适用条件已明确包含相应正则和弱唯一条件；没有把任意冗余控制的能量都等同于 state-path KL。
2. coupling_check 已在首次运行前加入 value_difference≤value_upper_bound+原预定 tolerance 的 80 位诊断，并在协议第9项说明。这仍是 log 数值诊断，不是严格机器区间界；原 tolerance=1e-60 没有改变。
3. signed factor 传播式之后已明确聚合自身的乘加/舍入误差还需另外加入，不能用只传播局部势误差代替全机器误差。

root 同时把独立对称性 normalizer、二阶矩与另一输入 covariance 关系写入首次运行前的检查。新增公式已手算确认：从中间状态出发，令 a=2^(-3νH)，两端概率均为 (1−a)/3，中间概率为 (1+2a)/3。因此 E[s²]=5/12−a/6，E[s(1−s)]=1/12+a/6；与新增 Python 的 Fraction 分母一致。AND/OR 方差均为各 Cell E[s²] 的乘积减4^(-K)，另一输入协方差为各 E[s(1−s)] 的乘积减4^(-K)。每个 Hν>0，后一协方差严格为负。程序检验另一输入的分布变化等于 (1−epsilon)covariance/Z，正确；这种正响应降低没有被偷换成未知标签上的质量降低。

这些补充不改变6个固定模型、参数或路径网格。当前数学、尺度、时间符号、固定输入和资格实现相互一致。本审阅没有运行任何实验，也没有作新原理或通用 LLM solver 的优先权声明。
