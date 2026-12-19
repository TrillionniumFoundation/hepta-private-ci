# 联合子树：唯一执行入口合同（候选，未执行）

状态：仅编辑、逐字逆差、JSON/字节身份与闭包检查；未作 Python AST、import、LP、CDF、actor、RNG、原模型或 H 执行。
首次执行由 root 审阅后独占触发。既有 coarse、TTT、1D 三次实际 inconclusive 原件保留。

## 1. 固定对象和输入

本次仍为原 lambda=500 候选、原 heldout16、原网格、原风险和费用。
不声称 shared85 Bellman 最优，不重新训练或挑种子。
19 个只读数学输入合计 5,237,853 字节：原 result + 16 prompt、已完成 TTT result、已完成 1D result。
输入身份来自 INPUTS_JOINT_SUBTREE.json：
e4bc4bff71080471953ccda467009932ab7c0b1d；
SHA256 231d5cde98c9807eb1385f839534bf48ffc299a1db7ed2d7fe91241bd1a2e4ef。

原16 prompt 和粗结果只从
/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-coarse-partition-20261217-v2/run_01/calculation
读取。TTT、1D result 分别从其原 v1/run_01/calculation/result.json 读取。
每一输入均同次读 bytes → 核 SHA/Git/大小 → 保存原字节快照；结束后再次核原件和快照。
不写入任何旧任务目录。

## 2. 冻结源码

数学 helper 4eb7b4df4187450ee33bcc2cba5e43205ceb1975；
主入口 da858e44d490253aac21a280be34e4001faeae6f；
证明 61bcefed077c3d487dd91ee072ae5c8d76c3bb7d。
数学/API 独审 031781cf1306b64e176081b7340c3b1645fa62a0；其范围不包含新 runner。

bounded_runner.py：03dc2bef89c8fe4bdf2066a3cbfd216f0fa5a261，
SHA256 29cf0c5d6b2508ee61b3e67893e0d56425aba5e5900139a9b222b0ee4bb94b6b；
stage_sources.py：bfc715545522eb8d94cb609057c3df9ccfc5be97，
SHA256 3953438a8968bc2e5fb5aecd747e74717f46ca69b347c6886b1d57d2bf0595fe。
manifest.json：7a560fc4115c03ddc47e76fa74b114b3c82940a3，
SHA256 673a9dc78733ab24e4c8b7ce3d7588b9611219afd2ca49f51b55dbf516d169e6。

manifest 精确绑定 11 个源文件、165,462 字节和 4 个各小于 64 KiB 的 base64 包。
7 个数学模块按依赖次序从同次已核 source bytes compile；原 evaluator 只留档，不载入。
strict_intervals 载入后、partition_rows 载入前，将 normal_cdf_details/normal_cdf 替换为计数并拒绝的 guard。
未声称存在额外 KernelRow guard；新 core 的缓存调用链已静审，旧 flat-row 方法显式拒绝。

## 3. 固定工作与原始输出

16 prompt × 28 树接口 = 448 次；896 个精确最值、22,176 叶、27,216 节点。
读取原 12,208 CDF 缓存条目；重组 9,216 count-gap cells，计算 1,088 个缓存行 image exp。
“0 新 CDF”不表示“0 数值运算”；固定 payoff 和 image 指数仍以原有向区间模块求值。
无新网格、物理行、actor、RNG、训练或 TTT 全门重跑。

每个最值保留所有叶和内部节点的实际精确质量：prepared bound L/U 或显式字典索引 I。
字典保存精确有限十进制词；root mass、objective、约束和完整分配 SHA 一并保存。
每 prompt JSON 上限 64 KiB，精确词字典 32 KiB；不因容量不足删掉证书。
runner 核完整编码、字段、计数、原件绑定和同量嵌套；不另解 LP，不冒称第二数值实现。
任何 prompt、身份、分配、容量或截止错误都使整次失败并留部分原件，不自动重跑。
accepted/statistical_acceptance 始终 false；即使理想实数界判号，也不回填原训练接受字段。

## 4. 资源与进程范围

完全沿用已实际通过的 1D 入口资源主体：
父 whole wall 60 秒；子 CPU soft/hard 30/31 秒、RLIMIT_CORE=0、nice15。
观察父/子 RSS 峰值之和不超过 256 MiB；这不是 RLIMIT_AS、cgroup 或 CPU affinity 硬隔离。
五个数值库线程环境变量设 1；该子任务本身为串行标准库。
Mac /usr/bin/python3 3.9.6，-I -B，不使用 -O。
父传剩余 duration，子按自身 monotonic epoch 重建局部 deadline；
父原 START+60 始终决定成功，子重基不能延长它。
无论 leader 是否退出，都验证自己创建的整个进程组消失；失败最多共享 2 秒清理。
源快照、原始输入读取/哈希、输出验证、inventory、receipt 和最后 stdout 都在父成功截止内。
每一日志 64 KiB，最终出版后的截止/RSS/总大小继续检查；越界仅能发布失败状态。

新 TASK 内全部保留文件（incoming 包、stage、源、快照、输出）总上限 2 MiB；
19 原始数学输入快照 5,237,853 字节单列排除，其字节仍真实保留。
沿用 child 原 1 MiB payload 门，并为 result/receipt 预留两个 64 KiB；
启动前继续预留 1 MiB child + 七个 64 KiB 最终元数据。
固定 stage 布局的启动前静态上界为 568,024 字节，原门槛 589,824，余量 21,800。
该估算仅含冻结文件与成功 stage receipt；provider 日志在 TASK 外。
真实 runner 仍扫描全部 TASK 文件，不能把估算当实际已通过。
本合同、独审、逆差说明作为 Git 元数据保存，不额外复制进 2 MiB TASK。

## 5. 调用顺序

新 TASK：
/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-joint-subtree-tightening-20261217-v1
仅 create-only stage_sources.py 和 incoming/manifest.json + 四个 bundle 先到达。
stager 自有 10 秒、每文件 64 KiB、整体 stage 1 MiB 合同；成功后才考虑首次计算。
输入目录必须是原实际保存的普通文件；不能为满足身份用重算结果替换。

stage 命令参数：
--manifest-sha256 673a9dc78733ab24e4c8b7ce3d7588b9611219afd2ca49f51b55dbf516d169e6
--stager-sha256 3953438a8968bc2e5fb5aecd747e74717f46ca69b347c6886b1d57d2bf0595fe

首次 runner 参数：
--manifest-sha256 673a9dc78733ab24e4c8b7ce3d7588b9611219afd2ca49f51b55dbf516d169e6
--runner-sha256 29cf0c5d6b2508ee61b3e67893e0d56425aba5e5900139a9b222b0ee4bb94b6b

实际从 staged/bounded_runner.py 启动；它只创建一个 run_01 和一个计算子进程。
不会由本稿触发执行、更新 Git ref、重复旧门或扩充 cohort。
