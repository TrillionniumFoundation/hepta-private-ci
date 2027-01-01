# OTEL 实际费用观测链：20 源完整审计

固定 canonical 85f378d4738b655294ff3b31647a2817ba87232c，完整语义审阅新增20件，从1704推进到1724/3898，余2174。Root核全文包、连续EOF范围、精确父余集及20件当前研究源码原字；支持复读不计增量。

实际链为 core配置 → provider → metrics/SessionTelemetry → runtime summary。已确认启用/禁用、取消、Delta reset、失败告警和shutdown路径。token/墙钟/estimated_usd是观测，不是共同条件费用law；应由真实执行owner保留费用和未知结果，再投影遥测。shutdown timeout不是worker静止，preview限额也不是上游输出总量限额。

未确认本闭包需要立即修改的新P0/P1；不增加任意cap或移除既有隐私/禁用规则。完整源、逐件notes、支持调用链及失败取回历史在两个原始包中。两个包全部实际SHA和集合已核同，fresh readback记录绑定f8研究源；不声称current main全仓已审完，不把源码审阅当Rust测试。
