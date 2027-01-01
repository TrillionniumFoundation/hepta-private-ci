# 固定 20 案资格：工作和原件容量上界 V1

本文件是执行前纸面界。没有运行 fixture、序列化候选结果、Decimal、AST 或计时。数值算法、原 32-bit Fraction 输入门、P256 网格、ROOT_BITS=160、128 次 inverse 迭代帽均沿用原冻结包；上界不等于实测量。

## 1. 科学调用分开计量

10 个正例的完成点上限依次为 (1,8,1,3,1,0,2,0,3,1)，和为 20。P07 每点有两个内部节点，故总数学 backup 上限为 20+2=22。其余完成点各有一个内部节点。10 个拒绝都发生在 log/旧 inverse 之前。P08 的预算耗尽发生在首次旧 inverse 预留之前，但它已有真实叶 log 和两个 Phi 点所需的直接 sqrt，不能写成“算术 0”。

原 public 调用为 17 optimize+3 evaluate_at=20。Work 每个 public 调用跨所有 face 累计；外层将全部 20 个原快照求和。reserved 不超各原 limit，因此最粗跨调用预留和不超过 19×80000000+4096=1520004096。attempted 含失败预留，不能用该 bound 冒充它；原 attempted 逐字保存。原库 observed 计数另行跨 20 次作差求和，不清零。

每个真实完成点恰一次独立 evaluate，另有 5 个固定解析锚。reference 公共调用最多 25；内部 root 最多 22+5=27；每个 root 恰 280 次独立 h，因此 h 上限 7560。成功时检查 actual_roots=actual_backups+5、actual_reference_calls=actual_completed_points+5；失败时没有返回的内部参考计数保持 null。reference_checkpoints 只是回调次数，不等同 root/h 计数。

## 2. 旧库实际计数纸面帽

每个候选 backup 调用原 inverse 一次；原 inverse 至多两个 _inverse_point，各最多 128 步，另外一个 h(-4) 准入。因此至多 257 次 h、256 次 inverse_iterations。gradient slope 至多额外两次 cosh。每个非零 h 的 logcosh 含 cosh 的 80 项、log 的 128 项及三次 sqrt；每次 sqrt_bounds 记录两次 integer isqrt。

| 原计数字段 | 全任务上界 | 推导 |
|---|---:|---|
| inverse_calls | 22 | 完成 backup 总数 |
| inverse_point_calls | 44 | 每 inverse 至多 2 |
| inverse_iterations | 5632 | 22×256 |
| h_evaluations | 5654 | 22×257 |
| cosh_series_terms | 455840 | 22×(257+2)×80 |
| log_series_terms | 723712 | 22×257×128 |
| integer_square_root_calls | 34148 | 22×(257×6+10)+4 |

最后一行每 backup 额外 10 次 isqrt 来自两次 Phi 点 sqrt、一次梯度方差 sqrt、两个 tanh sqrt，共 5 个 sqrt_bounds。P08 在未获 inverse 预留前又完成两次 Phi sqrt，即额外 4 次 isqrt。零点短路只会减少实际值。新 log_probability 的 128 项使用新 Work 原语，未误计入旧 elementary.log_series_terms；by_kind 和 reserved 完整保留。

这些库计数不是全部 CPU 指令，也不含 JSON、Hash、磁盘、Python/Fraction 关系核查及宿主监督费用。实际 wall/CPU/host 费用由未来 transport 另记；actual_online_planning_fee=null。资格成本不被写成线上免费规划。

## 3. 同点记录的固定结构界

本 20 案最大 K=3、N=4、context=2、label=2。一个 Evaluation 重复展示根值/根梯度以及 N 个值、NK 个节点梯度，区间对象总数至多 1+K+N+NK=20。值端点在 [-4,0]，梯度在 [0,16]，均以 2^256 为分母；每个端点/宽度的十进制字符串至多 80 个 ASCII 字符。

Typed 包装后的单个区间保守限 512 B，故 20 个区间不超过 10240 B。点界、梯度中心/半宽、weights 等完整 ratio 使用原已证至多 512 bit 规范有理数界，单 ratio 按 512 B 计；至多 11 个 ratio，再加固定 ID、字段名和容器，整个 typed PointBound 保守小于 32 KiB。该界针对本固定结构；不是任意 MAX_NODES=7 问题的相同 wire 声明。

原固定输入仅 12 个 prediction Fraction、4 个节点、最多 3 个收费支持，以及短 ASCII IDs。逐字段展开捕获标签、元组/列表和 Case 字段，完整 typed Case 保守小于 16 KiB；非法 float 原字和 fees=None 更小。FIXTURES 的 20 个 Case 与各 INPUT 的重复合计不超过 640 KiB，另给 identity/deadline/容器留量。

