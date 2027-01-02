# 原保存输入对称性审计：正式 Colab 路线实际前缀

冻结源码与独审通过后，Root 将 6 份私有输入通过正式 manifest 准备完成；metadata 阶段退出 0，仅编译定义，没有解码原数组或执行目标。正常 plan 接受源哈希、六输入身份、60 秒 process profile 及八个结果/证明文件路径。

正式 execute 已完成 allocate 和 bind，并产生唯一 adapter job。run 随后返回 OSError，正常 inspect 仍为 RECONCILIATION_REQUIRED；没有收到科学输出或终态。外层 CLI 退出 0 只表示它返回了状态对象。本目录不报告对称性、可行性或训练胜负结果。

正在沿原 identity 使用已部署 diagnose-inputs 检查运输阶段。原任务不换 key 重提，旧 EWMA UNKNOWN 属于另一原 identity。24 维的对称退化判断尚待实际结果；同一 12 维域的 DIRECT/BP 主比较可单独冻结，不能以待审计的对称性当作既知条件。

正式诊断接口以 INPUT_DIAGNOSTIC_ORIGINAL_ROW_SCOPE_INVALID 退出2；该接口拒绝不能判定科学目标的远端执行阶段。
