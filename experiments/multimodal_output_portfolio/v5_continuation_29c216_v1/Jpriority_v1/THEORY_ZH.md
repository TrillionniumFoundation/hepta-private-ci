# J 优先、四个质量弱约束与实际 F32 落点

状态：独立 source-only 后继方法。没有运行本包的词资格、QP、模型、投影、更新或端点评估。
冻结的 equal-five 版本与实际来源不改。本包只改共享 projection W 的提案规则；不是 foundation tower 训练。

## 1. 三个不同命题

同一实际 N2 点给出五列保存 F64 条件伴随 `g_J,g_T,g_I,g_A,g_V`。
两行 R 的种子已含全局 context posterior，原 `aggregate_column` 只按 row0+row1 求和，不再除以二。
这些列仅对已声明的同点、固定 hard 终端词条件图成立；它们不是 changing-generator hard codec 的完整导数。

本方法分别检查：

1. 一个有限有理代理模型中的最优方向；
2. 原始五列 F64 词和实际 F32 权重位移的精确点积符号；
3. 完整新输出、codec、旧目标评分及新递归图得到的实际 J/四H 词比较。

第 1 项不替代第 2 项，第 2 项也不推出第 3 项。第 3 项是最终候选接受门。
四个质量下限是此次新研究选择的规范要求，不是所有 NDU 偏好都必须附带的公理。

## 2. 不扩大原有理输入门的代理

设 W 有 N=768d 个坐标，1≤d≤2048。对每列非零的原始词实数 g_i，令

`k_i=ceil(log2(max_j |g_ij|))`, `a_ij=round_even(2^(20-k_i) g_ij)`, `b_i=a_i/2^20`。

零列规定 k_i=0、a_i=0。幂指数只用整数 IEEE 字段计算，没有调用 log2 或 libm。
即使 k=-1074 或 k=1024，也不构造可能下溢/上溢的 F64 缩放常数。

每个 a_ij 是 signed i32，|a_ij|≤2^20；最近偶数舍入满足

`|b_ij - 2^(-k_i) g_ij| ≤ 2^-21`。

证明：由 k 的定义，原缩放值在 [-1,1]。精确整数商/余数实现间隔 2^-20 的最近偶数舍入，误差至多半个间隔；端点 ±1 不越界。
代码保留原 g 词、指数、每个完整 a 向量与来源 ACK。负零在代理中变为整数零，但其原始词仍在原请求中。

因此，代理并非原梯度的精确重命名。小方向、抵消和活动面都可能变化；本包不把代理上的 stationary/HOLD 解释成真实梯度或硬目标不可改进。

## 3. 精确 Gram 与沿用原 QP

只计算 15 个独立条目 `G_ij=Σ_l a_il a_jl / 2^40`，分块 4096 坐标。
N<2^21，故未约分分子绝对值<2^61，分母为2^40；输入符合原256bit门。
矩阵是五个实际代理向量的精确 Gram，因而 PSD。实现仍调用原 PSD/bit/算术门，没有放宽门或造第二 QP。

调用冻结 `quality_routes.j_priority(G,(0,0,0,0))`，等价于

`min_d 1/2 ||d||² - b_J·d`，约束 `b_m·d≥0`，m=T,I,A,V。

原解算器至多枚举16个活动面，保留每个尝试。接受的 KKT 给

`d*=b_J+Σ_m λ_m b_m`, `λ_m≥0`, `b_m·d*≥0`, `λ_m(b_m·d*)=0`。

严格凸目标使 d* 唯一；对偶乘子不必唯一。由互补性，`b_J·d*=||d*||²`。
所以非零 d* 是代理上的 J 严格上升、四H弱可行方向；d*=0 时，在此代理锥内不存在 J 正斜率方向。
资源/位数拒绝或没有返回 KKT 不能宣称不可行。原实现的完整返回与全部来源同字继承。

选择性归一只用一个正标量 `S=max(1,Σ|c_i|)`，其中 c=(1,λ)。实数代理方向 d*/S 保持所有零右端约束的符号。
本版没有非零质量边际；不能把同一归一化规则无条件移到 `b_m·d≥ε_m>0`。

## 4. 实际方向、固定步长与精确落点过滤

缩放后的 c_i/S 转为实际 F64，按固定列序形成实际方向。
所有 coefficient words、每列 term/partial sum、最后共同 maxabs 缩放、trial64 和完整 trial32 都保全。
有限 F64 系数可下溢为零；这里不将实际浮点 lift 冒称精确 KKT 向量。

