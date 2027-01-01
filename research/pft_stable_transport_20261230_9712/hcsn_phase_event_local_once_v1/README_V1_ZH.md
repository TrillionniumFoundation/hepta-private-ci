# Phase4 本地单次执行入口 V1（准备态）

这是一份单文件外层，复用已审 Schur Actions 外层的只读身份、独占写入、pipe/selectors、wait4、只清理自身未收割进程组和有限收尾模式。没有修改 Phase 的 14 份源，没有另加资格套件。

根代理已观察 /usr/bin/python3 为 3.13.5，NumPy 2.2.4，SciPy 1.15.3，并已物化和核对原 14 文件。因此本入口不建 CI、不安装或下载任何依赖。先前只查过官方 runner/PyPI 元数据，没有执行 setup 或下载 package 字节。该路线已停止，不混入本次费用。

## 调用与原件

准确命令、SHA 和路径见 PROTOCOL_V1.json。外层必须使用 /usr/bin/python3 -I -B（不加 -S，实际已安装的包需要正常 site 路径）；子进程同样 -I -B。脚本与 actual_local_v1 输出放在原科学目录外。所有输出独占创建，不覆盖任何原件。

只有一次科学 Popen。子进程 stdout/stderr 是 PIPE，因此子进程 RLIMIT_FSIZE=0 不会拒绝 stdout；落盘由常规外层完成。完整 child.stdout 至多 1 MiB，child.stderr 至多 64 KiB，INTENT 至多 32 KiB，TERMINAL 至多 64 KiB。四者上限合计 1,212,416 字节。源读取、runtime 绑定与后核均为字节/metadata 操作，不导入 Phase、NumPy 或 SciPy。

runtime before/after 记录实际 interpreter binary、模块定位、package __init__ 和 METADATA（或 PKG-INFO）字节身份；安装布局有 RECORD 则也核它，缺失时明确 false，不杜撰。该有限绑定不等于完整已安装目录或 BLAS 库的字节证明。科学原回执还须报告预定 NumPy/SciPy 实际版本与同解释器。

## 收尾与成本

CPU 90/95 秒、AS 512 MiB、1 CPU、内部 alarm120 秒沿用原科学预算。外层从 Popen 前开始观测，130 秒循环门，异常仅 SIGKILL 自身未收割 child 的进程组，再等待10秒 wait4。正常完成必须有退出0、两pipe EOF、原始JSON通过及 source/runtime before-after 相同。

attempted但没有handle、或未取得wait4终态时保持 unknown、whole_child=null，不称0执行、不重放。科学失败日志完整保留；stderr的有限错误消息不替代原始stdout。最终TERMINAL写入/flush或外层退出失败也不能被内部通过覆盖。

wait4提供完整科学子进程 CPU/RSS；wall是父进程从启动前到观察终态的经过时间。外层自身成本截至 terminal 序列化前；完整父进程/执行服务费用仍为null。130秒循环不保证中断阻塞Popen或文件系统系统调用，根代理的普通执行终态监督必须保留外部超时事实，不能因此再次派发。

## 复用差异与未执行状态

相对已审 Schur 外层，本单文件去掉 GitHub event/admission、原archive及四科学文件处理；增加 Phase 冻结源/既有本地版本绑定和原7/16/5回执检查。wait4与收尾结构保留，等待500→130秒、stdout64KiB→1MiB、child CPU450/460→90/95、FSIZE→0；不施加旧Schur的nice/NOFILE32。五个线程环境变量固定为1。

准备阶段只有文本编写、静态通读、Git身份hash和未引用tree；0 import、0 AST/编译、0 新/旧控件、0 ODE、0 模型、0 数组、0 CI/H、0 commit/ref。没有静态检查冒称实际通过。本目录作为仓库工作交付保存在未引用Git树。
