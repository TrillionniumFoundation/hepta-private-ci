# F 组：唯一受管资格与实际退出

SOURCE ONLY。未执行 Owner、metadata、科学 child 或任何提供方作业。`ownership.py` 从已实际使用并审核的父目录逐字复制，原实现不改；manifest 记录精确来源/bytes/SHA。

外层只产生一个 child。默认 SIGCHLD、单线程、同 PID namespace、初始 ECHILD/subreaper 由原 Owner 检查；PID/PGID/SID 全取自该次真实 Popen 与内核。终态先 WNOWAIT 观察，保持 leader 未收割时只对其 owned group 发一次 SIGKILL 清理，再实际 Popen.wait、adopted drain 至 ECHILD。不能用 RESULT0、猜测 PID、会话声明或 ECHILD fallback 当真实 child0。

F v2 在 Popen 前额外检查 child cache 路径 absent；child 仍 independently create-only 初始化并首末查空。原 F v1 完整保留，未执行。outer 启动前的 cache absent 由外部实际只读预检确认；进程内检查不倒推启动前状态。

事件先存内存，日志 write/flush/fsync 异常永久锁存且不向 Owner callback 传播。任何 launch 后故障都清理同一个 child；LAUNCH 日志失败、源变化、输出封存失败都不可启动替代 key/child。

外层 main 开始计时；启动前最多 30s，Owner 等待截止为同一 main 起点 300s，child cooperative 为 launch 时刻加 240s；原 wait/drain 各 5s，收尾核验须在 350s 前返回，外部 H supervisor 360s。需要由真正 H request 提供 2GiB/200%CPU 资源门。source 中的 cooperative 检查不能抢占单个 native/read 调用。

passed 共同依赖：actual child wait=0、timed_out=false、Owner ECHILD 且无 adopted 子进程、事件/输出 IO无错、首末 source/runtime/input 身份一致、worker/driver passed、222 PATHS 和222 COMPARISONS 全部完整、gzip footer 可读、原始 UTF8字节数相符、所有 manifest成员 hash完整、计数与固定上界相符。该日志复读只检结构/身份，不重算 Fraction、不重播模型/RNG。

先科学实际收尾才核保存产物。未证实 child 收割和 ECHILD 时只记 snapshot/output_complete=false；闭合失败也可 output_complete=true，但 passed 必须 false。manifest 排除自身，最终 RESULT/manifest 写错误继续使原进程非零。原外部 H terminal、完整 stdout/stderr EOF 仍须在外层退出后另外采回；外层明确 tool_terminal_observed_here=false。

文件门或 scientific import 在 child 前/中失败都记录实际耗时、first_error 和错误链；输出路径创建本身失败无法强写本地结果时保留原工具 stderr/actual非零。不会以尚未建立的 result、manifest 或 observer 标记填充成功。

本资格仅固定已曝光32行、两输出生成器、自然192路径与定向30见证；全树旧保存物仅返回后审计。成功也不代表四模态完成、共享参数最优、自然路由全部覆盖、新 holdout 收益或墙钟加速。原 posthoc 负项与 HIA UNKNOWN 均保持。
