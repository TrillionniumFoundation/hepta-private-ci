# 同域 BP128 的严格 warm working-set：等价性与有限范围

## 1. 改动和固定来源

来源为 private-ci tree `fb7f82fef010ce8788957558a5fa5253ee550946`，原 freeze SHA256 `7bf5bc5de8cb0689b41675d4969d0b4ded0df39abc81f496013e1aa5ce2b9d92`。新源码使用独立 namespace；原实际运行目录未改。DIRECT 的默认空 working set、QP 主循环、独立 KKT、标量 binary64 反向图、384 TRAIN、379 域约束及 F32 实现路径保留。

唯一算法差别是 BP 第 2–128 个投影可以使用上一步**已完成独立 KKT 且已保存返回**的 solver working rows。每次重新检查当前点、同一 379 行数值域、所选行零 slack 与精确行独立性。新目标、梯度、线性系统和乘子仍全部新算；不复用上一目标、乘子或分解。

本稿只给完成返回时的等价结论，不保证 64 轮收敛、128 步完成、位数/证据不超限或实际提速。所有旧限额保持；warm 事实不提供收益或生产接受权，也不是不受信任 Python 的安全边界。

## 2. 已保存的重复开销

只读旧运行 41 个 JSON/JSONL 原件，11,296,934 字节，没有导入或执行 solver、反向图、Fraction 例程或模型。642 条 journal ordinal 连续；35 个保存 check 的点与 sparse dual 和各自 QP_RETURN 按 JSON 值相同。输入 bytes/SHA256 全列于 evidence/SAVED_METADATA_OBSERVATION.json。

35 个返回共 391 次 QP 迭代：34 个为 11 轮，step4 为 17 轮。step2–35 各有 9 个零长阻塞步，共 306 个。34 对相邻结果中有 33 对 working set 和 active rows 相同；唯一改变在 step4，189 换成 190，并有 2 次 drop。不得据此硬编码 9 行或禁止 drop。

第 36 个只保存 QP_INTENT 与一个 QP_STEP，未见 QP_RETURN。原计数为 393 次迭代尝试、392 次完成，36 次 backward 返回、35 次完整 KKT 返回。原结果仍为 INCOMPLETE_NOT_COMPARABLE，BP 在 ARM_ACCEPTANCE_DEADLINE 后选择原字 identity，不能用于质量排名。

事件间隔含中间工作、记录与调度，不是排他的线性代数 CPU。重复寻面是源码优化依据，不是速度测量。DIRECT 连续端点与其 F32 半步不同；coarse-halving 差距属于另一个问题，此处不改变该路径。

## 3. 工作面不变量

固定 P={x∈R^12:c_i+A_i x≥0，i=0,…,378}，当前可行 x，投影目标 t，f_t(x)=||x−t||²/2。原 solver 也支持严格正定 Q 的 xᵀQx/2+fᵀx；新 warm 接口额外只允许精确 Q=I。

W 必须是至多 12 个互异、有序 exact-int 行号，是前次 checker active_rows 的子集；当前点与前次已验证点逐 Fraction 相同，379 行的 name/constant/coefficients 数值 tuple 相同。当前再算 W 的零 slack，并独立求 A_W 的精确行秩。全部 active_rows 可能相关且超过 12，所以不能直接全部传入；采用的是先前 solver working tuple。零乘子行可以保留，旧乘子不参与新目标求解。

原方向系统为 [Q,−A_Wᵀ;A_W,0][p;λ]=[−g;0]。齐次解满足 A_W p=0，左乘 p 得 pᵀQp=0，因此 p=0；行满秩又给 λ=0，系统可逆。p≠0 时 gᵀp=−pᵀQp<0，原 exact SPD_DESCENT_IDENTITY 仍检查。

p=0、λ≥0 时仍须原独立 checker 全量检查后才算合格。若 λ 有负分量，保留原最小行号 drop，删除行保持独立。p≠0 时保留原全行 ratio/blocker 与确定性 tie-break，所有 379 个 poststep slack 检查不变。新 blocker 满足 A_j p<0，旧工作行满足 A_i p=0，故新行不在旧行空间中，添加保持独立。零长退化步同样合法，不跳过它们。

故 warm 初始面与原空面都满足迭代所需不变量。64 轮、重复 (point,W) 检测、位数界及停止语义原样保留。

## 4. 返回点唯一与 BP 前缀等价

任一独立通过的点 x 满足 g=Qx+f=Aᵀν、ν≥0、全部 slack≥0、ν_i slack_i=0。对任意可行 y，
f(y)−f(x)=νᵀ[A(y−x)]+(y−x)ᵀQ(y−x)/2≥(y−x)ᵀQ(y−x)/2。
严格正定性使不同 y 的右端严格正。因此通过完整检查的点是唯一最小点；不同 working set、对偶解、迭代数、日志不必相同。此论证不要求把超时、循环或 cap 当作不可行证明。

