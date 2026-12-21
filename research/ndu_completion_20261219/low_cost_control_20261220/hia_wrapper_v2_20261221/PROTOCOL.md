# v2：正常完成后的自有子进程空状态确认

本版本修复正常 driver 完成后的收尾确认方法，不宣称所有超时情况下都能可靠回收每个后代。候选阶段只做源码/AST/身份审阅；不编译、不运行 kernel 或 v2、不发信号。根代理发布冻结候选后另行授权唯一新执行，使用新输出目录。旧 outer 及第一次整体 failed 1/inner passed 0 的 437 次调用全部保留，不改写历史。

## 1. 只读诊断事实

诊断原件在独立 hia_wrapper_v2_review_20261221：该次 getpid=5，/proc/self 指向 5，/proc/thread-self 指向 5/task/5，status 中 Pid/NSpid 也为 5。两种 children 路径均 FileNotFoundError。当前证据不支持 namespace 数字错配；未读取实际 kernel config，不能将缺文件确定归因为某配置。

Linux 文档说明 children 文件是可选接口，且并发退出时可能漏掉其他 child。因此不用它判定完整空状态，也不把其中数值 PID 传给信号接口。[proc_tid_children(5)](https://man7.org/linux/man-pages/man5/proc_tid_children.5.html)

## 2. 科学检查保持不变

原科学五源对应 publication a9ac8b913047d48c5afb22139da99b7266684400、freeze SHA256 9b905ea69c4f8e9b6f3af5898c613259bda1670cb3b2a69b37b8770c3a925174，字节不改。仍用 180 秒主执行 deadline、原 worker 20 秒父级 deadline、10 秒 CPU/256MiB/core 0、两次预定 build、437 次 native 调用与原预期退出码。固定 Hepta/工具链/合成域不变，不修改 clang_capture。

原 native_call 和 Hepta clang_capture.run_bounded 都显式 start_new_session=True。一个新 leader processgroup 不覆盖全部 worker/linker。v2 不改变这一行为，不以 group signal 成功代替完整收尾确认。

## 3. 所有权与 PID 坐标

wrapper 是新的 Linux x86-64/glibc 单线程进程。启动前读取实际 libc sigaction：SIGCHLD 为默认且无 SA_NOCLDWAIT，不重设处理方式。ctypes 固定此 ABI 的 128B sigset、152B sigaction（flags/restorer 偏移 136/144）；其他平台拒绝。确认当前 PID namespace 等于 pid_for_children、初始 waitid(P_ALL) 返回 ECHILD，再设置并读回本进程 subreaper。

唯一 leader 由本进程 Popen(..., start_new_session=True) 创建；控制 PID 只来自该 OS 子进程创建结果。v2 不从 procfs 数字推断控制 PID，不开 pidfd，不扫描其他进程，不改变 namespace、MCP、slot、既有服务或 compiler。操作前再次核对自身 namespace 未变。

等待 leader 用 waitid(P_PID, leader, WEXITED|WNOHANG|WNOWAIT)，不提前 reap。非 None 结果必须绑定同 leader 和终态 si_code；ECHILD 是所有权失败。唯一等待者、默认 SIGCHLD 且无 SA_NOCLDWAIT 时，未回收 leader 保留 PID，不能被重用。[wait(2)](https://man7.org/linux/man-pages/man2/waitid.2.html)；[pidfd_open(2) 的 fork/回收条件](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)

唯一 group signal 前确认 getpgid(leader)=getsid(leader)=leader。这些数值与 Popen child PID 都由本进程 namespace 的 syscall 提供。未回收 leader 固定这个自建 session/group 身份；只对此 group 发一次 SIGKILL。尝试前后写入并 fsync 事件。ESRCH 仅在此前已观察 leader 终态时接受为空组；活 leader 的 ESRCH 失败。所有权/namespace 核对失败不猜 PID 发信号。

随后使用原 Popen 对象等待并回收 leader，最多 5 秒，记录实际退出码；回收前再用 WNOWAIT 确认所属关系，避免 Popen 的 ECHILD 处理被误写成真实返回码。回收后不再向旧 PGID 发信号，无第二次 group signal 或自动重启。

## 4. ECHILD、None 与回收证据

subreaper 接管变成孤儿的普通后代；setsid 不改变这一父子收养关系。[PR_SET_CHILD_SUBREAPER](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html)

leader 回收后，最多再观察 5 秒：

| waitid(P_ALL, 0, WEXITED\|WNOHANG\|WNOWAIT) | 含义与动作 |
| --- | --- |
| ECHILD | 确认没有本进程可等待的 child，complete=true |
| None | 仍有尚未进入请求终态的 child；有界等待，不能当空 |
| 终态 siginfo | 仅按该内核返回的自有 child PID 再 waitid 回收；前后 siginfo 相等；不向它发信号 |
| 其他错误 | 失败，不降级成 complete |

Python 也明确区分 None 与 ChildProcessError。[Python 3.12 os.waitid](https://docs.python.org/3.12/library/os.html#os.waitid)

通过条件为：driver_exit_code=0、未 timeout、无执行/所有权/身份错误、最终 ECHILD 且没有意外收养 child 被回收。descendant_cleanup.observed 保存实际回收的 siginfo；非空即失败。若宽限结束仍未 ECHILD，cleanup_incomplete=true、output_complete=false、整体 failed；可能仍有写者的 manifest 仅是读取时前缀快照，不称完整终态输出。

对持续运行且已脱离原 group 的未知 child，waitid(None) 不给出可安全信号的身份。本版本不猜 PID、不扩大扫描、不保证将其终止；记录实际 waitid/信号/reap 轨迹与未闭合状态。适用范围限冻结工具普通子进程，不宣称任意 clone/namespace/daemon 行为的通用回收或沙箱保证。

## 5. 冻结与原件

本目录 SOURCE_FREEZE.json 只列 ownership.py、outer_v2.py、PROTOCOL.md。外层检查旧五源、新三源加新 freeze 的前后身份；原科学 driver 自己的检查保持。保存 stdout/stderr、events.jsonl、START/RESULT/MANIFEST、两 artifact 和全部原科学输出。

实际 --driver 先 resolve，只接受名称 run_qualification.py；启动路径自身的字节身份必须等于旧固定 freeze 中该文件的身份，不仅检查同目录另一文件。静态审阅发现的任意 driver 路径缺口在首次 v2 执行前修正，初版候选摘要另存；旧 v1 科学执行不变。

记录未回收观察、信号前提、实际 syscall 结果、leader 真实回收、adopted child 回收与最终 ECHILD/未闭合状态。首次非预期失败保留并停止；任何后继执行须另经审阅、发布和明确授权。
