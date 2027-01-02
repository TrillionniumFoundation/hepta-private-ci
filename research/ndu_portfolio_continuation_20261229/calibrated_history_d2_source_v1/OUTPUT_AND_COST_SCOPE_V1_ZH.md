# 输出量与新增枚举成本的范围 V1

状态：本包只有源码；下表的“运行时观察”是函数在未来真正被 Runtime 执行时记录的量，本次没有生成任何实际结果对象。12 tests /16入口及上界表全部为预声明，不是 observed 数据。

## 1. 每类字段的含义

| 输出字段 | 类型与来源 | 不包含的声明 |
|---|---|---|
| task_identity / calibration_input_identity / parameters | 对实际传入完整 task 与校准声明的字节绑定 | 不认证物理数据、校准来源或最新 revision |
| policies[].ordinal / first_action / second_actions | 本次枚举生成的完整可见策略代表；零质量历史也有动作 | 不表示 owner 已接受或执行该动作 |
| policies[].model_value_interval_f64 | 原 count/tick 精确实数模型的计算区间 | 不是观测到的真实收益 |
| policies[].path_radius | 原 occupancy 核对声明 B/T/radii 的精确整数结果 | 不是从自然数据新估计的 TV |
| path_radius.raw_z | 未截断 delta_b+e 的分子，分母随 ratio 保留 | 不能标为仅 e，也不能再加 delta_b |
| policies[].uncapped_occupancy_error_ratio | 精确扣除共同初值项后的 e；可大于1 | 不提前截断，不抹去 Unknown 标签 |
| policies[].conditional_value_interval_f64 / total_error_upper_f64 | 同一策略在共同假设成立时的数值上下界/误差上界 | 不是实测误差，E0 不包含已由区间覆盖的相同数值误差 |
| selected_ordinal / selected_lower_bound_f64 | 稳定首个最大下界对应的完整策略及其下界 | 不宣称精确真实最优或共享 NN 可实现最优 |
| global_upper_bound_f64 / regret_upper_bound_f64 | 全部行为代表覆盖的声明策略类上界及条件后悔界 | 不扩展到未声明时钟、动作或缺失物理成本 |
| common_extra_error | 原 DeclaredUpper F64 或 Unknown，原声明未丢失 | Unknown 不等于0，DeclaredUpper 也不是来源认证 |
| work.*_calls_started / *_completed | 若实际运行，真实入口/成功返回的运行时计数 | 不把纸面预计计数填为 observed |
| work.mathematical_backups_* | 实际数学备份组入口/完成数 | 一组仍有两次 point 与两次 enclosure |
| work.scope_reserved_operations / occupancy_reserved_operations | 进入 public 子调用前成功扣下的保守语义额度 | 不是子调用实际 CPU 指令数或实际用时 |
| work.occupancy_successful_steps | 原 evaluator 成功结果所报的实际局部语义计数之和 | 不包含单独 public bind，失败 eval 没有伪造完整计数 |
| work.budgeted_operations | 共用数值 checkpoint 的累计及保守预留之和 | 数值 tick 的失败尝试可能已加1；外层失败预留不扣成功额度；不等于 wall-cost |
| planning_elapsed | 若实际运行，入口 Instant 到构造/返回检查附近的实际 elapsed | 不含外部排队、下载、序列化、进程监督和完整收取 |
| physical_calibration_verified / full_host_cost | 始终 None | 未知保持未知 |
| authority | 始终 DENY_ALL | 没有执行许可、持久化防回滚或生产默认路径更改 |

Failure 只保留原 error、已产生的上述 work 与 elapsed，不返回半张策略表。它不把未启动的后续调用计作执行，也不推断某失败阶段的完整 host 成本。

## 2. 第二阶段模型相容性的确切缺口

设第一动作 a 的近似联合访问质量为 w_hat_a(j,y)=sum_i B_i*T_a(i,j,y)/Q^2，可见质量 q_a(y)=sum_j w_hat_a(j,y)。本包的真实 binder 已逐字检查 q_a(y) 等于原 task 第一层 count 比例。

当 q_a(y)>0 时，要应用完整路径模型定理，还需要同一冻结第二阶段模型满足：
task_terminal_law(z | a,y,b)=sum_j [w_hat_a(j,y)/q_a(y)] * K2_hat(z | j,a,y,b)。

这里 z 是共同完整终止标签，必须同时具有相同终止收益、失败和已纳入的随机费用语义；动作 b 只由可见 y 选择，不能依 j。

本包没有 K2_hat 的逐行数组，因而不尝试验证这个等式，也不从 generator_digest 推断等式成立。models[1] 的绑定用于防止无声切换声明，不替代外部真实来源证据。零模型质量历史无需伪造后验，但仍保留合法动作、费率、标签和取值范围；真实过程进入它的差异须由共同初值/较早联合核误差界覆盖。

共同 calibration lineage/revision、cell/frontier、encoder、两模型、joint outcomes 和 physical/decision clocks 在各策略 scope 中完整保留。它们是同一输入值，不是新的可信时钟或认证服务。

## 3. 枚举成本如何进入后续实验

新增工作是真实的所有子备份缓存、1024行为上限内逐策略 occupancy/根备份、原任务重复验证、hash、分配和最终选择。原旧求解器成本与本次新增次数不混算。

固定全形状纸面上限是64子+1024根=1088数学备份、2176 point、2176 enclosure、1024 public bind、1024 public occupancy evaluate。其总语义预算的保守上界2,004,526包含外层循环；每个成功 eval 内部 rebind 也在606额度内。

这里没有测量新成本，也未把新规划开销自动塞进旧 fee rate 或填0。后续若比较实际净 NDU，必须在共同支付/时钟合同中计入本次规划及输入准备/失败/保留成本；或者给这些成本经正确值传递后得到的统一 E0 上界。原始费用金额不能直接冒充 NDU 单位的 E0。

Runtime 下一资格仅验证固定12项函数行为、预算/取消和限定数值区间关系。它仍不能建立自然校准、真实受控第二核或全端到端成本。后继接线需要实际同任务、同 encoder/HCSN/decoder 版本的完整 joint law /费用/校准来源，不能用该有限资格替代。
