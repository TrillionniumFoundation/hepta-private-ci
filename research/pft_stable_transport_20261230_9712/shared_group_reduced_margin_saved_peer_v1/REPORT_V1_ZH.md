# 共享 reduced-margin 参考核：保存记录只读审阅 V1

固定提交：public TrillionniumFoundation/hepta-private-ci @ ee0f032de68c8a250643edede227558dc7c702ad。

结论：已保存的这一次有限资格及 Root 独立结果检查，与原固定问题、手写见证、原始计数和正常终态一致；没有发现需要撤回本组实际结论的数学或记录缺陷。本次审阅没有执行 Python、原 solver、verify API、资格脚本或 Root 保存结果 checker，也没有新增模型/数组/路由调用。

本报告作者也是原参考核作者；本轮独立于原执行过程读取 Root 的保存记录、外层和另写 checker，并复核纸面见证。它不应被描述为另一位作者对原源码的第二次实现审计。Root 的独立源码/数学审阅以及独立保存结果检查是单独证据。

## 1. 实际原件与身份

完整读取了原始 58,554 B 结果的全部 32 条记录（逐条 result/certificate/trace/错误码与输入前后身份），而不是只读 README。stdout 与 QUALIFICATION_RESULT.json 指向同一 Git blob c29934ee84e373b13af69068c9ee816ee9f48ac0，SHA256 2892176f7a7feaa7d5fa857a69f031af43de66bad5504bea7842b3aed1e9a235。

另全文读取：

- STARTED_V1.json，2,546 B，blob 66fea35b0388953db620d53d7238175982d53e6e。
- OUTER_RESULT_V1.json，5,143 B，blob 4fea7045d0c4d5afe88a15e9bdb107035b8d8402。
- RUN_SHARED_MARGIN_ONCE_V1.py，7,036 B，blob 5684ffc717dff6d07d5399d2b41a47c07a8193cd。
- ROOT_SAVED_RECORDS_REVIEW_V1.py，6,788 B，blob 63cd9288d9245d33e79c2600a23cf74184feea6d。
- 34,738 B 保存检查报告、Root 源码准入、原 pins 与实际 README。

原九源的字节身份与提交记录、Root pins、外层执行前后身份一致。SOURCE_ONLY 文档是源码冻结时点的历史状态；其后的 actual_v1 与 README 清楚记录一次实际，并没有改写原文预写成功。

## 2. 全部调用与见证的核对

记录正好包含 17 个 solve 入口（11 数学问题和 6 输入拒绝）及 15 个 verify 入口（11 手写见证及 4 错误见证），合计 32。正常返回 22，InputRejected 10；8 个 solve 返回 feasible，3 个返回已证明的 infeasible。数学不可行是正常返回，不是异常或预算未完成。

纸面区分例与实际完整 certificate 对应：

- 同 key 的 ±2^-18 hidden、相反 target：两个折叠法向均为正，δ=2^18 可同时满足；key 相同不意味着 target 必须相同。
- 同 raw hidden 与相反 target：法向正负相反，λ=(1/2,1/2) 给 Cᵀλ=0、bᵀλ=1，属于真正不可行。
- 两个 outside 行之间的冲突：以不可编辑分数差作直接见证，不能靠修改 J 修复。
- outside target 已有足够 margin、以及零 hidden 的冗余约束：空 active 集产生唯一零补丁。
- 完整 outside maximum、无 outside 行、重复 active/rank-one 和三个 editable 行均保留正确约束，未用抽样竞争词替代完整词表。
- 非二进有理例 h=(α,2α)，α=2^-18，最优 δ=(2^18/5,2^19/5)，半范数为 2^35/5；输出不冒充 F32 可存的精确最优。
- 零 hidden 的正右端冲突，由单个归一化 Farkas 乘子 1 证明。

