# HIA wrapper v2 独立静态审阅

最终候选三源共 325 行，清单 SHA256 为 `e8de40ed691b816bd992e4ad95e53a28587882be27ed1a4a0017824c577f9af6`。逐行审阅及两份 Python 的 AST 解析完成；修正启动文件绑定后，未发现剩余确定错误。没有 import 候选、调用 Owner、发信号、打开 pidfd、启动子进程或执行资格／模型。

## 已发现并闭合的来源问题

初版外层只核验同目录固定 `run_qualification.py`，实际启动路径仍可由 `--driver` 指向另一文件。最终外层先 resolve 路径、拒绝非 `run_qualification.py` 名称，再计算实际启动路径的 `launched_driver_identity`，要求与旧五源中该项一致。这一修正发生在 v2 首次执行之前；初版身份与问题说明仍由候选清单保留。

最终 `outer_v2.py` SHA256 为 `fdfbbc3e1f4d8a5058a89f6984025ded65939c6ace0d171bacee34ba257ba7d0`，`ownership.py` 为 `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`，协议为 `906c975d22496cca43d3f0754cc8c96c8e96dad5b9405fad1c5136ebf7149058`。

## 所有权与收尾顺序

`prepare` 在新单线程 Linux x86-64/glibc 进程中核对 ctypes sigaction ABI，读取实际 SIGCHLD disposition 和 flags，要求默认 handler 且没有 SA_NOCLDWAIT。它同时核对当前与 children PID namespace、初始 `waitid(P_ALL)` 的 ECHILD，并设置且读回本进程 subreaper。此处的运行条件由源代码要求，本次没有实际执行这些 syscall 去验证当前环境。

leader 只从本进程的 Popen 创建结果取得，使用新 session。观察用 `WEXITED|WNOHANG|WNOWAIT`，保留 waitable leader；没有提前 poll/wait 回收的旁路。默认 SIGCHLD、没有 SA_NOCLDWAIT、唯一等待者这三个条件共同支持未回收 PID 不被复用。发信号前再次确认所属 child、namespace、PGID/SID 与该 leader 一致，且最多对这个 group 尝试一次 SIGKILL；之后才通过原 Popen 对象回收，不在 reap 后再次使用旧 PGID 发信号。[Linux pidfd_open 的 PID 保留条件](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)、[Linux wait/WNOWAIT](https://man7.org/linux/man-pages/man2/waitid.2.html)。

`reap_leader` 前再次用 waitid 确认 child 所有权，避免 Popen 对 ECHILD 的处理被误读为真实退出码。收养子进程阶段对 `None`、终态 siginfo、ECHILD 和其他异常分开处理。终态 child 只按 waitid 返回的本进程 namespace PID 回收；前后 siginfo 必须相同。None 不视为空；只有 ECHILD 才标 complete。Python 官方接口也明确区分这些返回值。[Python 3.12 os.waitid](https://docs.python.org/3.12/library/os.html#os.waitid)。

subreaper 可接收祖先链中的孤儿后代，setsid 本身不消除这种收养关系。但原 worker/linker 明确创建独立 session，leader 的 group signal 不覆盖这些 group。因此候选正确保留“脱组活 child 仍可能存在”的边界：5 秒内未得到 ECHILD 即 incomplete，不能声称统一终止完毕。[Linux PR_SET_CHILD_SUBREAPER](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html)。

## 成败、费用与历史边界

源码要求 driver exit 0、未 timeout、无执行／所有权／身份异常、最终 ECHILD 且没有意外收养 child 被回收，才整体通过。任何收养回收记录非空亦失败，不会用“现在已空”隐藏不正常的子进程生命周期。5 秒宽限耗尽时，`output_complete=false`、`cleanup_incomplete=true`；可能仍有写者的文件清单仅是前缀快照，协议已明确。

180 秒是 leader 主执行等待期限；另有最多 5 秒 leader 回收等待、5 秒 adopted 观察宽限。文件 I/O、fsync、身份读取不等于这些等待计时，不能把它描述成包含所有 I/O 的绝对 190 秒终止保证。候选也没有承诺任意 clone、namespace 或 daemon 行为的通用回收。

旧科学五源及 freeze `9b905ea69c4f8e9b6f3af5898c613259bda1670cb3b2a69b37b8770c3a925174` 保持原样；原 425 字节调用、12 标量调用、两次构建与原 worker 资源约束不因本修改改变。旧 outer failed 1／内部 driver passed 0 的运行仍封存。本结论是静态审阅通过，不是 v2 执行、cleanup 或科学资格已经通过。
