# Guard48 R2 保存原件的独立核对

## 输入与权限

本任务只读取已经完成的 qualification 原件。本次不导入原 SDK、packet/reference/author 代码，不加载 ELF，不调用 VM/native，不解码数值数组，不重算算术 oracle。读取 JSON 中已保存的十六进制输入/独立预期输出，计算其字节 SHA，属于保存证据核对。

原资格 job 为 1a2d4974782-5600-3fe9。输入目录固定为 /workspace/scratch/bd719729a748/guard48_r2_saved_custody_v2/originals。原 external/EVIDENCE_MANIFEST.private.json SHA 为 b0c2b490300085fe4474018468ec60e5267c1a95773f59370780f76a416ba0d2，绑定 87 件、5,494,720 字节；manifest 本身和外层终态另存。Root 原始 provider 工具对象绑定到完整小核心 ZIP bb4c9dc1438a7bf0b585d9591f178f4ba209ff0589e7f813bab403011a7df0f7 的对应成员。

完整资格原件已在 Library v0：Guard48_R2_Complete_Qualification_Originals.private.zip，1,788,636 字节，SHA dcd9c712dd59f97c4fc39565801caa406df4b2f20589ae546a76f2aa4da58999。119 个成员包括资格原件、读取回执和 Root 核心原件；它不是全部 source/metadata 任务的总归档。

## 核对顺序

1. 对 87 件原 manifest 输入逐字长度/SHA 核对，末尾再次核对全部 SHA。SQLite 用 mode=ro&immutable=1 打开本地保存副本，前后 SHA 一致。
2. 将两份完整 reference 返回、两份完整 native 返回、四份 entry 参数和 measurements 的 48 行逐一连接。reference 使用原 planned cases；native 使用原 SDK 的 baseline-VM value observation 投影，不混淆两个列表。
3. 仅对已保存对象重现官方 329f 的 _value_observation 字段投影，核 candidate VM 的 values/trap/resources，再核 native 全 prepared expected。此操作不是新的 VM 调用。
4. 分开 26 个完整算术预期、6 个格式拒绝/哨兵不变预期、16 个不支持且没有算术输出 oracle 的例。支持/格式组比完整独立输出 SHA；不支持组仅核返回状态、输入保持和两角色 VM/native 的观察一致，输出继续 discard。
5. 核 128 次独立完整输出哈希比较、192 次双缓冲 parity、192 次输入哈希、64 个 unsupported 输出弃用观察；96 VM 与 96 native 都是原保存返回所报告和逐项核对的旧调用。
6. SDK_JOURNAL 虽以后缀 jsonl 保存，实际是连续的 pretty JSON objects，按 JSONDecoder.raw_decode 逐对象解析。核 21 对工具 INTENT/RETURN、两编译 entry/return，以及四个 attempt→accepted→observed→saved 顺序；不将 entry 当完成。
7. 核 10 个 SQL request 全 completed 且 response 原对象存在于 journal；21 cost 全 completed；原 execution budget owner 已为空；59 artifact 行对应内容文件 SHA；leases/slots/versions 都为空。仅核所列字段、行数及字节，不额外宣称完整 DDL 等价。
8. 核原 worker→outer→provider 退出链，Root 的原 provider 对象必须 succeeded/exit0/complete/durable/terminal、非 timeout。核同一 ELF 两角色、artifact_bytes unchanged。

## 输出与资源

新 audit 目录 create-only，原 qualification 输入不写入。逐输出 O_EXCL/O_NOFOLLOW、完整 os.write/fsync，失败保留 FAILURE 或已完成前缀。新脚本只运行一次，建议外部 timeout --signal=KILL 12s；内部直接退出闹钟 8s、CPU 5/6s、AS 256MiB、一个可用 CPU、单文件 2MiB。失联/退出缺失不能升级通过。执行器当前离线时只保存源，不预填实际通过。

公开 report 只含计数、哈希和边界；完整返回、capability URI、SQLite 和原 journal 留私有 Library。公开 per-case 表只含固定 case ID、角色、状态和核对布尔。

## 结论边界

完整返回对象不是原 native 输出缓冲字节；本任务不会补造未保存的 raw buffer 或 VM 子进程 stdout。独立 expected bytes 不是 actual native bytes。16 个 unsupported 输出没有新的算术正确性断言，status3 溢出例未被本批覆盖。有限 48 例资格不等于所有输入 refinement，不等于真实 708 行字段接受，更不等于质量改善、参数 owner 事务或生产采用。

原 missing-job-directory collector 1a2d4a49696-5600-4073 仍 UNKNOWN，不重放、不 retire。此次已完成的文件逐字回收与本地保存件审计是独立身份。

本源码编写期间只有输入元数据/JSON schema/只读 SQL 形状观察；旧 journal 逐行 JSON 解码初尝试失败后已纠正为连续 JSON 对象读取。没有算术目标重新执行。正式 report 仅由完整冻结核对器成功终态产生。

## 保存件审计 v2 勘误

首个本地 saved auditor 在 artifact_bytes 的精确类型门退出 1：原 SDK 以字符串 "55512" 保存度量，核对器误用了整数 55512。保留旧源码、原工具退出、152 字节 FAILURE。新 v2 只把这一项改为精确规范字符串相等，不作宽松转换；原资格和所有输入不变。重做的是保存 JSON/哈希连接，不重做任何算术 oracle、VM/native 或模型。