正常单 case 返回最多 8 个完成 point 加 1 个 selected 副本；9×32 KiB 加完整声明输入、work、全目录和外层记录，保守小于 512 KiB。总完成点 20，最多 7 个正例 optimize 的 selected 重复，按 28 个 typed point 留量小于 896 KiB。其他正常返回字段及 10 个固定拒绝记录合计留 1 MiB 后，候选 RETURNED 总量仍小于 2 MiB。不是将每 case 的 512 KiB 上界乘 20 误作实际同时可达到结构。

CHECK 内 work、计数和类型元数据按每件 8 KiB；ENTERED 按每件 2 KiB。独立 reference 的 node/gradient 数量至多 4+3，Decimal110 字符串有固定有限精度；每组三件原件按每件 8 KiB，共至多 25×3×8 KiB=600 KiB。解析锚包含在这 25 组内。

源码/导入/资源/summary/seal/manifest 等普通 top 文件按合计 512 KiB 留量。入口将 bundle/output 根限制为 ASCII、各至多 1024 字符；固定相对路径少于 240 字符，源闭包有限，避免未声明路径长度放大来源记录。正常全量保守低于 5 MiB，8 MiB 总帽有余量；实际 inclusive manifest 与完整目录仍必须核实。

## 4. 失败原件和物理帽

候选和参考的原 first exception 保留 type/message/traceback；引用的原 error_record 将 message 限 1024 字符、traceback 限 8192 字符。即使按 JSON 最坏每 Unicode 字符 6 字节估计，每个 error 记录小于 56 KiB。Failure 至多保留 32 个 secondary，另外记录 secondary_seen/secondary_record_failed；不存在无界异常串联。

单个失败诊断按 32×56 KiB 加一个 primary、短 stage/state 与时钟留量小于 2 MiB。某个原返回或完整诊断若未能编码/写入，记录保存失败并继续保留首错，不能把缺失原件标为已完整。已写的 partial 文件纳入 scan 和 retained 总量。8 MiB 是正常固定计划的充分纸面量，同时是所有失败路径的实际硬门；不宣称任意外部磁盘/内存损坏时仍可完整保存一切诊断。

单件系统 FSIZE 4 MiB 保持原方案；逐字复用的 JSON writer 采用更严格 2 MiB。固定正常记录小于这个 writer 门。q_store 每次写前检查现有全部文件字节和新 record 字节，总帽 8388608；每件 put 用 O_EXCL/NOFOLLOW、fsync、close 保首错并 exact readback。容量不足即失败，不删除旧原件或缩小已要求的科学返回。

Manifest 的 bytes_including_self 通过最多 12 次十进制长度固定点取得。它不包含自己的 SHA，由外层原件索引提供。若 manifest 之后发生 stdout/close/deadline 错误，新 FAILURE 可能晚于 manifest；最终完整收取须以实际目录为准，不把旧快照伪装成最终全目录。原内容不可覆盖。

## 5. 名单与失败边界

20 案每案 4 件，共 80。固定 point caps 的和为 20，允许 point reference 文件最多 60。5 个解析锚各 3 件，共 15。top 白名单共 13（其中 FAILURE 唯一异常名）。因此全部允许文件名共 168；完整正常成功最多 167。实际提前闭合时少于上界，不能要求为未做的 reference 填空结果。

硬 FILE_COUNT=192，目录附加上界 64；实际固定布局目录不超过 33。q_contract 的 reference 名单按各 case 自身 cap 生成，P06/P08 没有可用 reference 文件名，不能借通用八槽增加参考。所有文件只有新固定 JSON 原件；不生成媒体、模型、数据库或二进制候选输出。

候选 seal 恰含 84 件：80 个 case 原件，加 FIXTURES、IMPORTS_CANDIDATE、SOURCE_BEFORE、RESOURCE_BEFORE。seal 本身另计。其后最多 75 个参考/锚文件及 7 个 top 收尾文件给 84+1+75+7=167。科学输出 8 MiB 不包含外层 RUN/receipt/两流/归档；Runtime 必须另绑定并完整计容外层，不能直接沿旧 belief28 的 111/125/128 名单。

## 6. 期限与可用性限制

Science 为 240 秒共享绝对 deadline；cleanup 最多 30 秒且不越过 started+270；外层 300。旧 inverse/cosh helper 仍是有界的原函数，Runtime 需完整进程树硬监督。合作式检查和纸面操作帽不保证任何环境都能 240 秒内完成，超时保持失败与实际 partial，不自动重跑。

本文件所有数值为纸面常数和固定结构计数。实际计数、容量、耗时、误差比较结果须由唯一未来 RUN 的完整原件填充；本源码交付不产生任何成功科学声明。
