# 共享 B49 最终 caller 与资格接线静审

## 结论与所审对象

对不可变副本 `source_review_v1/` 的 caller、阶段控制、I/O、来源绑定和资格接线，**未发现新的执行前源码阻断**。此前提出的返回计数时点与 `/proc/self/maps` 读取上限两项已落实。当前两协议仍是 `DRAFT_AWAITING_REVIEW`、`execution_authorized=false`；本静审不把它们当成已执行，也不代替 ROOT 对唯一事件的授权。

审阅基准为 `REVIEW_INDEX.json`，3,908 字节，SHA-256 `56abbef220a2fbde33abfc0b542acf3193dbcb9c2d2d55c77ffb2f1ae1e2c58b`。已逐字核完 24 源、144,872 字节及两协议的长度/SHA；两个协议的 `source_files` 均与该索引完整相等。synthetic 协议为 6,513 字节、`3e83130db16bf3c18641b479c867dcaa2bcec449af637704a853f61668db014a`；real 协议为 7,051 字节、`e440cf95704b49a96791c51245da0fa6fb75621473374af1272d84f70d738de5`。

完整读取了 controller、phase entry/tasks、资格验证器、闭合 I/O、保存输入绑定/读取、实际 producer、数值 profile、launchers 和原 AST 源；并核对此前已读的数学模块及全部固定源身份。八条来源记录中七源保持原字；`numeric_profile.py` 是明确记录的 I/O 修订，不能称八源全部未变。已从原 2,340 字节 preimage 独立生成 diff，恰等于保存的 2,485 字节 `NUMERIC_PROFILE_IO_ONLY.diff`。六份文档/准备记录 pin 与 input-index 的完整原字 hash 也核对通过。

本次没有导入任何目标模块，没有运行资格、求解器、模型、head、BFS、DP 或 PMF，没有打开 533 件研究载荷。input-index 仅核文件身份，没有按其路径读取真实数组。`qualification.py` 由本审阅者编写；因此这里审的是其在他人 caller 中的接线，不将资格算法本身冒称独立第三方审阅。其算法仍须 ROOT 独立源审。

## 1. 合成资格确实先于真实载荷

合成入口只接收 RELEASE 与空 `previous`，不读取真实 input-index；数值环境资料与全部源先核字节身份，再建立关闭的读取域。合成模块集合没有 `saved_inputs`、`phase_tasks` 或实际 producer。资格的 `source_bytes` 参数虽被传入，但固定源明确不使用它，0 head 的口径成立。

`QualificationFailure.partial_report` 被 phase entry 放入失败 RESULT，保留意图、返回和异常计数。目标函数一返回就先把 `ledger.target_returned` 置真，再验证 schema/完成条件；因此“函数已经返回但 observer 拒绝”不会被记为未返回。异常不会释放真实阶段。

真实 controller 在创建三科学子进程之前调用 `verify_qualification.verify`。该门核原 qualification H 的 durable exit0、完整同步日志、未超时/取消/截断，核旧协议和当前协议的全部源及资源完全一致，核通过结果、seal/result/profile 连接，以及前后完整数值 profile 等于原 profile。真实协议中的资格身份目前为 null；正式派发前必须填入唯一实际成功资格的 protocol/result/seal/profiles/terminal/job 身份，不能用预期结果填充。

## 2. 真实输入与原教师轴

prepare 的 `bind` 先开放恰 12 份 metadata，复核原预检和原参数恢复的完整 H 终态，绑定原预检 protocol/index/aggregate、193 项原输出 manifest、原 B49 seal 与实际父/参考 body。它只接受 `filtered_direct_belief49`，没有切换 raw teacher 或 Q147 teacher。

177 个世界的 ordinal/output_name/case_id/group/split/state/support 轴逐项连接；三个研究角色固定为 H48、父 Q6、已保存支持报告。原 teacher/own 引用只用于 identity join，不重新开放原动作数组或 own 图。原 parent-body、original numeric-profile 与先前已验证 producer 的绑定继续存在。全部轴及 533 件/21,451,286 字节总量通过后才开放这些载荷路径。

后续 `load_records` 从已保存支持报告取原正支持序列，核根、顺序、计数、原 H/Q/teacher/own 引用；逐支持行核 hidden、固定 Q0..Q3、key 原字和 legal mask，再构造 exact Fraction 特征。它不重做 BFS，只对这 1,236 条支持行检查有限性/界限，不能宣称重新检查全部 76,984 行。

## 3. 三个独立阶段与仅一次候选

三个子解释器先创建并等待 stdin；源/data 不会因创建进程本身就开始科学处理。controller 完整接收某阶段日志、观察 exit0、读回 seal 和每个输出成员 SHA，并验证 manifest、RESULT、profile、资源快照及后续工件属于该 seal，才释放下一阶段。失败或未知不自动重试。

