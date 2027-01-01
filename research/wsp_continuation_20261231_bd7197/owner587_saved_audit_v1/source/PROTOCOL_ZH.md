# 587 已完成事务：完整保存数据独立审计

## 范围与原件身份

唯一输入为已完成私有 ZIP：13,671,012 B，SHA256 `2599fd4a29c06d5a09c52ed0023f6f2f74a7f7407f2223e02c109971c6b1d67e`。原科学 job 为 `1a2d2a52e84-5600-1a45`；原结果 a24c70f7…e3698、外层 13eb79b5…24ff2，原工具观察 0b400be1…cba99。包有 2,641 原件共 43,371,683 B，加 custody 自身三件，共 2,644 成员。审计读取已经封存的六份 SQLite；不打开 live service 数据库，不恢复、退休或重派任何 SDK 身份。

这次是新的保存数据计算。不得称为零计算：它将独立解码 1,182,208 个 F32 字、累计 591,104 对差平方和/父平方和、重建 578 个页结果与 4 个合并结果，读取并比较实际保存的全部原生输出字节。新 SDK、编译、VM、native、模型、forward、随机生成、训练和候选选择均为零。原 90 fixtures 不替代本次完整图像审计，本次完整图像审计也不证明任意图像上的原生 refinement。

## 执行与资源

Root 是唯一派发者。新 idempotency key 和新的输出目录只允许一次成功或失败尝试；任何失败不得改写原科学终态。完整请求以固定原复制式 venv Python 的 `-I -S -B -c` 执行，stdin 带源码和独立 config；脚本比较 sys.orig_argv 的实际 -c 原字、stdin 源 SHA、Python 完整版本与 invocation 路径。

成功总墙时从第一行 monotonic 起 55 秒，包含解压、核验、报告、fsync 和最终门；provider 60 秒、1 CPU、512 MiB、nice 15。CPU soft/hard 45/46 秒，AS 512 MiB、FSIZE 16 MiB、core dump 0。累计 ZIP 解压读取上限 256 MiB；每成员 16 MiB；新输出最多 32 件/32 MiB。没有子进程、网络、动态目标载入。Python audit hook 只允许固定输入 ZIP 只读和新输出根，禁止模型/数值运行库/SDK/随机模块导入；这是源级访问守卫，不宣称 OS syscall sandbox。

SQLite 使用自己刚复制的 saved bytes，`mode=ro&immutable=1` 和 query_only；每份 integrity_check 后核副本原字。原 ZIP 起始整 SHA、所有成员 CRC/SHA 和最终 stat 必须通过。成功文件仍需外部真实 exit 0，文件内 completed 不能代替 provider 终态。

## 独立算术

有限 F32 字的值为整数 I 乘 2^-149：次正规 I=fraction；正常 I=(2^23+fraction)·2^(exponent−1)，符号单独施加，正负零均为整数零。每页独立求 S=Σ(I_E−I_P)^2、D=ΣI_P²，不调用原 exact_reference 或任何 task 函数。完整域 |I|<2^277；591104<2^20，因此 S<2^576、D<2^574，原 9-limb 页面容量足够。非零完整 D 必须为正。

阈值固定原 binary64：k=5764607523034235，层 q=60、全局 q=61；比较 S·2^(2q)≤D·k²。页与合并输出按原 wire 的完整 160/384 B 独立打包，对照 saved native buffer、SQL artifact 内容、receipt 和日志。全局直接合并 578 页，不合并三个 PASS 布尔值。原 CPU 范数只核保存报告和来源；不重新运行 float reduction，也不声称整数门取代原 CPU 门。

## 事务、锚与生命周期

从保存的 child 与 DIRECT 完整 9988 B safetensors 容器独立解析六个原因子。只允许 model.scorer.3.A 的固定 [6912,9984) 段；其他五因子（含 B）、header 和尾字节逐字不变。固定 B 非零，A 为 768 词且实际 768 处变化。原 parent/base/snapshot 三层锚、原预算及固定计划 hash 全部保留。

读取 forward 与 inverse page 的原 readbuf/mutbuf，以索引/expected/target 的 768 triples 独立重建输出；完整 target-word IR 必须等于这份已保存写集与实际旧 typed head。stage、inverse restore、postcommit 的五个实际 runner 返回分别为 0/1/5/0/6；完整 child/A 还原。CPU private receiver 的指针/状态还原只按保存的原源码观察证据审核，不以本审计伪造一次新的 tensor 操作。

分别比较 owner、parameter、norm 三库的所有原逻辑行：owner generation 不变、epoch+2；只有两个完成的原 stage/decision operations；两个 service 各新增两个 fresh lease 且全部 inactive。旧行不改；sqlite_sequence 只允许单调，不宣称数据库字节完全不变。验证新增 artifacts/requests/costs 的精确有限集合和全部保存字节。逐事件核 582 norm intent/entry/return、5 parameter entry/return、4 acquire/release 成对及顺序，不用 producer 总计替代日志。

## 证据边界与公开投影

source 58 冻结、65 交付与六份后来控制文件区分；metadata 11 件；run 2546 清单加终态/清单自身共2548；继承原件11。此审计不重新读取 1GB 原 runtime 闭包，只核保存的绑定与原成功 postcheck。原 cgroup 文件证明已保存的一次 1 CPU/1 GiB/nice15 观察，不外推连续观测。

公开报告只含显式统计、SHA、精确整数与有限结论，排除 SQL 原行、lease IDs、artifact capability URIs 和原工具私有对象。原完整 ZIP 和六个审计 SQL 副本只作私有 custody。没有 checkpoint 生产采用、live model pointer patch、金融收益/NDU 质量提升或旧失败重分类声明。新审计 failure 的前缀 counters 不等于完整工作量。
