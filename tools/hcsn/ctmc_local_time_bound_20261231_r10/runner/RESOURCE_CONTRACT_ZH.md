# R10 单进程执行与原件合同

状态：本包装只做AST静态准备，尚未执行保存算术。逻辑请求 hcsn-ctmc-local-time-r10-20261231-v1；科学源为28c9c00c816b3fad326ee8cbb8a67bbae26eb40c，SOURCE_MANIFEST SHA256 4f2bad69e823ddd4bd3054e3512b3757eac302dc638f6204fbb0ae2ceed50e5d。数学、768格、Q192、原参数和1/50门完全不变。

## 1. 资源及范围

run_isolated.py和localize_saved.py通过同一个Python进程的runpy顺序执行，不创建科学子进程。无需反向重建或后台worker；H原任务终态仍须独立读取，不能因包装写出收据就声称进程已经回收。正式H外层timeout=35秒、MemoryMax=268435456字节、CPUQuota=100%，nice=10。H服务/监督进程另列，不声称所有服务内存都包含在Python地址空间。

包装在模块入口记录START，明确解阻塞SIGALRM并读回，安装SIG_DFL和不可延期的25秒ITIMER_REAL，随后才导入其余标准库。25秒覆盖前置检查、复制、runpy、后读、ZIP和最终状态写入。OS默认终止到时不运行Python finally，因此必须保留最后落盘证据，未知RAM不能谎称已保存。H35秒是独立外层硬监督，不把多出的10秒用作新科学预算。

科学运行前设置实际affinity={0}，RLIMIT_AS=(192MiB,192MiB)，RLIMIT_CPU=(20,25)秒，RLIMIT_FSIZE=(32MiB,32MiB)并读回；同时读取实际统一cgroup的memory.max=256MiB与cpu.max恰为一CPU。后置再读资源、掩码和cgroup。单CPU允许顺序运行，不能与其他活动科学任务占同一核。主体自己15秒门含读取/哈希、解析、768格、阶段快照和后读；最终结果编码和归档独立列在完整25秒中。

## 2. 路径与来源

唯一输出目录为 /home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-local-time-r10-20261231-v1。父路径须canonical且存在；读取真实/proc/self/mountinfo最长唯一挂载，拒绝RAM、overlay或模糊挂载。statvfs可用容量至少128MiB。输出mkdir为exclusive，既有目录拒绝、不清理、不覆盖、不重放；H UNKNOWN只恢复同原任务身份。

科学SOURCE_MANIFEST在runpy前按固定SHA核对，并逐项验证3科学文件全部字节；自身runner及本合同也按RUNNER_MANIFEST核定。输入是完整R9 RESULTS，4,624,366字节/SHA a56cefea86d7c21bb3e9d45b73f08982b003c2cb1b17b8c2c9730c0a542b746f，绝不缩减为compact。完整输入、科学源、manifest、runner和本合同复制到自有目录，exclusive写入/fsync/逐字回读，然后才开始runpy。

单个R9输入已超过当前Colab private CPU600的4MiB单件门；公共入口亦不接受此外部输入方式。正式派发仍记录已核当前合同证据，不能用URL、拆件或压缩源绕过准入；Kaggle401仅在对应实际fresh或历史观察的日期归属内陈述。根批准后由正式H受控ROG执行，准备/传输/来源核验费用另列。

## 3. 判断与生命周期

包装分别读取科学RESULTS和EXECUTION_RECEIPT，核完整SHA/UUID、原R9拒绝不变、6通道/768格完成、所有新格门、15秒、零新模型调用和未采用runtime。entry_exit必须与真实科学acceptance一致，但exit0本身不代替任一门。

源与输入的原始路径和自有副本全部后置读回、比较原字节；资源继续满足。ZIP包含全部现存完整输入、源、日志、科学结果/进度与包装前置收据，ZIP单文件上限32MiB，逐一解压读回成员长度/SHA。最终WRAPPER_STATUS在ZIP完成后另写，避免自指；该最终状态必须与原ZIP一并外部保存。ZIP和JSON的写入/回读实际耗时属于总截止。

只有数学门、全输入/源/资源/归档/时限都通过才acceptance=true。科学充分界拒绝保留完整面板，任何异常保留已挂载writes、postflight、archive成员前缀。开始写源/输入之前先把write intent落盘；core每16格持久化。SIGALRM、RLIMIT或外层强杀仍可能使之后RAM不明，须据H终态与现存原件如实记录，禁止把缺文件当作没有运行并另开同键或新键补跑。

普通Python异常尝试完成后读与归档但不能越过仍在运行的25秒timer。无子进程，因此没有单独session遗留；H的stop/cancel/reconcile仅针对唯一原任务，不能泛杀。0新ODE/jet/exp/trig/参考/轨迹是源码语义及固定记录，不意味着保存有理数、哈希、压缩或传输没有计算成本。

## 4. 实际执行前冻结项

RUNNER_MANIFEST绑定包装和本合同真实字节；EXECUTION_PLAN另外固定正式可执行argv、cwd、H资源和唯一key。源码/manifest/计划的只写与AST不算保存算术完成，后续唯一实际执行必须另有UUID和收据。当前不得报告R10任何数值结果。
