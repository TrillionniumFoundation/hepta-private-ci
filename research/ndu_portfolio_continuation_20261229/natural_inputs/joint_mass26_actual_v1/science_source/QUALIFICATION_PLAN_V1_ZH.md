# 联合质量敏感性固定资格计划 V1

状态：SOURCE_ONLY_PLAN，尚无资格入口或 RUN 批准，候选与参考均未执行。本文件固定今后应实现的验收集合；不得根据结果改样例、误差门、调用数或预算。

## 1. 固定调用账本与阶段

- 候选恰 26 次：8 正例、18 拒绝例。
- 独立有理多项式参考恰 8 次，只对应正例。
- NDU 求根、平方根、Decimal、浮点 FD、AD、神经模型、媒体与随机采样均为 0。
- fixture 构造和序列化属于真实 host 工作，单独测量；不包装成免费步骤或原 native W。
- 所有候选调用先完成或保留原失败。每案事前持久化 entered 及实际输入，随后持久化实际结果/异常/WorkSnapshot并更新 PARTIAL。
- 候选阶段结束后冻结全部输入与结果的完整身份和 CASE_SEAL，才允许导入 polynomial_reference。参考不得反馈或修改原候选记录。
- 若第一阶段失败，不通过重跑补齐。原始已产生结果、未运行案名、首个错误和 secondary 留存；没有全套结果时不得输出 passed=true。

候选单次 operations<=4096、effective deadline<=开始后5秒，输入64-bit、已约分中间值524288-bit。参考单次 arithmetic_steps<=8192、<=5秒。完整资格建议固定 1 CPU、AS512MiB、单文件2MiB、内阶段45秒、整树60秒、外层90秒，须先由ROOT/Runtime以具体运输合同审定；这些不是当前已观察资源，也不保证所有合法全域输入的完成时间。

## 2. 八个正例

| ID | 固定内容 | 必须检验 |
| --- | --- | --- |
| P01_one_state_constant | N=Y=1，C=-1，所有方向0 | mean=-1，s2=1，variance=0，全部方向0 |
| P02_nonsymmetric_critic | 两隐藏状态、单观察、C=[[-1,-2],[-3,-4]]，db=(-1/4,1/4) | 使用C+C^T；不能误用2C；两矩与独立商式相同 |
| P03_joint_b_and_kernel | b与K同时变化，原固定二状态二观察表 | m多项式的乘积一阶项完整，归一切向和0 |
| P04_tiny_positive_mass | q=2^-63，dq=q；另一观察补齐 | tiny分支仍为POSITIVE_MASS，不阈值截零；这是64-bit dyadic边界，不宣称最小可能q |
| P05_first_order_support_birth | 新观察dm=(1/8,3/8)，Q=1/2，C新分支=-b1^2 | birth posterior=(1/4,3/4)，v=-1/16；分支dP1=-1/32，dP2=1/512；普通posterior保持null |
| P06_second_order_support_birth | b(t)=(1-t,t)，第二旧状态K向新观察移动t | 新观察q(t)=t^2，候选kind=ZERO_FIRST_ORDER_MASS，方向0；参考q2=1，不称永远无支持 |
| P07_duplicate_sensor_joint_law | 同一bit重复观察，只有sensor00/sensor11两个共同原子 | mean=-5/8、variance=9/64、dmean=-3/32、dvariance=0；未乘独立似然 |
| P08_full_shape | 全4×4形状，每K项1/16，固定balanced方向和非对称C | 全四分支正质量，候选attempts恰2321、参考有理steps恰2569；全结果完整 |

全部固定输入的唯一生成文本是 qualification_reference/fixtures.py。它不导入候选或oracle。未来 runner 直接从原 tuple/Fraction 字段构建同名义 JointDirection，不插入自动归一化、裁剪或浮点转换。

P07 的重复sensor语义仅是这个已声明共同核的手工fixture：若错误改成两个独立bit，四原子下同一个仿射payoff的方差为9/128而非9/64。核心不会凭ID字符串识别真实物理相关性，也不把另一个数学上合法但语义不同的独立核自动拒成非法输入。

## 3. 十八个拒绝例及真实首拒路径

