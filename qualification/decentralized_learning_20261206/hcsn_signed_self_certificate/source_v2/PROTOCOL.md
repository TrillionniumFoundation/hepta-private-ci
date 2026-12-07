# 固定父体的 signed self 路径范数证书：预声明方案 v2

本协议与完整 source 在任何新 LP、Jacobian 数值、区间证书运行前冻结。先由 root 阅读并发布源，再执行唯一 attempt。程序不读取 receiver/event 的 train、validation、holdout、预测或分数，不调用原模型，不生成 episode，不拟合 head，不改变父体。这里只检查固定算子的数学性质。旧十二个无符号 M₂ 失败和全部质量结果不变。

## 0. 未执行设计的明确修订

v1 的七个源码/协议对象已保留，manifest Git blob 为 feacf77a145738d3f4a53484873891c194cf9ecc；其 LP、数值 geometry、guards、verifier 均未运行。执行前的解析复核证明旧 path0=(0…25,27,26) 对任何正权重都不可能满足一步 q<1，uniform ratio 精确为 20。独立证明 PATH_AGE_RESET_NECESSARY_CONDITION.md 已保存为 Git blob 78d39dfefea44cb8c24bccda273fe60b8f6d0054。

v2 仅把该 path0 改为标准排列 (0…27)，path1 不变；全部父体、drive/state 域、q 网格、权重量化、精度、预算、选择和结论规则保持。两个新路径的 uniform age-direction ratios 分别为 19 和 8；这仅说明 uniform fallback 为固定负候选，不保证非均匀候选可行。本次是零数值执行前的设计修订，绝非跑后调参。v2 完整源重新冻结并经独立审阅后才运行。

## 1. 输入、计数与声明域

唯一数值输入为此前已封存的 `TABLES.json`，SHA256 为 `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79`；其来源为固定 upstream `951e6f06b6b5a0595a3714df7767426f8e71c546` 和 parent fit `5b6aec2971b1a75e3132296e32867f23453e79c4`。PINS.json 记录额外身份，不另载模型或 checkpoint。

固定 seeds 为 65201、65203、65209、65311、65317、65323。每 seed 的 frozen/program16_11 recurrence 必须逐字节相同；其 input/bias 并不相同，不能把两个模型整体称为相同。程序核对全部十二份记录、六种不同 recurrence、允许边只有 self 及 0/1→7，再仅检查 **6×8=48 个不同 self block**。每个 self 有两种路径候选，总计 96 个候选；不把重复 family 计作独立证据。

参考算子把已固定的 binary32 coefficient bits 解释成精确实数，使用连续 Bernoulli、tanh 与精确线性求解。这不是实际 FP32 分支/舍入运算的导数或部署证书。

外部输入域为全部有限实数五维输入，全部 Cell 状态属于质量为 1 的非负单纯形。原驱动为 `u=30*tanh(raw/30)`，所以对任意这些输入和固定参数均有 u∈(-30,30)。本次取闭包 **u∈[-30,30]、s∈Δ28**，并允许 u 与 s 独立变化，构成更大的验证域。它来自源码饱和结构，不来自样本最值。±30 处使用连续延拓 g=0。独立放宽域中的反例未必满足实际 u/s 依赖，不自动是原非线性模型的不稳定轨迹。

## 2. 被验证的函数与独立实现

在零质量切空间 Z={z:1ᵀz=0}，参考 self Jacobian 为

`J(u,s)=A(u)+g(u)[A′(u)s]cᵀ`, `g(u)=1−(u/30)²`, `c=F*w_self`。

Q 的 diagonal 为 −(up+down)，lower 为 up[:-1]，upper 为 down[1:]，up[25]=0。唯一质量逃逸是 index 0 的 down[0]。因此 R=(I−hQ)^−1 为非负列次随机矩阵，且

`fᵀ = h*down[0]*R[0,:] = 1ᵀ−1ᵀR`。

程序使用第一个表达式减少无谓区间依赖，并用

`R′=h*R*Q′*R`, `f′ᵀ=h*(down′[0]*R[0,:]+down[0]*R′[0,:])`。

