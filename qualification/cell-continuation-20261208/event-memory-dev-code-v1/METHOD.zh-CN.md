# 三状态进程编排：实际运行前源码阶段

该实现遵守已发布的 f620881f 公开 DEV 协议；本提交之前未执行本轮新候选程序。
三个独立状态 worker 顺序传递完整 checkpoint：第一进程执行并学习 R_A1/M_A1；第二进程先冷恢复并查询新任务，再执行 M_A2/B1/C1、幂等重放、零信用反事实和事先计划的撤回；第三进程再次冷恢复并查询。
每个 suite 都有在原件写定之后启动的独立 execution child。父进程保存 PROCESS-ATTEMPT、实际 STARTED PID、完整 stdout/stderr/returncode 和成本；状态进程内回读原始 attempt/execution 才派生并接收标签。
所有程序与状态进程均限一次启动；同目录或同session入口重复调用由 create-only 记录拒绝。launch error、timeout、部分输出和状态失败均保留，不自动重试。
完整 exposure 分母包括 unknown/conflicted/withdrawn；最终报告另保留已声明、已尝试启动、结果文件、不明以及未声明套件数，不能把未观测调用数写成0。
父层 waited worker CPU 与 execution 子进程 CPU 分项记录。前者包括操作系统归入该等待结果的后代用量，不能再与 execution 分项相加。总体墙钟/父CPU从构造PLAN前开始，到最终RESULT序列化之前；模块导入和最终写入另在外层进程成本中。
8 项无候选执行单元测试通过（0.248秒，其中4项为IO合同回归）。新4项覆盖启动失败、超时部分流、伪造派生 observation 与状态worker失败不重启。
下一步固定本源码快照并实际执行预注册的5个suite、3个状态进程。所有source owner信任仍为UNANCHORED；没有旧校准、神经前向、独立确认或采用资格。
