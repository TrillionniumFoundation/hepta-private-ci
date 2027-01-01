# H36 P256 完整续行：调用、费用、原件与普通测试 V2

状态 SOURCE_ONLY；本包不含 runner，不做 provider/部署/重载，不替换原 I/S58。
生产 generation：dbcb42e46f6e1e75eec89462f569a5c889fa6190f5245c8ba259849ebb179567。
原 I/S generation：83080e8c46ffbc6e43d997aad19ce56a6f492743775fabfc716a3e019d054e66。
原 basis generation：7674e60ac5897df5946c856dc40898416af1364bce6006c10b4523050a62c535。

## A. 两个明确范围

实际读回入口 evaluate_family(controller, expected_source_generation=..., work=..., trace={})。
严格接受原 OfflineContentController 与原 JointOwner，且 controller.work is work。
调用者从一开始就把本包逐字继承的 Work 交给原 I/S capture/create/restore 和本入口；
逐字副本的类模块身份不同，旧 optimizer.Work 不是此新 nominal class。
已经运行的其他 Work 对象不能转换、清零或延长 deadline 来绕过预算。
必须保留同一原资源预算与已有费用；新的 run/objective 仍按 I/S58 原合同创建。

低层 enclose_policy(FrozenPolicy, work=..., trace={}) 只证明声明路径上的数值条件保证。
它检查真实合法 action/quote/clock/fee 与完整剩余长度，但调用者提供的质量摘要不是认证。
真正与 owner/质量记录绑定的 ActionValue 只能按 evaluate_family 的完整路径取得。
新 selection 模块是具名版本 fork；旧 v2 源和旧 exact-type/profile 门完整保留。

evaluate_family 不运行原 capture_historical_quality、setup、模型初始化/forward、
读取新 raw target、原 native solver 或任何 owner mutation。
它读取当前已有 owner、已加载模型参数 metadata、已保存计划、已验证质量记录；
质量 JSON 的既有 F32 bytes 会被原 read_evidence 重新做标量算术核验。
parameter_digests 是实际已加载参数的读回，不能称零工作或新的神经推理。

调用必须处于原 isolated single-thread 使用条件；原 f/e/tree WORK 是共享可变计数。
代码能检出计数回退等改变，但文件双读、digest 和前后 owner 比较不是对恶意同 UID、
并发 monkeypatch 或更换 Python 对象的原子可信快照。

## B. 一次正常 family 的固定调用和逻辑 reserve

令 n=36-slot，A 为完整合法首动作数，1<=A<=5，1<=n<=36。
原 solve 精确计划次数 A*n；每条 n 次。actual 只在真实调用处累计，不预填180。
每条路径的完整原 solve / counters / 输出与前后 Work 均留原件。
同一个 Work 承担下列新的逻辑 reservation；任何失败都不退款：

| 项目 | 单位或保守上界 |
|---|---:|
| 原 inverse 既有 reservation | 每槽 200000 |
| 原两次单分支 risk、backup 和两节点 validate | 每槽另64；约40个 f 级调用，64留余量 |
| 新 slot 原件/结构/counter 记录 | 每槽另256 |
| 已知 fee 转 P256 | 每槽另10 |
| 路径真实合法性逐步核验 | 每槽另32 |
| 每路径终值转换、类型/header/profile | 43 |
| 每路径完整政策编码 | 32768 |
| 每路径原件编码 | 524288+4096*n |
| 因此每路径总 reserve | 557099+204458*n |
| 五条36槽路径上界 | 39587935 |
| 两次 source 读回 | 2*(4MiB+98)=8388804 |
| 两次当前 owner capture | 2*2MiB + 36+2A+4*slot <=4194490 |
| 一次完整质量 read_evidence | 4885 |
| 2478 node/header 与完整 edges | 2478*(64+48)=277536 |
| 过去成本 history / graph bytes / saved-plan decode | 655360+524288+2200000 |
| 冻结路径 choices | A*(32*n+8)<=5800 |
| family 定义 / P256 rows | 2MiB + 5*524288+65536 |
| producer 索引原件hash/编码 | 8MiB+65536 |
| 新 selection 包装与原内部步骤 | 1MiB + A+3 |
| snapshot、最终返回 | 64+64 |

