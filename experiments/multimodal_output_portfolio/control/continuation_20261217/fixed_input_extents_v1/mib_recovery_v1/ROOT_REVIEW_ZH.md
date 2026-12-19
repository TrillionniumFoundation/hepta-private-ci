# 1 MiB 恢复核心：ROOT 审阅与实际执行状态

## 审阅对象

固定源码 `fc27b10df397aba2643c424a0d1f2f08b0f0a535`，37767 字节，SHA256 `96dcdefa0db25a603e89bc5d9095bc35805fd26e29e9dfad82ab7d89cd1b47f3`。ROOT 已逐段阅读全文，并重新从 Git 原始文本完成 724 项纯数据检查：33 个变化块正反向重建、四个保留函数（函数边界不包括分隔空行）、旧 recovery11 历史适配、四组固定计划及 86 个范围/对应进程参数/父状态。独立审阅 blob 是 `4b21b0a999c69726a3ff830a90ac899bb47e7b02`，以随附原文为准。

检查没有执行候选 Python、模型、解码器或科学实验。原本 2 MiB 恢复11的 _02 候选未放置、未启动；本版 _03 保留旧未知任务的八份围栏历史和未知成本，不把未知时间/流量写成零。

## 资源与方法选择

固定失败范围重新划成不大于 1 MiB 的子范围，完整 canonical extent 仍需所有子范围实际接收并重新验哈希。四个案例计划总共 86 次 GET / 90056458 请求体字节，单任务仍是两条 HTTP 流、20 秒 socket、内部 840 秒 / H 900 秒、1 GiB 内存、CPUQuota 100、nice 5，无自动重试、重定向、HEAD 或替换来源。旧失败、未用部分字节与未知成本保留。此变化只处理数据取得，不改样本、训练目标或测试结论。

## 实际 source 放置

旧 CREATE_SOURCE.json 的 mode 参数不被正常 H binary_write 接口接受，首次调用返回参数错误、没有创建文件。ROOT 仅移除此字段，使用四个合法字段创建一次；源码当时完整回读一致。本轮持久化记录含新一次正常 file_info：同一路径、同一版本、37767 字节、上述 SHA256，mode 384。上下文恢复前的 write/full-read 原始 MCP 响应没有保存在本次 Git 记录中，不重造该原始响应，也不重写已存在源码。修正后的请求另存 CREATE_SOURCE_VALID_REQUEST.json。

## 已观察到的真实执行

- epic15_02：job `1a28ba15d0b-774e-693c` 成功退出0，完整 stdout 35514 字节已接收并保存为 blob `6c0ed3c7a87462eee4faf56f74de4977e5a2ddb3`。8/8 个子范围，e224 完整 canonical，8388608 字节，wall 22.454498668201268 秒。
- epic14_01：job `1a28ba334f7-774e-6948` 正常状态为成功退出0，完整持久 stdout 54165 字节；这里保存权威状态，完整 receipt/records 由后续接收记录补充。一次全文接收 MCP 超时，不据此重跑计算。
- epic17_01：job `1a28ba7ae09-774e-6955` 正常启动已保存；最近一次状态读取发生 SSH original deadline expired。此检查点不把读超时当成任务失败、成功或静止证明。
- epic11_03：本检查点尚未启动。

原 prepared DELIVERY 的 prepared_only/peer pending 是当时状态，原文保留；本文件和 actual/ 下原始响应记录其后发生的审阅与动作。现有 assembler/P 不兼容新模式，必须完成明确的版本适配后才能接纳。尚未完成16个 EPIC 对象的发布方完整 MD5；没有64样本自然 bank、训练或自然数据增益结论。