reset 总质量必须精确等于 1。每个几何包络还检查 A 每列包含质量 1、A′ 每列包含 0，不能把必要的一致性检查当作数学证明的替代。Q 的边方向、顶边零值、底部唯一逃逸条件在源码和独立审阅中核对。

固定路径 π 和正权重 w 定义 `N_w(z)=Σ_i w_i |Σ_(j≤i)z_(π_j)|`。若 P 为路径前缀矩阵、B 的列为相邻状态差，则

`||J||_(Nw,Z) = max_j (Σ_i w_i |(PJB)_ij|)/w_j`。

本轮只检查一步共同路径范数。没有暗中追加两步组合、其它排列、网络重训或其它范数。全连续通过仅是强的充分条件；没找到它不等于没有有用 Circuit。严格收缩会遗忘初态，与有限精度下无限期稳健瞬态记忆不应同时宣称。

## 3. 有限开发搜索

两条排列仅按既有空间 index 和相邻 age 坐标选择两个固定位置，在任何本轮数值前固定：

- path 0: `(0,1,…,27)`；
- path 1: `(27,26,0,1,…,25)`。

这是两个声明的路径距离，不声称原 generator 本身是一条此顺序的循环；真实空间双向边、index 0 逃逸和混合 reset 仍按原 Q/A 计算。

九个等间距 drive 锚点固定为 −30、−22.5、−15、−7.5、0、7.5、15、22.5、30。每点使用全部 28 个 simplex 顶点；对固定 u，J 对 s 仿射，最大诱导范数可约化到这些顶点。有限 u 网格仍然只服务提名，不构成连续域证明。

固定循环顺序为 seed 升序、cell 0…7、path 0/1，再按 k=4,8,12,16,20 尝试 q=1−2^-k。每次 LP 27 个变量，约束 `Σ_i w_i |H_ij|≤q*w_j`，`1≤w_i≤65536`，目标 `min Σw_i`。使用 SciPy HiGHS dual simplex，固定 primal/dual feasibility tolerance 1e-9、最多 20,000 iterations、每调用 2 秒。至多 480 次调用；包含 NumPy/SciPy import 的提名阶段内部 wall cap 为 180 秒，达到后不再调用 LP。外层 child timeout 为 240 秒，包含余下候选序列化/诊断。

每 path 取第一个数值成功并在预定 bounds 容差内的向量，按 ties-up 规则量化到 2^-20，然后夹到已声明的正权重边界；这些操作明确会改变原 solver 向量。原向量、solver 状态、耗时和异常全部保存。未提名成功时使用预声明 uniform w=1 fallback，不将数值 LP infeasible/timeout 当成数学不可行。

每个最终固定候选额外保存九个锚点各一个数值最大列/顶点索引，供严格验证器尝试证明反例。该索引只决定检查位置，没有证明力。全部 96 个候选序列化、fsync、计算 SHA 后封存，第二进程必须读取同一 SHA。允许 solver 版本影响提名结果；最终证明不信任 solver 的成功标志或浮点范数。

## 4. 严格验证：q、精度与预算

全体候选使用同一个严格目标 **q_cert=1−2^-24**。权重量化分母为 2^20。权重 `a=min w`、`b=Σw` 满足 `a*TV≤N_w≤b*TV`，报告 b/a；不省略不良条件数。

`verify.py` 不 import NumPy/SciPy/原模型，不调用 proposer 的几何函数。它只与 proposer 共用固定常量、字节输入解析、SHA 和 I/O 辅助。独立推导 rates、R、R′、A、A′，所有通过/失败判断仅使用 Python integers/Fraction。浮点仅用于成本时钟。

区间网格分母固定 **2^192**，每个加、乘、正分母除法向外取整。固定点中间整数 cap 为 1,024 bits；精确 Taylor Fraction cap 为 16,384 bits，转 dyadic 的临时 numerator 另允许再加 192 bits。达到 cap 不提高精度，只停止为 INCONCLUSIVE。

