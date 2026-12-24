# F7 R4：真实失败与完整原件

F7 R4 在约 7.805 秒返回 exit 1。五次求解实际返回：1 SAT、4 UNSAT、0 UNKNOWN；第六个 query 尚未开始。前五项子证明成立，但完整资格没有通过。

两侧各 385 个终态全部 return，完整结果内存均通过 Store8 结构核；随后规范 guard 双射检查失败。这不构成语义反例，也不能当作 F7 refinement 通过。后 14 项资格未运行，原失败和已耗费用完整保留。

ZIP 保存全部 13 个原文件共 1,259,672 B，原 JSON/SMT 文本未重序列化。Root 完整读取、逐文件 SHA、manifest、五个单独结果与 PROOF 一致性及 ZIP 内每个 payload SHA 已核。没有另调用独立 ZIP 解析器。独立复核仅消费 3 个 metadata，范围详见其报告。

后继条件定理：保留同顺序优先 merge、每行都向同一初始数组的同一位置写返回值，并由当前运行同 H/同 AST 的真实 coverage UNSAT 建立覆盖性后，原 return/abort/memory 差异等价于原两条标量返回值差异。R5 实现及执行另行进行；本失败结果不回写。
