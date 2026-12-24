# 余项接口与条件性线段核（SOURCE ONLY）

## 1. 范围

本包新增证明、接口、121行纯核心和纸面oracle表。grid_repair无文件I/O、NumPy、Torch、模型、LP、AD、Native或exp/log，不新增owner；尚未import、AST、运行或形成候选。它复用已发表saved_error_budget.Work，返回位帽16384不增加。
原15例保存值诊断、16源及模型历史均不改；本包不读取正在执行的诊断。未来调用仍需Root单独审核授权，本包无actual request或dispatch key。

## 2. 必须先具备的余项记录

每个seed的记录绑定同一STEP600、512 IDs、96列、原矩阵与均匀g、两bias原字、r/eta/epsilon及上游/费用/评分/完成语义。原H0不能被本核complete替代。

| 字段 | 必需含义 | 缺失处理 |
|---|---|---|
| reference_definition | 理想图或锚定延拓、饱和分支、固定权重与域 | unresolved |
| reference_norm_factors | 若用moment，512与均匀mhat正值 | 不作相关除法 |
| derivative_error | 每行／逐输入单侧系数误差或L1上界及依据 | unknown，不是0 |
| smooth_remainder | 完整实际线段／待选alpha域的单侧Taylor界 | 端点残差不能代替 |
| paired_machine_bridge | F64图／评分／normalized概率相对参考的增量界 | 保留未闭合 |
| qplus_bridge | 同payoff整数分配差；MAC可用9600 sum(w)/Q | 不混成机器导数 |
| rounding_debit | 相同alpha域、同k下a·(s-u)的单侧扣减 | 或先形成实际字再核 |
| saved_interval_loss | 保证保存CE／moment区间门的附加宽度 | 只得真实量条件结论 |
| evidence_scope | bound来源、精度、适用状态域、是否全段 | known布尔不当证明 |
| measured_residual | 固定已评价点的实际残差 | 不冒充uniform_bound |

真实量、保存数值门与owner完成分开。某项为0必须有依据；missing/null不能转0。逐输入界经固定正权重覆盖全部512顶点，不能只取旧最大输入，也不能扩成全动态保证。

## 3. 转成2049条条件

预声明certifying_k∈{0,...,7}，R=(1/16)2^{-k}>0。alpha为primary权重，z=(1-alpha)zI+alpha zP；不改变原物理步长。两端需同一IDs/96列与已核infinity盒；primary可以原参考违约，逐行界负责修复。本核不读取这两个完整向量，来源与盒证据仍由caller核。
若a·s>=R a·z-d_a且实际有利增益>=a·s-rho，则需a·z>=(rho+d_a)/R，root用严格>。端点a·zI/P可用已证下界；正混合仍是下界。已经在实际s核点积时，不能重复扣同一d_a。
moment root可用a=R_j、rho=B_j^M/(5mhat_j)。若还要求保存DeltaM上端严格负，B_j^M须加入有效“保存差上端−真实差”上界；true gain正不自动证明数值区间分离。
uniform CE Armijo可用p>=4(rho_u+omega)/3，另计线性舍入扣减。moment形式保持5(mhat_u-U_{0,u}/4)p>=B_u^M+5U_{0,u}omega；不盲除可能非正系数。可把左边当一般仿射行并取正确单侧界；无法转换的caller保留unresolved。
顺序固定：0..511是quality_improvement（原negative_quality_delta的反号）；512..1023是negative_pixel_change；1024..1535是negative_MAC_change；1536..2047是root且严格>；2048是uniform_armijo_affine且>=。
最后一行仅为充分条件，不替换均匀g目标。附加严格hard要求的不可行不能证明原弱hard问题不可行。

## 4. API与精确整数裁剪

intersect(rows, objective_start, objective_end, objective_kind, certifying_k, checkpoint, observation)
需要2049个dict，严格键为index/kind/start_lower/end_lower/required；后三数为Fraction、各分子／分母<=4096bits。文本解析与来源核验属于caller且另计费，不得无界解析后再交核。
objective_start/end是同一均匀g在zI/P上的精确值，或明确单侧下界；objective_kind分别为exact_uniform_reference、certified_uniform_lower。后者仅优化线段的该仿射保守目标。
令P=np/dp、C=nc/dc、b=nb/db、Qalpha=2^20，所有分母正。条件等价于
\[
mA\ {\ge\text{ 或 }>}\ D,\quad A=(nc\,dp-np\,dc)db,\quad D=Qalpha(nb\,dp-np\,db)dc.
\]
A>0用floor/ceil给整数下界；A<0反号给上界；A=0显式判真／假。严格>端点不同于>=，用整数divmod的向下商，不用浮点容差。
全部行都处理，即使早期交集已空；限制0<=m<=2^20。非空时按uniform目标斜率选端点，再逐行精确核mA-D；目标相等确定选下端。
返回alpha仍是原2^-20网格数。与盒内binary64两点精确混合仍在infinity盒，坐标分母至多2^1094（denominator bit_length<=1095），兼容原word输入界。该混合由后继caller完成，本核不写参数。

## 5. 有限位长与费用

三Fraction各部<=4096bits时，交叉乘积给|A|<2^12289、|D|<2^12309；0<=m<=2^20时|mA-D|<2^12310。商和ceil校正同在16384位内。objective的Fraction中间值用未约分的保守估计亦<12311bits。这里只界登记返回值，不界GCD内部临时整数或Python分配。
每行构造9个integer op；最坏负斜率裁剪5个；选点复核2个。2049行最多32784个登记integer operations。含输入6 checks／行、divmod两个返回、objective等，保守<80000 integer checks。objective sub/mul/add及alpha ratio共4个Fraction op。
本核caps固定Fraction16、integer100000、integer checks160000，原返回帽16384。每行外部checkpoint只能承担既定deadline等控制，不暗中运行模型。shape/index/comparison/hex格式、时钟和分配不冒充已登记算术。
无新的数据遍历/gzip/共同分母消元；最多保留2049个(A,D,strict)作末次重核。wall/RAM/来源/保存输出仍由现有受控caller负责，core不是owner。
在有效fresh observation前提下，格式need、checkpoint、Work错误均锁存primary_error；finally保留partial rows_built、selected_rows_verified、work及wall/CPU，异常重抛、complete=false。Work初始化未完成时arithmetic为None，不当作零工作证明。

## 6. 后继与不能推出的结论

交集空的status为no_grid_point_for_given_segment_requirements，不是96维不可行、无更小步或无其他实现。非空为conditional_segment_requirements_satisfied，并明确residual_evidence_verified=false、original_2048_rows_recomputed=false、actual_words_formed=false、physical_feasibility_claimed=false。
后继先审界的真实依据，再以原形成／验证层从同一checkpoint生成八个F64槽、完整核2048行和exact p/p4。RN及至多一次inward之后p不再对alpha仿射，不能称本核已优化actual p。
原五门、first-feasible和失败/未运行费用保持；fixed-epsilon实际诊断另存。若后继新增robust选择门，须明确新协议，不追认本轮。
本包没有给出实际rho/L/delta/paired值，没有读活动诊断、形成方向、跑oracle或派H。真实诊断只能给固定点信息；哪项可升为全段余项界，仍需独立依据。