分支保持固定：零等式模满秩且存在提交教师时，只报告理想 logit 族排除并明确 CANCEL solve/actual；满秩但没有提交教师时只产生唯一理想零参数；其余情形恰一次原固定 QP。模秩不足不当作有理数秩不足。没有第二素数、第二 solver、半径扩大、缩放修复或候选择优。

唯一参数点先序列化为实际 F64 原字，检查有限性、147 保护字及原球。内向充分线性行检查单独保存；协议明确允许实际字门通过的唯一点进入 actual，即使内向行未全过。这个分支不把充分强化的失败冒充原开放问题无解，最终动作结论仍由实际 producer 决定。

actual 从封存工件重读同一 parent/candidate/H/Q，并再核参数字门。完整 1,236 条父 Q6 及动作先复现、保存并 fsync；任一父不一致都返回 baseline-mismatch，不调用候选。仅父门全过才运行最多另 1,236 条候选 head，检查全教师支持动作和固定 Q0..Q3 原字。`CachedProgram` 的 original out、sigmoid 和完整 Q AST 保留，只将已保存 hidden 表达式代入；没有重建 encoder。

若全部通过，复用的范围只限同一固定 own-law/初态/合法动作/费用/终止/收益与教师正支持上的 PMF。它不是新分布验证，不自动继承另一实现的前向费用，不构成概率校准、全网络等价或经济 NDU 提升。原代码保留 `production_NDU=false` 与 `actual_F64_family_excluded=false`。

## 4. 数值环境与 I/O 修订

最终 phase entry 为 16,367 字节、`d3e150d86b5f9fc67fecf7ca5409ed0857102d6493ec8b76b26a8506f21c4a71`；controller 为 16,354 字节、`9acbe50dd31239e2972c81cbd9f9e15c45e3ee1de842684ae205b7411b201316`。返回计数修改在两条实际调用路径均已落入执行顺序。

新的 numeric profile 为 3,388 字节、`a4217ef8e2b3802242cdc66ab446438d764a1c382bf698d02c92859e0f8ee6c8`。每次 maps 读取最多请求 1 MiB+1，并对超限拒绝；BufferedReader 的有界 read 与此前单次 `os.read` 后误判短读不同。运行库哈希按实际 fd 完整读、核 EOF、前后 stat 和 SHA；每件 64 MiB、总预扣 256 MiB（含 EOF 探测）另列，profile 返回字段未变。

预哈希路径检查与 profile 本身的 maps 读取均入实际 maps 字节计数。二进制预扣、实际完成、maps 和研究 I/O 分列；运行库导入的所有物理 I/O 并未声称全被该计数器覆盖。六个线程变量、实际 OpenBLAS 一线程、FE_TONEAREST、渐进下溢代表点及前后完整 profile 比较均保留；这仍不等于对所有浮点运算的全域误差证明。

## 5. 资源、日志与失败的准确口径

prepare/solve/actual 的进程 CPU 软硬界为 40/41、15/16、15/16 秒；controller 在创建子进程之前是软 5/硬 41，SIGXCPU 默认致命，之后降为 5/6。不能把创建前硬帽称为 6。全链另验父加已回收子 CPU 不超过 75 秒；79 秒只是三个子硬帽和降限后父硬帽的和，并非所有阶段同时具有该总硬限制。

三个子阶段按顺序运行，60/25/25 秒局部墙钟不能叠加放大全 controller 100 秒。外 timeout/H 原约束另层保留。每进程 AS 768 MiB 不等于实测总 RSS；H 的资源请求是否实际落实仍须原正式回执核验。

子 Writer 在写入前检查单件/阶段输出，保留 512 KiB 终末空间。父以流式方式限每子 stdout+stderr 64 KiB，溢出只存前缀并拒绝“日志完整”。总体 32 MiB、父控制与日志 8 MiB 是终末全量验收；不把事后 `rglob` 计量说成共享目录写前硬预留。阶段与父在最终 stdout flush 后仍检查时间边界，正式通过还要求原 H durable exit0 和完整日志，不能只凭较早写出的 `complete=true` 工件。

失败清理限当前持有的 Popen 子进程组，并给直属子设置父死亡 SIGKILL；程序没有重放历史 UNKNOWN 的路径。关闭 I/O 是 Python 审计钩子，不能称原生安全沙箱，也不能把显式 Fraction/模工作单位称为全部 CPU 算术指令。异常可能只留下部分日志/工件，源明确拒绝完整成功，不能据失败或资源拒绝宣称可行集为空。

## 尚未发生的事项

本记录不声称合成资格已 PASS、不声称零等式将达到 rank49、不声称已有候选或收益，也没有替 ROOT 派发。未增加任何可选测试、参数搜索、真实样本或数值事件。
