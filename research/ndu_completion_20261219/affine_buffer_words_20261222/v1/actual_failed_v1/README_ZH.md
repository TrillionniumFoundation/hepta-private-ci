# f1/f3 V1：内存边界查询实际超时

实际 H `1a2a9ebdb92-d253-20534` 已正常落为失败：exit 1、完整持久终态、双 EOF，无强制 timeout/cancel。stdout 前约 60.452 秒。

B01 固定两 body 的绑定通过；B02 只返回两条查询：入口非空性 SAT，f1 的 machine_memory_access_bounds 为 unknown，reason_unknown=timeout，后者耗时约 59.766 秒。其余 16 条计划查询与八个后续案例没有执行。没有局部完整证明或整体通过。

Root 完整读取七件原始输出，共 36,303 B，并将两条原查询及独立结果与部分报告精确核对。ZIP 保存原字节；SOURCE V1、失败目录和原请求均保留。这个 unknown 是证据未完成，不能解释为反例或不可能性。

下一版本应从实际 guard/address 结构推导并核对区间包含关系，改善原边界义务的求解；完整 u64 域、abort 写入前缀、Array 观察及原条件范围继续保留。没有重放本次请求。
