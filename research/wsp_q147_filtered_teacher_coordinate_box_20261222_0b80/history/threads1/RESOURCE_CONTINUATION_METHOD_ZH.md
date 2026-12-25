# 固定矩阵的原生单线程续接：待审，尚未执行

原真实事件 H `1a29da91b4c-d253-a1b3` 已明确 durable failed、exit 1，全部子进程终态且日志完整。它完成了 177 世界的矩阵准备：1,377 个教师正支撑状态、1,200 条正概率边、4,569 行比较约束、202,321 个 CSR 非零项，单行盒不可行见证为 0。随后进入一次 LP wrapper 调用并报 `MemoryError: std::bad_alloc`，没有返回参数点；后验进程从未获放行。没有可行或不可行结论，也没有候选收益。

原父 after-fsync 成本为 CPU 3.351319313 秒、wall 4.162603684 秒；成功 prepare 内部算术为 1,230,157 操作、CPU 2.867683107 秒。旧事件与坏分配错误全部保留，不复用原 key。既有 six BLAS 环境变量和单 CPU affinity 不等于显式指定 HiGHS 原生线程数；默认线程池是一个可能原因，现有收据没有证明因果或过去的峰值内存。

此独立续接只增加 `options['threads']=1`，保持 `highs-ds`、presolve、55 秒求解时间、200,000 迭代上限、两项 1e-10 容差、steepest-devex、固定线性保留目标、147 坐标盒及 2^-40 先序裕量。832 MiB 活跃子进程 AS 与 H 1 GiB 不提高。已 pin 的 SciPy 1.16.3 前端对原生扩展选项发一条固定 OptimizeWarning，再原样交给 HiGHS 的类型和值检查。新提案仅允许下面这一条完整通知，保留在 `warnings` 中；其他或额外 warning 均使提案不合格，实际精确后验也独立核同一条字面值与 threads=1。

`Unrecognized options detected: {'threads': 1}. These will be passed to HiGHS verbatim.`

合成资格仍是独立一次固定夹具：81 点、1,065 标签、3,300 比较、4 舍入、12 拒绝、一次合成原 AST head 和一次微型 LP；微型 LP 由 9/16 原始/对偶精确值交叉检查。它验证这个新资源选项的路径，不把旧失败或旧资格更名。预算保持 15/16 CPU、20 秒 alarm、25 秒外 timeout、35 秒 H、832 MiB AS。

真实续接只有 solve、qualify 两个预创建 stdin 门控子进程，不存在 prepare 角色放行。`reuse_preparation.py` 先验证旧 start、durable failed 状态、完整日志、各子进程终态及旧失败类型，然后核旧 prepare/solve 全部 manifest 成员，并核原 8 份矩阵/支撑工件完整 SHA。之后只把原 MATRIX_SEAL 交给一次新 solve；不重建矩阵或重新 BFS。所有旧算术成本单列，不冒称新事件零历史成本。

新父/solve/qualify 硬 CPU 上限之和降为 7+61+86=154 秒；活跃832、等待64、父64的最大 AS 之和为960 MiB。阶段预算不扩，外350/360/390秒接受与监督上限保持。新输出上限72 MiB来自parent8、solve16、qualify32及四日志各4 MiB。所有旧输入、49 Belief 保护、精确行和序列化检查、原 NumPy/BLAS 生产者检查不变。

旧 LP attempt 已开始，新事件如获准最多再开始一次，所以历史最多两次实际 wrapper attempt；不能写成整体只尝试过一次。新点只有完整精确门、原生产者全部教师可达动作一致时，才继承此前过滤教师已完成的 own 177 回报。该线性 retention 目标不是 NDU 最优目标。原177已曝光、每世界CVaR可能变坏、无新64/1024、无生产部署结论均不变。
