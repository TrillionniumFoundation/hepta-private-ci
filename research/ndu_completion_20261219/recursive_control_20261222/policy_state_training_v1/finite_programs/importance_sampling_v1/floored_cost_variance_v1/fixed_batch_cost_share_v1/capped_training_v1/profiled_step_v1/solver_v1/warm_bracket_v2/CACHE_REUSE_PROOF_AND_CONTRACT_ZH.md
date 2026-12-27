# 同一点、同方向的已返回导数括号复用

## 1. 状态与来源

本包是 source-only 后继；没有调用新 solver、checker 入口、H、模型或随机数。
父源码为 7c7349e3083ad386ab35ae277a2ab64870df3a81 中的 profiled_step_v1/solver_v1。
父自然包为 0ddeea8f7a2ff96a237e4ec6b667c9ae41c96b33，188524 字节，SHA256 898e1253b4bf0ab865bb0dea4bc0e917dcc0e51456376df1e2d2f8b6fc177e00。
Root 的唯一父入口已经完成 9 solve / 2595 checks；这不是本后继的实际结果。

本次只读取得父 RESULT.json 全文一次：blob 40959160a11d97786b72d87a54b7e09526ebadb7，336070 字节，SHA256 5f56671677fd99ca70dc9becbcb593c037a67d39d7daccc90dda8ea1ec588662。
该原件由 Root 发布于 e97f9524f48ee4b1bb2d9fddd5e95034f4b11709。
PREDECESSOR_ANALYSIS.json 只投影此已保存对象，不重算旧求解过程。

固定普通案例在 8 次更新后仍为 budget_exhausted。
其原 gap 是 134188593111202202271/9605432416781155733608960，约 1.397e-5。
第一步之后，原 trace 的 7 次更新都选择 gamma=0；它们分别从 [0,1] 重算 12 次二分，终点仍为 [0,1/4096]。
因此存在可复用的已返回信息，而不是必须提高迭代或算术帽。

## 2. 保持的数学目标

仍使用父包的固定系数、概率 floor、成本变换 t_i=c_i q_i/C、H=sum(t_i/c_i) 和
Phi(t)=Psi(t,z*(t))。
z*(t) 按父 PROFILED_TRAINING_VALUE.js 精确消去步长；F=0 的线性/零分支保持原字。
每个 trial 都在其新的 t 上重新计算 z*、q、eta、价值与 profile 梯度。

本改动不改变原 joint concavity、N 顶点线性 oracle、2N joint gap 恒等式、初始 eta 语义或终止准则。
五个支持模块原字不变；求解器仅加入局部缓存、来源记录和相关计数。
原九个固定输入、真值、正常与耗尽状态要求保持逐字一致。

## 3. 可复用条件

令当前迭代的方向为 d=v-t，phi(gamma)=Phi(t+gamma d)。
一个缓存记录只来自本次 solve 中紧邻的上一条完整 lineSearch，且保存：

- 完整规范化目标参数的字符串；
- 有理数当前点 t；
- chosen_vertex 编号与完整顶点向量 v；
- 两个真实返回端点 lo、hi 的 gamma、值、profile 梯度、方向导数和来源；
- 创建它的迭代编号。

命中必须同时满足：

1. 创建迭代恰为当前迭代减 1；
2. 目标参数完全相同；
3. t 的每个有理分量经原计量 cmp 严格相等；
4. 顶点编号相同，且顶点的每个有理分量经原计量 cmp 相等。

缓存不接受调用者传入，不跨 solve，不从磁盘、旧 RESULT 或其他候选装入。
初始 q 不属于目标参数，但当前 t 必须相同；tolerance 保守地也包括在目标键中。
任何不匹配都按原 [0,1] 规则启动，不变换旧括号坐标。

## 4. 复用的证明

