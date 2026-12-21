# 固定旧权重 raw96 整路径实现对照：预声明协议 v1

## 1. 科学问题与先后门禁

本轮只回答：在同一批已使用的输入、同一组冻结参数和同一完整量化控制策略下，新 fused HIA 控制实现与向量化 NumPy 实现的**带完整记录的单路径耗时**有何差别。不会新增训练、读取标签、调整权重/量化格式、改旧资格源码或把旧负速度结果覆盖为新结论。代码候选通过 AST 不等于实际资格通过；全部新源、完整身份 freeze 与远端发布字节先闭合，根任务再单独授权有限资格。有限资格真实外层及 HeptaRuntime 终态闭合后，根任务另行冻结该资格收据与计时负载协调收据并授权 formal，不能自动串行升级授权。

A–D 的《NUMERIC_CONTRACT_ZH.md》《PATH_CONTRACT_ZH.md》《QUALIFICATION_PROTOCOL.md》共同适用。R2 原生机器码来自固定 science publication 569457c6228035d18fb0c4bfd80e0d13538eab03，原二次资格/保存字节审计保持原件。R2 构建环境为 Python 3.12.3/GNU ld 2.46；本轮调用环境为已安装的独立 **Python 3.14.4 / NumPy 2.3.5**，需要新资格，不能继承旧 Python 3.12.16 或旧调用环境的数值/性能结论。

## 2. 固定配置、数据与费用

| 顺序索引 | 配置 | 决策计算 | 预留/实际 Linear MAC |
| --- | --- | --- | --- |
| 0 | static_T | 固定一次 T，不构造或调用 actor | actor 0；整路径 8,992 |
| 1 | legacy_F64_softmax | F64 dot→合法 mask→shifted exp/归一化→首索引 argmax | 每次 288/288 |
| 2 | F64_direct_logits | 相同 F64 dot→合法 mask→首索引 argmax，省 actor softmax | 每次 288/288 |
| 3 | guarded_NumPy | 向量化 RNE→有号 int64 dot→严格动作判据，必要时旧 softmax 回退 | 每次预留 576；实际 288 或 576 |
| 4 | guarded_HIA_fused | 同一 raw96 域、尺度、整数参数、阈值的已保存融合机器码，随后同一判据/回退 | 与配置 3 完全相同 |

主要实现对照固定 **3↔4**。1↔2 用于分开“省 actor softmax”的影响；1↔4、2↔4、0↔4 同时含策略或菜单/费用差别，只作次要行为及时间对照，不能全部归因于原生代码。生成器、文本采样 softmax、refiner 仍为 F64 NumPy；不声称整个神经网络已原生 HIA 或使用 GPU。

只使用旧 pre-confidence 的 1103、2207、3301 三个 profile 与相应旧 joint.npz。读取 joint.npz 时 FrozenGenerator 实际解码所有数组，包括未用于新控制的旧 actor 层，完整列出，不声称只读了生成层。原外部 writer cohort 的 inputs.npz 固定 3,823 行、id 1,000,000…1,003,822、x 为原始 F32[3823,128]；文件 SHA 和三个 checkpoint SHA 在 common.ASSETS 固定。它是已经使用过的 cohort，重复请求不是新样本。不存在 targets 参数或新的下载/评分路径。

真实物理预算 B=18,000；base=5,792、T=3,200、I=4,928，每个整数或 F64 actor dot=288 MAC。guarded admission=6,368，始终预留当次最坏 576 及单 refiner 后下一决策责任，按实际 288/576记账；r=(B−spent)/18,000，回退导致的已花费用会影响下一状态。只有合法连续 r 超快域的状态 16 可以退回 F64；其它 Core/ABI 非零状态立即失败。严格动作接受阈值为 floor(D(Ea+Ek))+1，恰好达到该整数阈值接受；不把小误差解释为旧 softmax 全域动作等同。全部失败/回退/负速度保留。

NumPy 快路先检查完整有限输入与真实域，ldexp 的正整数幂缩放在固定域内没有溢出，rint 在运行时确认的 FE_TONEAREST 下作 ties-to-even。转 int64 前显式检查有限值与整数盒；由固定 profile 的 Python 整数绝对和界重新确认每列 |c|+Σlimit_i|Aij|≤2^62−1，所以每项乘法、任意部分和、bias 加法及最终分数差不溢出。这个静态论证须由本轮有限资格独立 Fraction/RNE 对照实际新 NumPy 环境和原生 ABI；不能替代资格执行。

## 3. 有限资格：独立一次执行