取相互独立的最坏 n=36、A=5、slot=35（保守松界），总新 reserve <=70126082。
已有 caller 花费另外保留；原 Work.limit 仍最多100000000，deadline仍是原 started/deadline。
余额不足、超时、变更或原 inverse 数值门失败均原样失败，不自动增加预算或再跑。

这些是具名逻辑 reservation，包含有界源读取、metadata 和序列化项目；
不是逐 Python 指令、CPU cycle、SQL 字节或 wall time 的统一测量单位。
200000没有被用来掩盖新序列化费用。物理模型资源费仍是原四轴 tariff。
原 owner 内部读取/参数哈希和原 capture 的其他实现开销仍按原合同实际保留，
不得因 reserve 表或 new_model_calls=0 声称这些工作免费。
最多一次原 solve 是合作检查的有界量子；旧求根内部没有本 Work 的 checkpoint。

## C. 成功原件的有限字节界

FamilyEvidence 返回 originals 的 immutable bytes；不是仅返回hash。
固定最多23件，接口门24件；每件名为闭集逻辑名，不带私有宿主路径。

| 原文 | 最大字节 |
|---|---:|
| source_before/source_after | 2*65536 |
| snapshot | 65536 |
| owner_before/owner_after | 2*524288 |
| 完整 graph.tsv | 524288 |
| 完整 saved plan.tsv | 2097152 |
| 原 quality.json | 131072 |
| 原 objective.json | 65536 |
| 原 setup.json | 32768 |
| 原过去费用和全部 slot records 的 history.json | 655360 |
| 完整 policy_0..4 | 5*32768 |
| 完整数值 numeric_0..4 | 5*524288 |
| producer.json | 65536 |
| decision.json | 524288 |

合计 <=8126464 B，比8MiB门少262144 B。
每个 call 保留完整 Problem、Solution 与11计数的 before/after/delta。
由 P256有号端点最长79字符、63bit累计计数最长19字符，逐字段长度界：
Interval 171B、Problem 534B、Solution 641B、每组counter 520B，
完整一槽记录<=2861B，严格小于源码4096B门。
entry 的 work_before 经过单独 encode(...,65536) 硬门。
finish 的 work_after 没有单独65536门，只有完整 evidence 的524288硬门；
本版不再把这两种门写成相同的约束。
对本固定 enclose_policy 的成功、隔离单线程路线，可另证 work_after<=81920B：
它至多新增/更新10个 by_kind 键：
original_profile、policy_type、policy_header、policy_step、exact_terminal、
exact_slot_fee、slot_record、original_tree_slot、whole_policy_bytes、policy_return。
这些键都带固定ASCII前缀 h36_p256.，长度不超过128；值受 Work.units<=100M。
原 _observe 只新增/更新1个fixed和6个elementary键；每个初始值<2^63，
36槽新增最多1184256（log_series_terms），各值仍<2^64、十进制最多20字符。
其余初始键/字符串不改，成功路径 secondary_types 不增加。
reserved_units、attempted_units、metered_entries、elapsed_ns 仅有限数值增长，
均可用含符号20字符作序列化上界；deadline、limit、counter_scope保持原值。
保守按17个键各增加152B、4个标量各增加20B，新增<=2664B；
所以 work_after<=65536+2664=68200<81920。
这是从真实初始编码门和固定代码得出的后界，不是额外执行门或实测。
36*4096+65536+81920=294912B；余下固定header小于4096B，
故完整单路径数值原件严格小于512KiB。
完整 FrozenPolicy 的字段长度上界7138B，wrapper留512B仍远小于32768B。
初始 Work maps 的256/16项、128字符key、63bit值和16个secondary类型有明确门；
初始key即使含非ASCII字符，也已计入 entry 的真实canonical编码长度，
后续新增键均是上述闭集ASCII键，不能重复按未知Unicode膨胀估计。
该后界仅用于这一 numeric evidence 内的 work_after；
不推广为任意caller自定义Work方法或任意其他调用跨度的snapshot保证。

