# 信息序列与保覆盖二次参数求解：SOURCE_ONLY

唯一外部入口为 `solve_sequence_cells(original_information_problem, exact_tolerance, fresh_journal, max_cells=127)`。输入仍使用原 InformationProblem/Problem/Terminal/Branch/Action/Fraction 类型。内部 SequencePlan 仅由本次 admit_sequence 产生，不是一个可由外部提供的准入证明。

原有限树 core 与 information_partition 文件原字保留。本实现不调用旧 admit_information 的 256 完整策略乘积门，也不调用旧 oracle、solver、qualification 或根函数。新结构入口保留原 core 的支持、正概率、树、费用声明和 ell_upper<=64 覆盖门；信息标签仍核完整过去信息/动作前缀、相同动作集合和不重访。没有放宽旧入口。

## 同一目标与内层

仅 beta>0 时使用新二次系数 rate=lambda、center=m。D>0 时 m∈[L,U]，lambda∈[beta/(2*ell_upper),beta/2]；这是原树准入派生的有效较宽有理域，不宣称已收紧到最小无根域。ell_upper 不能与新 lambda 混名。D=0 时原准入仍执行，再精确压缩到 m=L=U、lambda=beta/2，即使原 ell_upper>1。

每个中心内层返回完整可行确定性信息策略及 H=C+max E[u(Y)]；C 只加一次。所有原叶 chance 乘积逐条保留，同信息类动作共享、同父不同信息类相加，终端前缀系数不丢。beta=0 单独完整求均值，不除 beta、不创建参数 cell。零概率边仍拒绝。未知真实费用不能用 declared_net_terminal 声明补成已结算。

## 全域界与停止

完整 cell 上界为 min(支持U,父上界,H+lambda_c*r_m²+((delta+D²/4)/lambda_c)*r_lambda²)，根没有父项。完整中心 H 才能竞争全局下界；未完成系数/递推前缀均不充当上下界。

active_cells 是唯一规范 leaf cut。校验从根及完整 children 的几何联合重建该 cut，不靠辅助 committed 标志。先完整求 child1，再 child2；child1 可改善下界，但父仍 active。两子完整后仅以一次 active_cells 赋值替换父，随后补信息性阶段标志。该赋值后异常时新的 cut 已完整，之前异常则父 cut 仍完整。每份完整 bound snapshot 保其原 active ID 元组。

单 cell upper 可小于其它 cell 策略下界，不能逐 cell 据此拒绝。只有完整全域 upper>=全局 lower 的核验有此量词。

`TOLERANCE_MET` 仅在完整 cut 的 UB-LB<=tolerance 时返回。`CELL_BUDGET_LIMIT` 保留有效粗界并明确 tolerance_met=false。beta0 用 `MEAN_OPTIMAL`。算术或结构拒绝抛原异常，caller journal 保当前阶段、运算数/返回、完整过去点、当前点和第一错误。零容差没有一般有限停止保证。完整声明界不等于物理校准、神经全局最优或新留出成绩。

## 共享算术与静态工作界

全次调用恰好创建一个原 Arithmetic。scope 只变日志位置，不重置 operations 或 maximum_bits。原门保持 Fraction 256 bits、250000 checked calls。原二元操作先计算再检查，不能声称零临时大整数；对已接受 256-bit 两操作数，一次加减/乘除的原始整数最多513 bits，随后可能拒绝。结构、比较、分配、排序、序列化不计为 checked calls。

设 N<=32、叶 T、边 E=N-1、信息类 G、序列 S<=N；每个完整策略 realization 中非零序列数 R_j<=S。新结构准入及 tolerance 检查为12+T+3E次。beta>0 域计算6次，每完整 cell 为31+6T+G+R_j，完整 snapshot为1次。

正常完整分裂后 cell数 P 为奇数且<=127，snapshot数等于P。全部成功/预算返回路径 checked calls 为

    18+T+3E + P*(32+6T+G) + sum_j R_j.

分别放松各量至其上界，至多36719次，低于原250000门。beta0 为13+3T+3E+G+R。异常保实际已完成前缀及失败 checked call，不承诺非法无限输入的宿主内存界。

不枚举完整政策。准入后固定中心的系数归约、反向序列算术和策略恢复关于展开节点/边/序列数线性。canonical 标签排序、有限字串比较/哈希、完整过去元组构造另计；完整结构构造不能笼统称线性。每次 cut 校验/最高 upper 选择扫描至多127 cell，最多63次完整 split。

## 输出与物理边界

journal 保每 cell 的全部原叶系数、每序列/信息类动作值、策略及几何，不只保存摘要。returned_result 与 journal 中同对象可能被 naive JSON 重复展开；owner 应保存 work 一次并另存返回身份/短摘要，Fraction/dataclass 用独立 exact serializer，不重进算术门。不得为输出帽截断前缀。具体 owner/固定输入须逐字段冻结 JSON 帽，checked-call 数不是 CPU 或输出 bytes 证明。

本包源码与手算规格未导入或执行。已发生操作仅原文件复制、文本阅读、AST语法解析、字节计数/哈希和不可变包保全。没有物理 owner、freeze 或新求解结果；未来首次执行由 root 独立冻结和授权。
