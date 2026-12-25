# Selected trajectory：实际退出与所有权外层候选

本组只有标准库代码。当前只复制既有 ownership.py 原字节、写源码和 AST；没有 import 候选、读取训练数组、构造模型、资格、训练、创建子进程或发送信号。科学源码在相邻 selected_trajectory_training_20261221，独立 freeze；本组另以 `hepta.selected-trajectory-execution.freeze.v1` 冻结 OWN_NAMES 五文件。正式执行仍需先发布两组完整 freeze 并逐字节回读。

## 固定接线

`collect.py --mode qualification` 只运行资格；`--mode training` 只运行训练，必须额外给上一项资格目录、退出收据及其 SHA。不会从资格自动启动训练，也不会失败后补跑。全部输入、旧模型、解释器 prefix、两个 freeze SHA 和两个 publication 都显式传入。实际科学 driver 是固定相邻目录的 qualify.py/train.py，不能用任意 argv 替换。

输出根目录必须全新且独立。collector 在 `stage/` 创建唯一 stage wrapper；wrapper 在 `stage/qualification` 或 `stage/training` 创建唯一科学进程。真实科学流保存在 `stage/stdout.log`、`stage/stderr.log`，wrapper 流保存在 collector 根目录的同名文件。训练每100步的进度在科学 stdout；运行期间可按明确任务路径只读观察。任何失败都保留原目录和日志，不覆盖旧身份。

wrapper 先验证科学15源、科学 freeze、七个固定 train/初始checkpoint身份、旧 model.py、本组五源和本组 freeze。父进程使用固定 Python3.14.4 及显式隔离 prefix，解释器实际文件摘要前后相同；科学子进程进一步验证 NumPy2.3.5/Torch2.14.0+cpu、模块路径和2/1线程。此处未宣称整个环境内所有文件已有逐字节快照；运行环境选择与 Colab/Kaggle 优先核查由正式执行前另记，本候选没有创建云任务。

## 等待和收尾

ownership.py 原字节 SHA为 `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`，来自已发布的 hia_wrapper_v2_20261221；不修改既有文件或MCP配置。它仅接受 Linux x86_64/glibc、64位指定sigaction布局、单线程、SIGCHLD默认且无SA_NOCLDWAIT，并先确认 ECHILD。只读 `/proc/self` 的本进程 namespace/status，不枚举或从proc数值路径取其他PID。

scientific leader 经 Popen `start_new_session=True` 创建；PID取自本进程OS子进程创建结果。等待使用同命名空间的 waitid WNOWAIT 保留 leader。确认自己的 leader/session/group 且PID尚未reap后，只对这一个自建组发送 SIGKILL；随后实际 Popen.wait 及本subreaper的ECHILD结束检查。正常完成后仍执行该清理步骤。只有明确 `complete=true, observed=[], final_waitid=ECHILD` 才可通过。

资格 leader 等待窗口固定900秒，训练固定7200秒，leader reap与adopted等待各5秒。这不是所有预检、哈希、JSON、fsync、设备I/O或整个任务的绝对上限。对于主动逃组的live后代、不可中断内核等待、外部SIGKILL或主机失联，不宣称普遍可靠终止；不能确认时为失败/cleanup_incomplete，不能猜成功、换key覆盖或信号未证明身份的进程。

collector 自身也先用同一Owner.prepare证明默认SIGCHLD、单一waiter和同命名空间；对自建wrapper先取得 WNOWAIT 的确切终态，再实际 Popen.wait，并比对退出码，最后确认自己的ECHILD。collector不以内部passed代替OS退出。局部记录/中断错误后仅等待原子进程，保存失败，不创建替代进程。上游强制终止的普遍收尾仍不在此保证内。

## 资格收据和训练门

只有 wrapper 真exit0、科学driver真exit0、未超时、两层ECHILD、完整科学manifest、全部声明路径/更新数、源/输入前后不变同时满足，collector才写 `QUALIFICATION_EXIT.json`。`actual_exit_code` 的范围明确是collector亲自wait的stage wrapper；另有 `scientific_driver_exit_code`。该收据绑定科学driver、两个publication/freeze及科学/外层manifest，并符合已审 training_state.qualification_gate 的schema。训练过程本身仍复核其精确SHA及全部资格原件。

成功的stage在退出前fsync文件与目录；collector核验该真实退出后才声明相关输出durable。其自身最终结果和完整manifest再次fsync。collector自己的真实退出还必须由上游工具/进程收据记录，不能把内部RESULT、打印行或计划命令伪装成工具原回包。若上游工具提供原始terminal/read回包，完整另存；若仅有会话观察，必须如实标明证据边界。

科学主线仍是原定1920 forced、12 sampled π、6 greedy资格与9fits/5400更新/691200训练π路径；没有新增科学调用、数据或调参。全部原始结果在实际运行主机保留，可按已闭合fit串行归档/送Library，避免要求小型本地共享盘同时容纳全包；不删科学原件、不减训练数量。
