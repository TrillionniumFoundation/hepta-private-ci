# Hard-budget 分层结果的独立保存状态审计 V2

## 1. 本候选状态与范围

本目录是独立 V2 源码候选，尚未导入或执行；本次准备只读取源码、固定文件身份与保存的执行元数据，不解压状态数值、折叠 atoms 或运行原 solver、新 DP、采样、actor、模型。根审阅、实际发布并另行授权后，才唯一执行 V2 保存数据审计。margin 分析目录及其冻结文件完全不参与本候选。

V1（科学 publication `ceccf3ef5158a19b1f812ae49171f4d4308fd007`，执行 publication `87546bde92435b1ba07388b946d8af345a50d074`）已经唯一实际运行：工具 `f3b31f` exit 1、Popen.wait 1、非超时、最终 ECHILD。它在来源门错误地要求整个 outer identity 前后相等，尚未进入 moments、状态或比较复核。完整失败原件和冻结源不改。V2 修正的是固定身份与动态加载观测的范围；不是把 V1 改写成通过，也不改变任何数值阈值、DP、moment 或成本算法。

审计者不是 `compare_stratified.py` 的作者，独立实现采用“固定已保存终点，反查所有合法末层数量”的组织；但审计者参与过上游 saved-cost 后处理。因此仅称此 solver 的独立实现检查，不称整条研究的作者独立复现。旧结果正确与否由未来审计得到，当前不预填通过。

原实际分层运行的 publication 为 `c051d6ee2ef715b163343b3dc00988341c903c8f`，科学 freeze 为 `aac9b5a76836b0874d309555e6963f9a42f56c8a78a2459fbdca1d63812d1079`，执行 freeze 为 `3cab736bc2c7a0b2ce59b699b772c5e3f13b6f2c735a5aabaaf7a956c02e667b`。原 [固定科学源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c051d6ee2ef715b163343b3dc00988341c903c8f/research/ndu_completion_20261219/stratified_mlmc_hard_budget_20261221) 只用来了解格式与固定合同，候选不会导入它。

## 2. 四根输入、真实退出和字节闭合

`INPUT_BINDINGS.json` 绑定四根完整文件集合：run_v1 13 件（12 payload 加清单）、science_execution_v1 14 件（13 payload 加清单）、原 nonlinear MLMC run 11 件、原 saved-cost run 13 件，共 51 件。后三类旧数值文件只读；输出必须是另外一个从未存在的目录。四根的所有顶层和嵌套 MANIFEST、实际文件集合及 SHA 均在审计前后校验，不仅核几个摘要。

新分层 run 的完整清单 SHA 为 `22f990ce497db2e24a7535025ab0c476d1ade61a446e69e644d9edbebba0c86d`，实际 execution 清单 SHA 为 `1c3f4b3778b6fe4a3e54179724a79f20219c518e037e7adc597a631c87c04eea`。DP gzip 为 1,484,872 B，SHA `0be2d77fe2cf06e68138784270ddea048e03dc337c776cdff5a7a822e454dd81`。

真实外部工具初始记录是 chunk `5b4d2a` / session 6794，终态 chunk `195ec4` / exit 0。审计核实际 REQUEST 与 ACTUAL_EXEC_REQUEST、原始 terminal/poll、独立执行 receipt、真实 child wait 和 stdout/stderr；不能仅用 intended_exit_code 或内部 passed 来宣布退出。原 Owner 的九事件必须完整，包含 WNOWAIT 观察、持有未 reap leader 的组所有权、实际 Popen.wait 0、最终 ECHILD 与空 observed。

原 outer 的 `identity_before.frozen` 与 `identity_after.frozen` 七项身份组必须完全相等；它们不是七个文件。保存记录中的 runtime 819、inputs 38、science 4、execution 4 与另外三项单文件身份分别核其结构。原 outer 源码本来就比较这一 `frozen` 部分；V1 错把另一个 `loaded_runtime` 动态观测也包含进了相等门。

