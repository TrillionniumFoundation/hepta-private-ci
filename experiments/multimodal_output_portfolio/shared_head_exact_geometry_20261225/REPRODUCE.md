# 固定两阶段运行入口

候选源码在完整 Git 发布前不得导入科学模块、运行20例或诊断。
root 发布后生成真实 publication 回执，字段必须满足 supervise.source_publication；
不得用准备阶段临时 SHA 或猜测 commit 替代真实回执。

执行器位于 source/execution，子源码由完整 SOURCE_MANIFEST 预验后复制至独立
output/source，实际 child 从这份逐字快照启动。CPython3.14.4 executable SHA、
单CPU、四个线程变量1、实际RLIMIT回读、所有返回前缀和最终实际进程退出均保留。

阶段一唯一资格：
python3.14 -I -S -B execution/supervise.py --role qualify --commit ACTUAL_COMMIT
--executor-manifest EXACT_EXECUTOR_SHA --publication ACTUAL_RECEIPT --output NEW_QUAL_ROOT

阶段二须由root直接读回资格终态与完整归档后单独授权：
同一入口 --role diagnose，另给 --assembly-root ORIGINAL_ASSEMBLY_ROOT
--oracle-archive ORIGINAL_ORACLE_ZIP --qualification-root COMPLETE_QUAL_ROOT
--qualification-manifest EXACT_OUTER_FILE_MANIFEST_SHA --output NEW_DIAGNOSTIC_ROOT。

ORIGINAL_ASSEMBLY_ROOT:
/home/qian-qi/work/ndu-head-gram-training-29c21622-20261225-v3/first_assembly_q1
ORIGINAL_ORACLE_ZIP:
/home/qian-qi/work/ndu-head-action-oracle-29c21622-20261225-v1/first_diagnostic_r2.original.zip

此命令只描述接口，不是执行记录。prepare/AST不导入上述模块。
每role外层h180秒、CPUQuota100、MemoryMax1GiB、nice15；
child CPU100/105、AS768MiB、wait120s、cooperative110s。
wait从launch后开始，不冒称整个executor入口墙钟保证。
任何未知状态只恢复原key/job；首次失败/部分输出不得重试或改精度。
诊断既不导入模型，也不运行旧终端oracle、旧训练或新评分。