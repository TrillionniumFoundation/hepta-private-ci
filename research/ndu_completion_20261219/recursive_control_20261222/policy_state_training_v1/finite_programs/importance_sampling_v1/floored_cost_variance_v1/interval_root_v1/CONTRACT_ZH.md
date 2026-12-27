# 有下限成本—方差目标的首个有界区间求根器

状态：源码候选，数值入口尚未调用。此前 238 项有理检查由 Root 已经唯一执行；本包不调用那个入口，也不调用旧 LP、importance 或区间组合检查。

## 1. 精确对象与入口

输入是有理数数组 `{A,c,l,M}`，维数 1 至 4。每个系数使用整数或 `n/d` 字符串，原分子和正分母分别最多 32 位。要求 A 非负且非全零，c、l 严格正，sum(l)<1，M 非负，并进一步证明 M≤(sum sqrt(A))²。

目标为 Γ(q)=C(q)[S(q)−M]，其中 C=sum(c_i q_i)、S=sum(A_i/q_i)、q_i≥l_i、sum(q)=1。M 是固定参数。统计 CV 问题不能被默认改成 M=0；第五个用例明确是 CS 问题，其自身输入 M=0。

依次装载 FLOORED_CV_ARITHMETIC.js、FLOORED_CV_ROOT_SOLVER.js、FLOORED_CV_ROOT_CHECKS.js。定义函数不会运行求解。唯一新验收入口是 `runFlooredCvRootChecks(solveFlooredCv)`；生产接口是 `solveFlooredCv(input, configuration)`。本包没有训练、采样、远端宿主、文件写入或后台任务。

configuration 只可降低 D/O/I/P 等循环帽，不可提高硬资源帽。输入须为已解析的普通 JSON 数据，不能传 getter、Proxy、函数或自定义转换对象。固定验收的全部输入在检查源码中逐字列明。

## 2. 依据与保留结果

依赖两个已完整审阅原件：

- FLOORED_COST_VARIANCE_GLOBAL_OPTIMUM_ZH.md：blob 96826026bfd81c7d664fd7893b38643d04d3d945；19,966 B；SHA256 1d8bd1e9b70e8b253140d41d5d1d63bd343c4e63e35f15679a507e685544c765。
- FLOOR_CV_INTERVAL_ROOT_CONTRACT_ZH.md：blob 7fdc1171c411de89639087ed34cb1da2e3c40899；14,322 B；SHA256 a69e82a6b2517273fc0441fc9b189f89f9ee0a75ff5c1cae4c02adc1113eb9a1。

唯一全局解满足 r_i=max(l_i,sqrt(A_i/(α+βc_i)))、α≥M、β≥0。零 A 项固定为 floor。依据是全局差恒等式，不把 Γ 当成凸函数。

先保存真实可行 q0_i=l_i+(1−sum(l))/N。若 M 的域尚未证明，只保留概率及 floor 可行性，candidate、certificate 仍为 null。一旦域合格，计算 q0 的 C/S/V/Γ，以非负方差给下界 0。以后只在新候选及证书完整算完后替换 incumbent。失败保留最后完整 incumbent、证书、根盒和 trace；pending 保留当前操作已产生的分量和阶段。

## 3. 输入域与零方差

先对 A 的分子、分母分别做有界整数平方根，识别精确有理根。全部精确时直接比较 M 与根和平方；否则用固定精度 0、16、32、64 位向外包围。M≤下端即合格，M>上端即 invalid，全部允许层仍跨越 M 则 domain_unresolved。未决不能叫不合法或无解。

本实现不符号化任意代数根和。有些真实等号输入可能在有限精度内未决；不自动增精度、不猜等号、不改用另一求解器。精确有理根和等号且归一化根满足全部 floor 时，允许精确零方差出口；其他情况只声称证明过的值区间。


## 4. G、F、H 的区间逻辑

初始 α、β 上界由 sqrt(A)、sqrt(A/c) 的向外根和与 slack=1−sum(l) 构造，向外舍入到固定 2^-40 网格。

