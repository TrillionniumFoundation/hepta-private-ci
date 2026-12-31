# 离线两阶段资源合同

每阶段只用一个已协调CPU、一个Python进程：AS hard/soft256MiB、CPU soft20/hard21秒、文件hard/soft4MiB、core=0。导入候选及资格公共模块之前实际施加限制；--cpu必须在原affinity集合，set后readback为单元素。

run_stage.py从开始即设默认、解阻塞的25秒SIGALRM，后续不延长。公共资格模块为20秒合作截止。派发必须另用外部25秒硬监督，例如GNU timeout --signal=KILL 25s，并保存正式终态，覆盖启动至收据。内部returncode不替代外部监督。

AS256MiB只指唯一Python进程，不宣称GNU timeout或宿主管理器总RSS也受该值约束。没有科学子进程；model audit hook禁止fork/exec/subprocess/socket/SQLite连接。无provider、云分配、新科学请求。

根目录/输入全pin；output是根目录内新独占目录，启动前至少2MiB实际可用空间。35输入776,009B的物化成本单列，不含6.8MiB金融FIELD或任何ODE。每件输出≤1MiB，stdout/stderr另保留。

固定格式：

python -I -S -B run_stage.py source ABSOLUTE_REPOSITORY_ROOT ABSOLUTE_NEW_SOURCE_OUTPUT CPU

python -I -S -B run_stage.py model ABSOLUTE_REPOSITORY_ROOT ABSOLUTE_NEW_MODEL_OUTPUT CPU

只有source真实通过及原件核验后才运行一次model。实际主机、路径、CPU和外监督argv必须事前留存；当前0派发。mkdir/资源/源码hash等前置失败由stdout及原监督原件保留，硬信号不保证finally。

安装、注册、激活runtime和真实provider观察不属于此次离线资格。
