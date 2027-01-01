# Indexed fixed12 gate：13例有限资格待审包

状态：SOURCE_ONLY / NOT_DISPATCHED。Core沿用已发布22550B原件，入口q16_cell_index12x128，返回0/1..12/13/14/15。13个手算案例的期望为：

`[12,1,0,0,0,13,13,13,13,13,14,14,14]`

workload62331字符<65536，使用正常fill_byte和bytes_hex。所有source/input/正式profile身份见SOURCE_FREEZE与REQUEST_SEQUENCE。运行器和retained checker由已成功boolean inline2协调器仅作新身份、13case、不同资源路径预言的适配；没有修改数学Core、源准入、预算或形式化checker。

批准后唯一调用runQ16Indexed13V1，6个输入全文按pin提供。正常链8mutation，context300s/native10s/256MiB，两VM及两native批各13例，0warmup/1rep；同ELF两角色，仅功能观察，不测优化收益。完整收取后唯一retained checker；全局ledger只私留，公开精确本实验投影。详情见EXECUTION_PROTOCOL_V1_ZH.md。

本包未运行Core/VM/native/model或任意旧资格；140 capture路径仍未闭合。本Core的零半径合法不代表旧factor codec零半径可用。Root负责所有ref变更和正式执行。
