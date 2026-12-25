# R2 保存结果核对：独立解包与真实 waiter 外层 v2 候选

本外层只准备源码；未执行解包、audit、编译或科学原生调用。原四审计文件与其 `CANDIDATE_MANIFEST.json` 保持 a6be04d7… 原字节，已预发布85551c03e93537aa891f532d97119e3cdbfc6f13。本外层与本协议由 `OUTER_V2_CANDIDATE_MANIFEST.json` 单独绑定，实际执行前须完成 root 静态审阅和预发布。

固定输入是 ROG `r2/delivery_v1` 中原10,634,636 B归档与210,390 B成员表，其完整SHA在外层源码中固定。全新输出使用与 archive/source 隔离的新目录，不能覆盖既有产物。先哈希两个输入，预留不少于两倍91,149,536 B原始载荷加64MiB磁盘余量，再只接受1138个固定唯一普通成员。每个成员必须完全匹配成员表的路径/大小/哈希；拒绝绝对路径、`..`、反斜杠、链接、重复、额外或缺失成员，不用 `extractall`。复制流按声明大小封顶，每个提取后另行回读哈希；解包前后原归档/成员表不变。失败留存已有部分目录与退出。

真正科学执行不会再次发生。唯一子进程执行已经审阅的 `audit_saved.py`，读取新解包副本、原归档和成员表，只写独立 `audit/` 新目录。它不调用原生成器/oracle/compiler/FFI/模型。外层仅加载归档中已固定SHA的 `hia_wrapper_v2_20261221/ownership.py`，用于已资格的进程所有权与 Linux libc 过程控制；这不是重新运行旧ABI资格或模型核。

v1 外层源码/协议/清单完整保留且未执行。v2 仅修复事件日志错误传播与最终门：每个事件先保留内存，再尝试 write/flush/fsync；任何日志I/O异常锁存，不从Owner回调传播。prepare/launch后立即检查锁存，一旦异常便进入原进程清理；后续事件仍保留内存。最终事件先标记为关闭前的暂定门状态，再明确close日志；最后才结合日志错误/close确认计算overall passed、output_complete与snapshot。最终emit或close失败不能留下passed=true，完整内存事件和错误列表写入RESULT。四份已发布audit源、数学/ABI/数据/容差、解包与等待参数均不变。

运行环境固定为 ROG Linux/Python3.12.3。Owner 在启动唯一子进程前检查默认SIGCHLD、单线程/单waiter、同PID namespace与初始ECHILD，建立自有会话。审计 leader 的执行等待上限为300s；解包、哈希、终态清理不包含在这300s内，不宣称整个I/O绝对上限。外层HeptaRuntime任务应独立配置600s上限。

正常结束或异常/超时后都只处理该已创建子进程：单次自有进程组清理；保存WNOWAIT终态，再调用实际 `Popen.wait`（沿已资格 helper）；显式比较内核预计码与实际返回码。超时后最多额外5s等待可读终态，实际reap本身由 helper 的5s上限约束。即使组清理/终态观察失败，也在 finally 中尝试同一个子进程的真实wait，不生成新key或重跑。只有真实reap、最终ECHILD且没有意外后代才 `output_complete=true`；其余保持失败/snapshot，不把None当空。

最终ECHILD之后只做字节哈希与JSON读取，不再创建子进程。必须同时满足实际audit退出0、AUDIT.passed/exit0、完整child manifest、源码与归档前后身份同一才能overall通过。`reviewed-publication` 是 root 已回读的外部预发布标识；外层自己执行的是固定SHA门，不冒称重新联网验证Git。外层RESULT/manifest仍不能代替原HeptaRuntime的真实terminal/read，运行方须保存其完整原始回包。

首次失败停止，保存完整stdout/stderr、owner事件、外层RESULT、部分AUDIT与非自包含manifest，不静默修补或重试。核对通过只说明保存记录数学/内存/账本/进程来源一致，不新增科学样本，不证明全输入模型动作等同或性能优势。

授权后的调用形状：`/usr/bin/python3.12 -B audit_outer_v2.py --source <本候选目录> --archive <固定原归档> --inventory <固定成员表> --output <全新ROG任务目录> --outer-manifest-sha256 <外层清单SHA> --reviewed-publication <root已核固定commit>`。
