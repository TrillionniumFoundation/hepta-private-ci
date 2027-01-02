# 同 12 坐标有限 F32 修复：独立源码与数学复核

## 结论与身份

源设计通过，无需修改原冻结包。审查绑定 CI tree `647df46e842f86c8e6272718fde99cb4e7e88d60` 与 SOURCE_FREEZE SHA256 `fed78d1067d4dcfe64d99202357078568fc68f1eff938995c9bfb1a5a1712a1a`。源包 18 个成员及其 manifest 共 19 原件均独立取回并逐长度/SHA 核对；17 个 freeze 条目与原出版清单一致。

本次全文读了四个执行源码、三个原参考源码和协议，并额外读了旧 `payload_check.py` blob `4934d46852442e679a1b6baca72cc05d891610f2` 的真实 materialize。没有读取十个私有输入的内容，没有执行目标模块、Fraction、RNE、候选、solver、模型、C.score 或 H 任务。源准入成立，实际运行准入仍为 false。

## 1. 162 次提案与零词

固定顺序为旧 tau=1/2 字段、旧 current、128 个端点格角点、32 个 tau=1−2^(-k) 固定射线点，k 从 2 到 33。源在生成时要求零坐标恰为 {1,2,3,4,11}，其余七个正 half 坐标均不可精确表示，因此二选一数目恰为 2^7。结构不匹配会拒绝，不能改成另一候选族。

去重键是十二个非负 half-word 元组。编号按首次出现固定，保留所有重复来源；候选全集先写入持久 journal，再计算候选目标。后续没有根据可行性或目标调整步长、角点或数量。

F32 非负有限词按整数编码与数值同序，含零、subnormal、normal 以及 binade 边界。二分寻找最大不超过目标的词，区间长度小于 2^31，因此每次不超过 31 比较。相邻值的中点用整数乘法精确比较；等距时选择编码偶数，包含 subnormal/normal 和指数跨界。负目标、非有限词或超过 maxfinite 的目标均拒绝。

effective a=2*x。未改 half-word 的四个旧词原字保留，包含 signed zero；修改为零时明确写 [-0,+0;+0,-0]。该策略逐语义对应旧 materialize。以 half-word 去重不会混淆不同输出策略：全部候选都从同一个 current 物化，incumbent 的完整 384B 还必须与此策略逐字相等。最终重物化等于输出的门也检查了零符号策略。

## 2. 全部原约束与精确排序

原域保持 12 个非负行、1 个原父预算行、354 个保护行、12 个 finite-halfword 上界，共 379。不是只检查四条旧失败行。原 48 个 old 特征词在两物理行中均逐位固定；原 parent 的 posterior 部分数值为零，预算行必须逐系数等于 4−old_cost−sum(cost_h*a_h)。

对 half-word，令其 F32 数值为 I*2^(-149)，则 effective a=I*2^(-148)。一行的 13 个有理系数取正 LCM D 后，slack 的符号严格等于整数
C*2^148 + sum(B_h*I_h)
的符号；没有有向舍入或浮点近似。

原 J(a)=1/2*a^T Q a+f^T a+c。取全 Q/f/c 的正 LCM L 后，统一分母为 2*L*2^296，分子为
sum(U_ij*I_i*I_j)+2^149*sum(v_i*I_i)+2^297*w。
源码要求 Q 精确对称，上三角的 off-diagonal 加倍与完整 144 项相同。所有候选分母相同且为正，所以整数分子排序就是精确 J 排序。

每个不同候选均检查全部 379 行；只有可行者计算 J。两个已保存 baseline 任一失败会使本轮失败，不能悄悄丢弃。完整枚举时严格小于才替换 best，精确相等保留最早编号。因此成功后 J_selected 不大于 incumbent，也不大于 current。这个结论不保证严格改善，更不保证全 F32 格最优。