G(β)=F(M,β) 夹住合法归一化域边界 βmax。M=β=0 只作为形式端点，绝不做除零求值。G 的严格区间符号可二分；跨零时使用原合同的残差导数下界。βmax 下端始终合法，外层试点不会越过它。域夹宽目标固定 2^-34；若迭代帽不足，只保留合法夹逼。

给定合法 β，内层保留 α(β) 的真实区间 [a,b]，并使用

H(β) ∈ [h] + [a+2β cmin, b+2β cmax] ([F]−1)。

这是积分残差运输，不是泰勒近似。只以完整区间严格正/负决定符号。外层使用 β*∈β+[H]/[cmin,cmax]，再用 α 的全局斜率界运输 α* 的盒。全部更新端点向外投影至 2^-40 网格后与原盒相交，避免递归分母膨胀。固定网格或精度停滞返回 budget_exhausted。

令 u_i=1−sum_{j≠i}l_j。仅在归一化根盒中，对 A_i>0 使用 α*+β*c_i≥A_i/u_i²；A_i=0 则根坐标等于 l_i。这个界绝不用于截断未归一化 trial 的 F/h。

## 5. 可部署分布及值界

根分量包围满足 L_i≤r_i≤U_i、L_i≥l_i、sum(L)≤1≤sum(U)。令 ρ=1−sum(L)、W=sum(U−L)。W>0 时输出 q_i=L_i+ρ(U_i−L_i)/W；W=0 必须 ρ=0，直接 q=L，不能做该除法。每个输出分布都重新精确检查 mass/floor，并直接计算 C/S/V/Γ。

定义 C_low=max(cmin,sum(c_i L_i))、S_low=sum(A_i/U_i)。合法下界为 max(0,β_low C_low²,C_low max(0,S_low−M))。历史最佳下界不回退；真实可行 incumbent 给上界。新 root box 只包含真实最优 r，不承诺旧 incumbent 也在新盒内；二者分别供 lower 与 upper，逻辑不混用。

只有 upper−lower≤2^-20 才返回 value_enclosed。gap=0 才将 exact_optimal_value 标真。未达到目标不会报告 infeasible、exact optimum 或假定的中点最优。

## 6. 工作和位宽帽

每个 solve 调用单独建立私有 meter，无 reset 接口，输出 work 是冻结快照。8 个固定调用是明确的独立预算实例，不能把它们说成一个求解调用。

| 项目 | 硬上限 |
|---|---:|
| N；原系数分子/分母 | 4；各32 bits |
| 已准入约分分子/分母 | 2048 bits |
| 整数中间值；根移位分子 | 4097 bits；4097 bits |
| 根精度层 | 24、40、56、72 bits |
| 输入域精度层 | 0、16、32、64 bits |
| D / O / I / P | 64 / 64 / 48 / 4 |
| rational construction + comparison | 600000 |
| Euclidean GCD remainder steps | 4000000 |
| integer sqrt calls / search steps | 60000 / 4000000 |
| trace events / canonical trace bytes | 4096 / 2097152 |
| 每次操作预留 trace 空间 | 65536 bytes |

rational construction/comparison 计数不冒称全部 BigInt 原语；GCD 和整数根另计。每个整数根用有界二分，并以 mid≤n/mid 比较，避免产生不必要的超宽平方。移位前先检查位宽。根包围可通过平方/整除验证，绝不调用浮点 sqrt。

在位宽失败时 max_* 记录的是该次尝试的大小，可能高于“已准入”位宽帽；失败对象不进入后续准入算术。由已准入2048位操作数产生的乘加临时对象有4097位界。sqrt 的移位另受同帽约束。输入解析文本长度也先行限制。

输入/归一化/候选所有循环有独立上限。这些帽同时生效，不承诺能耗尽每一重循环才触发另一帽。理论最大 isqrt 调用数不超过50724，但更早的操作、GCD、根步骤或 trace 帽仍可终止。

## 7. 失败、输出和审计

