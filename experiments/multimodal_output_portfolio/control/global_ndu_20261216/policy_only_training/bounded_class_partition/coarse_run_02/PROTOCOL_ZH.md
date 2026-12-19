# 固定 heldout16 coarse partition：Mac 进程本地时钟修复合同

状态：v2 候选；仅核源码字节和静态逆差，未 AST、import 或执行本版。
原 v1 的实际失败和原件保留；root 审阅全部源、stage bundle 与此合同后决定唯一修复运行。
这是同一确定性区间算术，不运行原训练、actor、sampler、RNG、MC 或 HIA。

## 1. 冻结目标和源码

- strict_intervals.py：44ce191bc6aa9abd3ad7816218f32cae67a0b1bc；
- partition_rows.py：c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8；
- bounded_policy_partition_plan.py：97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d；
- evaluate_bounded_partition.py：6d45baf28faa556c60bdc0cc00a6ddf8f29735ad；
- 本轮 bounded_runner.py：f349756538235aab095f4d94347e7782fedaf3c3。
- 构造3736c521fb499dacdf4317bab1a2a0044112aadb、候选e0c7e6ba4d206f49d80087a2fd2826401fa26883不改。

只计算原 heldout16 = {-7/8,-3/8,3/8,7/8} 的笛卡尔积，uniform joint-root mixture。
固定 lambda500、eta=7/10、原预算/费用及129个正因子图；不计算训练网格、不替换候选。
mesh 始终为 epsilon,b/2,b,3b/2,2b,3b,5b,8b,15,29，epsilon=1e-6、b=39/40。
不自动细分、改变精度、追加数据或重试取有利结果。

所有公式使用 construction 的理想实数常数。b=39/40、g0=log(1+exp(-7/10))等
不声称与 Python .9/.15/.7 的逐字浮点计算相同。有限lambda转移也只在同一理想law下成立。
static四head都为sigmoid(-2)，init+decoder总费同为.04，所以16prompt的Rstatic相同。
无权mean(normalized partition)因此是正确joint-root比值，不能泛化到prompt-dependent baseline。

## 2. 一次运行的资源与身份

普通 Mac /usr/bin/python3 3.9.6，-I -B，optimize=0。仅一个 serial 数值child。
child固定 nice15、CPU soft/hard=180/181秒、CORE=0；不安装依赖。
whole phase 240秒从parent首次源读取前的START开始，包含import、数值计算、原件写入、
gzip、inventory、receipt及最终stdout。root的正常外层进程限时270秒。
cleanup共享2秒；leader已退出仍须检查原process group，不把reap当成全部后代消失。

父进程仍以自身首次 import 后记录的 START + 240 为整个 phase 的唯一成功截止时刻。
启动 child 前计算 remaining_seconds = deadline - time.monotonic()，只传该剩余时长，
不传父进程的绝对 monotonic 值。child 拒绝非有限、非正或大于 240 的 duration，
再用自己的 START + remaining_seconds 设进程本地 deadline。started/child_receipt
保存 inherited_remaining_seconds、local_deadline_monotonic 和 clock_scope；started
另存 local_start_monotonic，父记录发送值并核局部相加恒等式，绝不比较两进程绝对起点。
child 的局部时钟检查仅辅助拒绝；父原 wait、完成观测、gzip、receipt、stdout 后的
240 秒检查仍全部存在。启动和传参延迟不会延长父成功窗口，也不能仅凭 child passed
认定全 phase 成功；超时清理仍共用原 2 秒并令最终 passed=false。

Mac的RSS512MiB是child和parent的实际peak验收阈值，不是AS/cgroup硬限制；
不声明CPU affinity，parent归档CPU单独记录。上述成功期限不是硬实时抢占证明。
一旦观察超时、超RSS、非0退出、group未清空、来源变化或不完整cohort，最终passed=false。
数值区间跨1时可得到有效的inconclusive；资源/代码中断则没有有效的完整mixture。

每prompt固定763个CDF interval调用、10个physical rows、129个factor terms。
16prompt共12208/160/2064，最多24416个CDF标量端点、4712288个Taylor求和项，
另有首遗漏项更新。API不把series余项冒充全部roundoff宽度；CDF返回区间已含定向舍入。
资源达到上限后不自动扩充工作或改候选。

## 3. create-only stage

唯一task目录：
/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-coarse-partition-20261217-v2

root先用普通文件写入口在该目录incoming/放manifest.json和两个bundle_*.json，
并放stage_sources.py。每个输入文件都小于64KiB，完整payload小于1MiB。
manifest有独立外部SHA256；两个bundle有size/SHA256/Git blob身份；
其中六个原始源文件逐一有size/SHA256/Git blob身份。

stage_sources.py仅做字节校验与create-only写入staged/，不import或执行数学源。
所有输入校验通过才创建staged/；已有staged或receipt拒绝，不覆盖旧目录。
部分I/O失败保留本次前缀并写失败receipt，不能把它当作已完成准入后盲目再启动。
stage自身10秒成功期限由普通外层短进程监督；它不占后面的240秒数值phase，
但其incoming、脚本、receipt和全部staged原件都计入整个task的16MiB保留量。

