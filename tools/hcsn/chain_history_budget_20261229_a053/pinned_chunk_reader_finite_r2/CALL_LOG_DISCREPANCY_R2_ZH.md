# 原日志的可变引用差异

这是对既有原件的只读核对，没有重新运行候选。两份日志各有 441 个事件，递归比较只有 sequence 5 的 value.provider_calls 不同：逐事件写盘的 CALLS.jsonl 为 0，最终 CALLS.json 为 999。

固定 qualifier 的 Journal.event 把传入 value 字典引用保存在列表，并立即序列化到 JSONL、flush 及 fsync。group 1 随后有意把 statistics 返回副本的 provider_calls 改成 999，检验其是否污染 reader 内部统计；sequence 7 再次读取仍为 0。最终列表序列化因此记录了这个副本的后续修改。来源行号与全 SHA 见 CALL_LOG_DISCREPANCY_R2.json。

这是资格记录器最终汇总的快照缺陷。事件发生时的该字段应引用原 CALLS.jsonl；不能把最终 JSON 的 999 解释为执行了 999 次 provider 调用，也不能把两份日志称为逐字一致。原件与代码保持原样，138 条 check 和原 SUMMARY 结果均保留。这不扩大原资格的功能或性能范围，也不掩盖该日志缺陷。

根另行用标准库独立核对完整归档、返回字节、输入守卫及调用序列，625 项检查通过，记录原文在 ROOT_READER_R2_ACTUAL_RECONCILIATION_V1.original.json。该复核没有导入候选或原 oracle，也没有复跑资格；它是运行后证据复核，不能替代原始运行。
