# F7 R5 metadata01：实际通过与完整原始证据

本次 H `1a2a9cb0fcb-d253-200fc` 正常退出 0，complete、durable、终态确认及 stdout/stderr 双 EOF 均取得。16 个案例全部通过；11 次实际查询为 5 SAT、6 UNSAT、0 unknown。整段在 stdout 前耗时 22.697685244958848 秒，原 60/40/160/180 秒边界保留。

原先阻塞的返回值/内存查询已通过：同次原 coverage 查询 UNSAT；两侧各 385 个完整终端行均为同一初始内存上的 Store8，故原优先序 merge 的完整可观察违例可约简为原 rv != mv。没有跨侧 guard 双射、互斥或新增 SMT 前提。实际第六查询求解 13.369102490134537 秒，原循环与第七 invariants/no-cutoff/no-abort 义务保留。

ZIP 包含全部 25 件原始输出（2,462,355 B），包括完整 proof、全部 11 份查询及各自结果。Root 全文读取并核 SHA/MF，逐项连接独立 query/result 与当前 proof；归档使用原始 UTF-8 字节，没有重新序列化 JSON。ZIP 每个 payload SHA 已核，未另行声称独立 ZIP 解码器验证。

结论范围是固定私有 ABI 和保留前提下的完整局部 f7 Python Core/x86 模型与 f6 jam 组合；硬件 ISA、公共调用可达性、整 affine 三缓冲效果、公共 lowering_refinement 与 production 准入仍未由本次结果建立。R1–R4 原失败保留。