只计算一次 `W_trial=F32(F64(W_before)+(1/16)d_float)`。不试第二个步长、方向、精度或更新。
随后直接对原始 g_i 词和实际 F32 差做精确点积，不用 F64 dot 的符号决定资格。

任意有限 binary64 字都可写作 `n64*2^-1074`；任意有限 binary32 字都可写作 `n32*2^-149`。
因此

`s_i=Σ_j n64_ij (n32_trial,j-n32_before,j) * 2^-1223`

是精确有理数。实现按4096坐标块累计 Python 整数，最后只对5个总量约分。
最大有限 F64 的 |n64|<2^2098；两个有限 F32 的差对应整数绝对值<2^278。
N<2^21，故累计绝对值<2^2397；固定4096bit中间门足够覆盖本输入域，且仍实际检查。
原始词、各块完整分子、累计分子和最终有理数全部保存。

进入新投影的必要条件为：实际 W 词发生变化、s_J>0、四个 s_m≥0。
任何失败都保存本次原方向/原 trial W，返回 HOLD 或 NO_WORD_CHANGE，不另提案。
这仅证明保存条件伴随的 word-linear 命题，不证明 hard objective 一阶可导，也不证明有限步硬质量上升。

## 5. 为什么仍需要完整新端点

即使某光滑真实 H 满足 `∇H·d=0`，也可能有二阶下降；而硬 codec 的 floor/argmax 边界通常没有可用普通 pathwise 导数。
本包因此不使用固定115词控制器的 LH50/LJ90，也不把条件 Jacobian 的精度声明扩大到共享 W/encoder。

若过滤通过，使用两个原 F 的完整固定 tower hidden/mask 和新的同一 W，真实重新做八 Linear、八 pool，产生两个明确新 schema 的 cached-W tickets。
随后新进程消费这些新 embedding，重生完整 N2 physical/raw/output 图，生成18 bundle/72 payload，先 seal/readback，再读既有授权且已曝光的三份旧 target export。
重新计算18个硬四评分、八个新 native C0 与完整 raw-log J、四个 normalized gross H。

最终只接受实际实现词满足 `J_trial>J_initial` 且每个 `H_trial,m≥H_initial,m` 的端点。
本次仅一步，所以 current=initial；不将此接口改称多步初始地板。
原 `sw_accept.compare` 对保存 F64 数值按 exact Fraction 比较，但不提供它们与实数递归值的误差包络。
它验收的是明确定义的 implemented-word objective，绝不是整个 IEEE 图的可微证明。

任何提案算法只要随后按同一定义、费用、完整输入来源独立评价端点，就可以研究有限改善；先验统一 Hessian 界不是这种后验端点路线的逻辑必要条件。
反之，若要不看新端点就保证实数/硬质量改善，则还需本包没有提供的导数/曲率、离散边界及误差条件。

## 6. 真正固定的对象与变化的路径

固定所有 foundation towers、其完整保存 hidden/mask、原58数组中的 base/kernel/生成器/控制权重、观察、旧目标、规范费用和 utility 定义。
只更新真实 `language_model.embedding_projection.weight`。
固定 utility/head 权重不等于各状态的 rho/kappa/A 数值不变：新 W 改 embedding/state 后，原 state-dependent 偏好路径会按原源重新计算并计入完整 J。
不把这类由固定函数定义的状态变化误记为另训一个可任意自增的 utility 头。

训练提案的 QP/精确点积/保全开销另记实际 normal 资源，不按 gain 或代理维度缩小实际花费，也不回写原动作费用。
若未来把该解算器放入在线控制器并对其算力收费，需要另外固定费用和状态模型。

## 7. 接受范围

本包是两条已曝光开发输入上的独立探索性研究，不要求无法证明的全局首次运行否定断言，也不把它们标为新 holdout。
equal-five 的源码、提案、可能正负结果均保持。这里的新方法没有读取未来评价结果后选择位数、步长或准入符号。
完整全局最优、共享神经策略可实现性、全encoder/decoder训练、跨样本泛化都不由这一次候选推出。

源依据：`dependencies/direction` MF cc146158…及其真实原QP依赖；`dependencies/same_point` MF58b6b8de…；原shared-W V1R2 MF334e3bde…保存在provenance。
