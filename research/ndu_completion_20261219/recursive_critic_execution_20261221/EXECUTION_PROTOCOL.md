# 固定 Critic V2：独立外层的系统链接绑定修订 V2

本修订是 SOURCE ONLY，没有运行 checker、旧 reference、新元数据准备或 Owner。此前 V1 元数据已因标准库链接门真实 failed/exit1，原件完整保留；本修订只写源码和 AST，不把该失败改成通过。原科学六源保持 d61c6bb6a834cc6c222c7ac8c47755e3b01dcc48，数学预算保持 62 例 / 366 具名检查。

## 绑定与启动

独立 execution 目录只允许 collect.py、outer_common.py、EXECUTION_PROTOCOL.md、SOURCE_FREEZE.json 四个普通非链接文件。collect 在导入 outer_common 前核四项目录和传入的外层 freeze SHA，再核全部三源。外层 freeze 由独立准备程序生成，绑定科学 freeze 完整身份和原 Owner a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372。

fixed 根恰含 execution、ownership、recursive_critic_qualification_20261221、recursive_critic_bounds_20261221、recursive_reach_adjoint_20261221 五目录。各自目录清单、六科学源、七输入、两个 freeze 和 Owner 首末核对。不存在科学导入或原参考运行前的路径扩展。

实际解释器必须是准备所得的 CPython 3.14.4 / 52e0a13e…，使用 -I -S -B -X pycache_prefix=<准备绑定的新任务空目录>。标准库完整普通文件清单/字节、原缺失查找路径、实际 sys.path、环境 loader 键、所有已导入模块和本进程映射文件都按 runtime 检查。运行中可加载已冻结的标准库/Owner 模块，因此首末实际 loaded 列表分别保存；要求相等的是完整 frozen 身份集合，且两次 loaded 都必须落在声明集合内。

系统 stdlib 根固定 /usr/lib/python3.14，只接受已观察的三入口：_sysconfigdata__x86_64-linux-gnu.py、sitecustomize.py、config-3.14-x86_64-linux-gnu/libpython3.14.so。首层文本、唯一允许的 libpython.so.1 中间节点及三个普通最终目标与准备代码相同；逐层 readlink 链、最终 bytes/SHA 必须完全等于 runtime.stdlib_links。其他/目录链接、循环、未知链节点和非普通目标一律拒绝，目标权限错误直接失败。-S不变，sitecustomize/usercustomize 必须不在 sys.modules。系统链接例外不应用到科学、外层或 Owner 源码目录，亦不修改系统链接。

冻结不提供并发写锁，不把首末字节检查宣称为抵抗所有并发源码替换的机制。没有更改环境变量来制造通过，也不修改用户缓存、全局解释器、MCP 配置或原科学文件。

## 唯一进程与资源

预定 ROG durable H 请求一次，whole-job 300 秒、memory_max_bytes=536870912、CPU100%、nice10。工具实际请求和权威终态另保存；源码记录要求的资源值不代替操作系统实际生效证据。

collect 只有一个科学 child：固定解释器与上述 flags，固定 check_critic.py、两者一致的 publication、传入科学 freeze SHA，输出到全新任务 qualification_v1/science。qualification_v1 位于 fixed 之外。首次失败保留，不自动重跑或删输出。

复用原 Owner：单线程、SIGCHLD 默认、相同 PID namespace、初始 ECHILD、子 reaper；自己的 start_new_session leader 由 WNOWAIT 保留 PID 身份。180 秒 child wait 后（正常完成也一样）只对已证明属于自己的 retained leader group 进行原一次收尾，真实 Popen.wait 最多 5 秒，再最多 5 秒收养子进程观察/回收。最终成功要求 ECHILD 且 observed=[]。本科学不声明创建额外进程。

无法证明范围的 PID 不发送信号；出现脱组存活后代、None、wait/namespace/IO 异常均整体失败并保留 cleanup_incomplete 等事实。180+5+5 不包括任意阻塞文件系统的绝对时间，H300 是独立上层监督；本合同不保证所有异常场景都能留下完整结果或回收逃组后代。

## 日志、结果与失败

Owner 回调使用不抛出日志 I/O 异常的 emit，锁存错误后继续必要 owned cleanup。最终事件、journal.flush/fsync/close、两个 child stream 的同步与关闭均纳入整体通过条件。任何已锁存错误不写成功 EXIT_RECEIPT。若输出目录或最早 journal 建立失败，可能只有 H stdout/stderr/退出原件；不把缺 RESULT 当作通过。

DRIVER_WAIT 保存真实 Popen.wait 返回和 cleanup。OUTER_RESULT 分开 actual_child_exit_code、timed_out、cleanup、日志错误、科学检查和内部 intended_exit_code。成功 EXIT_RECEIPT 仅证明本外层观察到的 child0/ECHILD；若其后写 manifest/stdout 失败，H 仍可非零。整体完成必须由上游真实 H exit0、未超时/取消、output_complete/output_durable/terminal_publication_confirmed、全部 stdout/stderr EOF 和完整 MANIFEST 联合确认。

科学输出门独立读取已保存三文件和它们的字节清单，要求首末科学身份一致、18 次参考完成、全部组/负项计数固定。records.jsonl 的结构推导为 578 行：begin1、node126、direction48、counterexample4、update31、named_check366、structural_totals1、finished1。逐具名 passed 和边界记录均核对，但不重新执行数学/reference，不将结构检查计为新增数学断言。

原62/366结果即便通过，也只覆盖确定有限夹具；不是训练、真实多模态模型、学习critic全域残差或部署提升证明。正式执行之前仍须根全文审阅、冻结发布、真实 Git 字节回读和单独唯一运行授权。
