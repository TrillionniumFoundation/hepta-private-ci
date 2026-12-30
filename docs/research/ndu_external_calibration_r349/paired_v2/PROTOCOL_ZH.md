# 保存数据再分析：固定入口、范围和失败边界

状态：SOURCE_ONLY_UNEXECUTED。仅三件新 Python 及固定 CONFIG；本文件不是 H 请求。Root 可在完整源审后用本地隔离 Python 执行一次；本次作者未导入或执行新模块，未跑新界、测试、样本、科学、H。

## 入口和数据

完整入口 source/reanalyze.py，两个位置参数为 CONFIG.json 与 CONFIG.output_path。LOCAL_INVOCATION.json 固定全部绝对路径，Python -I -S -B；源码只显式加入已固定 sibling 目录，所有实际 import 均为标准库或两件已固定 sibling 模块。没有 import 旧 calibration/simulator/reference/enclosure，没有网络、subprocess、PRNG、模型、Torch、BP、求根、优化器、平方根或超越函数调用。

CONFIG 包含原 archive 路径、whole pin、500 个明确 member 名称/大小/hash、三源码 pins。archive 只读，全部成员常规文件、单件≤1MiB、总解压≤3MiB；程序不 extract 到文件系统。逐个核对新固定清单和原 ARCHIVE_INDEX；不同归档或缺件即失败。

完整108个 raw 文件只用于读取原 indices，不生成新 draw。全部108个 raw 均做完整 shape/hash 与一次直方图；其中36个 train 直方图随后不用于拟合；72个 calibration 直方图用于原矩接合；144个已保存 critic/action 组合重构原精确 sample sums/second moments/mean/variance，与原字逐项接合。每个 critic 既核 binary64 word，又核 exact rational。baseline 必须是 train 冻结的同一固定 action。

完整支持和费用读取原 LAW 的 outcomes/cost/terminal，true count 字段显式丢弃，不进入新概率集合。原任务 full-support 原义不变。后继概率集合只来自旧两个 critic 的保存均值/二阶矩置信约束。读取归档字节时当然覆盖历史真值文件；新界形成阶段不解析这些真值，四个 BOUND 及 ALL_NEW_BOUNDS_FROZEN 落盘后才解析旧 true-comparison 进行独立保存结果核对。这是已观察结果之后的新方法，不能据此声称历史盲测。

## 固定有限菜单

- seeds39001/39002 × n64/4096，全部四份原 policy；不重新选择动作。
- 原144行校准矩、108 raw/158976 bytes；0新样本。
- 每batch2策略×6状态×2原critic的有理传播，24个 anchor 记录、四batch共96个；24个root/action概率集合共96个原矩约束。
- 每batch6状态paired差，全部24状态差；共8个根的 old/local/paired/combined 下界。
- 最后只读原48个真实policy-value区间与8个true-difference区间；没有新 true backup、inverse、参考求解。
- 所有原负结果和新负/不确定结果保留；adopt=false。所求仅是原固定策略值差，不是 V*、训练收益或自然媒体质量。

四个结果下界在同一旧 E0 条件下有效。程序不构造新 centered-Hoeffding event，不用样本极值定支持，不将 calibration-selected policy 当独立固定政策。大状态/逐层独立校准只在正文作为未来方案，本入口未实施。

## 资源

本地总外层 wall 上限要求60秒；作者不发 H，Root 的实际调用者负责此外层界。进程设置 CPU≤60秒、地址空间≤512MiB、单文件≤4MiB，55秒 SIGALRM；postprocess逻辑checkpoint45秒。输入archive两次物理read共802794B，解压2684716B，source/config读取合计仍在8MiB计划内。无任意目录扫描。

新共同 Meter最多2,000,000个逻辑事件/原index，已保留有理数与输入整数≤4096bits。它不声称计量每个Python指令、Fraction约分或临时乘法的CPU操作；系统时间/内存限额独立生效。输入数值已由whole pin固定；源码在有理操作后对所保留主要结果检查位数，不把这个描述成完整raw-integer trace。

输出新目录 create-only。预计正常8个JSON：RUN_STARTED、4个BOUND、ALL_NEW_BOUNDS_FROZEN、SAVED_TRUTH_AUDIT、RESULT；单件≤4MiB、累计预留≤16MiB，不拆分超限输出。源码/输入首末按相同绝对路径、hash与metadata核对；不称原remote metadata在本地副本仍相同。

## 失败

输入/identity/shape错误、时间/位数/IO超限停新依赖；首异常对象和 traceback 保留，独立最后archive/source读仍尝试，后续异常另列。os.write循环处理短写，fd关闭一次，不重复可能已经被关闭的fd。输出尝试先登记，已有部分文件不删。

条件区间为空记 BoundInconsistency，保该batch失败，继续互相独立的其余固定batch；不会用真值补边界、重采样或更换半径。最终 complete 表示程序流程收口，不意味着每个条件数值界通过；bound_rows_complete、各status/原event独立记录。

RESULT 的 output_snapshot 排除自身和其后 summary 尝试，首错可能发生在最终保存或stdout阶段；这种后发错误不回写已保存 RESULT，而由原进程失败/trace与已存在文件保留。严重进程中断、内存耗尽或文件系统失败不保证完整RESULT落盘。未发生的操作不能标 completed。

## 当前静态记录

三新模块仅做AST parse、imports与固定输入字节核；没有运行函数或mock。一次本地打包断言把499原件的2373984B错当含index的总量，已保留STATIC_BUILD_FAILURE_001；正确总量为2373984+310732=2684716B。该失败不是原科学失败，也未启动新再分析。

uniform extension的两处文字勘误另有e991e363… immutable继任，原1d040不改。本脚本没有actor迁移路径，也不计算U15样本量。
