# 策略 cells 与固定 law 增量 DP：18 个新增合成功能例

状态：完整 SOURCE_ONLY 冻结准备；目标模块没有 import、没有调用。仅做 AST 与字节核验。请求等待根审阅；本文件不授权执行。

## 1. 封闭范围

本次只检查新 `exact_affine_policy_cells.py` 与 `exact_incremental_fixed_law.py` 的新增行为。两个目标文件逐字等于根已全文审阅的 v1 源；已资格的 `f32_coordinate_interval.py`、`rational_f32.py` 只是其现存依赖。原 `frozen_value_core.py`（b98f3c44…1314）逐字作为独立完整 DP 对照，不修改其 recurrence。

不读取原 177 世界、H48/raw50、任何模型或实际价值；不运行旧 25 项 RN32 和旧 18 项 rank/ball 资格。下列 DP 都只针对冻结的 4 状态合成图；结果不是模型质量，也不能证明 NumPy/BLAS 单调。

## 2. 完整固定用例

`LITERAL_CASES.json` 保存完整原字 fixtures 和预期，不调用目标算法生成预期。12 个策略例加 6 个 DP/拒绝例固定顺序恰好一次。

|序号|固定例|必要行为|
|---|---|---|
|1|READ 被 mask 屏蔽|只取合法固定动作的 first maximum|
|2|仅 READ 合法|完整有限 F32 域仍只有一个策略|
|3|零斜率与 WAIT 并列|先索引 WAIT 胜出|
|4|零斜率与 REPAIR 并列|READ 先索引胜出|
|5|正斜率跨零|严格 tie 在零仍保 WAIT|
|6|负斜率跨零|下降方向边界与前例相反|
|7|两条相反斜率共享实数阈值|零点单独 cell 不得遗漏|
|8|同 rank 两条切换|两状态在同一事件组原子应用|
|9|最小 subnormal 一半阈值|不可表示实数阈值映射到相邻 rank|
|10|有限 F32 两端和零原字|不枚举全域；新封装保留原 ±0，否则 +0|
|11|只有零 rank|singleton 域仍完整保存|
|12|固定非 READ 动作并列|先从常量动作按 first index 定竞争者|
|13|后继变化及其反向事件|增量整向量等于原 full DP；逆向恢复 seed|
|14|根和后继同组变化|全部 policy 更新先于任何新 recurrence|
|15|全合法边闭包的保守祖先|多算的根允许值不变，不得错改其他状态|
|16|两个 world × 两个 law|4 个可变缓存独立；未受影响的世界/日记不变|
|17|1:2 非二进质量与零质量边|独立归一化精确分数；零质量不创建祖先依赖|
|18|过期前驱与反向边拒绝|后一个 stale 项不能导致前一项部分写入；错误图不运行 DP|

12 策略例包含 14 条 affine row，预期完整输出 20 个 cell、9 个状态 switch；3 个 signed-zero wrapper 检查属于新的 API，未调用旧资格用例。阈值只存在于这些手写合成数，非模型阈值。

全部合成 law 是 4 状态、6 动作；原完整 core 独立执行自己的质量归一化与固定策略 recurrence。新 backend 的输入 adapter 从同一原 literal raw mass 独立构造 Fraction。对每个 seed 及每个更新后完整 4 状态向量，同时要求等于字面预期及原 core 的完整 DP。没有只比较根或只比较自身第二次计算。

## 3. 预声明工作量

成功时恰好 9 个新 backend full seed DP、10 个增量更新；新 recurrence 共 54 行、46 个边项。原完整 core 恰好 19 次 full DP、76 行。共验证 9 个合法合成 law；额外一条 backward-edge 只进入预检后拒绝，故新 law intent 为 10、成功 return 为 9。

增量祖先处理 18 个顶点、检查 8 条反向边、应用 13 个策略变更。另 2 个预声明 ValueError 是第 18 例的成功判据，不是丢弃的失败；两次拒绝的原错误文本保留。实际若任何计数不同即整体拒绝，不在执行中修改预期。

所有 partition 的 query 总量上限为 512，阈值二分总步数上限 448，每条最多 32；这是合成功能操作数，不包装成 1 次真实候选。RN32 和球区间旧测试不重新运行。独立 full DP 对照的工作也完整计入，不声称增量检查零 DP 成本。

## 4. 单次资源与失败处理

同一个已固定 Python 解释器，以 `-I -S -B` 启动唯一 `run_qualification_once.py protocol SHA`。CPU soft/hard=5/6 秒，模块 wall=15 秒，AS=256 MiB，单文件≤1 MiB，NOFILE=64，core dump=0，CPU0、nice15。无外层重试或第二 child。资源是本次独立小功能资格，不借用旧科学任务的预算。

创建独占 execution 目录后先保存 STARTED。所有 case 的 STARTED/COMPLETED 及内部 DP 日记逐条 append、flush、fsync；最多 512 条事件。完整 stdout/stderr、每例原观察、所有内部操作数、RESULT/TERMINAL 与失败 traceback 留存。失败保留已完成与未知前缀，不自动再次执行某个 case。SIGKILL 等不能生成终态的情况由外部工具观察据实记 unknown，不以静态预期补完成。

Python audit hook 拒绝网络、子进程/exec、ctypes 动态加载、模型/SDK import；读取只允许实际 8 个固定源/fixture、协议、解释器、标准 runtime 与本次输出。没有账户、云端、registry 或当前 H/V 的输入路径。真实 profile 使用 os.uname，不调用可能启动子进程的 platform.platform。

成本报告为本进程 CPU 快照、模块 CPU delta、模块 wall、maxRSS。该 runner 没有调用 wait4；不能将这些快照标成 wait4 CPU，外部工具 wall 是另一个范围。

## 5. 通过边界

若未来恰好 18 例完整通过，仅表明所冻结源码在这些有限合成例中的实跑结果。它不证明实际 H 的 source identity，不证明整族实际 BLAS 单调，也不证明 e6e85 价值改进。真实一维优化仍须另冻结 objective/law/保护/完整当前捕获与数值语义，且必须另审执行合同。

当前方法及请求是 SOURCE_ONLY；本准备没有启动目标模块、合成 DP、真实 Actor 或任何模型候选。
