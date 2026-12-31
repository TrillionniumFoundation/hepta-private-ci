# R13 独立执行资源合同

固定逻辑请求 hcsn-joint-rate-fano-compile-r13-20261231-v1。科学源码 compile_saved.py、包装 run_isolated.py 与两数据输入均由 SOURCE_MANIFEST.json 及其外部 SHA 绑定；source-commit 必须为实际冻结提交。当前仅源码/协议冻结，尚未执行。

父进程在读取输入或导入编译器之前设置 affinity={0}，RLIMIT_AS=(64 MiB,256 MiB)。64 MiB 是实际软分配上限；保留256 MiB硬上限只为 fork 子进程可在 exec 前改为 (192 MiB,192 MiB)。父不会在运行中提高64 MiB软上限。两进程同CPU0，并发地址空间软上限之和为256 MiB，不把独立RSS峰值相加冒称同刻内存。父 CPU hard25秒、FSIZE16 MiB。子设置 AS192 MiB、CPU soft20/hard25、FSIZE16 MiB，并由编译器再次读取/固定相同限制。

子启动前在独立 session/process group 内设置 Linux PR_SET_PDEATHSIG=SIGKILL，并用 PR_GET_PDEATHSIG 实读核对；随后确认直接父PID仍为原父。父创建前写入 attempt，Popen返回才记录 returned/launch=1。创建异常且没有返回句柄时保守记录 UNKNOWN、reaped=false；仅从未尝试才可确认未启动。父不能用“没有句柄”代替已经回收。

子从输入解析之前起使用20秒 SIGALRM，可抛出并保存异常。编译器记录内层算术/前后输入检查所用秒数；20秒之后的有限原件收集仍受外层25秒硬墙钟约束。父在轻量系统导入后立即记 START 并建立25秒默认 SIGALRM（显式解阻塞），此后才设置资源、导入其余模块、解析参数和创建结果目录；后续只检查剩余时间，绝不重新延长，整个 final write/terminal 输出和解释器退出前始终保持开启。普通等待在 START+24秒截止，为自有组清理及原件留余量；默认 SIGALRM不可被其异常处理吞掉。若最终回执未到或被硬限终止，不得声称已完成/已回收。

清理只针对已经返回的自有直接子进程和 PGID=PID，核对 /proc start_ticks；创建后尚未写入身份时可核对当下直接父关系补记录。已退出子进程 wait 回收；poll/identity/kill之间退出的 ProcessLookupError 不是新失败。任何真实清理异常记录 cleanup_failure、reaped=false，仍尝试 postflight 与原件收集。PDEATHSIG 在父意外死亡时杀死子进程；该性质不替代实际回收收据。

输入两文件共776472 B，限大小/完整SHA后才解析。Python大整数文本限制显式设200000位，因为既有保存精确残差本身包含长分数；所有长分数来自固定原件。本次Q192每步外向舍入避免表达式规模累积。参数产物为两个16B/8B提案及同字节合格副本。RESULTS原始上限1 MiB、数据压缩上限49152 B；包装stdout上限128 KiB、stderr64 KiB，最终包装记录上限2 MiB。包装读取/校验结果不执行其内容。

显式 --provider 与 --persistent-root 必须匹配冻结字面映射：local=/workspace/scratch/3c210f35677b；rog=/home/qian-qi/work/hcsn-audit-3c210f35677b；colab=/content/hcsn-audit-3c210f35677b；kaggle=/kaggle/working/hcsn-audit-3c210f35677b。根必须已存在、为目录、resolve 后仍为原规范路径；新 run-directory 的 resolve 必须严格位于根内。使用 /proc/self/mountinfo 的最长路径匹配核查实际文件系统，拒绝 tmpfs、ramfs 及不明确的叠挂类型，记录实际 mount/type，再以 statvfs 核验至少16 MiB可写空间。该检查不把云非RAM工作目录当成跨会话持久存储；Colab/Kaggle必须在释放前完成正式collect并核验原件。ROG自有目录是平台持久磁盘，不使用/tmp作唯一副本。若路径已存在，只读恢复原身份。源与输入执行前后校验；编译器原字节 RESULTS、错误/部分门、参数文件、stdout/stderr以及包装状态全部保留。外部工具只负责启动这个固定包装和把原件立即转至函数存储/Git，不能重派未知身份或修改预算。执行者应记录准备耗时、实际工具session、全部返回码、原件SHA与最终Git回读。

资源和25秒条件由实际运行回执核对，不把这份合同本身说成实际已施加的证据。没有新增ODE、金融、候选或训练调用；这不抹去旧原件的生成成本。
