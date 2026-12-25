# 保存状态审计 V2 的有限执行外层（科学已发布、执行待授权）

## 1. 当前状态与唯一入口

本目录是 SOURCE ONLY 候选。当前只写源、读取身份、做 AST；没有导入 Owner 或审计模块，没有启动审计、DP、模型、native、采样或新 atoms。科学 V2 七件已由 root 实际发布至 67b54fb1b61e85e9758a868382d67c4b3601d157；此候选不授权运行。外层定稿、root 审阅并明确授权后，才按请求模板执行一次。

科学 V2 目录固定为 `research/ndu_completion_20261219/stratified_mlmc_saved_audit_v2_20261221`，科学 freeze 为 `4c1a6c05ccc761e2e59d18eac3e313611488d7757a88b8bac7d94ee29222bdb3`。实际 publication 已填入；消费回执是从 root 原始 6,996 B 发布记录投影的七科学文件合同，明确标注 derived_projection=true/original_tool_output=false。原记录八件 text/Git blob 回读全真及实际 ls-remote 4034a9/exit0 保持；scope 不加入科学目录。原回执 SHA 为 1c8be0b08830ae8c18a172faa3ec87e1efe75286cf9b78516d969fc2498a3689，完整原字另存。此处没有执行新网络回读，也没有将投影冒称原工具输出。原 V1 科学 ceccf3ef / 外层 87546bde 已真实退出 1，原件及 Library 包完整保留。V2 的 Owner 和 256 行外层 Python 逐字节复用 V1，数学规模不改。

外层四文件加 SOURCE_FREEZE 为精确目录集合。正式请求中的新 scientific publication/receipt 与 `EXECUTION_FREEZE_SHA256` 必须来自真实发布和定稿 freeze；模板仍标记 `authorized_execution=false`，不可因该模板存在而执行。科学七件和原四输入根不改。

## 2. 固定解释器、输入与时限

外层和唯一子进程都使用实际 CPython 3.12.16，`-I -S -B -X pycache_prefix=<fresh-absent>`，拒绝 optimize。外层缓存与子缓存是新输出根的两个不存在的子路径，均不会通过 -B 创建；审计输出另为 `audit/`。外层精确绑定解释器、既有 Owner、timeout、科学七件及 69 个声明 stdlib 文件（子审计的 65 项加 platform、ctypes 两源与 _ctypes 扩展）。这不是完整 OS、动态链接器或 glibc 文件闭包；Owner 在运行时仍会核真实 Linux x86_64/glibc ABI、SIGCHLD、单线程、namespace 和 ECHILD 条件。

四个旧输入根在 EXECUTION_BINDINGS 固定，传给子进程。子审计前后核全部 51 输入及嵌套清单；外层不再折叠 atoms 或计算 Bellman 数值，只核它的完整产物、声明计数和身份闭合。

时限分层：科学 main 内部 240 s；外层前置准备不得超过 20 s，否则不 launch；唯一 child wait 300 s；清理单独最多 5 s 等待观察、5 s Popen.wait 和 5 s adopted drain。正式命令最外层是固定 `/usr/bin/timeout --signal=TERM --kill-after=5s 350s`，配置总门限 355 s，低于 360 s，不把工具的 yield/poll 间隔当成 OS timeout。时间不是实时 OS 调度保证。

GNU timeout 的实际本地 `--help` 已在准备阶段读取：正常返回被管命令状态；超时默认 124，监督器自身错误 125，调用错误 126/127，KILL 为 137。本请求不设 `--preserve-status` 或 `--foreground`。外部终态不为 0、缺失或 unknown 均不能宣布本次成功。

## 3. 所有权与真实退出

直接复用已审 Owner `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`，不重写 PID/PGID 算法。按固定字节验证后用文件路径导入，不将其父目录加入 sys.path。Owner prepare 取得初始 ECHILD、默认 SIGCHLD 和 subreaper；launch 创建唯一新 session 子进程。

保存 WNOWAIT 终态，不提前 reap，保持 leader 对 PGID 的所有权。无论正常完成还是失败，最多一次信号只作用于这个已确认的 owned process group；随后尝试真实 Popen.wait 并比对 kernel code，再 drain 到 ECHILD。无证据的脱组活后代不猜测 PID、不发信号；最终 non-ECHILD 或非空 adopted observed 都阻止通过。出现清理错误也继续尝试实际 wait，不以内部 intended_exit_code 代替它。

SIGTERM/SIGINT 进入内存失败状态，并在尚未进入清理时触发收尾；清理期间再收到的信号只记失败，不抛异常打断自己的清理。外层硬 KILL 若先发生，仍可能留下未确认的后代状态；这种执行只能记 failed/incomplete，不能推断它们已停止。保持所有失败和工具终态，不重试。

## 4. 日志、末次身份与完成条件

所有 Owner 事件先存内存，再 write/flush/fsync；异常锁存，不向外传播，也不跳过清理。prepare/launch 后立即检查日志错误。最后 execution_closed、流 flush/fsync/close 的错误也纳入 failed。完整 child stdout/stderr 保存为文件，不设截断；外部监督器和 wrapper 的 stdout/stderr 由 root 的真实工具请求重定向到另外的新执行证据目录。

末次检查科学七件、外层源和 freeze、解释器、声明 stdlib、Owner、timeout 与实际 publication receipt。子产物须严格为 START、LEVEL_RECHECK、STATE_RECHECK、COMPARISON_RECHECK、AUDIT、MANIFEST；逐文件哈希全部相等，AUDIT 为已完成、无失败、51 输入前后相同、76,035 状态和 75 四方案行完整，15 affine 负结果仍保留。外层只核这些保存声明，不重新执行任何科学算术。

内部成功是以下条件的合取：真实 Popen.wait 0 与 normal kernel exit 一致、非超时、最终 ECHILD/无 adopted child、所有源身份不变、完整子产物通过、没有错误/日志失败/中断。RESULT 和 MANIFEST 的落盘或最后 stdout 失败还可能使实际进程退出非 0，因此 root 必须另外保存外工具原始 initial/poll/terminal、完整 streams 和实际退出；内部 passed 绝不替代该门。

早期 bootstrap/参数/目录错误可能没有内部 RESULT；最外层 GNU timeout 和工具完整 stderr/真实退出仍是依据。成功后也不自动运行任何下一个任务，不重跑原 solver，不产生新最优 DP 表、新 atoms、模型或 RNG。计时只说明这次保存数据审核工作量，不是估计器采样成本或推理延迟。
