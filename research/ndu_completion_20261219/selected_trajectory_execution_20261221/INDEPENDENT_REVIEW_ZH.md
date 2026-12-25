# Selected trajectory 执行外层独立静态审阅

## 结论

候选五文件543行、4份Python AST已完整读取，绑定清单 SHA `e7cf85892aae5707f1c3c9f7b734f5db32d06c9ad4afaf8201af9bbf977ae732`。源码首末身份相同；与此前静态通过的15份科学源逐项对应。当前未发现确定错误。

本审阅只运行自有的源码复制、SHA、AST与字面量清单检查。没有import候选、调用其进程/所有权API、发送信号、解码数组、构造模型或执行资格/训练。实际执行能力与退出结果仍须另取真实原件。

## 固定依赖和 argv

io_common 的 OWN_NAMES 恰好覆盖本组五文件；SCIENCE_NAMES 与科学 experiment_io.SOURCES 的15项顺序及集合一致。两份freeze均核精确SHA、schema与文件身份，科学输入七项、原model身份及900/7200秒等待值均核对。科学子进程还会检查完整PLAN和固定七输入合同。

父/子使用显式同一Python3.14.4与隔离prefix，解释器实际文件摘要首末一致，科学入口另检查NumPy2.3.5/Torch2.14.0+cpu、模块位于prefix及2/1线程。此合同不等于整个环境内容的快照。publication只在代码内检查40位十六进制格式，实际Git原文回读仍由上游冻结流程提供。

collector→stage传科学参数及mode、execution freeze/publication；stage→科学driver移除execution专用参数，固定选择相邻目录qualify.py或train.py。training额外传qualification目录、receipt及其SHA；qualification拒绝这三个多余参数。输出必须是新目录。单次调用只启动指定mode，没有资格结束后自动进入训练的分支。

## Owner、终态及收尾顺序

ownership.py与既有已发布版本逐字节相同，SHA `a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372`。断言前提由非优化解释器保证；prepare检查Linux x86_64/glibc、sigaction布局、单线程、SIGCHLD默认且无SA_NOCLDWAIT、同PID坐标及初始ECHILD，然后启用并回读本进程subreaper。

stage只持有其Popen创建的scientific leader；WNOWAIT保持leader未回收，核group/session及namespace之后，最多对该自建组一次SIGKILL，再实际Popen.wait回收leader。未reap身份避免信号时PGID复用。ECHILD与“waitid暂时没有终态”明确区分；cleanup必须complete、observed为空且最终ECHILD。任何已观察adopted child都会使本合同不通过，即使它之后被回收。

collector也独立prepare。其正常顺序为：Popen创建唯一stage → 阻塞waitid(P_PID,WEXITED|WNOWAIT)取得终态 → 实际Popen.wait → 退出码与si_code/status一致 → collector自身waitid(P_ALL)必须ECHILD。None或残留终态均失败。正常路径没有从proc枚举推断其它进程身份，也没有在最后ECHILD后创建新子进程或导入科学模块。

若局部记录/中断失败，collector仅等待同一个已创建子进程，不创建替代执行。stage保留失败、源码后验、日志和可获得的cleanup状态；缺失timed_out/driver状态不会被默认成成功。

## 与 training_state 的收据逐键绑定

| 训练门消费键 | collector的来源与范围 |
|---|---|
| schema | `hepta.selected-trajectory-training.qualification-exit.v1` |
| actual_exit_code | collector实际wait的stage wrapper，要求0 |
| terminal_state | stage真实退出、两层收尾验证后为succeeded |
| timed_out | false，并核stage记录 |
| output_complete | leader回收、stage observed为空及两层ECHILD |
| output_durable | 已实际退出stage先完成文件/目录fsync |
| exit_confirmed | stage实际wait与先前未reap终态码匹配 |
| source_freeze_sha256 | 同一科学freeze参数 |
| publication | 同一科学publication参数 |
| driver_identity | stage保存并核对的实际qualify.py身份 |
| qualification_manifest_sha256 | 完整stage/qualification清单实际SHA |

训练门还核receipt原文件SHA、qualification全体成员集合/大小/SHA及完整RESULT中的seed、1920/12/6路径、216差分、4个pair/12项标量梯度等。stage与collector对科学manifest分别核对；收据另含科学driver退出码、wrapper manifest及execution freeze/publication。以上键与已审training_state.py相容。

## 必须保留的边界

900/7200秒是scientific leader等待窗口，reap和adopted各加5秒；预检、哈希、JSON、fsync、设备I/O及collector阻塞等待没有统一绝对墙钟界。不可中断内核等待、逃组活后代、上游强制终止或主机失联，不在普遍终止保证内；不能确认收尾便失败或incomplete，不推断成功。

收据的actual_exit_code明确是stage退出，collector不能自己观测自己的未来退出。它仍可能在写好stage成功收据后，于最后身份检查或自身封存失败。此时必须以上游观察到的collector失败为准，不能仅凭QUALIFICATION_EXIT文件存在启动训练。同理，内部RESULT可先于最终fsync/OS退出写出，不能替代上游真实退出。这一边界与候选协议及分阶段授权相符。

本报告只确认静态接线与声明范围，没有宣称新qualification、训练或所有权实际运行已经通过。
