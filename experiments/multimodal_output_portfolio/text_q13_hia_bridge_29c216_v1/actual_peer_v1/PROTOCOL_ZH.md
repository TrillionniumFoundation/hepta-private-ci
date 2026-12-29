# 已完成 Q13 的一次独立只读验收

输入固定为根已取得的唯一正常作业 `1a2b958b133-49c7-13ea` 的四份 normal 原文、完整 receipt 与完整 ZIP。来源任务 key `ndu-text-q13-hia-first-29c21622-v1`；原源码 MF 为 `b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871`。先检查并保存原始请求/START/终态/两流，再全读 ZIP 的 2408 个成员，之后验证成功声明及每一保存返回关系。原源/输出均只读。

## 此次计算范围

不导入候选，不运行量化器、原 Core 解释器、原参考公式、模型、codec、target、H 或 Git。允许的运算是保存 JSON 的精确整数解析、SHA/CRC/EOF、F64 词与原 JSON 数值的逐词绑定，以及已保存有理证书的四则、大小关系和相互一致性检查。没有新的 affine dot product、Q26 dot product 或 Core opcode 求值。

舍入检查只验证已返回的整数是否满足其保存输入、误差和 ties-even 证书，不重新选择一个舍入整数。Core 检查沿固定 Core JSON 读取保存的 174 项轨迹顺序、u64/bool 类型、五次调用的参数、保存 SSA 值和返回接线；除校验 literal 与保存常数一致外，不执行 opcode。不能把这一结构检查称为新的官方 HIA 证明或逐指令重执行。

原 752 个 class 请求全部与 49 份保存输入、原 6392 个参数词、原八次 reference 的完整请求/返回/checks 绑定。对返回的 A/L/Q、原 epsilon、class bound 做一致性检查；八组各 93 competitor 的差、allowance、严格 slack、保存赢家全部逐项核对。两份 workload 的 376 cases、完整 base64、MAP、六个 u64 参数和 expected u64 与 class 返回一致；Python int 保留全部十进制位数，不经过 JavaScript Number。

## 完整保全与顺序

原 source-run 的 FILE_MANIFEST 顺序必须是 REQUEST→RETURN→CHECKS；每个 CHECKS 的 return pin 必须精确指向已保存完整 RETURN。八组 margin、两份 workload 与 RESULT 汇总也逐项回指这些原件。来源 science readback 实际覆盖其 manifest 中的 2300 个成员；本审计另外全读 manifest 自身，故完整 science namespace 为 2301、总 ZIP namespace 为 2408。不得将两种计数混用。

先保存完整 ZIP inventory、normal 两流与 receipt；失败时另存失败阶段、最后 check 和完整 traceback，不改来源 normal 状态，不把失败前缀标为成功。成功时另存全部 call index、752 类保存值关系表、八组完整最小 slack 摘要、两 workload 身份和独立 READBACK_RESULT。来源档案与本审计报告分开引用。

## 有界执行

独立本机只读进程，CPU 45/50 s、协作 wall 45 s、外层 timeout 55 s、AS 512 MiB、单文件 20 MiB、ZIP/展开总量各上限 80 MiB、最多 5000 个 ZIP 成员、每成员 2 MiB、报告单件 8 MiB、检查流 16 MiB。原实际 ZIP 4,244,045 B、展开 21,276,552 B。无子进程、无自动重试。所有写入仅在新 owned 输出目录 create-only；自己的源 MF 在执行前后复核。

当前任务的只读实际执行授权来自根：文本 V2 delta 完成后可直接执行此已封验收器。该授权不延伸到量化、Core/HIA 执行或任何新科学调用。两份原 workload 为 74,815 / 74,821 B；此验收器不进行 HIA 上传，后续 4×188 拆分属于独立运输/调用合同，不追认为原 workload 已通过服务端 UTF-8 门。