十个错误码与冻结字面预言分别一致：GROUP_KEY_MISMATCH、TARGET、RATIONAL_CANONICAL、PROBLEM_FIELDS、DIMENSION、MARGIN_POSITIVE、HALF_NORM_NOT_VALID、KKT_NOT_VALID、CERTIFICATE_PROBLEM_PIN、DELTA_SHAPE。拒绝记录均 completed=0，保留已完成原语，不混入正常返回计数。

32 条 trace 的 attempted/admitted/returned/validated 与各原语计数之和相等；总计 1,985，单次最大 305，最大规范位数 40。此处只是保存整数计数的加总与比较，不是重新执行算术核。每条问题/见证前后字节身份一致。

## 3. Root 的独立保存检查到底检查了什么

已全文阅读独立 checker；它只导入标准库 Fraction/JSON/Path/hashlib，没有导入参考核或调用 solve/verify。它从冻结完整词表与 hidden 重新形成 C,b，并直接检查：

- feasible：全部可行 slack 与对偶乘子非负、互补、x=Cᵀλ、半范数、原完整词表每个竞争词的 margin；
- farkas：非负、Cᵀλ=0、bᵀλ=1；
- outside_conflict：两行都不可编辑且固定差确实不足；
- 来源、规范输入/见证身份、拒绝码及前后文件身份。

保存报告列 333 个 passed 检查，包含 8 个可行解的 16 次额外完整词表比较。16 是这些小问题的所有竞争者数，不是实际大词表测试。其 trace_caps 对本组采用 admitted≤4096 的额外小集合检查；生产公开 work_cap 仍是 8,000,000，不能混淆两者。

本次只读审阅该 checker 和它已保存的检查项，没有再运行它；Root 该复核过程自身 CPU/RSS 未测量，不能并入下面资格子进程成本。

## 4. 数学范围与正常终态成本

原证明的完整词表折叠、Kronecker Gram 和 KKT/Farkas 条件成立：对于非空闭多面体，最小半范数点唯一，active 乘子可不唯一；独立 active 支撑给有限枚举的完备性。奇异子集不是问题不可行证明，必须以有效 Farkas/outside 见证作结论。空 active、零法向和未编辑 target 前置条件均有实测区分例。

参考 verifier 与 solver 共享 helper，不能称为独立实现；手写见证及 Root 的直接 Fraction 检查提供另一路证据。此次最大实际 d=2、q=3、n=3、V=4，且不是这些最大值全部同时出现；不能宣传为已跑 d=128 或最大 API 规模。

外层源码为 create-only actual_v1、一次 fork/exec 和唯一 wait4 回收。保存终态是 wait_status=0、exit_code=0、reaped=true、kill_sent=false；观察墙钟 1.35505500599902s，远低于35s门。该正常路径的完整 child CPU 为 0.151809+0.112941=0.26475s，Linux wait4 最大 RSS 14,592 KiB。源码未知/终止故障分支没有由本组额外验证，不把正常终态当成对所有 outer 故障的资格。

正文 CPU 0.056977448s、墙钟0.998608156s 截止于最终 JSON 编码/写入/stdout 之前。I/O 快照 bytes_written=0 正是这个截止位置，不是“没有写出结果”；原件确有相同的结果文件和 stdout。计数 1,985 不含 GCD、Python 内部、hash、JSON、进程启动与退出；完整 child 时间已单列。

本组纯合成有理数据、五个身份值为 TEST_ONLY，占位 digest 不证明真实模型来源。没有建立 RNE/native margin、hidden/router 稳定、EOS、真实 owner/CAS、历史权重识别或总体泛化。有限组合枚举的最坏成本随约束数指数增长；这些小例耗时不应与大模型训练/编辑基线直接比较。

## 5. 审阅保存范围

READING_METADATA_V1.json 只记录本次元数据/身份核对、实际计数投影和零新执行。REVIEW_IDENTITIES_V1.json 给本次固定原件完整身份。未修改任何 source、actual、Root report 或分支；仅新增未引用的审阅对象。