资格只解码旧 train_inputs 的前两行 id 1059/205；qualification 身份作用域明确排除实际外部 inputs.npz 的字节读取。完整 SOURCE_FREEZE 身份创建步骤会读两份输入文件的字节作哈希，并不解码数组，范围另记。所有参数/source/environment/父依赖身份仍在资格前后核对。

每 profile 80 个 raw96 输入，总 240；每 profile 6 个 ABI 布局，共 18。固定组件原生 258 次，再加 3 次 r=1025 的实际状态 16 回退，共 **261 次：186 成功、75 预声明拒绝**，原生 dot 53,568 MAC。独立 NumPy dot 同为 53,568 MAC，6 次配对 r 回退 F64 共 1,728 MAC。另有 42 个严格阈值样例、100 个菜单样例。生成路径 **102**：30 个真实配置路径、30 个明确标记的路线覆盖路径、42 个旧实现参考路径；另 15 个提前拒绝不执行任何生成器。真实路径原生调用数以实测为准，不预填；路线覆盖先执行真实 F64 dot 再覆盖动作，不能冒充自然 HIA 分支访问。完整 raw/ABI 输出、拒绝前后自有 bytes、full-u64 状态、RNG 与实际费用逐次保存。

入口为 outer.py --phase qualification，先验证 publication receipt 和 qualification 全闭包字节，再 fresh child 导入 NumPy/科学模块。child wait 上限 300s；该上限不含入口身份 I/O 和另行有界清理，不能误称所有操作绝对 300s。HeptaRuntime supervisor 计划 900s，稳定幂等键仅使用一次；无自动重试，失败保留后单独审议。

## 4. 正式 Latin 顺序与完整计时范围

正式共 **5 配置×5 轮×3 seeds×3,823=286,725** 路径；75 个串行 fresh worker，各 32 次暖机，再依原 id 顺序完整跑 3,823 次。暖机共 2,400，全部实际生成路径 **289,125**，attempt/return 日志 **578,250** 行。第一个暖机请求单列 fresh-process first request，仍包含在 32 次内，不额外增加请求，不声称操作系统页缓存是冷的。

循环顺序固定 round=0…4，再 seed=(1103,2207,3301)，再 position=0…4；该位置的配置为 CONFIGS[(position+round+seed_index)%5]。每个 seed 的每配置跨五轮恰好占据每个顺序位置一次。不能根据途中速度、负载或行为挑选/替换轮次。worker 只运行所选 refiner，无完整树、oracle、标签或未选分支计算。

每次 request 的 wall/process-CPU 窗口包住输入切片与 F32→F64 提升、构造固定 SeedSequence/PCG64、全部真实生成层、actor 特征和域检查、转换/int64或 FFI、严格判据/实际 F64 回退、采样、账本检查、逐层 dict、概率/特征/图像 hex、最终 image.copy 与记录返回。概率/图像/账本复查、gzip 写出和 fsync 在 return 后、计时窗外。**这是带完整记录与检查的路径延迟，不是无记录生产部署延迟。** 3↔4 的共同记录、菜单、回退与费用一致；HIA loader 自身借用/sentinel/前后 bytes 观察属于实际实现开销，包含在窗内，不隐藏为免费。

Python 启动/导入、完整身份哈希、环境观察、checkpoint/输入解码、CDLL 装载、首请求、32 暖机循环、formal 循环、结尾核对分别保存。循环计时包含循环外层日志 I/O，另与逐路径窗口之和并列。backend/fallback 小计是路径窗口内的嵌套分量，不能再与路径耗时相加。ru_maxrss 是该进程从启动起的 Linux KiB 高水位，包含设置/导入/全部路径，不能解释为单路径额外内存或各阶段差值。

各 worker 实测 FE_TONEAREST=0、实际 OpenBLAS getter 返回 1、所有线程环境变量=1。记录 NumPy/OpenBLAS 精确字节、CPU/model、affinity、cgroup CPU/memory quota 和宿主 load；全部 worker 的可观察环境合同/affinity/limits须一致，缺失的 cgroup 值保持 null，不推断为没有限制。根任务用实际 HeptaRuntime 资源回执控制同一个正式作业的配额，不与本任务其它训练/计时并行；全局其它任务不存在不是可证明的前提。

每 worker wait=600s，formal driver wait=10,800s，外部 supervisor 计划 12,000s。开始 formal 时必须有实际 8GiB 输出余量；每 worker 开始和每 128 请求检查至少 512MiB，直接 gzip 流式保存完整日志，不造大未压缩副本。任何不足立即保留实际失败，不能缩 cohort 或删原件。父进程超时时若另 session 的子孙仍未能确证回收，只能标记 snapshot/incomplete 并先 reconcile；不得凭未知终态换 key 重跑。