只存储 lo<hi、phi'(lo)>0、phi'(hi)<0 的严格括号。
父目标在可行正 t 上为可微凹函数；cap 与 interior 接缝的 profile 梯度按原包处理，F=0 另有显式分支。
因此 phi 为一维可微凹函数，phi' 单调不增，所存区间含该线段上的极大点。

若上述键全部相同，则 t、v、d、目标和解析 z* 映射全相同。
新一轮的 phi 与产生缓存的一轮是同一个实函数，而不只是近似相似。
已返回的有理端点值与导数可以原字复用，旧严格括号仍有效。

下一轮从该区间继续最多 12 次二分。
每次实际调用 trial 返回中点值及导数后，才按精确符号替换端点。
命中之前不额外求值旧端点；导数比较与键比较仍计入原算术计量。

等导数零时停止该轮二分，lo=hi，后续不保存为严格括号。
右端导数非负的原 [0,1] 情形仍直接考虑右端点，也不保存缓存。
严格括号缓存的 hi 导数必负，所以命中不会把内部端点冒充原线段的右边界 1。

## 5. 原标准步长与全局界仍保留

标准 gamma=2/(k+2) 不变。
它不在当前两个端点之一时，仍真实调用 profile trial，包括标准点位于复用括号外的情形。
候选仍按原顺序比较 current、lower、upper、standard，仅严格更大才替换，保留原 tie 语义。

于是每个完整更新都满足：
Phi(t_next)>=Phi(t_current)，且 Phi(t_next)>=Phi(t_standard)。
缓存改变的是可用的已完成一维搜索信息，不删除标准步长保障。

每个被接纳的迭代仍独立计算线性 oracle，保存该点的 Phi+gap 上界。
累计 lower 为真实已评价候选的最大值，upper 为已评价全局上界的最小值。
只有累计 upper-lower<=tolerance 才报告 optimal_within_tolerance。
括号变窄、命中缓存或某个局部方向导数很小都不直接触发全局成功。

不承诺本后继在八次更新内必收敛；首次实际耗尽或验证失败必须原样保存。

## 6. 来源与返回计数

profile_return_id 在完整 profile 返回时按本 solve 顺序赋号。
trial_return_id 在点、profile 值和方向导数全部返回后赋号。
last_returned_trial 先保存完整标准字符串，再把紧凑 ledger 行追加，最后增加 trial_returns。

每条 ledger 含 trial_return_id、profile_return_id、迭代、顶点和 gamma。
缓存端点来源只有两类：当轮已接纳历史的 gamma=0，或 ledger 中的真实 trial。
缓存命中不调用 returnedProfile，不增加 profile_returns 或 trial_returns。

新增字段：

- cache_lookups：进入的查找次数，包括可能未完成的键比较；
- cache_hits / cache_misses：查找完成后确定的命中/失配次数；
- cached_endpoint_reuses：每命中加 2，表示接纳两个已有端点记录；
- cache_stores：完整 lineSearch 保存严格括号的次数；
- trial_ledger_bytes：实际紧凑 ledger 行序列化字节和。

cached_endpoint_reuses 不是“省下了两次新求值”。
父算法原本已经持有 gamma=0 的 current 值；这里只报告复用了两个已有端点对象。
当前迭代的 profile 与线性 oracle 仍按原流程真实重算并计数。

算术 operations 仍只计原 rational construction 与 cmp，GCD、位宽另有原计量。
字符串比较、JSON 序列化与对象复制没有伪称为零 CPU；它们受固定维度、源长度、迭代数与输出帽约束，但不在该算术计量定义内。

## 7. 失败前缀

cache_lookup 在比较前保存 started 和来源迭代，逐个加入已完成的相等性事实。
键比较耗尽时保留真实 partial lookup；未完成比较不计作命中或失配。

命中时 starting_endpoint_records 立即保存原端点。
方向构造或后续 trial 耗尽不会制造新的 endpoint 返回。
bracket.derivative_upper=null 仍只表示本轮尚未接纳到 bracket 字段，不表示该数值从未计算过。

