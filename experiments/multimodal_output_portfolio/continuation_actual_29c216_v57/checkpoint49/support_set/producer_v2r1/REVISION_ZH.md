# v2r1：AS-B01 有限关闭修订

原 bb509805 的工作处理器只抛异常；一次性工作 alarm 已消费后，数学层 failure 文本与入口 traceback 格式化先于 finally 的关闭时钟，因此存在无关闭 alarm 的 unwind 区间。原包为未运行 SOURCE_ONLY，根不派发它；本报告不改写旧历史。

新运行入口只增加两个 close_clock() 调用：alarm 在 CLOSING 检查之后、raise 之前；main 的 except 在任何 str/traceback 之前。close_clock 是原 once-only 函数，设置 CLOSING 后取 min(START+180s, now+60s)，finally 不重置。关闭 alarm 分支直接 os._exit(124)。原CPU90/120、AS256MiB、单CPU/nice15、3MiB/32MiB保存帽、120/60/180时间值不改。

正工作超时进入数学层 except 之前已有关闭 alarm；普通数学异常的内层保全期间原工作 alarm 仍在，其处理器会启用关闭 alarm，入口 except 再立即启用一次性关闭。没有在异常文本格式化、错误原件写入或 source-after 之间取消关闭 alarm。硬截止可能只有部分已 fsync 原件，不能宣称完整receipt必然存在。

三份 source/as2_*.py 原字不变；输入3ac15、理论47d227、共同字段合同aca4、全部20例/39根及负例分工不变。SOURCE/任务执行路径和idempotency key变为新的v2r1 namespace；数学schema仍v2，独立reader必须改为精确新MF，不能接受兼容任意源码。新actual均null。

此修订只做源码、AST结构和元数据/完整ZIP核验；未触发真实 alarm、未调用数学函数或运行入口，不冒称定时实验通过。
