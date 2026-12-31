# Joint76 stored-F32 桥接包：独立静态审阅 V1

## 结论与覆盖

对 hepta-private-ci 未引用 tree 542eca97315a84c3c63fc1cd47f900fd707f23d9 的五份文件完成全文静态阅读，合计26,996 B；逐文件UTF-8字节数/SHA256均与已给Git身份相符，prepared manifest中四项身份也全部匹配。包括9599 B纯函数和2541 B完整原RNE源，没有只看理论摘要。

在其明确的前提下，未发现阻挡这份纯函数后续接线的数学或指数错误。它仍是prepared draft：没有I/O、main、实际资源wrapper或完整未来source/output绑定。本结论不授予actual准入；必须先有唯一Schur actual的completed_compatible、外层exit0、完整228等式/共同dual、source前后相同和原INPUT/capsule/D身份，才能调用一次后处理。unknown、incompatible或不完整时RNE必须为0。

本次0代码导入/AST/运行、0数组/NPZ/checkpoint、0solver/model/native/cloud、0旧22控件。没有读取未来或已有实际witness，没有新候选。完整读取范围见同包身份JSON。

## 1. 绝对权重RNE：所有边界核对

新函数把optimum[h][coordinate]这个绝对X*直接交给原round_binary32_exact，不是对更新X*−P舍入再加父P。原RNE SHA59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456未改。

逐支核对：

- 分数输入必须是规范Fraction且分子/分母各≤32768 bit；这不是所有临时整数都≤32768 bit的声明。
- exact zero的符号单独继承；非零负数下溢保留负号，含负半最小次正规tie到-0。
- magnitude<2^-126走次正规整数网格，round后的m允许恰为2^23，即最小normal；等于2^-126走normal得到同一字。
- normal的bit-length估计经一次比较修正，给正确floor(log2|x|)；significand进位到2^24后右移并升指数。
- Omega=2^128−2^103是RNE溢出中点；等于Omega也返回overflow，不能计作max-finite误差样本。
- _nearest_even的余数比较及奇偶位给ties-to-even。无float/F64中间值。

纯函数核新词的有限性、准确解码值以及rounder给出的精确error；任一overflow立即失败。可信rounder身份由未来adapter逐字绑定，不把传入callable当不可信Python安全边界。

## 2. 残差与包络的尺度完全一致

有限F32写成U·2^-149，|U|<2^277。H_units是76个长度128的feature列；代码按old protect32、teacher12、exposed32的列序计算3×76结果。

| 对象 | 精确单位及上界 | 代码结论 |
|---|---|---|
| S−P的单位整数 | 2^-149，绝对值<2^278 | update_subtractions及278-bit门正确 |
| 单个更新×feature | 2^-298，分子绝对值<2^555 | 555-bit门正确 |
| 128项dot | 2^-298，分子绝对值<2^562 | 562-bit门正确 |
| 减去冻结q | q分子<2^302；最终安全界<2^563 | 563-bit residual门正确 |
| half-ulp b | b_units·2^-150，b_units=2^(max(e,1)−1) | b=2^(max(e,1)−151)正确 |
| beta=sum b|H| | 分母2^299；单项<2^530，和<2^537 | 2|residual_num|≤envelope_num正确 |
| Q=sum b² | 分母2^300；384项分子<2^515 | square507/aggregate515-bit门正确 |
| Cstored=||S−P||²/2 | 分母2^299；分子<2^565 | 没有漏掉half-energy的1/2 |

输出词的相邻舍入格距最多2b；2的幂处较小的下侧间距不会破坏此上界。零、次正规和max-finite附近也覆盖，overflow已排除。逐坐标实际error与b仍作精确比较，不只依赖这个论证。

R=(S−P)H−q=EH的最后等号依赖已sealed的X*H=PH+q。纯函数明确不认证外部lineage；不能用它的包络检查反向替代原理想可行性证明。H的277-bit门也不替代原F32字来源、行序和capsule身份核验。

登记的完整body乘加数是2×228×128=58,368，各自对应residual和beta；228残差、384更新/能量平方及384 b²。是有限显式动作计数，不是Python/GCD或文件I/O的全部工作量，也不是已经执行的次数。

## 3. 能量、可行性和最优性没有混称

设Delta=X*−P。Cstored−Cjoint=<Delta,E>+||E||²/2，而||E||²≤Q，所以

|Cstored−Cjoint|≤sqrt(2 Cjoint Q)+Q/2。

令a=|signed_difference|−Q/2，a≤0直接通过，否则检查a²≤2 Cjoint Q；源中分支正确，无需浮点sqrt。33046-bit error、33334-bit energy差及后续65536/131072派生门与有限输入相容；这些是规范派生分数门，不是原solver位长cap的偷偷扩大或无条件成功承诺。

只在全部228残差为0时才输出optimum_gap并要求非负。只过192个保护slab，或能量低于理想Cjoint，都不会被称作精确可行最优性gap。即使所有slab过门也没有宣称F32格点最优或slab最优。3x=1的不可表示例和(1/5,2/5)逐词cast失败但(1,0)可行的区别正确。

## 4. Teacher、outside与native边界

旧32和新增已曝光32列合计192项，实际残差门5000|r|≤2^298与保守beta门5000 beta_num≤2^299正确。teacher36残差全部保留，没有临时调teacher容差；teacher_score_tolerance及native相关返回为null。

历史gamma=5001/5000经过F64 log/exp、绝对分数锚定与lift，不能仅靠gamma字面值证明实际理想B有相同全词表margin。42008 B capsule不包含完整outside分数，也不包含新权重Torch kernel误差合同。因此stored-real通过不推出native保护、argmax、teacher或自由EOS通过。这些限制在理论、最小接线文档和纯函数返回值中一致。

已给native迁移式的误差符号正确：从旧Y分数迁移时，需同时保留新旧target/competitor误差；outside的理想delta为0，不自动意味着其native误差差为0。不同hidden、cache、dtype或实际前缀还需额外项。按实际前缀归纳到EOS的长度预算、初态/cache、停止条件也已明确。

有一处建议作非阻断文字精确化：理论§5同时说“固定bias”并写真实绝对分数z_j^S=W_j^S h。若固定bias并非零，应写
z_j^S=W_j^S h+b_j（或明确此处限定bias-free head）。
固定bias在新旧位移/保护残差中会相消，却不能从绝对全词表margin定义中省略。例如两行W=0、bias=(1,0)时，绝对margin来自bias。此项不影响本纯函数的权重差残差/能量，也不要求重跑任何资格；建议未来native接线文档补这一行。

## 5. 可接纳与仍须等待

可接纳：此固定五文件包的数值代数、RNE调用方向、dyadic指数、误差/半能量界、严格可行才叫gap的规则，以及不把teacher/native前提补成事实的范围。

仍须等待：真实compatible Schur回执/完整文件身份、原INPUT与capsule/source/spec逐字段接线、真实witness体积后的单进程资源预算和原子输出/终态方案。raw_rows与Fraction/大整数不能直接json.dumps，作者最小清单已要求先分离1536 B行文件，再精确编码其余结果；此I/O尚不是本包已实现内容。

没有要求重复旧资格或另建通用框架。审阅只新增本报告与身份记录；作者五个原件未改。
