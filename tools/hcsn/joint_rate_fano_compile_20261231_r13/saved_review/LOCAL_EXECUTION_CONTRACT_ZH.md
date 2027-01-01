# R13 独立保存复核：本地唯一执行补充

根节点已据全文独审授权一次保存算术；ROG当前ENOSPC，不在ROG派发。本次复用只读本地179016B R11与597456B父原件，均已独立SHA核对；只新增37780B R13结果副本、原冻结checker、48B实际字段和小原件。

原checker保持0d82e1a8d785255ccc15b2be0c7b5b737338afac逐字不改，SHA115d361a1f00462dfb5d90effbbb62de9f7940e0844c5bd8b8e06c0afbc63058。source_model独审为5df01418ec300c819508660f809b6e205d111093。

run_local_review.py与checker在同一个Python进程内运行，0子进程创建、0原compiler、0ODE。进程进入后立即安装不延长的默认25秒SIGALRM、CPU2单核和AS256MiB硬/软限；CPU软/硬20/25秒、FSIZE1MiB、CORE0。外部另用GNU timeout --foreground --signal=KILL 25s，从Python启动前监督该唯一进程；外部timeout由taskset同样固定CPU2。只声明目标进程AS256MiB，不虚称监督器和平台内核也包含在该数字中。

现有RECEIPT/RESULTS或pending意味着恢复原身份，不覆盖重启。执行前可用空间至少768KiB；checker结果≤128KiB并保留其临时检查点。runner结束前的回执、源/结果哈希及真实资源读回在25秒计时内。正常外部终态由exec真实exit_code另存，不能把进程内accepted字段单独当成外部回收证明。超时只终止该无后代的自有进程，保留已有前缀，不重跑。

唯一命令：

/usr/bin/taskset -c 2 /usr/bin/timeout --foreground --signal=KILL 25s /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 -I -B /workspace/scratch/3c210f35677b/hcsn-r13-independent-review-local-20261231-v1/run_local_review.py

生命周期与目录名绑定同一逻辑请求hcsn-r13-independent-saved-review-20261231-v1。代码冻结和AST不是算术执行；结果须另行记录实际UUID、18门、外部终态、前后原件身份和全部新增成本。