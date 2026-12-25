# Direct preference conditioning：一次资格执行封套

本封套只运行已发布的 894 比较资格，不运行训练；科学成功不能代替外部 H 的实际进程退出。`ownership.py` 沿用原通过 affine 876 资格的完整字节，SHA256 `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`。

## 来源和启动前置

`EXECUTION_FREEZE.json` 固定三个封套文件、四个科学源码根、原 131 参数完整 run/execution 根、原科学 freeze、两份实际发布收据及新的唯一输出根。四科学组为 adapter、base_core、qualification、upstream；原三个形成模块与五个上游快照不改。科学 freeze 的 prior manifest 钉住两棵原结果完整文件集，先逐件验证，结束后再验证。两份发布收据都要求固定 commit、实际观察 commit 相同、内容和 Git blob 完整回读相同及真实 ref exit 0；执行收据以 `source_freeze_sha256` 绑定执行 freeze，不把科学 freeze 混入该字段。

封套启动用固定 `/usr/bin/python3.14 -I -B`；版本、可执行文件大小/SHA 和三包入口 SHA 必须符合科学 freeze。NumPy/SciPy/mpmath 的实际版本和模块入口由科学入口再次核实。此绑定不声称已验证整个安装树或所有 ABI。线程环境固定 OPENBLAS/OMP/MKL 各 1。输出必须不存在，并且与全部源根和原结果根无祖先或后代重叠。外层创建新的空 cache，科学子进程用 `-I -B -X pycache_prefix=<fresh cache>`，不会把已有 pyc 当来源。

## 所有权、时限与日志

预算为科学 main 内 600 秒、封套自入口起 650 秒、H supervisor 720 秒；H 申请内存 4 GiB、CPU 200%、nice 10。不同层时钟互相重叠，不相加，不称内核耗时；nice 是启动请求，不独立声称进程实际优先级已经读取。

Owner 先核单线程、SIGCHLD、同 syscall PID 命名空间和初始 ECHILD，再创建唯一自有 session leader。等待最多 min(620 秒，封套剩余预算)。若超时或异常，只对持有未 reap leader 所保证的自有 group 做一次终止尝试；之后独立等待终态，先 WNOWAIT 观察、再实际 Popen.wait，并核两者退出码相同。最后 drain 已收养后代，只有最终 ECHILD、空 observed 才可成功。未知脱组活后代不被假称已清理；其发现/清理能力仍限既有 Owner 契约。

事件写入错误锁存，不让记录错误中断 cleanup；任何一次日志失败、最终 flush/fsync/close 失败、来源首末不同、时限耗尽或科学输出不闭合都不能 passed。启动前 verify/mkdir/open 的早期失败由外部 H 的真实终态/双流保留，不虚构此时已有完整内层 RESULT。

## 成功范围与收回

科学完整清单必须闭合；RESULT 绑定当前科学 freeze/publication，明确 840 坐标比较、54 状态方向比较、1799 次完成 forward、6 次 reverse、5397 次 body、3 结构病例、3 个零 v 保存面对照、4 个 aliasing forward、1 个公共偏移 forward。要求原模型重跑 0、优化/训练更新 0、错误/失败检查/日志错误均为空且来源首末相同。894 是差分比较数量，不把额外断言数或保存面对照混算进去。

外层保存 COMMAND、BEFORE/AFTER、完整 stdout/stderr、所有 Owner 事件、科学全部输出、RESULT 和完整 MANIFEST。外部还必须保存 H 的原 request、launch、所有实际 status/read、真实退出及双 EOF；外层 RESULT 中的成功不替代这项。失败不改容差或病例，不自动重跑；未知状态只恢复原身份。最终公开投影去除私有路径和 nonce，完整原件继续保留。
