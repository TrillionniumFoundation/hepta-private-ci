# Circuit occupancy candidate003：EXECUTE / CHILD 独立静态审阅

结论：在固定可信数值源码、原计划仅调用一次、Linux isolated Python 的合同下，未见影响本轮单次执行和原件保留的阻断。接受进入原定唯一调用；本审阅没有导入、factory 求值、运行 driver、求解或测试。

审阅范围为两个完整外层：EXECUTE.py（10469 B，SHA256 db5279898e1f5be24b2deacc38f377c5074ca7de88c2bba661bdc28a777e5278）、CHILD.py（1725 B，SHA256 1fdae211d6ce79cebad50b52cb9b02754831ac5a85f2d485c39df2b0cc1cb505）。实际读取 EXECUTION_PLAN.json（SHA256 680411a3f2aea6da7aa2bfb540431c672df0fb6168e355948fd4e59a290e2923），两外层身份与其 source_files 精确一致；另只读 run_study.py 的显式模块加载及原始结果保全片段，核对 -I 不依赖隐式 cwd/sys.path。未重新审或执行四个数值模块的31案资格。

核查通过的实现：
1. 外层要求 Linux 和 isolated 标志、外部给定精确 plan SHA、完整固定9文件集合及字节/SHA；输出目录与源目录互不包含，并以 exist_ok=False 创建。
2. INTENT 和 stdout/stderr、LAUNCH、最终 PROCESS_RECEIPT 均 create-only；INTENT/LAUNCH/receipt 写后 flush/fsync，固定输出目录不能静默覆盖旧运行。
3. 唯一 Popen 使用明确解释器/argv、-I/-B、空 stdin、白名单环境、close_fds、新 session；Linux 子进程在运行 CHILD 前安装 CPU soft/hard 20/25s、AS512MiB、单文件FSIZE4MiB。
4. 原驱动同时核实际 rlimit。外层30s wall终止、16MiB磁盘底线和最终whole-child wall≤20s接受门不同：超最终门的完整结果仍被保留但不被认可，没有自动重试。
5. Popen 成功后的异常（包括 LAUNCH 写失败）进入拥有者 cleanup；TERM→有限wait→KILL→reap，未用PID去杀无关进程。启动前失败没有科学子进程。Popen 自身的创建失败由标准库负责收集其未成功返回的子进程。
6. CHILD 的审计 hook 禁止声明的 Python socket/进程API，finally 以create-only写blocked_api_attempts。它明确不是OS syscall隔离承诺；无需把它夸大为防恶意ctypes或任意原生扩展的沙箱。
7. -I 下 driver 用 spec_from_file_location 显式加载本目录模块；先安装 rational_work 再 solver，独立 reference 在已写/读回 primary seal 后加载，因此未见普通导入路径导致必然启动失败。
8. 只有原始driver complete/completed、31 primary和31 reference、checks全部一致、guard无阻断、源前后不变、原件逐项hash复核才设置accepted。结果与日志在判定失败前仍保留；getrusage(RUSAGE_CHILDREN)的原始值与时段定义没有伪装成请求级CPU归属。

范围说明：
- 单次由已冻结计划及根调用者控制；create-only阻止同输出目录重放，不是跨任意新目录/其他调用者的全局执行次数服务。
- TERM/KILL无法保证进程外部断电或SIGKILL下仍完成最终receipt；源码没有据此捏造终态。这里接受的是正常受控执行及可捕获异常的保全机制。
- FSIZE是每文件限制；总JSON16MiB来自已审driver的OutputStore和外层磁盘底线，不把RLIMIT_FSIZE写成总目录上限。
- 原组31案仍0次执行；本审阅只进行源码读取与字节身份比较，0科学/0native/0模型/0新参考计算。
