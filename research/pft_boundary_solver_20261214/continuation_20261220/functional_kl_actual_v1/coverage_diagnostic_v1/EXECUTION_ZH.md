# 已暴露四臂结果的只读诊断：单次执行入口

本轮只修订诊断源码、协议和外层启动器，并做 AST、文本与字节身份检查。未运行本诊断，未调用模型或优化器，未打开 NPZ 数组。首次源冻结、Git 发布和科学执行由根代理完成。

## 本次修订

原始独立静态审阅保留在 PRIOR_STATIC_REVIEW.json，绑定旧源码 938a8578… 和旧协议 90554fd6…。本轮处理其两个具体问题：

1. 逐行保留 inside/outside/rounding 的平方项、inside–outside 交叉项、proxy–rounding 交叉项以及 inside–rounding、outside–rounding 两个拆分交叉项。保存总平方范数的两种分解和有符号误差，用原来的绝对重建容差 1e-10 核对坐标恒等式、交叉恒等式与两种平方范数恒等式。
2. 最终源码哈希改为受保护读取。读取失败时记录错误、source_sha256=null 和 source_unchanged=false，仍继续写 RESULTS.json 与 FINISHED.json。

这些检查是普通 F64 的重建诊断，不构成舍入误差区间证明；交叉项可以为负，不能作为因果贡献比例。输入身份、原始四个 κ、主臂、0.01 质量门、0.95 严格概率门、零概率容差、SVD 阈值 1e-10 和原始重建容差全部保持原值。原始科学失败不会被诊断通过改写。

## 唯一入口

根代理发布本目录权威 SOURCE_FREEZE.json 后，以协议中的精确绝对解释器启动 execute_registered.py，并提供：

- --source-commit：该次发布的 40 位 commit；
- --source-freeze-sha256：权威 SOURCE_FREEZE.json 的完整 SHA256；
- --run-id：登记的唯一小写标识；
- --inputs：已归档四臂证据的绝对根目录；
- --output：与输入、源码都分离的全新绝对目录。

SOURCE_FREEZE_PROPOSAL.json 只是待审阅候选，不是可执行授权，也不会被启动器当作权威冻结读取。已有输出目录拒绝复用。启动器不更新 Git、不发送网络任务、不重试，也没有备用诊断或数值回退。

## 两层前置门

父控制器先创建 STARTED，再校验权威冻结及所有冻结文件、协议固定值、RESULTS.json、10 个 NPZ 整文件大小与 SHA256。NPZ 的成员身份声明须与已绑定的原 RESULTS.json 一致。这个预检不使用 np.load，不打开成员数组；诊断本体仍在使用成员值之前逐项核验成员身份。

解释器必须逐字匹配：
/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python

同时核对 sys.prefix 确为该 venv。仅比较 realpath 不够，因为 venv 的 python 与 /usr/bin/python3 可能指向同一个基础二进制。Python 3.12.3、NumPy 2.3.5、threadpoolctl 3.6.0 是固定要求。

父控制器只启动一个子进程。子进程再次校验登记、源码和全部整文件输入，核对实际加载的 NumPy/threadpoolctl 版本、实际线程池、一 CPU affinity、nice 和资源上限，随后仅调用一次冻结诊断。所有数组读取都发生在这一显式诊断阶段。

## 资源边界

子进程固定一个允许的逻辑 CPU、一个 BLAS 线程、nice=15、RLIMIT_CPU=120 秒、RLIMIT_AS=1 GiB。父控制器对冷子进程施加 120 秒墙钟超时；该计时包括子进程预检和导入。超时仅终止自己创建的进程组，最多给予 2 秒退出宽限，随后强制终止；不重调度。

RLIMIT_AS 是子进程地址空间上限。CPU affinity 将该子进程限制在一个逻辑 CPU；本脚本不冒称安装了 CFS 配额，也不把 RLIMIT_AS 描述为已测量的聚合 cgroup MemoryMax。根代理的 Hepta 调度层可照既有规范增加 CPUQuota/MemoryMax。父控制器自身只处理小型元数据和分块文件哈希；其预检、末次哈希及总墙钟单独记录。

所有 BLAS 环境变量固定为 1，并在实际加载的线程池上再次确认。诊断和启动器都禁止写入 Python 字节码缓存。

## 原件与终态

外层目录保留 CONTROLLER_STARTED、RUN_REGISTRATION、PREFLIGHT、冻结/协议副本、WORKER_LAUNCH、stdout、stderr、WORKER_STARTED、WORKER_ENVIRONMENT、DIAGNOSTIC_DISPATCH、WORKER_TERMINAL 和 CONTROLLER_TERMINAL。

诊断本身使用外层目录下全新的 diagnostic 子目录，保留其 STARTED、DIAGNOSTIC_ARRAYS.npz、RESULTS、FINISHED。父控制器检查 FINISHED 是否绑定实际 RESULTS 哈希，并重新核验派生 NPZ 整文件字节身份；不为此打开数组。

最终输入和源码哈希逐个受保护读取。单个文件丢失、变更或不可读会让身份门失败，并保留该错误，而不会阻止其他终态信息写出。所有输出目录内文件连同外层回执使用原 2 MiB 总预算；最终回执也纳入精确字节记账。外部 Hepta 作业日志不属于此目录，不能伪称已在该字节量中。

operator_launches、worker_launch_attempts、成功取得子进程的 worker_launches 和诊断 dispatch 分开记录。没有权威子终态时，诊断是否进入保持未知；不能把未知解释成 0 次工作。超时、版本拒绝、输入变化、资源设置失败和诊断失败都保留，不自动补跑。不可捕获的 SIGKILL/主机掉线可能只留下 STARTED；这种情况必须依靠外部作业终态如实归档。

“diagnostic_checks_passed”只表示本次归档重建/描述性核对通过，不表示原始训练或迁移质量成功。new_model_calls、new_solver_calls、new_parameter_fits 和新 holdout 评估始终为零。

## 静态交付的限制

STATIC_REVIEW.json 检查语法、固定字段、源码调用位置、原始输入声明与审阅问题的修补结构。没有执行新源码或模拟异常，也没有验证当前 ROG 连接、文件可达性、资源实际就绪或数值结果。这些门留给根代理发布后的唯一登记尝试。