| ID | 唯一目标改动 | 预期首拒 |
| --- | --- | --- |
| R01_bool_not_fraction | b首项换True | FRACTION_TYPE |
| R02_mutable_belief | b换list | BELIEF_TUPLE |
| R03_state_count | b长度5 | STATE_COUNT，在后继shape之前 |
| R04_duplicate_joint_id | 两个相同合法ID | DUPLICATE_OUTCOME |
| R05_negative_belief | b=(-1/4,5/4) | BELIEF_RANGE，在sum检查之前 |
| R06_belief_mass | b=(1/4,1/4) | BELIEF_NORMALIZATION |
| R07_negative_kernel | K首项负 | KERNEL_RANGE |
| R08_kernel_mass | K首项减为1/4且不补另一项 | KERNEL_NORMALIZATION |
| R09_belief_tangent | db=(1/8,1/8) | BELIEF_TANGENT |
| R10_kernel_tangent | dK一负项改0 | KERNEL_TANGENT |
| R11_zero_radius | tau=0 | FEASIBLE_RADIUS |
| R12_belief_endpoint | db=(-1,1)，tau=1 | BELIEF_ENDPOINT |
| R13_kernel_endpoint | K一行方向(-1,+1) | KERNEL_ENDPOINT |
| R14_critic_box | C首项改+1/4 | CRITIC_RANGE |
| R15_denominator_bits | b的分母2^64，位长65 | INPUT_BITS_OR_DENOMINATOR，必须在gcd前 |
| R16_kernel_tuple_shape | K最内一行换list | KERNEL_SHAPE |
| R17_mid_second_branch_budget | 原P08，operation_limit=1500 | WORK_LIMIT，attempts1501、completed_branches1、无部分结果 |
| R18_preexpired_deadline | 原P03，调用前已到期的绝对deadline | SensitivityDeadline/DEADLINE，attempts1、completed_branches0、expired=true |

R01只实际覆盖bool；float/int被同源exact Fraction门排除，但不能把未运行的类型变体另计案例。R18只证明preexpired路径，不假称覆盖primitive执行中或落盘finally中的deadline。R17是预声明的中途有限工作预算拒绝，不是模拟时间中断。

R01–R16应在准入阶段拒绝，completed_branches=0。不得以“出现任意异常”替代上表指定的异常名义类型和code。Unexpected timeout、NameError、SyntaxError或参考失败都令资格失败，不能计为预期拒绝。

## 4. 独立数值检查

对8正例逐项核：
1. 候选m/dm与参考多项式0/1阶系数完全相等，q/dq与参考q0/q1完全相等。
2. 分支kind一致；所有分支原矩/方向及六个总体数值与商式oracle exact Fraction equality。
3. 原posterior/出生posterior的null语义、概率归一、切向和、variance>=0及固定DENY_ALL。
4. P01、P05、P06、P07另核表中手工固定值；P08另核预先声明的两种计数。
5. by_kind总和等于attempts，来源与输入前后身份不变；完整结果没有暴露任何执行权。

对g/psi本身，本计划只通过固定方向的独立商式检验它们产生的方向值，并结合已审解析式。不得声称已穷尽所有Jacobian列或验证任意神经critic导数。

## 5. 文件、失败与时间

未来 runner 的输出只能包含纯JSON元数据和精确有理数；建议以带符号十六进制分子与正十六进制分母保存，避免平台十进制大整数格式限制。固定8正例的每个有理输出纸面小于4096 bits，完整原件可按2MiB/件设计。完整文件清单和归档总量仍须在真正runner/transport源码中逐项冻结，当前没有伪造RUN或artifact receipt。

每个保护范围记首个primary及原traceback；清理、保存、fsync、stderr和最终输出错误只追加secondary，有首错时不能覆盖。phase必须有持久到期状态，任何下一候选/参考调用前检查，并在最终flush后检查elapsed。科学成功不自动等于运输成功；最终须同时有所有固定case/身份/计数门、进程exit0和实际监督/保留门。

所有费用未获得时仍为null。这个资格即使未来通过，也只证明固定有限有理前置模块的功能与数学一致性，不证明自然校准、联合HCSN训练、真实参数改进或owner授权。