V2 额外固定本次已保存观测的精确增量，而不声称这是原执行的一般动态规则。所有已有 module origin 必须不变、不得删除；新增 module 名称及路径必须恰为 INPUT_BINDINGS 中从原 AFTER 提取的 12 项。mapped_files 无删除、新增恰为绑定的 4 项。每个前后 module 路径须属于原冻结 runtime 或原两执行 Python/Owner 的固定源码路径；每个 mapping 须属于原冻结 runtime 或固定解释器。三项项目源码的身份再与原 frozen execution/owner 对照。不存在“任意后导入模块都允许”的规则。此增量只是一个固定历史的范围检查，不是未来运行环境白名单。

当前审计不再次调用这 819 项旧运行时文件：它核保存身份与实际退出，并为自己的标准库声明另一份 65 文件闭包。原 inner 的 119 个身份及 source/publication 必须一致；用于重算 moments 的旧 run/cost-run 文件须与这些原输入身份相同。其余真实退出、清单和来源条件保持 V1 合同；逐条件静态范围审查另存审阅目录，不把源码审阅当成 V2 实际通过。

## 3. 保存 moments 的独立复算

固定五 profile：affine、quadratic、cubic、reciprocal、entropic；固定 p∈{1/4,1/2,3/4}。完整读取已保存的 154 cases、1,840 atoms 和 835 passed checks；不运行这些 checks 的原科学代码。仅将既有 1,815 个 level atoms 折叠为 15×5 层 moments；其中 1,215 个 fine 引用是同批数据的重用，不能计为新样本，其余 25 个旧反例 atoms 保留在完整文件闭合范围内。

每层只从已保存 probability、fine、coarse、delta 折叠 mass、mean、second 和 variance。检查 probability>0、mass=1、delta=fine−coarse、支持数量/合法 counts、原 case moments 及保存 LEVEL_MOMENTS 全部相等。不重新枚举二项原子、计算原 profile 函数或产生 RNG。

固定 c=(1,2,4,8,16)、r=3/8、a=Σₗ(1−r)rˡ=32525/32768、C=Σₗ(1−r)rˡcₗ=3905/2048。用已保存五层量独立复算共同 finite t4、fine 二阶矩、cap 二阶矩和三种旧对照；条件截断的二阶矩为 aS、期望调用为 C/a。还核原 saved-cost 的完整 15 行，包括有号差、比值、零分母和条件化恒等式，不筛选不利 profile。

所有科学数值以规范 Fraction 字符串解析；不接受先转 float 的近似，也不用舍入容差。有限目标偏差和与旧 infinite target 的共同偏差都保留，不改变比较目标。

## 4. 76,035 个保存状态的局部 Bellman 检验

每个保存状态为 (profile,p,j,b,V,n,predecessor_cost)。为每个律建立的仅是已保存行的索引，不是另一张经过优化计算的新 DP 表。根状态须为 j=−1、b=0、V=0、n=空。层 j 的已保存 exact-cost 集必须恰为 b∈[Σᵢ≤ⱼcᵢ,1024] 全部整数，不能缺失或重复。每律 5,069 状态，15 律合计 76,035。gzip 全部读到 EOF/CRC，并累计展开字节与原报告相等。

先对每行检查正整数配置、成本 Σcᵢnᵢ=b、方差 V=Σvᵢ/nᵢ。再读取其保存前驱，核 predecessor_cost=b−cⱼnⱼ，前驱配置恰等于 n 的前缀，且 V=V_prev+vⱼ/nⱼ。这提供一个确实达到保存值的合法见证。

随后固定该已保存终点 b，逐一检查所有合法末层正整数 m；前驱是保存表中的 (j−1,b−cⱼm)。必须有 (V,n)≤(V_prev+vⱼ/m,n_prev附m)，按 Fraction 方差先比、相同方差再比整配置字典序。合法前驱集合全部检查，无 beam、抽样或剪枝。

归纳证明是独立的：根状态正确；如果前一层全部保存最小值与字典序均已检验，当前合法见证给可实现上界，全部候选不等式给不高于任意合法配置的下界，两者相等。审计不更新任何保存 V，不创建新的最优值；预计算 vⱼ/m 只是候选算术缓存。局部候选检查计数须与原 transitions 相等，并保留 8,000,000 硬上限，不预填它们已通过。

