# 固定20项资格：预计值，尚未执行

唯一被测线段核为已发表703e3bb7a4d9e272de782713d5bb4daf9b18486b的原grid_repair.py。其原12个纸面类别全部保留，增加8项合同和位界测试。这里的margin三元组是合成输入，不冒充真实2048×96矩阵或余项依据。
记Q=1048576。未改hard行取P=C=b=0，未改root行取P=C=1,b=0，最后Armijo行取0>=0。12个正常intersect调用中9个非空、3个空域；空域是正常算法结果，不是全96维不可行依据。
前三份资格源码独立保存fixture规则、预期整数端点和完整观察值。独立oracle不导入integer_row/clipped_interval/kind；对两个区间端点及存在的相邻格点，以Fraction重新逐条算P+alpha(C-P)，核完整2049行。

| 顺序/名称 | 特定输入 | 预计区间、选择或拒绝 |
|---|---|---|
| 1 positive_weak | hard 0→1，b=1/2 | [524288,Q]，选Q |
| 2 positive_strict | root 0→1，b=1/2 | [524289,Q]，选Q |
| 3 negative_weak | hard 1→0，b=1/2 | [0,524288]，选524288 |
| 4 negative_strict | root 1→0，b=1/2 | [0,524287]，选524287 |
| 5 zero_weak_equal | hard P=C=b=0 | [0,Q]，选Q |
| 6 zero_strict_equal | root P=C=b=1 | [Q+1,-1]，alpha=null |
| 7 conflicting_bounds | hard alpha>=3/4，1-alpha>=3/4 | [786432,262144]，alpha=null |
| 8 outside_grid | hard alpha>=2 | [Q+1,Q]，alpha=null |
| 9 negative_threshold | root alpha>-1/2 | [0,Q]，选Q |
| 10 constant_objective | hard alpha>=1/2；目标1→1 | [524288,Q]，选524288 |
| 11 input_4097_rejected | 输入分子2^4096 | checked_integer_bit_cap，0行完成 |
| 12 planned_checkpoint | 第7行完成后专用回调抛错 | PlannedStop，7行费用保留 |
| 13 numerator_4096_allowed | hard P=C=b=2^4096-1；目标1→0 | [0,Q]，选0，额外覆盖负目标斜率 |
| 14 denominator_4096_allowed | D=2^4096-1，hard 1/D→2/D，b=1/D | [0,Q]，选Q |
| 15 returned_16384_allowed | 原Work.mul：2^8191 × 2^8192 | 返回2^16383，16384位 |
| 16 returned_16385_rejected | 原Work.mul：2^8192 × 2^8192 | fraction_bit_cap，检查到16385位，未返回 |
| 17 missing_last_row | 只有2048行 | all_conditional_rows，0行完成 |
| 18 wrong_signed_kind | 首行误标negative_quality_delta | complete_original_row_order，0行完成 |
| 19 boolean_k | k=False | original_eight_k，不能把bool当int |
| 20 late_extra_field | 第8行多一个键 | row_fields，7行费用保留 |

第15、16项属于共享Work算术边界，明确不是合法4096位输入经intersect自然生成16385位的声明。两因子先经原ratio检查，再调用原mul；拒绝项Fraction attempted=3、returned=2，乘法增量为1/0。maximum_checked_fraction_bits=16385包含被拒值，不能叫最大已返回位数。
正常应得到20个案例文件、18次intersect加2次共享Work调用、13次正常返回和7次指定拒绝。13次返回中的3个空域不是物理通过；所有answer的physical_feasibility_claimed仍必须为false。
全局超时/IO/保存/核验错误不是任何预期负例。只有指定异常类型与固定消息可匹配；匹配后仍核全局checkpoint。未知错误保留原首错和完整可得费用，终态为未完并非通过。
本包没有实际资格值；预计值不能作为H0、实际通过或候选选择依据。