完整 trial、最后一个完整 profile、pending_profile、pending_evaluation 与已接纳 history 的父语义不变。
只有整条 lineSearch 完成后才替换 bracket_cache；不完整的新搜索保留上一个已完成缓存记录。
即使缓存后来键失配，旧来源记录仍可审计，不会被默默解释成当前可用的括号。

ledger 记录全部完整 trial；未完成方向导数的 profile 不冒作 trial 返回。
所有预算异常仍返回 budget_exhausted 及真实可行 baseline/累计界，不报告 infeasible。

## 8. 资源与固定执行请求

每个 solve 的原上限保持：

- N<=4，n<=64，输入分数字符串<=24 字符、系数<=32 位；
- 有理化后 2048 位，乘法/移位中间 4097 位；
- 600000 次计量算术，4000000 次 GCD 步；
- 最多 8 次 t 更新，每轮最多 12 次二分；
- history 原默认 262144 字节、原硬帽 1048576 字节；
- profile_attempts<=121，trial_attempts<=112；
- 独立 checker 原 600000 算术、4000000 GCD、4000 断言；
- 完整 RESULT.json 原帽 16777216 字节。

缓存只减少冷启动右端求值的需求，不提高任一上限。
每轮仍最多 14 次 trial；总 ledger 最多 112 条。
gamma 最多经历 96 次二分，分子分母长度和固定小整数元数据使每行低于 512 字节，故 57344 字节是由原帽推出的上界。
这不是新增求解额度。缓存、来源和 ledger 实际输出都保存在原完整结果帽内。
扩充的 step 记录同样计入原 history_bytes，必要时可以更早耗尽。

固定请求只调用 runProfiledCappedTrainingChecks(solveProfiledCappedTraining) 一次。
仍为原九个案例，不调用旧 21/47/52/238 入口、LP、根求解器或路径枚举。
初始 eta 不可输入；零 t 更新也计一次真实初始 profile。

## 9. 独立验收扩展

PROFILED_CACHE_CHECKS.js 只使用独立 checker arithmetic/model，不调用 solver 的值函数或缓存辅助函数。
它逐项验证：

1. 目标键和 t/vertex 键与已独立复核的 history 一致；
2. ledger 连号、迭代、gamma、profile id 与实际返回计数相接；
3. 每个端点可以追到已接纳 gamma=0 或真实 trial，且不引用未来迭代；
4. 端点的 t、z*、q、eta、H、价值、梯度和方向导数用独立有理模型重算一致；
5. hit 当且仅当紧邻上一完整缓存的完整键一致；
6. miss 的来源与原因真实，已变点或已变方向不得复用；
7. 从 starting endpoints 按实际新 ledger 中点重演每轮二分；
8. 标准 gamma 调用与复用语义、ending endpoints 的原始返回引用相接；
9. 仅完整严格括号能写缓存，最后缓存和所有新增计数吻合；
10. 原已接纳上下界、独立 KKT 真值、真实可行 q/eta 与失败前缀继续由父 checker 检查。

普通案例前三条搜索的来源要求不放宽：首次为空 miss，第二条因点/顶点改变 miss，第三条应复用第二条的同点同方向括号。
该要求只在确实到达至少三条 lineSearch 时执行；不会把更早的算术耗尽改写为成功。

原独立数学模型和已固定解析真值未改。
缓存检查不是统计覆盖证明，也没有新训练数据或参数拟合。

## 10. 静态与实际的分界

当前只完成源码编写、只解析不调用的 JavaScript 语法检查、字面分数规范化检查、源 pin 与正反补丁接合。
不把这些记录为 solver 资格通过。
执行请求的 actual_start 与 actual_result 保持 null。
Root 审核后只执行冻结请求一次；首次失败、所有返回前缀和真实计数保留，不追加隐藏重试。