未来审计会实际进行上述有理算术和所有候选比较，其 CPU 工作不是零；“不新解 DP”只说明不再次生成最优值表。该检验成本也不是估计器采样成本或模型推理性能。

## 5. 全部 75 行四方案和负结果

预算固定 B∈{64,128,256,512,1024}。对每个保存的 stratified 选择，检查其确实是保存末层状态，并对所有 b≤B 的保存末层候选核 (variance,cost,allocation) 顺序不等式。由此验证最终方差最小、相等时较低实际成本、再相等时配置字典序规则。

独立重建每一行四方法的全部字段：mean、variance、MSE、allocation/repeats、deterministic/worst/expected calls、两种 unused budget、有号 variance 差、ratio_defined、ratio 及 lower/equal/higher。direct 与两种随机层对照固定重复 floor(B/16) 次；随机节省的调用不回填新样本。expected calls 不能替代 worst-case bound。

每行也核显式合法配置 (B−30,1,1,1,1) 的上界。affine 的 v0>0、其余方差为零，但仍强制每层至少一次，因此全部 15 行必须保存 V_stratified=v0/(B−30)>v0/B=V_direct。其他方案或 profile 输给 direct 也全部保留，任何“必须优于 direct”的总体通过门都不存在。

75 行和 300 个方法单元的全部标签汇总须与原 SUMMARY 一致；原 15 组 wall/process CPU 时间只核完整身份与非负类型，明确它们含 DP 算术和完整状态日志，不混入 abstract inner-call 成本。本审计不建立新模型质量、critic 可部署性、walltime 优势或全体估计器全局最优。

## 6. 启动、失败与输出

当前只有源码。未来仅一次固定 CPython 3.12.16，实际使用 `-I -S -B -X pycache_prefix=<fresh-absent>`；解释器和声明 65 项 stdlib 的 SHA 首尾核对。六科学文件加 SOURCE_FREEZE 必须是 source 目录的精确集合，拒绝其他模块、链接或 cache。验证新 publication receipt 与自身源后才 import 三个本候选 helper；不导入原 solver、compare_saved、NumPy、Torch 或 ctypes。

CLI：`audit_saved.py --run <run_v1> --execution <science_execution_v1> --prior-run <原MLMCrun> --cost-run <原savedcostrun> --output <全新目录> --cache-prefix <fresh-absent> --freeze-sha256 <新freeze> --publication <新发布commit> --publication-receipt <根实际回执> --publication-receipt-sha256 <真实SHA>`。必须先以 Python 的 -X 设置 prefix，再把同一路径传给脚本；不能导入后才补设。

新 receipt schema=`hepta.stratified-saved-audit.publication.v1`，字段 publication、source_freeze_sha256、actual_remote_head、actual_ls_remote_exit_code=0，以及 readback_checks 七项（六源加 freeze；name/bytes/sha256/content_equal=true/git_blob_equal=true）。这些只在实际发布和读取后由 root 填写，当前不预造成功回执。该次新审计的 publication 不替代原 c051d6ee…运行身份。

固定审计 main deadline 240 s，单行最多 1 MiB，状态解压最多 128 MiB，启动输出空间至少 16 MiB。输出从未存在且不覆盖任何输入；脚本不启动子进程。根在授权执行时另保留实际外层工具/OS 退出和有限硬时限，内部 AUDIT.passed 不代替真实退出。

成功输出 START、LEVEL_RECHECK、STATE_RECHECK、COMPARISON_RECHECK、AUDIT 和排除自身的 MANIFEST。复算输出包括完整 75 行诊断，不仅成功子集。失败保留 FIRST_FAILURE、源和输入末次身份、所有已完成文件；Bellman/终态选择的不等式反例会包含精确保存状态与合法替代候选。第一次错误即停，不修改输入、预算、常数或阈值，不自动重试。

审计前后全 51 输入、65 stdlib、解释器、新源码及发布回执身份必须相同。任何来源、日志、算术、空间、deadline 或落盘错误都使运行失败；早期尚未建输出的 bootstrap 错误由外层真实 stderr/exit 保留。当前所有这些数值结果尚待未来唯一授权运行，不能把 AST 成功称为保存状态审计通过。