最后另用 mantissa*2^(exponent−150) 的 F32 解码表达式复核 96 词、旧 48 词、四词映射、全 379 个 Fraction slack、原父预算和完整 144 项 J。主枚举的整数化与最终 Fraction 求和路径分开。它们仍共享被固定的原约束/目标输入；本任务不会重新构造 384 行 TRAIN Gram 或重跑旧 KKT。

## 3. 位宽与账目

实际门要求 LCM 位数不超过 8192，行有理系数绝对值不超过 2^192，目标系数不超过 2^320。有限 F32 的 |I|<2^277。于是行整数项小于 2^(8192+192+277)，十二项和及常数项仍低于 8704 位；目标二次项小于 2^(8192+320+554)，144 项、线性项与常数项总和低于 9216 位。源码仍逐值检查边界，而不是依靠这段证明跳过实际输入门。

最多 162*379=61398 次主候选行检查；最终独立 379 行另计。12 个端点 bracket 加 384 个 ray RNE，共 396 个 bracket，因此二分比较最多 12276。F32 整数解码最多为 396*33+384*2+3*96+12+162*12=16080；最终 96 次不同公式解码单列。每次可行点目标是 78 个上三角项（每项两次整数乘法）和 12 个线性项，共 168 乘法、90 加法、79 移位。

成功 journal 最多 2 个准备记录、1 个候选全集、324 个候选 intent/return、1 个最终记录，共 328，低于 400 记录门。上述不是对 Python/Fraction/gcd/解析/哈希/fsync 的全部底层指令计数；所有这些成本仍计入同一实际 CPU 与墙钟。此审查没有运行候选以估计完成速度。

## 4. owner、元数据与失败证据

owner 是一个独立 CPython 进程，内部不派 child，要求 isolated/no-bytecode、单 Python thread、一个 CPU affinity、nice 至少 15、CPU 40/42 秒、AS 512 MiB。工作 checkpoint 为 50 秒，CPython alarm 为 52 秒，并处理 SIGTERM/SIGXCPU；这些是解释器信号触发，不等于 OS 硬界。Root 必须另绑定真实 55 秒外层和 1 秒清理、外层退出及完整 stdout/stderr。

metadata 不导入两个科学模块，仅保存源码、十份原输入字节与实际 observed runtime。science 必须先核 review/admission/metadata 的真实 SHA 与 scope。两科学模块均按 freeze 原字 compile/exec；相关标准库与 cp437 已在 runtime_before 前载入。runtime_after 与 diff 在拒绝相等门前先保存，source_after 同样保留。这里没有把 observed runtime 冒作整个机器镜像。

所有输出 create-only；完成的每条 journal 都 fsync。若异常发生在 baseline 候选，它可能只留下 intent 与 FAILURE；不能要求不存在的 return。文件配额耗尽、初始化失败或硬退出可能没有 FAILURE、TERMINAL 或 ZIP，原 raw 前缀与外层观测是必需证据。已经写出的 SELECTED.f32le 若后续 source/runtime/输入或打包失败，只是未合格保存字段。内层 terminal 先于打包，之后失败会把真实外层 exit 置为失败，不能仅取内层 completed=true。

正常云模板目前并未获得运行资格；必须支持固定私有输入、真实 runtime、原资源和无 ZIP 时的全 raw 失败收集。此次通过不授予云分配、账号轮换、profile 修改、科学执行或生产采用。

## 5. 解释边界

输入协议的“无新科学信息”只能解释为没有新输入观测。本轮候选、RNE、约束和目标计算都是真正新增工作，不能与 C.score=0 混成零计算。Q/f/c 明确包含原 TRAIN 标签的信息；此选择与旧 label-free first-feasible tau 不同，不能回填旧 DIRECT 的同预算成绩。

旧连续目标、原 KKT flags 和输入 hash 是已保存来源。新源检查这些身份与所需字段，但没有在本次源审或未来 finite repair 中重新证明旧连续最优性。所有实际 denominator/几何/可行 baseline 门仍待 Root 的一次真实新运行。失败不证明域不可行，成功不证明新的 holdout、ACT、NDU 或金融收益。