root使用最终交付中的实际manifest SHA与stager SHA传参；它们不是从目录名字推导的身份。
接着仅一次调用staged/bounded_runner.py，传相同manifest SHA与实际runner SHA。
runner重复核stage receipt、数学四pins和实际源码字节；snapshot与原件前后复核。
child从同批已hash的bytes编译四个模块，不先hash再另读一批未绑定源码。

路径合同限定新任务目录的独占稳定父目录；resolve/symlink/前后hash不是并发恶意替换的证明。

## 4. 原件和传输

calculation/保留所有已完成的prompt_00.json至prompt_15.json前缀。
单prompt≤512KiB；原计算payload≤9MiB，result≤128KiB。失败时不补造缺失prompt。
parent只在child已reap且原group消失后处理这些文件，绝不再调用数值函数。

原JSON、stdout、stderr保留原字节。另用gzip(level9,mtime0,filename空)压缩，
同次解压核回原字节；压缩串按40KiB切成gzpart，仅保留这些分片，不再存重复whole.gz。
transport_manifest列原文件size/SHA256/Git blob、完整gzip身份和每个分片身份及顺序。
重建只拼接这些片并验证gzip/raw两个身份，不运行其中内容。
40KiB分片使原始块与常见base64包装均有空间落在64KiB单文件回收窗口内；
实际工具读取仍要观察原请求结果，不把这个格式设计称为已经取回。

整个task的逻辑保留字节上限16MiB，包含incoming、stage原件、source snapshots、
全部raw、gzip分片、logs和最终manifest/receipt；不是文件系统quota或物理block预留。
staging≤1MiB，log每流≤1MiB。parent预留4*512KiB，写每份gzip前核当前actual总额。
压缩率不预保证；若raw+gzip不能装入限额，保留已有raw/prefix、最终失败，不扩大预算。
parent JSON各≤64KiB，方便整件回收；gzip失败不允许把原积分再跑一遍来缩小结果。

## 5. 解释与停止规则

完成时保存每prompt的retained/full/finite-lambda包络、0D/1D/TTT贡献、
原CDF输入/输出区间、共同row mass、余项摘要及实际工作量。
全局先mean(retained)，仅加一次原3*delta_domain，再按(1-alpha)转到lambda500。
只有该16点mixture可得到strict_ideal_gain、strict_ideal_loss_for_this_candidate或inconclusive。
不把mixture结论冒称每个prompt正收益；负结论不证明整个85维类无收益。

passed只说明完整固定计算和资源/来源门通过，不要求候选优于static。
statistical_acceptance保持false，F64_sampler_error_verified保持false，原teacher trial不改。
原teacher一次SGD已完成且低于static；本构造是另外一个已冻结的解析候选，不能替代其结果。
本次失败或inconclusive均保留原件；下一版本如确有必要必须据实际宽度/失败原因另行说明。

## 6. 实际失败与窄修范围

v1 源提交 ed85657c3105c0f485548bfd6f25ba02ebf25237 的唯一实际 job
1a286093e1a-774e-321f 已由 root 读取为 exit 1、elapsed 0.164126208 秒。
原 820B stderr 报 child_main 的 inherited finite whole-phase deadline；
失败发生于 calculation 目录创建和四个数学模块加载之前，不是积分不收敛或候选收益结论。
v1 的目录、失败日志、receipt 和原提交保持；v2 使用上面的独立 task 与 coarse_run_02
Git 目录，不能覆盖或重命名原失败为通过。

原因有精确原源依据：CPython v3.9.6 的 Apple monotonic 分支在每个进程内以
static t0 = mach_absolute_time() 初始化后执行 ticks -= t0。
因此各进程的 monotonic 数值不保证共享原点；不能拿父 deadline 与 child START 比较。
本次亲读 [CPython Python/pytime.c @v3.9.6](https://github.com/python/cpython/blob/v3.9.6/Python/pytime.c)
的对应 Apple 实现，整文件 Git blob 为 89d63e080422b34e20257549b4edd5ee680c35ad。
[Python time 文档](https://docs.python.org/3/library/time.html#time.monotonic)
也将 macOS 的跨进程共同 clock 记作 Python 3.10 的变更。

修订只含 task v2 名称、跨进程剩余时长传参、局部 deadline/clock_scope 记录和校验。
stager 只换 TASK；四个数学 source、16 个 prompt、原 mesh、全部阈值和工作 cap 不变。
bundle_01 原字节与 Git 身份复用；bundle_02 只替换 runner 与本合同，
manifest 随真实源身份更新。正文和静态逆差不是 AST 或实际运行证据。
此前已完成 scalar/primitive 的原数值结果仍有其父 phase 的成功检查和原资源回执，
并且远低于原 60 秒；不为本次兼容性修复重跑这些门。
它们的旧绝对 child-clock 传参模式不能据此推广为可重用的 Mac 3.9 跨进程合同。