对 Bernoulli 采用 `I0(z)=∫exp(tz)dt`、`I1(z)=∫t exp(tz)dt`，B=1/I0，B′=−I1/I0²。I0/I1 随 z 单调；端点包络给连续区间，B′ 可与已证明的 [-1,0] 相交。将参数减半到 |z|≤1/2，Taylor 固定截到 N=24；第一个遗漏项绝对值除以 `1−|z|/(N+2)` 给共同几何尾界，I0/I1 再分别除以 N+2、N+3。使用正量倍增：

`I0(2z)=(exp(z)+1)I0(z)/2`；
`I1(2z)=[exp(z)I0(z)+(exp(z)+1)I1(z)]/4`。

最多 16 次倍增、20,000 个唯一 moment endpoints。实际计算数、最大位宽、所有 moment 包络都会保存。

区间 Thomas 的 26 个 pivot 下界必须严格正；不满足仅表示当前区间包络未解决，可按冻结预算细分。R 的每个元素可与已证明的 [0,1] 相交。区间或质量身份出现不可能的矛盾属于执行错误，不能记 PASS。64 个固定精确有理算术/零 moment guards 在证书前执行，计入成本。

首先共享计算九个 point geometry，对候选保存的固定列/顶点用严格区间求范数：**只有 lower(norm)>q_cert 才记该候选 FAIL**。Upper 超过门槛、下界未超过时不构成反例。

其余候选从 [-30,30] 开始按广度优先二分。每个 box 先共享几何与两种路径变换，再按原 96 候选顺序检查。先用 PA′ 各坐标的状态凸包尝试快速充分界；若未通过，再按 vertex 0…27、column 0…26 显式检查，遇到首个未解决的 upper 停止该 box 并细分。只在全部所需列的 upper≤q_cert 时覆盖该 box。分片覆盖完成才 PASS；任何深度到顶未解决则 INCONCLUSIVE。

最大深度 7，即最多 128 leaves/255 dyadic geometry nodes，加九个 points，最多 **264 个 geometry**，这些在候选间共享。全局 norm row terms cap 为 **8,000,000**，严格验证内部 wall cap **600 秒**，外层 child timeout **660 秒**。最后序列化/receipt 成本另外实记。全局 cap 后尚未解决的候选逐项 INCONCLUSIVE，`attempted=false` 标明未执行，不能统称失败；任何已完成 PASS/严格 FAIL 保留。不会为了补齐结果延长原 attempt 或更改精度/阈值。

## 5. 输出语义与全成本

- **PASS**：某一冻结 π,w 的整个连续放宽 self-family 已证明 norm≤q_cert；只适用该参考算子、单纯形和零质量方向。
- **FAIL**：保存了严格 point lower witness，否定该固定候选在放宽 family 的不等式；不否定所有路径/权重，更不直接证明实际非线性不稳定。
- **INCONCLUSIVE**：搜索/区间/位宽/时间/分割预算无法判定，或未执行；不是 FAIL。

每 self 的两个有限候选中任一个 PASS 则 self PASS；两个都严格 FAIL 才标 finite-candidate FAIL；其余 INCONCLUSIVE。输出明确 claim 只针对本次有限候选。即使某 seed 八个 self 都通过，本轮也没有计算完整跨 Cell 误差、FP32 质量方向、异步投递、参数切换或任务质量证书，不能直接宣称生产 Circuit 安全或 foundation-model 涌现。

`run.py` create-only 创建 attempt 目录；已存在则拒绝，不复跑覆盖。源六文件/manifest 和 TABLES 前后核对。提名、seal、独立验证顺序执行，环境 BLAS/OMP threads=1、PYTHONHASHSEED=0、PYTHONOPTIMIZE=0。保存全部 SEARCH、96 proposals、seal、point/box/positive-pivot 日志、moments、候选结论、stdout/stderr、子进程退出与 CPU/wall/peak-RSS。母进程 outer receipt 不把进程 complete 等同 certificate PASS。正式宿主外层 receipt 继续记录启动和 outer import 成本。

此时仅写源并允许语法编译，不运行上述 search/guards/verifier。Root 独立阅读、源发布后才执行一次完整 attempt；此协议没有授权修改任何旧实验。