BP 起点、384 行、常数 F64 views、η=1/trace(Q)、每步图构造与反向累加顺序不变。假设在同一冻结 CPython/binary64 环境中，冷/热两条路径都完成到第 k 步且此前权重点相同。则第 k 步参数转换与常数相同，原 Graph 逐操作相同，实际 F64 gradient words 相同，exact target 相同。两投影若均通过完整 KKT，则由唯一性输出相同。归纳得到**两路径共同完成的前缀**相同。

旧实际只完成 35 个投影。不能把未观察到的冷路径第 36–128 步或其最终 F32 结果填成已成功。若两次未来执行都完整完成 128 步及原 realization，在相同输入/运行库/舍入条件下，相同端点与原确定性 F32 路径给出相同首个可行 τ 和 payload；若某次触发时间或证据界，原 identity fallback 仍可能不同于另一次成功选择，不能把这个实际差异称为投影算法不等价。

DIRECT 使用 warm_seed=None，仍走原空工作面；新 science 仅在 BP.run 增加 warm_working=True。它不改变 DIRECT 的算术或 F32 规则，也不保证两次不同墙时运行的外部终态相同。

## 5. 源码 provenance 与失败闭合

warm_working.capture 只由 BP 源在原 K.verify 和原 BP_PROJECTION 保存返回、projected_updates 计数完成后调用。它绑定上一步 label、point、dual、完整 KKT true 字段、identity-SPD、原 solver working、checker active rows、379 数值域及同一个 Arithmetic 实例。seed 为不可变 namedtuple；该类通过预载 collections 构造，正如原 reverse_graph.Node。没有文件读取、反序列化、RNG 或外部 seed 接口。

下一步消费要求 step 恰增 1、同 Arithmetic、没有插入别的 QP/KKT 返回、同点同数值域、精确 I；消费计数防本次源流程重复使用。随后重新算所选行零 slack 与精确秩。原 shape_problem 全 379 起点可行检查仍先执行。origin 元数据不作为数值系数；它仍由原完整 input/source freeze 约束，不能通过仅数值 tuple 比较替代来源闭包。

这些检查不是对伪造的任意 Python 程序签名。真正“前次 checker 返回且文件保存”的前提来自已审 BP 调用顺序与冻结代码；单独手工构造同形字典不提供权限。不得对外暴露 seed 构造/替换作为不受信输入 API。

非法 seed、非 tight 行、相关行或改变域触发明确 ValueError；不降级为空 working set、不自动重试。算术/时间/位数 cap 仍按原 LimitStop 处理。失败计数是尝试与完成分别保留，不把尝试当成功。每一个实际返回的 warm 投影依然运行未改的 independent_dense_check.verify，包含所有 379 primal、379 complementarity、12 stationarity 和 SPD 检查；旧 35 次检查在新协议中绝不跳过。

## 6. 有界附加成本

N=12，每个 warm basis 检查最多 12 行。确定性的首个非零 pivot 消元最多 66 个 elimination factor（div），后续列更新数至多 Σ(k=1..11)k²=506，每次更新是 mul+sub。零 slack 复核每行 12 mul+12 add+constant add，共 25 个 binary operations，12 行至多 300。因此每个 seed 的新 tracked Fraction binary operations ≤66+2×506+300=1378；127 次总额 ≤175006，全部进入原 300000000 cap，不是免费操作。

另外最多 127 次 144-entry identity 比较、127×379 个域行比较、254 次有界域快照。索引/名字/Fraction 相等比较、Python 内部整数/GCD与分配不声称由 binary-op 计数覆盖；它们仍消耗原 CPU/wall/AS。rank work 最多 12×12 个有理值，每个已存结果仍受原 WORK_BITS=131073 限制。某些一般合法输入可能因这些新中间量触发 cap；本稿不承诺其完成性。

127 capture、127 consume intent、127 accepted，再加 1 个 warm intent，共最多 382 个新 journal 事件，包含小型行索引/计数，仍算入原 20000 records、20MiB science、各文件和总归档界。没有增加输出配额；若未来位数或日志量超界，保留完整失败前缀。

保留原每臂 240 秒、worker515/525秒、CPU480/488、512MiB AS、owner20/22CPU与256MiB AS、540秒成功/570秒alarm、Root600+1秒、单 CPU/nice15及全部已冻结限额。未运行本增量的 solver、图、固定测试或模型；实际性能与完整128资格仍待 Root 新身份下的准入和终态。
