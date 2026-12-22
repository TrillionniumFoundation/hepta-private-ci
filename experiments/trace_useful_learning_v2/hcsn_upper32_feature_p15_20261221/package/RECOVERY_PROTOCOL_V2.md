# P15 结果保留缺口后的明确恢复复现 run-2

本事件由 root 在获知 run-1 成功退出、随后执行器重连且原临时目录不再存在之后明确授权。它不是自动 retry，也不声称恢复 run-1 的原结果字节。先保留全部已取得的 run-1 工具终态、已读摘要和路径缺失观察，再运行一次相同算法以形成可持久审计的结果。

## 1. 原事件与缺口

原身份 hepta-p15-saved-collocation-d01ae8c518bc-v1，实际 session1878 已 exit0。原 terminal JSON 记录 child CPU 5.830834秒、launcher wall 6.3010360920015955秒、maxRSS67932KiB、输出18,293,471B。已读取的 REPORT/COUNTS/CHECKS 摘要为88 checks、0 errors、32 face记录、344数组/12NPZ；四个Cell均有精确无约束U<Lold，但均gain非法；合法ridge四个J下降、零个U<Lold；四个正alias下界。

这些实际观测不等于全结果保留成功。原/tmp目录在重连后不存在，原18.29MB科学输出尚未镜像；原完整REPORT、array SHA清单和alias成员当前不能取得。没有编造原REPORT的SHA，也没有用2529组推定其成员。原terminal/缺失记录原字保存于 incident-run1/ORIGINAL_EXECUTION_AND_RETENTION_INCIDENT_V1.json。单独的摘要文件会明确标记来自已读取的工具输出。

## 2. 完全相同的输入与运行时

从 main 已验证原件重新读取两个归档：

- 理论/全部原输入476,830B，SHA1879c3597ae879b90011a9027af7719196eaf5badd4de508915498b4bed5f418，27原文件+manifest。
- 实现30,285B，SHA1b1d9bef9e6dae58aa43ddf2ee2cf895f6ca7ab592bfbb15a654cc2f5acfb058，11原文件+manifest。

在 original-theory-v1 和 original-implementation-v1 展开，每个成员校验原manifest。原实现FREEZE b6ef66ea4d4080635a7d1c0bfe45cf6307f2806f338b7906bd8c311de33cc5ee 原字保留。

恢复准备已经逐字检查原Python、NumPy初始化文件/两个数值扩展、OpenBLAS、Fortran与quadmath共7个运行时文件，全部size/SHA一致。结果和全部原pin见 RESTORE_ORIGINALS_RESULT.json。运行时不一致时必须停止报告，不替换版本。本次没有不一致。

## 3. 允许的最小适配

持久目录为 /workspace/scratch/d01ae8c518bc/p15-saved-collocation-recovery-v2。

新的科学身份为 hepta-p15-saved-collocation-d01ae8c518bc-recovery-v2。保持原核心和launcher文件名；仅适配核心的 EXPERIMENT_ID、THEORY、OUTPUT 三个顶层赋值，以及launcher的 EXPERIMENT_ID、OUTPUT 两个顶层赋值。HERE 本来取源码实际目录，不必修改。

THEORY 指向本目录的 original-theory-v1；OUTPUT 为 source/execution-v2。原函数体、算法、列顺序、数据、fixed anchor、尺度、唯一λ、gainfloor、QR/SVD阈值、KKT容差、候选/行数、计数和资源限制全部不变。所有函数体及去除这五个允许赋值后的完整AST须相等；完整差异保存为 SOURCE_PATH_IDENTITY_DIFF.patch。原冻结源也完整保留。

新的来源清单只把原理论文件路径映射到恢复位置，size/SHA保持相同。原runtime路径与SHA不变。原文件中描述run-1的历史元数据仍保持原字，本协议和新FREEZE明确此次run-2身份；不把历史字段改写成新结果。

## 4. 唯一执行与资源

新source/execution-v2必须不存在。对新FREEZE与全部来源再核验，workspace free必须≥256MiB。只执行一次同算法，不自动重试、不补跑失败Cell、不换特征或容差。

原预算原样保持：单CPU/BLAS单线程，CPU soft180/hard181秒，AS2GiB，core wall240秒，outer alarm265秒，总输出32MiB事后检查。全部输出直接写持久workspace，不写/tmp。任何失败/部分产物保留。

这次复现不是新增样本、独立确认集或端到端自由前向实验。native forward/law、目标生成、body VJP/JVP、安装、任务CE均仍为0。

## 5. 完成后的资格与归档

先核真实退出、全部44预期结果文件、所有NPZ成员、dtype/shape/raw SHA与前后输入身份；再立即把全包镜像main并独立file_info/解包校验。输出文件实际数量以真实manifest为准，不用理论数量替代读取。

两个运行的成本都保留：run-1成本没有因数据丢失归零；run-2成本另列，科学求解/特征构建实际重复两次。只对两个事件共有且已读字段进行对照，不声称未保留的run-1数组与run-2逐字相同。

后续只读核全部正alias组的原row→sample position/time，结合已冻结network.rs/direct.rs解释合法输入/同步时序。2529=2560−31只是先前推测，必须读实际成员后才能确认。任何上下文、初始化或消息调度修改须新profile和另行冻结协议；不得将sample ID、target或未来信息作特征，本事件不执行新增native实验。
