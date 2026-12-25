# Coupled selected：独立真实退出外层

只运行已发布并逐字冻结的单个 mode，不自动串联资格与训练。资格 source 仅 21 文件（19 Python、2 文稿）及三输入；训练 source 是这一完整集合加已审 Stage C 三文件。两个目录分别 create-only 安装普通文件，不混入未声明 Python。
`SOURCE_FREEZE.json` 的 `files` 绑定 collect、原 Owner、此协议和实际 RUNTIME.json；`science` 为 qualification/training 各自的 publication 和科学 freeze SHA。没有从任意输入覆盖版本的自动通道。
原 Owner 逐字复用 a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372，不改收尾算法。外层自身不导入 Torch；先核科学源/输入、执行源、解释器与已列运行库字节，再创建唯一新 session leader。
科学 child 使用固定 venv 的 `python -I -B -c BOOTSTRAP`。bootstrap 明确插入已核 source 路径、设置精确 argv 后 runpy；不依赖 cwd/PYTHONPATH。child 实际检查 Torch2.14.0+cpu 与 NumPy2.3.5 版本，训练/资格模块才随后执行。
运行环境采用新隔离修复的 venv；旧共享 venv 缺原生库的失败终态/日志完整保留，不改原环境。固定 Python3.14.4 与同版 CPU wheels；RUNTIME 记录当前实际文件和显式链接链，不将旧 metadata 当成库可用性证明，也不声称穷尽了整个系统的动态库。
qualification 主 wait 900s、training 主 wait 7200s；Owner 单独最多 5s leader wait 和 5s adopted ECHILD 检查。H wholejob 分别 1050s/7800s、4GiB、CPU200%、nice10，OMP/MKL/OpenBLAS 线程均1。不是全 I/O 的绝对时限，也不是任意逃组子进程的通用回收保证。
事件日志异常只锁存失败、不阻断 cleanup。保持 leader 未 reap 的所有权后仅处理自己 group，记录真实 `Popen.wait` 返回；最后必须 ECHILD 且未观察额外 adopted child。超时或日志/收尾缺口均整体失败，不伪造成功。
最终 ECHILD 后仅做字节/JSON检查，不创建新子进程。内层 RESULT、精确计划、全部 manifest、失败文件缺席和首末身份均核对；独立保存 DRIVER_WAIT、stdout/stderr、events、外层 RESULT/MANIFEST。
外层 RESULT 自身不声称已观察自己的进程退出。必须另收 H 权威终态和全量 EOF；资格实际外层/child 均0、源不变且完整产物核验后，root 的既定条件授权才允许唯一正式9fit。未知执行只查原 job/key。
首次非预期科学失败保留，不修改容差/源或自动补跑。版本和路径变更只能先明确保存原失败并重新冻结。runtime 修复是环境前置工作，不计为 LHS 效果或科学资格通过。
