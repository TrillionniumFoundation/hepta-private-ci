# Buffer R2 实际失败与局部进展

固定 H 完整结束且 exit=1、双 EOF。地址范围等价约简查询与栈/ABI 查询均返回 UNSAT；随后终态覆盖返回 UNKNOWN(timeout)。实际 4 次检查为 1 SAT、2 UNSAT、1 UNKNOWN；其余 14 次计划检查、八个后续 case 与 f3 未执行。

Root 全读 11 件原始输出、110742 字节并连接四组 SMT/独立结果/proof；80 个保留 bounds 根及35265字节逐项核验，checked goal 为 false。外层源码/输入/继承/编译器首末身份相等；内层 source_identity_after 和 solver_after 因失败仍为 null。整个 qualification 未通过，不重放 UNKNOWN。

原件无损保存在 ORIGINAL_OUTPUTS.zip，索引列出每件原SHA与载荷偏移。仅核对 ZIP 载荷原字节，不声称另跑 ZIP parser。原 R1/R2 失败保留；新的覆盖性推导须独立审阅并实际执行。本结果不构成 whole-affine 或硬件 ISA 证明。
