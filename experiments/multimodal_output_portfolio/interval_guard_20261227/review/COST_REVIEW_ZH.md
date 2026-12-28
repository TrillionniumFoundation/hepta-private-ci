# HIA guard 成本独立复核

仅审查现有原件，未重新执行 HIA 或 native。完整 cost.json 的 1,005,339 字节与 evaluation.json 引用的 SHA256 一致；evaluation、build_receipt、cost 的目标 context 一致。

目标 context 有 4 条明确归属记录：candidate 62,945,992 ns，verify 107,855,821 ns，emit 251,623,621 ns，verify 933,166,030 ns。使用 Python 原生整数相加得 **1,355,591,464 ns = 1.355591464 s**，恰好匹配服务给出的评价前 context 工具时间。

原件另有 **4,532 条 context_id=null** 记录，合计 **470,560,877,171 ns**，恰好匹配服务的 unattributed 字段。这些记录没有足够归属依据，不能计为本 guard 的成本；也未按时间邻近、请求名称或序号猜测归属。全部 4,536 条原始记录中没有其它非空 context。

服务单独报告 evaluation through report 为 **11,473,554,057 ns**、native child 为 **7,750,274,225 ns**。后者不再与 evaluation 相加，避免把内部子过程重复计费。评价后的分页、外部模型推理、发现过程、采用成本没有由该快照完整计量。原件明确 external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false、adoption_wall_ns=null，future_execution_count=0；本复核保持这些负结论。

这一结果仅限定到整数 guard 的已有工具与执行记录，不能表述为完整多模态模型的运行成本、后端全面精化或已证明的净加速收益。