## 5. 保存记录上的比较与报告

每 seed/round 完成五个实际 closed worker 后，才读取其保存记录比较，期间无模型重放。这些比较在所有路径时钟外。配置 3↔4 去掉且仅去掉名为 implementation 的嵌套观测字段，逐项比较其余完整 payload、score、fee、menu、features、RNG、draw、route 和 generator ledger。所有 warm/formal 都比较：**57,345 个正式 pair +480 个暖机 pair**。同一配置/seed/input 跨 warm/formal/轮次的完整语义摘要也必须一致，共 57,345 个首份请求身份及 **231,780** 个重复比较；不把重复次数当独立样本数。

全部 secondary 差异逐输入记录，不因它们而筛选结果。primary 或重复性差异留完整原始 payload及差异行，停止后续组。正式 sums 逐行重算后核对 worker 的 wall/CPU/MAC 汇总；每组/seed/round 的 ratio 与所有五轮合并 ratio 都报告，主量为 NumPy总窗口/HIA总窗口，及 HIA相对NumPy百分比变化。小于1的 speed ratio 与正的耗时增加均如实保留。没有 bootstrap/CI、无标签质量结论、无新增训练或参数搜索。

## 6. 来源与真实生命周期合同

common.SOURCES 精确列 13 Python+4协议共17源；另绑定3父源、5资产、完整固定 NumPy .py/.so/numpy.libs/metadata、解释器、libc/libm、已审原 R2 saved audit 与3个 profile构建原件。唯一 identity.py --plan 创建 SOURCE_FREEZE 需根任务另行授权；当前源候选不执行该命令。byte-only freeze、科学资格与 formal 是三个独立实际动作。

publication receipt 的 schema 为 hepta.raw96.wholepath.publication.v1，含 publication、source_freeze_sha256、remote_content_and_git_blobs_verified=true，以及 files 的精确18成员（17源+SOURCE_FREEZE.json）bytes/sha256。其实际原始 Git 回读由根任务保存；outer 验证该固定 receipt 的 SHA 和当地每项字节，明确不声称自己重新访问了 Git。发布 commit 与该 receipt 的 CLI SHA 在运行前固定。

formal 所需 --qualification-terminal 是**闭合任务收据**，不是孤立的一行 status：schema hepta.raw96.wholepath.completed-job.v1，outer_root、outer_manifest、outer_result、job_id，并完整嵌入 original actual_tool_start / actual_tool_terminal / actual_tool_read MCP 原始对象。门检查同一首次 ROG job、实际成功/complete/durable/terminal_confirmed、完整stdout/stderr offset0→EOF、最后outer输出与固定 RESULT 相等，以及原 launch.args 中明确包含 outer.py、--phase qualification、该输出绝对路径、publication 和 freeze。因此资格作业要使用显式直接外层命令，不能用隐藏参数的间接 launcher 替代。外层/内层完整 manifest 每项重哈希及固定102/261/15等数量同时验证。收据与原始工具输出另存于资格封存目录之外，以免追加文件改变已闭合 manifest。计时 worker 开始/结束都检查这一个固定收据及完整资格原件，不重新运行资格。

--load-attestation 使用独立 SHA 固定的 schema hepta.raw96.wholepath.load-attestation.v1：host=rog、带时区 issued_utc、known_this_task_training_or_benchmarks_running=false、global_concurrency_absence_claimed=false，及非空 known_terminal_evidence 列表（path/sha256/job_id 指向已终态的原始工具回包）。正式 driver 首次校验发行时间距运行≤900s，每份原件须 durable terminal，结束重核全部字节；该声明只覆盖已列本任务工作，不把 host load 观测当成全局无并发证明。根任务协调六 fit 等 CPU 工作窗口，不由本程序取消其他任务。

每个独立 stage 复用已审 ownership.py：默认SIGCHLD、单waiter/单线程、同PID namespace、fresh ECHILD，启动自有新session；WNOWAIT先见内核终态，再实际 Popen.wait核码，最后ECHILD且无意外adopted children。journal错误先锁存，清理继续；最终日志关闭也纳入通过条件。任何 wait/cleanup未知只能snapshot，不得无条件output_complete。stage闭合后才消费childmanifest，下一worker是新独立stage。整formal外层仍需其自己的原始HeptaRuntime真实终态/完整read回包，不能仅凭inner RESULT宣布整作业通过。完整日志/绝对路径/private nonce只进入私有证据；Git只发脱敏结果和来源索引。
