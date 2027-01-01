# 一次当前持久化快照的脱敏只读诊断

这不是服务重试，也不调用 `OmsJournal::Init/Replay`。原方法会写入、flush、fsync。新程序只用 Python 标准库和 O_RDONLY/O_NOATIME 描述符读取本次固定配置来源，再在本机内存比较。全部账户、现金、订单和事件正文留在本机，不另写副本；授权/fence/token 文件不在读取集合。

## 绑定范围

旧错误日志没有 OMS/HFX/config 的完整输入摘要，故当前稳定快照不能追认为旧 exit 6 的原批输入。程序明确输出 `historical_exit6_input_identity_proven=false` 和 `current_process_environment_reconstructed=false`。唯一 context 来源是先前 B0 实读且 SHA 固定的 execution.env；任何变化都停止。它的 STATE_DIRECTORY / CREDENTIALS_DIRECTORY 只在本机解析，限定 `/home/alex/` 下；分别拼接三个源码固定 basename，没有目录扫描或任意候选路径。

这不尝试实现整个 systemd 环境继承/覆盖规则。当前进程 environment 未读取，`/proc` 未读取。原 unit 的 EnvironmentFile 及旧 drop-in 绑定在源审稿中，不能据此冒称原进程内存与本次配置完全相同。

## 解析和判据

HFX1/HFXR1 只按已固定源码的字段/整行摘要/原锚关系读取；HFXR1 缺失是源码允许的情况，读取结束再次核仍缺失。OMS 支持完整 plain JSONL 或完整串联 gzip members，拒绝尾垃圾、截断、空记录、重复键、错型和超界。语法有额外保守上限，正常 binary64 之外的输入和不支持数值词法为 UNKNOWN，不当作没有错误。独立 reader 不构成整套原生 parser / runtime 的形式等价证明。

只保留 checkpoint 之后的原 tool/broker 来源及五类生命周期事件；其他记录仍完成格式解析，不能因未选中而允许坏数据。与原代码一致地排除固定配置所指的单独 crypto 合约。最多 8,192 选中事件，保留字段字符串合计最多 16 MiB。不导出 event/account/数量/现金值，也不导出逐值 hash。

评价顺序与原 evaluator 相同：submission→acceptance→execution→strict zero-fill cancellation→accepted unresolved→最终 baseline。输出 E1–E6 每项 evaluations/violations，另列固定 skip-code 和缺字段计数。原函数提前返回后未到达的分支计数为零，**不等于已经证明对应谓词为 false**。无完整输入或最终文件变化，`current_projection_qualified=false`；保留已发生读取/解析成本，不能下“无冲突”的结论。

零成交取消的两类存在性冲突通过预建 command/correlation 集合和坏 status 对集合实现，等价于原两个嵌套存在性检查；它们不推断缺失记录、不把错误消息当取消、不回填任何记录。

## 文件、资源和终末

配置 8 KiB、基线 16 KiB、可选检查点 16 KiB、journal physical 16 MiB。journal decoded 64 MiB；最多 65,536 记录/成员，每记录 256 KiB。所有 descriptor 前后身份及原路径指向均核对，多个文件仍不是原子快照。O_NOATIME 拒绝时停止，不退化成可能改 atime 的读法。

RLIMIT_CPU 20/21 秒、AS 384 MiB、NOFILE 64、NPROC 1、alarm 25 秒；H 为 30 秒、25% CPUQuota、nice 19、MemoryMax 512 MiB，进程固定一个现有 affinity CPU。成功验收需自 CPU <19 秒且 wall <24 秒；H/系统资源是各自限制，不把它们相加成虚构硬上限。只有 stdout，正常累计 64 KiB 写前帽；外层不可预期异常仅固定 ABORT 文本，不输出异常原文。

原 H durable exit 0、完整 RESULT/TERMINAL、postflush 检查均满足才算诊断完成。若源身份、路径、模式、权限、空间、输入或预算失败，保持原失败及 UNKNOWN，不能换 key 或扩大读取。完成诊断不代表 runtime 可恢复、市场可用或授权可以下单。

## 准备状态

当前只生成源码、AST parse 和源文件字节身份。没有导入/执行该诊断，没有开实际 env/HFX/OMS 载荷，也没有合成资格或现场算术试验。根已授权此具体只读诊断，完整源码供最后静审后冻结唯一请求。
