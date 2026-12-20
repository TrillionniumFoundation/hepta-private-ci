# Cached breakpoint v2：父子载体独立静态补审

审阅完整 launcher 9e2db537e39d1b316dfd6641a58b9093ef7066de（331行15430 B）、RUN51253b5b6e0a2a05f1e1d078649b6545fba62cc4、PROCESS076a357a2fe2041d06619972ebd6f497087ad009、合同71aba581da5b1c1bd406df9f87aa165958822390及预算25ee7db45071edbe578ff0ea70db3a3be46bafd5。此补充与668行科学source peer45aa7744999aaec7c53c4ce293dd306d609e5d14合用；无声明范围内剩余静态阻断，未运行父进程或科学子进程。

## 调用与身份

1. PROCESS 使用明确的 exec 前缀及冻结绝对 Python3.12.16 路径、-I -S -B -u、launcherSHA/RUNSHA/one-child。父的 sys.argv 长度5与冻结调用吻合；唯一 Popen 为直接 argv、shell=False、close_fds=True、新 session，科学子 sys.argv 等于完整 child_argv[5:]，长度6。没有第二次启动或重试路径。
2. 父只读核自己的源/RUN、子源/INPUT SHA与字节、固定完整 argv；不装载科学模块。新source/INPUT分别5669be05/21464ac3，所有指针与源审相同。冻结 RUN 的 data、child_out、parent_out 三条路径互异；源码要求输出未存在，父子输出分别create-only。
3. 子只读执行前已固定的11原件。父于观察到子结束后核 present child names、唯一manifest行、每件完整bytes/SHA/Git、总量、RESULT/RECEIPT和实际argv/exit；完整菜单状态另要求20文件。不是只读manifest元数据后就宣称原件齐全。

## 时限、资源与失败路径

4. 子deadline从 Popen 之前计180秒至观察到reap；timeout/logoverflow启动同一termination_started时点，TERM后2秒KILL、再3秒reap。finally cleanup沿用原时点，不再给第二个5秒窗口。子已reap后的pipe EOF至多再等2秒。仍未reap、日志超量、EOF不完整、artifact缺失或身份错误都不作为成功运输。
5. 父main入口200秒自退出处理器会杀仍运行的child group；父20秒CPU soft触SIGXCPU同样清理后退出。Popen前的源码/RUN预读也处于父时钟内。信号硬退出可能来不及写receipt/manifest，此时只能保prefix；这里没有将进程限额声称为一般内核阻塞情况下的绝对完成保证。
6. 父AS软128MiB/硬256MiB、CPU20/161、FSIZE2/4MiB；科学子按冻结值设置AS256MiB、CPU160/161、FSIZE4MiB。父保留足够的继承硬界使子能设置自己的软界。两者继承同一允许CPU affinity及nice≥15；这是两个进程限制，没有整体256MiB或cgroup配额声明。
7. 父CPU/RSS与reaped child CPU/RSS分别记账，不把两个maxRSS之和叫作并发峰值。receipt是在最终manifest和normal terminal之前写的；parent_elapsed字段明确prepublication。外部正常终态仍是最终运输验收的一部分。

## 输出与结论边界

8. 父stdout/stderr各≤512KiB，溢出保前缀并标记不完整、触发终止；各日志close后全字hash回读。父6件cap之和1179648 B、总界2MiB；科学20件总界4MiB；声明联合namespace界6MiB，不把父日志和回执藏进科学4MiB数字。
9. 退出0只表示相应程序按其状态完成。资源UNKNOWN即使有完整20件也不等于全部LP闭合；父保留child scientific_status和all_rational_lower_LPs_closed。任何closed仍仅为固定c^-放松LP，原NN可实现性、权重更新、部署接受都不由载体授予。
10. 原v1实际python3 -B与其提案差异继续保留。本v2准备要求完整指定flags和新输出路径，只有以后实际receipt/argv/正常终态符合才可写成执行事实；本peer不预填这些观察。

静态核只处理源码文字、JSON身份/argv及有限整数预算；不导入或AST解析候选，不执行Popen、DP、exp/log、模型、H、CI或ref。父子源均未由本审修改。科学668行的两个历史问题已由作者精确修复，负审2c4e1ba6e6fa41dc3d64c5ec792c5ccd80bcc8a8仍保留。