- invalid：明确结构、系数域或资源准入不符合，或已证明 M 超过域上端。
- domain_unresolved：有限根和区间无法决定 M 域；不声称无解。
- budget_exhausted：算术、位宽、循环、trace、固定精度/网格或归一化域分辨率不足。
- internal_error：有效区间空交、质量矛盾等实现不变量失败；不能包装成数值成功。
- value_enclosed：有实际可行分布及合法 gap 上界。

trace 记录实际完成的 F/h/H、根更新、候选和值界，并在计算前预留完整事件空间。pending 区分未完成事件。全部数值输出用约分字符串，不返回 BigInt 供调用者误作浮点。3 MiB 是每个结果的 canonical JSON 外包上限；trace 本身最多2 MiB，额外字段及一个≤64 KiB pending 保持在该包络内。8调用最坏 canonical 结果包按24 MiB计，调用方还须单独预算编码和持久化开销。

这不是已有模型或实际部署的收益证明；没有模型、训练、RNG、LP、宿主任务或旧 fixture 调用。原 q0、每个完成前缀及失败状态均须原样保存，不能在失败后自动调参或重跑。


## 8. 独立固定验收

新套件计划8个调用、全通过路径254项断言，调用途中失败则保留实际完成数量，不补填8或254：

| 用例 | 解析最优 Γ | 核心边界 |
|---|---|---|
| active_positive | 121/16 | 严格活动 floor |
| active_zero_A | 95481/6400 | A=0 必须留在 floor |
| equal_cost | 49/2 | 共同费用仍有活动下限 |
| zero_variance | 0 | β=0、弱活动、精确零方差出口 |
| irrational_CS | 7+2√6 | M=0，α=0，β*=βmax=(5+2√6)/3 |
| invalid_floor_sum | 不适用 | sum(l)=1 的明确拒绝 |
| input_domain_unresolved | 不作最优声称 | 固定输入精度只有0位，M=5 的域未决 |
| outer_budget_zero | 保留真实 incumbent | outerSteps=0，不能称无解 |

前四个数值来自此前已独立验证的固定 KKT 例子。本新套件不重新调用238项入口，也不使用求根器生成其“期望值”。第五例 r=(3−√6,√6−2)、Γ*=7+2√6、β*=(5+2√6)/3，通过独立有理比较器的符号及平方与6比较，不调用本求解器的 sqrt 或浮点近似来生成真值。

独立检查器直接重算输出 q 的 mass、floor、C/S/V/Γ；检验 LB≤解析最优≤实际 Γ(q)、实际 gap≤2^-20，并核根盒包含解析 α/β/r。它另外检查冻结 work 快照拒写、计数恒等式和硬帽。预算不足例保留原 q0=(3/5,1/5,1/5)，其 Γ=167/20；已有更好的可行 incumbent 可以保留，不能为了让测试对齐而丢弃改进。

独立检查器另有50000 rational constructions、50000 comparisons、2000000 GCD steps、8192位约分/16385位临时帽；至多8个 solve 调用。与求解器不共享算术实现。每个失败返回包含已调用求解结果、完成断言和检查器 meter。完整验收结果包按25 MiB canonical JSON上限准备存储，其中求解结果部分最多24 MiB。

## 9. 本次静态审阅范围

作者检查了：全有理输入域、根和未决出口、两类零方差出口、零 A 固定下限、G边界残差、H残差运输、α/β网格向外收缩、归一化根专用分母界、W=0分支、incumbent与lower分别保留、异常阶段和独立解析真值。

源码没有执行过求解入口、检查入口或任何旧入口。静态审阅不是运行结果，也不预填通过、迭代次数、耗时或精度表现。Root 应先全文审阅及核pin，再仅按固定请求执行一次，完整保留成功或失败的返回。若首次执行暴露确定实现问题，需保留原源及原失败，再审明确继任，不能静默改原件后重报原结果。

本实现可用于有限、固定的探索概率优化；它不解决神经参数表达、真实部署风险或更新后的目标与 law 变化。成本固定且正、贡献条件 law 冻结是原定理前件。对于随机贡献，A 使用 p² E||H||²；不能用 p²||EH||² 代替。