上表是成功可交付的原始 bytes 容量，不是 Python RSS、SQLite 物理体积或 owner 准入证明。
trace 保存实际对象/异常/traceback和失败前缀，不为了套字节帽删除它们。
任意外部恶意/无界 exception 或外部 owner 管理历史不在这个有限成功路线承诺内。
原 owner 的4MiB单状态和64MiB保留门不改，storage_admission_proven=False。
质量 JSON 包含原 private target/output；原授权的私有保留方式必须延续，不能自动当公开样本发布。

完整 graph TSV 的原界为 1024+2478*64+7844*40=473376<512KiB。
旧合法 fee<=2*10^8ticks、|terminal|<=18005000000 等已由完整图/原函数核合。
history 按原 canonical slot 对象重组，最多35*16384B加固定header，少于655360B；
没有额外双层转义整份 slot 字符串造成容量倍增。
主 trace 的 step 项最多5184，源码有限帽5200；每个 numeric trace 另外受同一个有限帽。
上界只由字段/路径/循环数静态推导，没有实际构造科学fixture或运行候选测容量。

## D. 失败与末检查

每次原 solve 的 Problem 先保留；真正调用前才增加 solve_attempts。
函数局部返回立刻保存 Solution，solve_returns 增1，随后保存全部累计计数。
原 Work._observe 与 check 的主次顺序不变；secondary的原对象/traceback额外保留。
因此 local_returned=True 不意味着 outer_completed=True，也不意味着 returned=True。
若最后返回检查失败，trace.provisional 有完整结果，returned=False，异常对象不改写。
任何前置/容量错误、旧库域错误或实际 source/owner变化都不能通过“重试”改成成功记录。
低层 entry 错误保留原输入引用；拒绝的任意caller对象不被宣称已经序列化为合格原件。

## E. 原 ordinary 方式可跑的7方法

tests/test_complete_paths.py；module=test_complete_paths；class=CompletePathTests。
无 __main__、无新 runner、无新 oracle、无 Torch/mock owner 或 decoder。
原 source-only 状态：AST0/import0/test0/模型0/native0。

1. test_single_slot_preserves_true_terminal_fee_and_prior_work
2. test_two_slots_equal_original_complete_horizon_two_chain
3. test_existing_tail_uses_real_remaining_slots_not_progress_layer
4. test_invalid_inputs_fail_before_any_original_solve
5. test_budget_failure_retains_input_without_a_false_solve_attempt
6. test_local_return_then_deadline_keeps_solution_and_counter_prefix
7. test_final_checkpoint_keeps_complete_provisional_evidence

计划低层 enclose_policy 总12调用：3正常返回、6原输入拒绝、1余额拒绝、2取消。
其中真实原horizon1 solve计划7调用；另一个测试用原 solve(horizon=2) 一次作原路径组合等值比较。
总旧public solve计划8，原backup/inverse计划9，原risk_point/probability_terms计划18。
这不是新的科学采样/独立数值oracle；不按结果改变门或追加case。
已有普通launcher/supervisor由Runtime绑定；本包不新增或扩大执行预算。
7方法通过也只闭合数值和局部保留接口，不等于 actual owner capture/family 或自然模态收益通过。

## F. V1 勘误与不变项

独立审阅者 general_ndu_solver 指出 V1 错把末次 work_after 写成有独立65536硬门。
本V2保留此finding并用现有源码推导保守后界；旧91件包7686fdf2c3e5b47635771558c0608e506341f467仍完整保留。
生产11、7普通测试、source generation、所有调用/预算/原件总帽逐字不变；未补新测试或执行。
实际硬接受条件仍是原完整evidence<=524288；80KiB后界是上述固定成功路线的静态证明。
