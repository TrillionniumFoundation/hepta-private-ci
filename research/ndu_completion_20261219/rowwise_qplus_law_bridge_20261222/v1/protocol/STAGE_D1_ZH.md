# D1：直接压缩输出与实际工作账本（SOURCE ONLY）

`bridge_io.py` 仅在获准的唯一科学进程中使用。JSONL 直接 gzip，数组直接 streaming ZIP/NPZ；没有完整未压缩 spool，也不重新执行或重试失败写入。当前仅 AST/身份检查，尚无压缩量或耗时实测。

真实压缩 writer 总写入上限为 1 GiB 减 8 MiB，保留 8 MiB 给入口/外层记录；单件 128 MiB、单 JSON 行 16 MiB、每 JSONL 卷未压缩预留 128 MiB、单 NPZ 原数组载荷 64 MiB。每次底层 write 先检查空间预算，再记录实际返回字节；部分写、write/flush/fsync/close 和编码/格式上限错误永久锁存。JSONL 的 raw_reserved_bytes 在写入前预留，只有完整写入+flush 后 records_written 才增长；失败时不能把预留称为全部已保存。最终外层另核完整输出实际大小及 manifest；超过限制真实失败，不能减行或重跑。

48 个完整审计卷，每卷 32 行：保留全部节点概率/整数表、每次 dense 的输入/输出身份和实际返回、完整 P* 历史概率、精确 TV/reward 差、两端新区间及全部逐行负项；同时保存新图像/feature/logit、旧新 q+ 的四个 u64 limb 和 output pushforward。普通失败还尝试封存已完成前缀和未完成行数组，NaN/-1 仅能留在明确 partial NPZ，不计为通过。

`work_accounting.py` 从实际调用日志区分 attempts、operation_returned、validated_returned；注册 MAC 只从真实返回 dense 累加。draft/T/I 调用数由实际对应首层返回统计；完整通过还要求全层实际数量及费用严格等于固定计划。q+ 编译与 reference 分开记录完整返回；失败内部未完成 reference 不假定其精确访问量。

所有固定总数来自 WORK_PLAN 而非数据筛选：30 见证 +1536 full-row、774390 dense、1046339328 MAC、59 次输入 NPZ 打开/58 个不同文件/1344 个旧 BATCH 成员。随机抽样、模型 tree、反向/优化器和 Hepta FFI 在本源码中没有调用；不声称 Torch/NumPy 内部初始化没有 RNG 或 native CPU 执行。I/O 时间记录与总 attempt 时间独立，不能把 dense 注册 MAC 当总 CPU 时间。
