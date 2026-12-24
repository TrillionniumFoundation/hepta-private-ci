# Buffer R3：f1七条原义务返回预期，f3地址范围仍超时

实际 H exit=1，完整/持久/终态及双 EOF 已收齐。9 次原检查为2 SAT、6 UNSAT、1 UNKNOWN。f1七条原义务全部满足原预期，包括覆盖性、完整return/abort/Array、cutoff/index及独立八字节前缀规范；覆盖查询耗时约0.000577秒。随后f3地址范围查询使用剩余44.38秒仍返回UNKNOWN(timeout)，后续九次计划检查和八个后续case未运行。

Root全文读取21件原输出266823字节，逐件核SHA/MF，并把九组原查询/独立结果/proof对应。bounds80根和coverage29根共93235字节逐项哈希；新coverage目标完整保留。固定原H和完整fault/cutoff集合没有改变。

整个qualification未通过。外层源码/输入/继承/编译器首末相等；内层source_identity_after与solver_after仍为null，不将f1部分返回提升成全套资格、硬件ISA或whole-affine完成。原失败与完整原件保留，不重放UNKNOWN。ORIGINAL_OUTPUTS.zip逐载荷SHA等于原件，未另跑ZIP parser。
