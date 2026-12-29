# 自然四模态研究的独立本地执行

## 目的与身份

本切片使用原始公开科学 CLI 在已授权 ROG 主机的独立目录执行。原 Colab 资源仍受 Login keyring 阻塞；本切片不进入该 runtime，不发出 Colab input/resource attestation，也不改变原 `native_admission.py`。原 Colab staging 与原任务身份保持原状态。本地结果仅归属新 profile `local-natural-phase-cpu600-as16g-v1`。

科学 core 固定为 `a20f39b0358bfd516f9cd217b08cdde7f583448b`，manifest `23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526`。完整 core、其 UPSTREAM_PINS 与精确环境锁逐字检查后，调用原 `verify_memory.py`、`plan_memory_time.py` 或 `run_memory_phase.py`。不改目标、步长、价格、候选数、上下文数、初始化、梯度或选择算法。

环境锁仍是 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，SHA `f76f64b67242e0ccc61ef2cca5bccfe5f7f2213ec38409429ee974a1b2440356`。依赖只安装到本请求独立 venv；完整安装收据另存。相同版本不表示不同主机的全部系统库或浮点结果已经逐位一致。

## 实际资源

`local_resource_runner.py` 在同一科学子进程中设定并实读：RLIMIT_CPU 550/560秒、地址空间16GiB、单文件4MiB、NOFILE64、CORE0；CPU affinity 为一个实际允许的逻辑CPU，nice至少15。父进程对科学子进程使用600秒墙钟期限，超时先请求终止，5秒退出宽限后仍存活则杀死该子进程组。宽限不是可继续做科学计算的额外预算。标准输出、标准错误和退出状态均原样保留。

这是每进程资源控制，不是网络隔离、权限沙箱、整机资源预留或全部后代的聚合内存证明。外层 HeptaRuntime 可以另有实际 cgroup 限制，其身份保存在外层 job 收据；本 runner 不伪称自己设置了 cgroup。程序只运行经散列核验的已授权科学源。原数据与源码在任务前后都核对，完整输出使用原 Store 和增量 journal 保留。

首先运行不导入科学模型的 `resource_probe`，核验实际限制。之后仅运行一次同环境的公开合成资格：不读取自然 bank、checkpoint 或私有目标。该新环境资格是本地执行与时间计划的依据，不能冒称旧 Colab 首次资格重现于相同硬件。

## 按实际测量选择分段

资格成功后，原 `plan_memory_time.py` 从完整资格原件计算固定三阶段时间估计，阈值仍为500秒，系数2与90秒保留量不变。这是调度估计而非最坏情况证明。只有原计划器将三个阶段全部判为可准入，才启动原 prepare/train/eval 三阶段 CLI。若任何阶段估计超过500秒，保留拒绝，科学阶段不开始；随后需要另行冻结候选级本地执行分段，不删候选、不减少上下文、不扩大原600秒墙钟限制。

本地文件系统可保留完整前驱 checkpoint，不适用 Colab 8MiB 私有输入传输上限。该区别是新本地执行身份的明确存储条件，不是悄悄扩张旧云任务。原三阶段 raw/journal 大小上限保持：prepare raw40MiB、train/eval raw72MiB、每阶段 USTAR journal80MiB。原始 raw 与 journal 同时存在，不能把80MiB写成整个本地目录的总占用。其前驱、输入、选择 seal 与输出 manifest 都按完整身份核验。

prepare 使用全部八个既有 train 情境，计算两套完整梯度和六个独立单步候选；train 对全部八候选、八 train 情境完成 actual/soft 比较并冻结选择；eval 在完整 train seal 验证后才读取八个 development eval 情境。两个数据切片此前均被研究使用，因此本研究仍是 development 评价，不是新的总体泛化确认。

## 保全和失败处理

每个 invocation 与输出目录只创建一次；重用工具请求键只用于查询原工作，不重新执行科学步骤。任一失败、超时、不完整 manifest、输入或源码变化都保留原件，并阻止其作为下阶段前驱。不会通过缩小 cohort、替换环境版本或修改阈值重跑成成功。若必须修复新 wrapper，则新源码身份和新的执行原因均单独记录，原失败不会覆盖。

公开 Git 保存 source、protocol、资源及统计摘要；自然媒体、完整 checkpoint 与逐候选原件保存在用户的私有任务目录及可用的授权文件存储。报告明确区分本地结果、既有云结果和仍未确认的云资源释放。
